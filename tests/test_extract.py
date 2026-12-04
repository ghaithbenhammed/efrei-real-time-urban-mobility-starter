"""Tests de l'extraction des données."""

from datetime import timezone
from unittest.mock import patch

import pytest

from data_pipeline.extract import extract_data
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError


@patch("data_pipeline.extract.get_current_weather")
@patch("data_pipeline.extract.get_vehicles")
def test_extract_success(mock_vehicles, mock_weather):
    mock_vehicles.return_value = [
        {"bike_id": "bike-001"}
    ]

    mock_weather.return_value = {
        "current": {"temperature_2m": 6.1}
    }

    result = extract_data()

    assert len(result["vehicles"]) == 1
    assert result["vehicles"][0]["bike_id"] == "bike-001"
    assert result["weather"]["current"]["temperature_2m"] == 6.1
    assert result["ingested_at"].tzinfo == timezone.utc

    mock_vehicles.assert_called_once()
    mock_weather.assert_called_once()


@patch("data_pipeline.extract.get_current_weather")
@patch("data_pipeline.extract.get_vehicles")
def test_dott_failure(mock_vehicles, mock_weather):
    mock_vehicles.side_effect = GBFSError(
        "API Dott indisponible"
    )

    with pytest.raises(GBFSError):
        extract_data()

    mock_weather.assert_not_called()


@patch("data_pipeline.extract.get_current_weather")
@patch("data_pipeline.extract.get_vehicles")
def test_weather_failure(mock_vehicles, mock_weather):
    mock_vehicles.return_value = []

    mock_weather.side_effect = WeatherAPIError(
        "API météo indisponible"
    )

    with pytest.raises(WeatherAPIError):
        extract_data()
