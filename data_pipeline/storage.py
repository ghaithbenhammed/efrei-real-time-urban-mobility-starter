"""Persistance PostgreSQL et Cassandra."""

import logging
import os

import pandas as pd
import psycopg
from cassandra.policies import DCAwareRoundRobinPolicy
from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster
from cassandra.concurrent import execute_concurrent_with_args
from dotenv import load_dotenv


load_dotenv()

logger = logging.getLogger(__name__)
EMPTY_COLLECTION_ERROR = "Collecte vide : stockage annulé."

COLUMNS = (
    "bike_id",
    "vehicle_type_id",
    "lat",
    "lon",
    "battery_pct",
    "range_km",
    "battery_status",
    "is_disabled",
    "is_reserved",
    "is_available",
    "last_reported",
    "ingested_at",
    "data_age_seconds",
    "weather_at",
    "temperature_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_kmh",
)


def to_native(value):
    """Convertit les valeurs Pandas en types compatibles SQL."""
    if pd.isna(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if hasattr(value, "item"):
        return value.item()

    return value


def vehicle_rows(df):
    """Prépare les lignes pour les bases de données."""
    return [
        tuple(to_native(value) for value in row)
        for row in df[list(COLUMNS)].itertuples(
            index=False, name=None
        )
    ]


def build_metrics(df):
    """Calcule les indicateurs métier d'une collecte."""
    if df.empty:
        raise ValueError(EMPTY_COLLECTION_ERROR)

    return (
        to_native(df["ingested_at"].iloc[0]),
        len(df),
        int(df["is_available"].sum()),
        int(df["is_disabled"].sum()),
        int(df["is_reserved"].sum()),
        int((df["battery_pct"] < 20).sum()),
        int(df["is_available"].isna().sum()),
        to_native(df["battery_pct"].mean()),
        to_native(df["range_km"].mean()),
    )


def postgres_connection():
    """Crée une connexion PostgreSQL."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "urban_mobility"),
        user=os.getenv("POSTGRES_USER", "mobility"),
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


def save_postgres(df):
    """Enregistre l'état actuel et les agrégats."""
    metrics = build_metrics(df)
    rows = vehicle_rows(df)

    columns = ", ".join(COLUMNS)
    placeholders = ", ".join(["%s"] * len(COLUMNS))

    insert_query = (
        f"INSERT INTO vehicles_current ({columns}) "
        f"VALUES ({placeholders})"
    )

    with postgres_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM vehicles_current")

            cursor.executemany(insert_query, rows)

            cursor.execute(
                """
                INSERT INTO fleet_metrics (
                    ingested_at,
                    total_vehicles,
                    available_vehicles,
                    disabled_vehicles,
                    reserved_vehicles,
                    critical_vehicles,
                    unknown_availability,
                    avg_battery_pct,
                    avg_range_km
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ingested_at) DO NOTHING
                """,
                metrics,
            )

    logger.info(
        "PostgreSQL : %s véhicules enregistrés.",
        len(rows),
    )


def save_cassandra(df):
    """Enregistre les snapshots historiques."""
    if df.empty:
        raise ValueError(EMPTY_COLLECTION_ERROR)

    hosts = os.getenv(
        "CASSANDRA_HOST", "localhost"
    ).split(",")

    cluster = Cluster(
        contact_points=[host.strip() for host in hosts],
        port=int(os.getenv("CASSANDRA_PORT", "9042")),
        connect_timeout=10,
        protocol_version=5,
        load_balancing_policy=DCAwareRoundRobinPolicy(
            local_dc="datacenter1"
        ),
    )

    try:
        session = cluster.connect(
            os.getenv("CASSANDRA_KEYSPACE", "urban_mobility")
        )

        columns = ", ".join(
            (*COLUMNS, "snapshot_day")
        )

        placeholders = ", ".join(
            ["?"] * (len(COLUMNS) + 1)
        )

        statement = session.prepare(
            f"INSERT INTO vehicle_history ({columns}) "
            f"VALUES ({placeholders})"
        )

        consistency = os.getenv(
            "CASSANDRA_CONSISTENCY", "ONE"
        ).upper()

        statement.consistency_level = getattr(
            ConsistencyLevel, consistency
        )

        ingested_index = COLUMNS.index("ingested_at")

        rows = [
            (*row, row[ingested_index].date())
            for row in vehicle_rows(df)
        ]

        execute_concurrent_with_args(
            session,
            statement,
            rows,
            concurrency=32,
            raise_on_first_error=True,
        )

        logger.info(
            "Cassandra : %s snapshots enregistrés.",
            len(rows),
        )

    finally:
        cluster.shutdown()


def save_data(df):
    """Persiste une collecte dans les deux bases."""
    if df.empty:
        raise ValueError(EMPTY_COLLECTION_ERROR)

    save_cassandra(df)
    save_postgres(df)
