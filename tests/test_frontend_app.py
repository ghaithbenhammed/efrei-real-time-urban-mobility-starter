
from pathlib import Path
from unittest.mock import patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from frontend.api_client import APIError


APP_PATH = str(
    Path(__file__).resolve().parents[1]
    / "frontend"
    / "app.py"
)


VEHICLE = {
    "bike_id": "test-bike-001",
    "vehicle_type_id": "dott_bicycle",
    "lat": 48.8566,
    "lon": 2.3522,
    "battery_pct": 15.0,
    "range_km": 10.5,
    "battery_status": "critical",
    "is_available": True,
    "is_disabled": False,
    "is_reserved": False,
}


KPIS = {
    "total_vehicles": 1,
    "available_vehicles": 1,
    "avg_battery_pct": 15.0,
    "critical_vehicles": 1,
    "disabled_vehicles": 0,
    "reserved_vehicles": 0,
    "avg_range_km": 10.5,
    "last_ingestion": "2026-12-05T10:00:00Z",
}


RESPONSES = {
    "/api/vehicle-types": ["dott_bicycle"],
    "/api/kpis": KPIS,
    "/api/charts/battery": [
        {"category": "critical", "count": 1}
    ],
    "/api/charts/range": [
        {"category": "10-20 km", "count": 1}
    ],
    "/api/charts/status": [
        {"category": "Available", "count": 1}
    ],
    "/api/history/metrics": [
        {
            "ingested_at": "2026-12-05T10:00:00Z",
            "avg_battery_pct": 15.0,
            "critical_vehicles": 1,
        }
    ],
    "/api/map": [VEHICLE],
}


def fake_api(endpoint, params=None):
    return RESPONSES[endpoint]


def empty_api(endpoint, params=None):
    if endpoint == "/api/kpis":
        return {
            **KPIS,
            "total_vehicles": 0,
            "available_vehicles": 0,
            "critical_vehicles": 0,
            "avg_battery_pct": None,
            "avg_range_km": None,
            "last_ingestion": None,
        }

    return []


@pytest.fixture(autouse=True)
def clear_cache():
    st.cache_data.clear()
    yield
    st.cache_data.clear()


def create_app():
    return AppTest.from_file(
        APP_PATH,
        default_timeout=30,
    )


def test_dashboard_displays_kpis():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        assert not app.exception
        assert len(app.metric) == 7
        assert app.metric[0].value == "1"
        assert app.metric[2].value == "15.00 %"


def test_dashboard_displays_charts():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        assert not app.exception
        assert len(app.get("plotly_chart")) == 5


def test_dashboard_displays_vehicle_table():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        assert not app.exception
        assert len(app.dataframe) == 1

        data = app.dataframe[0].value
        assert data.iloc[0]["bike_id"] == "test-bike-001"


def test_critical_filter():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ) as api, patch("streamlit_folium.st_folium"):
        app = create_app().run()

        app.toggle[0].set_value(True).run()

        assert not app.exception
        assert len(app.warning) >= 1

        assert any(
            call.args[0] == "/api/kpis"
            and call.args[1].get("battery_max") == 19.99
            for call in api.call_args_list
        )


def test_empty_dashboard():
    with patch(
        "frontend.api_client.get_data",
        side_effect=empty_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        assert not app.exception
        assert app.metric[0].value == "0"
        assert len(app.warning) >= 1
        assert len(app.info) >= 1


def test_vehicle_types_api_error():
    with patch(
        "frontend.api_client.get_data",
        side_effect=APIError("API indisponible"),
    ):
        app = create_app().run()

        assert not app.exception
        assert len(app.error) == 1
        assert "API indisponible" in app.error[0].value


def test_dashboard_api_error():
    def failing_api(endpoint, params=None):
        if endpoint == "/api/vehicle-types":
            return ["dott_bicycle"]

        raise APIError("Backend indisponible")

    with patch(
        "frontend.api_client.get_data",
        side_effect=failing_api,
    ):
        app = create_app().run()

        assert not app.exception
        assert len(app.error) == 1


def test_incompatible_battery_filters():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        app.slider[0].set_value((50, 100))
        app.toggle[0].set_value(True)
        app.run()

        assert not app.exception
        assert len(app.warning) >= 1


def test_manual_refresh():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ) as api, patch("streamlit_folium.st_folium"):
        app = create_app().run()

        initial_calls = api.call_count

        app.button[0].click().run()

        assert not app.exception
        assert api.call_count > initial_calls


def test_auto_refresh_disabled():
    with patch(
        "frontend.api_client.get_data",
        side_effect=fake_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        app.checkbox[0].set_value(False).run()

        assert not app.exception
        assert len(app.metric) == 7


def test_partial_map_results():
    def partial_api(endpoint, params=None):
        if endpoint == "/api/kpis":
            return {**KPIS, "total_vehicles": 2}

        return fake_api(endpoint, params)

    with patch(
        "frontend.api_client.get_data",
        side_effect=partial_api,
    ), patch("streamlit_folium.st_folium"):
        app = create_app().run()

        assert not app.exception
        assert len(app.info) >= 1
