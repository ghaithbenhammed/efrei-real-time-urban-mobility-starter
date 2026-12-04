
"""Tests automatisés des endpoints FastAPI."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError
from cassandra import DriverException

from backend.main import app


client = TestClient(app)


@pytest.fixture
def metrics():
    return {
        "total_vehicles": 3,
        "available_vehicles": 2,
        "disabled_vehicles": 1,
        "reserved_vehicles": 0,
        "critical_vehicles": 1,
        "unknown_availability": 0,
        "avg_battery_pct": 45.0,
        "avg_range_km": 30.0,
        "last_ingestion": "2026-12-04T10:00:00Z",
    }


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["documentation"] == "/docs"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready():
    with patch(
        "backend.main.check_databases",
        return_value={
            "postgres": "up",
            "cassandra": "up",
        },
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_kpis(metrics):
    with patch(
        "backend.repository.get_kpis",
        return_value=metrics,
    ):
        response = client.get("/api/kpis")

    assert response.status_code == 200
    assert response.json()["total_vehicles"] == 3


def test_kpis_filters(metrics):
    with patch(
        "backend.repository.get_kpis",
        return_value=metrics,
    ) as mocked:
        response = client.get(
            "/api/kpis?battery_max=19.99"
            "&available=true&range_min=5"
        )

    assert response.status_code == 200

    filters = mocked.call_args.args[0]

    assert filters.battery_max == 19.99
    assert filters.available is True
    assert filters.range_min == 5


@pytest.mark.parametrize(
    "query",
    [
        "battery_max=101",
        "battery_min=-1",
        "battery_min=80&battery_max=20",
        "range_min=-5",
        "range_max=-1",
        "range_min=50&range_max=10",
        "available=invalid",
    ],
)
def test_invalid_filters(query):
    response = client.get(f"/api/kpis?{query}")
    assert response.status_code == 422


@pytest.mark.parametrize(
    "endpoint,function",
    [
        ("/api/vehicles", "get_vehicles"),
        ("/api/vehicles/critical", "get_critical_vehicles"),
        ("/api/charts/battery", "get_battery_distribution"),
        ("/api/charts/range", "get_range_distribution"),
        ("/api/charts/status", "get_status_distribution"),
        ("/api/history/metrics", "get_metrics_history"),
        ("/api/map", "get_map_data"),
    ],
)
def test_list_endpoints(endpoint, function):
    with patch(
        f"backend.repository.{function}",
        return_value=[{"value": 1}],
    ) as mocked:
        response = client.get(endpoint)

    assert response.status_code == 200
    assert response.json() == [{"value": 1}]
    mocked.assert_called_once()


def test_vehicle_types():
    with patch(
        "backend.repository.get_vehicle_types",
        return_value=["dott_bicycle"],
    ):
        response = client.get("/api/vehicle-types")

    assert response.status_code == 200
    assert response.json() == ["dott_bicycle"]


def test_vehicle_history():
    with patch(
        "backend.repository.get_vehicle_history",
        return_value=[{"bike_id": "bike-1"}],
    ) as mocked:
        response = client.get(
            "/api/history/vehicles/bike-1"
            "?snapshot_day=2026-12-04"
        )

    assert response.status_code == 200
    assert response.json()[0]["bike_id"] == "bike-1"
    mocked.assert_called_once()


@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/vehicles?limit=0",
        "/api/vehicles?offset=-1",
        "/api/vehicles?limit=20001",
        "/api/map?limit=0",
        "/api/vehicles/critical?limit=0",
        "/api/history/metrics?hours=0",
        "/api/history/metrics?hours=721",
        "/api/history/vehicles/bike-1",
        "/api/history/vehicles/bike-1?snapshot_day=invalid",
    ],
)
def test_invalid_parameters(endpoint):
    assert client.get(endpoint).status_code == 422


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("PostgreSQL unavailable"),
        DriverException("Cassandra unavailable"),
    ],
)
def test_database_unavailable(error):
    with patch(
        "backend.main.check_databases",
        side_effect=error,
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Database temporarily unavailable"
    }


def test_openapi():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/api/kpis" in response.json()["paths"]
