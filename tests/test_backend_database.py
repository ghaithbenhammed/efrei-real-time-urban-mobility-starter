
"""Tests des connexions aux bases de données."""

from unittest.mock import patch

import pytest
from psycopg.rows import dict_row

from backend import database


def test_get_postgres():
    with patch(
        "backend.database.postgres_connection"
    ) as mocked:
        connection = mocked.return_value.__enter__.return_value

        with database.get_postgres() as result:
            assert result is connection
            assert result.row_factory is dict_row

        mocked.return_value.__exit__.assert_called_once()


def test_get_cassandra(monkeypatch):
    monkeypatch.setenv(
        "CASSANDRA_HOST", "node1, node2"
    )
    monkeypatch.setenv("CASSANDRA_PORT", "9042")
    monkeypatch.setenv(
        "CASSANDRA_KEYSPACE", "urban_mobility"
    )

    with patch("backend.database.Cluster") as mocked:
        cluster = mocked.return_value

        with database.get_cassandra() as session:
            assert session is cluster.connect.return_value

        assert mocked.call_args.kwargs[
            "contact_points"
        ] == ["node1", "node2"]

        cluster.connect.assert_called_once_with(
            "urban_mobility"
        )

        cluster.shutdown.assert_called_once()


def test_cassandra_connection_failure():
    with patch("backend.database.Cluster") as mocked:
        cluster = mocked.return_value

        cluster.connect.side_effect = RuntimeError(
            "Connection failed"
        )

        with pytest.raises(RuntimeError):
            with database.get_cassandra():
                pass

        cluster.shutdown.assert_called_once()


def test_check_databases():
    with (
        patch("backend.database.get_postgres") as postgres,
        patch("backend.database.get_cassandra") as cassandra,
    ):
        connection = postgres.return_value.__enter__.return_value
        session = cassandra.return_value.__enter__.return_value

        result = database.check_databases()

        assert result == {
            "postgres": "up",
            "cassandra": "up",
        }

        connection.execute.assert_called_once_with(
            "SELECT 1"
        )

        session.execute.assert_called_once_with(
            "SELECT release_version FROM system.local"
        )


def test_postgres_health_failure():
    with patch("backend.database.get_postgres") as mocked:
        connection = mocked.return_value.__enter__.return_value

        connection.execute.side_effect = RuntimeError(
            "Database unavailable"
        )

        with pytest.raises(RuntimeError):
            database.check_databases()
