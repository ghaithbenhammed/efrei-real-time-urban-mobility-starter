import pytest
from starter.api import weather_api


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_get_current_weather(monkeypatch):
    payload = {
        "latitude": 48.8566,
        "longitude": 2.3522,
        "current": {
            "time": "2026-12-01T18:00",
            "temperature_2m": 7.0,
            "relative_humidity_2m": 85,
            "precipitation": 0.0,
            "wind_speed_10m": 10.0
        }
    }

    monkeypatch.setattr(
        weather_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(payload)
    )

    result = weather_api.get_current_weather()

    assert result["current"]["temperature_2m"] == 7.0
    assert result["current"]["relative_humidity_2m"] == 85


def test_weather_missing_current(monkeypatch):
    payload = {
        "latitude": 48.8566,
        "longitude": 2.3522
    }

    monkeypatch.setattr(
        weather_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(payload)
    )

    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()
# Tests complémentaires de robustesse

import requests


def test_weather_network_error(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("Connexion impossible")

    monkeypatch.setattr(weather_api.requests, "get", fail)

    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()


def test_weather_invalid_json(monkeypatch):
    class InvalidResponse(FakeResponse):
        def json(self):
            raise ValueError("JSON invalide")

    monkeypatch.setattr(
        weather_api.requests,
        "get",
        lambda *args, **kwargs: InvalidResponse(None),
    )

    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()


@pytest.mark.parametrize("payload", [[], None, "invalid"])
def test_weather_invalid_payload(monkeypatch, payload):
    monkeypatch.setattr(
        weather_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(payload),
    )

    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()


def test_weather_timeout(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.Timeout("Délai dépassé")

    monkeypatch.setattr(weather_api.requests, "get", fail)

    with pytest.raises(weather_api.WeatherAPIError):
        weather_api.get_current_weather()