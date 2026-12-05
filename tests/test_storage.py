"""Tests unitaires de la persistance des données."""

from datetime import date
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from cassandra import ConsistencyLevel

from data_pipeline.storage import (
    COLUMNS,
    to_native,
    vehicle_rows,
    build_metrics,
    postgres_connection,
    save_postgres,
    save_cassandra,
    save_data,
)


@pytest.fixture
def fleet():
    timestamp = pd.Timestamp("2026-12-04T10:00:00Z")

    row = dict.fromkeys(COLUMNS, None)

    row.update(
        bike_id="bike-001",
        vehicle_type_id="dott_bicycle",
        lat=48.8566,
        lon=2.3522,
        battery_pct=15.0,
        range_km=10.0,
        battery_status="critical",
        is_disabled=False,
        is_reserved=False,
        is_available=True,
        ingested_at=timestamp,
        temperature_c=6.0,
    )

    return pd.DataFrame([row])


@pytest.mark.parametrize(
    "value",
    [None, pd.NA, np.nan, pd.NaT],
)
def test_native_missing(value):
    assert to_native(value) is None


def test_native_numpy_integer():
    result = to_native(np.int64(12))
    assert result == 12
    assert type(result) is int


def test_native_numpy_float():
    result = to_native(np.float64(15.5))
    assert result == 15.5
    assert type(result) is float


def test_native_timestamp():
    timestamp = pd.Timestamp("2026-12-04T10:00:00Z")

    assert to_native(timestamp) == timestamp.to_pydatetime()


def test_native_string():
    assert to_native("bike") == "bike"


def test_vehicle_rows(fleet):
    rows = vehicle_rows(fleet)

    assert len(rows) == 1
    assert len(rows[0]) == len(COLUMNS)
    assert rows[0][0] == "bike-001"

    battery_index = COLUMNS.index("battery_pct")

    assert rows[0][battery_index] == 15.0


def test_build_metrics(fleet):
    metrics = build_metrics(fleet)

    assert metrics[0] == fleet["ingested_at"].iloc[0].to_pydatetime()

    assert metrics[1:] == (
        1, 1, 0, 0, 1, 0, 15.0, 10.0
    )


def test_metrics_empty():
    df = pd.DataFrame()

    with pytest.raises(ValueError, match="Collecte vide"):
        build_metrics(df)


def test_metrics_critical_threshold(fleet):
    df = pd.concat([fleet] * 4, ignore_index=True)

    df["battery_pct"] = [19.9, 20.0, 40.0, 100.0]

    metrics = build_metrics(df)

    assert metrics[1] == 4
    assert metrics[5] == 1


def test_metrics_unknown_values(fleet):
    fleet["is_available"] = pd.Series(
        [pd.NA], dtype="boolean"
    )

    fleet["battery_pct"] = np.nan
    fleet["range_km"] = np.nan

    metrics = build_metrics(fleet)

    assert metrics[2] == 0
    assert metrics[5] == 0
    assert metrics[6] == 1
    assert metrics[7] is None
    assert metrics[8] is None


def test_postgres_connection(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only")
    monkeypatch.setenv("POSTGRES_HOST", "test-host")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "urban_mobility")
    monkeypatch.setenv("POSTGRES_USER", "mobility")

    with patch(
        "data_pipeline.storage.psycopg.connect"
    ) as connect:

        postgres_connection()

        connect.assert_called_once_with(
            host="test-host",
            port=5433,
            dbname="urban_mobility",
            user="mobility",
            password="test-only",
            connect_timeout=10,
        )


