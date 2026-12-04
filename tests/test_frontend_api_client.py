
"""Tests du client HTTP Streamlit."""

from unittest.mock import patch

import pytest
import requests

from frontend.api_client import (
    APIError,
    API_URL,
    get_data,
)


def test_get_data_success():
    with patch(
        "frontend.api_client.requests.get"
    ) as mocked:
        response = mocked.return_value
        response.json.return_value = {
            "total_vehicles": 5000
        }

        result = get_data("/api/kpis")

        assert result["total_vehicles"] == 5000

        mocked.assert_called_once_with(
            f"{API_URL}/api/kpis",
            params=None,
            timeout=30,
        )

        response.raise_for_status.assert_called_once()


def test_get_data_with_filters():
    params = {"battery_max": 19.99}

    with patch(
        "frontend.api_client.requests.get"
    ) as mocked:
        mocked.return_value.json.return_value = []

        assert get_data("/api/map", params) == []

        mocked.assert_called_once_with(
            f"{API_URL}/api/map",
            params=params,
            timeout=30,
        )


@pytest.mark.parametrize(
    "error",
    [
        requests.Timeout("Timeout"),
        requests.ConnectionError("Connection failed"),
    ],
)
def test_network_failure(error):
    with patch(
        "frontend.api_client.requests.get",
        side_effect=error,
    ):
        with pytest.raises(APIError):
            get_data("/api/kpis")


def test_http_error():
    with patch(
        "frontend.api_client.requests.get"
    ) as mocked:
        mocked.return_value.raise_for_status.side_effect = (
            requests.HTTPError("503")
        )

        with pytest.raises(APIError):
            get_data("/api/kpis")


def test_invalid_json():
    with patch(
        "frontend.api_client.requests.get"
    ) as mocked:
        mocked.return_value.json.side_effect = (
            ValueError("Invalid JSON")
        )

        with pytest.raises(APIError):
            get_data("/api/kpis")
