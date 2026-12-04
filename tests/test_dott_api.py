import pytest
from starter.api import dott_api


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_discover_feeds_multilingual(monkeypatch):
    payload = {
        "data": {
            "en": {
                "feeds": [
                    {
                        "name": "free_bike_status",
                        "url": "https://example.com/vehicles"
                    }
                ]
            }
        }
    }

    monkeypatch.setattr(
        dott_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(payload)
    )

    feeds = dott_api.discover_feeds()

    assert "free_bike_status" in feeds
    assert feeds["free_bike_status"] == "https://example.com/vehicles"


def test_get_vehicles(monkeypatch):
    discovery = {
        "data": {
            "en": {
                "feeds": [
                    {
                        "name": "free_bike_status",
                        "url": "https://example.com/vehicles"
                    }
                ]
            }
        }
    }

    vehicles_data = {
        "data": {
            "bikes": [
                {
                    "bike_id": "bike-001",
                    "lat": 48.8566,
                    "lon": 2.3522,
                    "current_fuel_percent": 0.75
                }
            ]
        }
    }

    responses = [
        FakeResponse(discovery),
        FakeResponse(vehicles_data)
    ]

    monkeypatch.setattr(
        dott_api.requests,
        "get",
        lambda *args, **kwargs: responses.pop(0)
    )

    vehicles = dott_api.get_vehicles()

    assert len(vehicles) == 1
    assert vehicles[0]["bike_id"] == "bike-001"


def test_invalid_feed_structure(monkeypatch):
    monkeypatch.setattr(
        dott_api,
        "_get_json",
        lambda url: {"data": {"en": {"feeds": "invalid"}}}
    )

    with pytest.raises(dott_api.GBFSError):
        dott_api.discover_feeds()
# Tests complémentaires de robustesse

import requests


def test_get_json_success(monkeypatch):
    monkeypatch.setattr(
        dott_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse({"data": {}}),
    )

    assert dott_api._get_json("https://example.com") == {
        "data": {}
    }


def test_get_json_network_error(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("Connexion impossible")

    monkeypatch.setattr(dott_api.requests, "get", fail)

    with pytest.raises(dott_api.GBFSError):
        dott_api._get_json("https://example.com")


def test_get_json_invalid_json(monkeypatch):
    class InvalidResponse(FakeResponse):
        def json(self):
            raise ValueError("JSON invalide")

    monkeypatch.setattr(
        dott_api.requests,
        "get",
        lambda *args, **kwargs: InvalidResponse(None),
    )

    with pytest.raises(dott_api.GBFSError):
        dott_api._get_json("https://example.com")


def test_get_json_invalid_payload(monkeypatch):
    monkeypatch.setattr(
        dott_api.requests,
        "get",
        lambda *args, **kwargs: FakeResponse([]),
    )

    with pytest.raises(dott_api.GBFSError):
        dott_api._get_json("https://example.com")


def test_discover_feeds_direct_structure(monkeypatch):
    payload = {
        "data": {
            "feeds": [
                {
                    "name": "free_bike_status",
                    "url": "https://example.com/bikes",
                },
                {},
                "invalid",
            ]
        }
    }

    monkeypatch.setattr(
        dott_api, "_get_json", lambda url: payload
    )

    assert dott_api.discover_feeds() == {
        "free_bike_status": "https://example.com/bikes"
    }


def test_missing_feed(monkeypatch):
    monkeypatch.setattr(
        dott_api,
        "discover_feeds",
        lambda: {"station_status": "https://example.com"},
    )

    with pytest.raises(dott_api.GBFSError):
        dott_api.get_feed("free_bike_status")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"data": None},
        {"data": []},
        {"data": {}},
        {"data": {"bikes": None}},
        {"data": {"bikes": "invalid"}},
        {"data": {"bikes": ["invalid"]}},
    ],
)
def test_invalid_vehicle_payload(monkeypatch, payload):
    monkeypatch.setattr(
        dott_api, "get_feed", lambda name: payload
    )

    with pytest.raises(dott_api.GBFSError):
        dott_api.get_vehicles()


def test_empty_vehicle_payload(monkeypatch):
    monkeypatch.setattr(
        dott_api,
        "get_feed",
        lambda name: {"data": {"bikes": []}},
    )

    assert dott_api.get_vehicles() == []


@pytest.mark.parametrize(
    "function_name",
    ["get_station_information", "get_station_status"],
)
def test_station_feeds(monkeypatch, function_name):
    stations = [{"station_id": "station-001"}]

    monkeypatch.setattr(
        dott_api,
        "get_feed",
        lambda name: {"data": {"stations": stations}},
    )

    function = getattr(dott_api, function_name)

    assert function() == stations


@pytest.mark.parametrize(
    "function_name",
    ["get_station_information", "get_station_status"],
)
def test_invalid_station_feeds(monkeypatch, function_name):
    monkeypatch.setattr(
        dott_api,
        "get_feed",
        lambda name: {"data": {"stations": "invalid"}},
    )

    function = getattr(dott_api, function_name)

    with pytest.raises(dott_api.GBFSError):
        function()