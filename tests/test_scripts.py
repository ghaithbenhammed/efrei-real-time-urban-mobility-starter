"""Tests des scripts de démonstration et d'analyse."""

from datetime import datetime, timezone

import pytest

from starter import main as starter_main
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError
from data_pipeline import inspect_data


@pytest.fixture
def vehicle():
    return {
        "bike_id": "bike-001",
        "vehicle_type_id": "dott_bicycle",
        "lat": 48.8566,
        "lon": 2.3522,
        "current_fuel_percent": 0.88,
        "current_range_meters": 67562,
        "is_disabled": False,
        "is_reserved": False,
        "last_reported": 1796377361,
    }


@pytest.fixture
def weather():
    return {
        "timezone": "Europe/Paris",
        "current": {
            "time": "2026-12-04T10:45",
            "temperature_2m": 6.1,
            "relative_humidity_2m": 93,
            "precipitation": 0.0,
            "wind_speed_10m": 2.4,
        },
    }


def test_starter_success(
    monkeypatch, capsys, vehicle, weather
):
    monkeypatch.setattr(
        starter_main, "get_vehicles", lambda: [vehicle]
    )

    monkeypatch.setattr(
        starter_main, "get_current_weather", lambda: weather
    )

    assert starter_main.main() == 0

    output = capsys.readouterr().out

    assert "Véhicules récupérés : 1" in output
    assert "bike-001" in output
    assert "6.1" in output
    assert "Les deux sources sont accessibles" in output


def test_starter_empty_vehicles(
    monkeypatch, capsys, weather
):
    monkeypatch.setattr(
        starter_main, "get_vehicles", lambda: []
    )

    monkeypatch.setattr(
        starter_main, "get_current_weather", lambda: weather
    )

    assert starter_main.main() == 0

    assert "Aucun véhicule" in capsys.readouterr().out


def test_starter_dott_failure(monkeypatch, capsys):
    def fail():
        raise GBFSError("Dott indisponible")

    monkeypatch.setattr(
        starter_main, "get_vehicles", fail
    )

    assert starter_main.main() == 1

    assert "ERREUR DOTT" in capsys.readouterr().out


def test_starter_weather_failure(
    monkeypatch, capsys, vehicle
):
    def fail():
        raise WeatherAPIError("Météo indisponible")

    monkeypatch.setattr(
        starter_main, "get_vehicles", lambda: [vehicle]
    )

    monkeypatch.setattr(
        starter_main, "get_current_weather", fail
    )

    assert starter_main.main() == 1

    assert "ERREUR OPEN-METEO" in capsys.readouterr().out


def test_inspect_data(
    monkeypatch, capsys, vehicle, weather
):
    data = {
        "ingested_at": datetime.now(timezone.utc),
        "vehicles": [vehicle, vehicle.copy()],
        "weather": weather,
    }

    monkeypatch.setattr(
        inspect_data, "extract_data", lambda: data
    )

    inspect_data.main()

    output = capsys.readouterr().out

    assert "Nombre de véhicules : 2" in output
    assert "Identifiants dupliqués : 1" in output
    assert "current_fuel_percent" in output
    assert "dott_bicycle" in output
    assert "MÉTÉO BRUTE" in output


def test_inspect_empty_data(
    monkeypatch, capsys, weather
):
    data = {
        "ingested_at": datetime.now(timezone.utc),
        "vehicles": [],
        "weather": weather,
    }

    monkeypatch.setattr(
        inspect_data, "extract_data", lambda: data
    )

    inspect_data.main()

    assert "Nombre de véhicules : 0" in (
        capsys.readouterr().out
    )