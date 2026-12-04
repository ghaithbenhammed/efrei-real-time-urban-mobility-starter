
"""Accès aux données métier."""

from backend.database import get_postgres, get_cassandra
from backend.schemas import VehicleFilters
from datetime import datetime, timezone
from cassandra.util import Date

def fetch_all(query, params=()):
    with get_postgres() as connection:
        return connection.execute(
            query, params
        ).fetchall()


def fetch_one(query, params=()):
    with get_postgres() as connection:
        return connection.execute(
            query, params
        ).fetchone()


def build_filters(filters: VehicleFilters):
    conditions = []
    params = []

    mappings = (
        ("battery_pct <= %s", filters.battery_max),
        ("battery_pct >= %s", filters.battery_min),
        ("range_km >= %s", filters.range_min),
        ("range_km <= %s", filters.range_max),
        ("is_available = %s", filters.available),
        ("vehicle_type_id = %s", filters.vehicle_type),
    )

    for condition, value in mappings:
        if value is not None:
            conditions.append(condition)
            params.append(value)

    where = (
        " WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    return where, params


def get_kpis(filters: VehicleFilters):
    where, params = build_filters(filters)

    return fetch_one(
        """
        SELECT
            COUNT(*) AS total_vehicles,
            COUNT(*) FILTER (
                WHERE is_available IS TRUE
            ) AS available_vehicles,
            COUNT(*) FILTER (
                WHERE is_disabled IS TRUE
            ) AS disabled_vehicles,
            COUNT(*) FILTER (
                WHERE is_reserved IS TRUE
            ) AS reserved_vehicles,
            COUNT(*) FILTER (
                WHERE battery_pct < 20
            ) AS critical_vehicles,
            COUNT(*) FILTER (
                WHERE is_available IS NULL
            ) AS unknown_availability,
            AVG(battery_pct) AS avg_battery_pct,
            AVG(range_km) AS avg_range_km,
            MAX(ingested_at) AS last_ingestion
        FROM vehicles_current
        """ + where,
        params,
    )


def get_vehicles(filters, limit=10000, offset=0):
    where, params = build_filters(filters)

    return fetch_all(
        """
        SELECT *
        FROM vehicles_current
        """ + where + """
        ORDER BY bike_id
        LIMIT %s OFFSET %s
        """,
        (*params, limit, offset),
    )


def get_critical_vehicles(filters, limit=10000):
    where, params = build_filters(filters)

    where += (
        " AND " if where else " WHERE "
    ) + "battery_pct < 20"

    return fetch_all(
        """
        SELECT *
        FROM vehicles_current
        """ + where + """
        ORDER BY battery_pct, bike_id
        LIMIT %s
        """,
        (*params, limit),
    )


def get_battery_distribution(filters):
    where, params = build_filters(filters)

    return fetch_all(
        """
        SELECT battery_status AS category,
               COUNT(*) AS count
        FROM vehicles_current
        """ + where + """
        GROUP BY battery_status
        ORDER BY battery_status
        """,
        params,
    )


def get_range_distribution(filters):
    where, params = build_filters(filters)

    return fetch_all(
        """
        SELECT
            CASE
                WHEN range_km IS NULL THEN 'Unknown'
                WHEN range_km < 10 THEN '0-10 km'
                WHEN range_km < 20 THEN '10-20 km'
                WHEN range_km < 40 THEN '20-40 km'
                WHEN range_km < 60 THEN '40-60 km'
                ELSE '60+ km'
            END AS category,
            COUNT(*) AS count
        FROM vehicles_current
        """ + where + """
        GROUP BY 1
        ORDER BY 1
        """,
        params,
    )


def get_status_distribution(filters):
    where, params = build_filters(filters)

    return fetch_all(
        """
        SELECT
            CASE
                WHEN is_disabled IS TRUE THEN 'Disabled'
                WHEN is_reserved IS TRUE THEN 'Reserved'
                WHEN is_available IS TRUE THEN 'Available'
                ELSE 'Unknown'
            END AS category,
            COUNT(*) AS count
        FROM vehicles_current
        """ + where + """
        GROUP BY 1
        ORDER BY 1
        """,
        params,
    )


def get_metrics_history(hours=24):
    return fetch_all(
        """
        SELECT *
        FROM fleet_metrics
        WHERE ingested_at >=
            NOW() - (%s * INTERVAL '1 hour')
        ORDER BY ingested_at
        """,
        (hours,),
    )

def serialize_history_row(row):
    """Normalise les dates Cassandra pour l'API REST."""
    result = row._asdict()

    for key, value in result.items():
        if isinstance(value, Date):
            result[key] = str(value)

        elif isinstance(value, datetime):
            if value.tzinfo is None:
                result[key] = value.replace(
                    tzinfo=timezone.utc
                )

    return result

def get_vehicle_history(bike_id, snapshot_day, limit=1000):
    with get_cassandra() as session:
        statement = session.prepare(
            """
            SELECT *
            FROM vehicle_history
            WHERE bike_id = ?
              AND snapshot_day = ?
            LIMIT ?
            """
        )

        rows = session.execute(
            statement,
            (bike_id, snapshot_day, limit),
        )

        return [serialize_history_row(row) for row in rows]


def get_map_data(filters, limit=10000):
    where, params = build_filters(filters)

    return fetch_all(
        """
        SELECT bike_id, vehicle_type_id,
               lat, lon, battery_pct,
               range_km, battery_status,
               is_available, is_disabled,
               is_reserved, ingested_at
        FROM vehicles_current
        """ + where + """
        ORDER BY bike_id
        LIMIT %s
        """,
        (*params, limit),
    )


def get_vehicle_types():
    rows = fetch_all(
        """
        SELECT DISTINCT vehicle_type_id
        FROM vehicles_current
        ORDER BY vehicle_type_id
        """
    )

    return [row["vehicle_type_id"] for row in rows]
