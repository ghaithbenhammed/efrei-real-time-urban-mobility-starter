
"""Tests des requêtes et de la logique métier."""

from collections import namedtuple
from datetime import date, datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from cassandra.util import Date

from backend import repository as repo
from backend.schemas import VehicleFilters


def test_empty_filters():
    assert repo.build_filters(VehicleFilters()) == ("", [])


def test_all_filters():
    filters = VehicleFilters(
        battery_min=10,
        battery_max=50,
        range_min=5,
        range_max=40,
        available=False,
        vehicle_type="dott_bicycle",
    )

    where, params = repo.build_filters(filters)

    assert where.startswith(" WHERE ")
    assert where.count("%s") == 6
    assert params == [
        50, 10, 5, 40, False, "dott_bicycle"
    ]


def test_zero_filter():
    where, params = repo.build_filters(
        VehicleFilters(battery_max=0)
    )

    assert "battery_pct <= %s" in where
    assert params == [0]


def test_parameterized_filter():
    value = "' OR 1=1 --"

    where, params = repo.build_filters(
        VehicleFilters(vehicle_type=value)
    )

    assert value not in where
    assert params == [value]


def test_fetch_all():
    with patch("backend.repository.get_postgres") as mocked:
        connection = mocked.return_value.__enter__.return_value
        connection.execute.return_value.fetchall.return_value = [
            {"value": 1}
        ]

        assert repo.fetch_all("SELECT %s", (1,)) == [
            {"value": 1}
        ]

        connection.execute.assert_called_once_with(
            "SELECT %s", (1,)
        )


def test_fetch_one():
    with patch("backend.repository.get_postgres") as mocked:
        connection = mocked.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value = {
            "value": 1
        }

        assert repo.fetch_one("SELECT 1") == {"value": 1}


def test_get_kpis():
    with patch(
        "backend.repository.fetch_one",
        return_value={"total_vehicles": 2},
    ) as mocked:
        result = repo.get_kpis(
            VehicleFilters(available=True)
        )

    assert result["total_vehicles"] == 2

    query, params = mocked.call_args.args

    assert "COUNT(*)" in query
    assert "battery_pct < 20" in query
    assert params == [True]


def test_get_vehicles():
    with patch("backend.repository.fetch_all") as mocked:
        repo.get_vehicles(
            VehicleFilters(battery_max=30),
            limit=10,
            offset=5,
        )

    query, params = mocked.call_args.args

    assert "LIMIT %s OFFSET %s" in query
    assert params == (30, 10, 5)


@pytest.mark.parametrize("filtered", [True, False])
def test_critical_vehicles(filtered):
    filters = VehicleFilters(
        available=True if filtered else None
    )

    with patch("backend.repository.fetch_all") as mocked:
        repo.get_critical_vehicles(filters, limit=20)

    query, params = mocked.call_args.args

    assert "battery_pct < 20" in query
    assert params == (
        (True, 20) if filtered else (20,)
    )


@pytest.mark.parametrize(
    "function,expected",
    [
        (repo.get_battery_distribution, "battery_status"),
        (repo.get_range_distribution, "range_km"),
        (repo.get_status_distribution, "is_disabled"),
    ],
)
def test_distributions(function, expected):
    with patch(
        "backend.repository.fetch_all",
        return_value=[{"category": "test", "count": 1}],
    ) as mocked:
        result = function(
            VehicleFilters(available=True)
        )

    query, params = mocked.call_args.args

    assert expected in query
    assert "GROUP BY" in query
    assert params == [True]
    assert result[0]["count"] == 1


def test_metrics_history():
    with patch("backend.repository.fetch_all") as mocked:
        repo.get_metrics_history(48)

    query, params = mocked.call_args.args

    assert "fleet_metrics" in query
    assert params == (48,)


def test_map_data():
    with patch("backend.repository.fetch_all") as mocked:
        repo.get_map_data(
            VehicleFilters(battery_max=20),
            limit=100,
        )

    query, params = mocked.call_args.args

    assert "lat, lon" in query
    assert params == (20, 100)


def test_vehicle_types():
    with patch(
        "backend.repository.fetch_all",
        return_value=[
            {"vehicle_type_id": "dott_bicycle"}
        ],
    ):
        assert repo.get_vehicle_types() == ["dott_bicycle"]


def test_serialize_history_row():
    row_type = namedtuple(
        "Row",
        ["snapshot_day", "ingested_at", "battery_pct"],
    )

    row = row_type(
        Date("2026-12-04"),
        datetime(2026, 12, 4, 10, 0),
        82.0,
    )

    result = repo.serialize_history_row(row)

    assert result["snapshot_day"] == "2026-12-04"
    assert result["ingested_at"].tzinfo == timezone.utc
    assert result["battery_pct"] == 82.0


def test_serialize_aware_timestamp():
    row = MagicMock()
    timestamp = datetime(
        2026, 12, 4, tzinfo=timezone.utc
    )

    row._asdict.return_value = {
        "ingested_at": timestamp,
        "battery_pct": None,
    }

    assert repo.serialize_history_row(row) == {
        "ingested_at": timestamp,
        "battery_pct": None,
    }


def test_vehicle_history():
    row = MagicMock()
    row._asdict.return_value = {"bike_id": "bike-1"}

    with patch("backend.repository.get_cassandra") as mocked:
        session = mocked.return_value.__enter__.return_value
        session.execute.return_value = [row]

        result = repo.get_vehicle_history(
            "bike-1", date(2026, 12, 4), 10
        )

    assert result == [{"bike_id": "bike-1"}]

    session.prepare.assert_called_once()

    assert session.execute.call_args.args[1] == (
        "bike-1", date(2026, 12, 4), 10
    )