def test_postgres_missing_password(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    with pytest.raises(KeyError):
        postgres_connection()


def test_save_postgres(fleet):
    with patch(
        "data_pipeline.storage.postgres_connection"
    ) as connection:

        cursor = (
            connection.return_value
            .__enter__.return_value
            .cursor.return_value
            .__enter__.return_value
        )

        save_postgres(fleet)

        cursor.executemany.assert_called_once()

        assert cursor.execute.call_count == 2

        assert (
            cursor.execute.call_args_list[0].args[0]
            == "DELETE FROM vehicles_current"
        )

        query, rows = cursor.executemany.call_args.args

        assert "INSERT INTO vehicles_current" in query
        assert len(rows) == 1
        assert rows[0][0] == "bike-001"

        metrics_query, metrics = (
            cursor.execute.call_args_list[1].args
        )

        assert "INSERT INTO fleet_metrics" in metrics_query
        assert metrics[1] == 1
        assert metrics[5] == 1


def test_postgres_empty():
    df = pd.DataFrame()

    with pytest.raises(ValueError):
        save_postgres(df)


def test_postgres_failure(fleet):
    with patch(
        "data_pipeline.storage.postgres_connection",
        side_effect=RuntimeError("Database unavailable"),
    ):

        with pytest.raises(RuntimeError):
            save_postgres(fleet)


@pytest.mark.parametrize(
    "level, expected",
    [
        ("ONE", ConsistencyLevel.ONE),
        ("QUORUM", ConsistencyLevel.QUORUM),
        ("ALL", ConsistencyLevel.ALL),
    ],
)
def test_save_cassandra(fleet, monkeypatch, level, expected):
    monkeypatch.setenv("CASSANDRA_HOST", "node1, node2")
    monkeypatch.setenv("CASSANDRA_PORT", "9042")
    monkeypatch.setenv("CASSANDRA_KEYSPACE", "urban_mobility")
    monkeypatch.setenv("CASSANDRA_CONSISTENCY", level)

    with patch(
        "data_pipeline.storage.Cluster"
    ) as cluster, patch(
        "data_pipeline.storage.execute_concurrent_with_args"
    ) as execute:

        save_cassandra(fleet)

        cluster.return_value.connect.assert_called_once_with(
            "urban_mobility"
        )

        assert cluster.call_args.kwargs["contact_points"] == [
            "node1", "node2"
        ]

        session = cluster.return_value.connect.return_value
        statement = session.prepare.return_value

        assert statement.consistency_level == expected

        execute.assert_called_once()

        rows = execute.call_args.args[2]

        assert len(rows) == 1
        assert rows[0][0] == "bike-001"
        assert rows[0][-1] == date(2026, 12, 4)

        assert execute.call_args.kwargs["concurrency"] == 32
        assert execute.call_args.kwargs["raise_on_first_error"]

        cluster.return_value.shutdown.assert_called_once()


def test_cassandra_empty():
    df = pd.DataFrame()

    with pytest.raises(ValueError):
        save_cassandra(df)


def test_cassandra_connection_failure(fleet):
    with patch(
        "data_pipeline.storage.Cluster"
    ) as cluster:

        cluster.return_value.connect.side_effect = (
            RuntimeError("Connection failed")
        )

        with pytest.raises(RuntimeError):
            save_cassandra(fleet)

        cluster.return_value.shutdown.assert_called_once()


def test_cassandra_write_failure(fleet, monkeypatch):
    monkeypatch.setenv("CASSANDRA_CONSISTENCY", "ONE")

    with patch(
        "data_pipeline.storage.Cluster"
    ) as cluster, patch(
        "data_pipeline.storage.execute_concurrent_with_args",
        side_effect=RuntimeError("Write failed"),
    ):

        with pytest.raises(RuntimeError):
            save_cassandra(fleet)

        cluster.return_value.shutdown.assert_called_once()


def test_save_data(fleet):
    with patch(
        "data_pipeline.storage.save_cassandra"
    ) as cassandra, patch(
        "data_pipeline.storage.save_postgres"
    ) as postgres:

        calls = MagicMock()

        calls.attach_mock(cassandra, "cassandra")
        calls.attach_mock(postgres, "postgres")

        save_data(fleet)

        cassandra.assert_called_once_with(fleet)
        postgres.assert_called_once_with(fleet)

        assert [
            call[0] for call in calls.mock_calls
        ] == ["cassandra", "postgres"]


def test_save_data_empty():
    df = pd.DataFrame()

    with pytest.raises(ValueError):
        save_data(df)


def test_save_data_cassandra_failure(fleet):
    with patch(
        "data_pipeline.storage.save_cassandra",
        side_effect=RuntimeError("Storage failed"),
    ), patch(
        "data_pipeline.storage.save_postgres"
    ) as postgres:

        with pytest.raises(RuntimeError):
            save_data(fleet)

        postgres.assert_not_called()


def test_save_data_postgres_failure(fleet):
    with patch(
        "data_pipeline.storage.save_cassandra"
    ) as cassandra, patch(
        "data_pipeline.storage.save_postgres",
        side_effect=RuntimeError("PostgreSQL failed"),
    ):

        with pytest.raises(RuntimeError):
            save_data(fleet)

        cassandra.assert_called_once_with(fleet)
