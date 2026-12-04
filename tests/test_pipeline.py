"""Tests de l'orchestration du pipeline ETL."""

from unittest.mock import patch

import pandas as pd
import pytest

from data_pipeline.pipeline import (
    run_pipeline,
    print_report,
    main,
)
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError


@patch("data_pipeline.pipeline.transform_data")
@patch("data_pipeline.pipeline.extract_data")
def test_run_pipeline(mock_extract, mock_transform):
    raw = {"vehicles": [{"bike_id": "bike-001"}]}

    expected = pd.DataFrame(
        {"bike_id": ["bike-001"]}
    )

    mock_extract.return_value = raw
    mock_transform.return_value = expected

    result = run_pipeline()

    pd.testing.assert_frame_equal(result, expected)

    mock_extract.assert_called_once()
    mock_transform.assert_called_once_with(raw)


def test_print_report(capsys):
    df = pd.DataFrame(
        {
            "bike_id": ["bike-001", "bike-002"],
            "battery_pct": [10.0, 80.0],
            "range_km": [3.0, 60.0],
            "battery_status": ["critical", "good"],
            "is_available": [True, False],
            "is_disabled": [False, True],
            "is_reserved": [False, False],
            "temperature_c": [6.1, 6.1],
            "data_age_seconds": [100.0, 200.0],
        }
    )

    print_report(df)

    output = capsys.readouterr().out

    assert "Nombre total de véhicules : 2" in output
    assert "Véhicules disponibles : 1" in output
    assert "Véhicules critiques : 1" in output
    assert "Batterie moyenne : 45.00 %" in output


@patch("data_pipeline.pipeline.print_report")
@patch("data_pipeline.pipeline.run_pipeline")
def test_main_success(mock_run, mock_report):
    df = pd.DataFrame()

    mock_run.return_value = df

    assert main() == 0

    mock_report.assert_called_once_with(df)


@pytest.mark.parametrize(
    "error",
    [
        GBFSError("Dott indisponible"),
        WeatherAPIError("Météo indisponible"),
        ValueError("Données invalides"),
    ],
)
@patch("data_pipeline.pipeline.run_pipeline")
def test_main_failure(mock_run, error):
    mock_run.side_effect = error

    assert main() == 1
