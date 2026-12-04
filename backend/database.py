"""Connexions aux bases de données du backend."""

import os
from contextlib import contextmanager

from cassandra.cluster import Cluster
from cassandra.policies import DCAwareRoundRobinPolicy
from psycopg.rows import dict_row

from data_pipeline.storage import postgres_connection


@contextmanager
def get_postgres():
    """Connexion PostgreSQL avec résultats sous forme de dictionnaires."""
    with postgres_connection() as connection:
        connection.row_factory = dict_row
        yield connection


@contextmanager
def get_cassandra():
    """Connexion Cassandra avec fermeture automatique."""
    hosts = os.getenv(
        "CASSANDRA_HOST", "localhost"
    ).split(",")

    cluster = Cluster(
        contact_points=[host.strip() for host in hosts],
        port=int(os.getenv("CASSANDRA_PORT", "9042")),
        protocol_version=5,
        connect_timeout=10,
        load_balancing_policy=DCAwareRoundRobinPolicy(
            local_dc="datacenter1"
        ),
    )

    try:
        session = cluster.connect(
            os.getenv("CASSANDRA_KEYSPACE", "urban_mobility")
        )
        yield session
    finally:
        cluster.shutdown()


def check_databases():
    """Vérifie la disponibilité des deux bases."""
    with get_postgres() as connection:
        connection.execute("SELECT 1").fetchone()

    with get_cassandra() as session:
        session.execute(
            "SELECT release_version FROM system.local"
        ).one()

    return {"postgres": "up", "cassandra": "up"}