"""Tests unitaires des transformations ETL."""

from datetime import datetime, timezone

import pandas as pd
import pytest

from data_pipeline.transform import (
    transform_data,
    normalize_weather,
    battery_status,
    availability_status,
    clean_boolean,
    clean_text,
    clean_numeric,
)


@pytest.fixture
def sample_data():
    """Jeu de données fictif et contrôlé pour les tests."""
    return {
        "ingested_at": datetime(
            2026, 12, 4, 10, 0, tzinfo=timezone.utc
        ),
        "vehicles": [
            {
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
        ],
        "weather": {
            "timezone": "Europe/Paris",
            "current": {
                "time": "2026-12-04T10:45",
                "temperature_2m": 6.1,
                "relative_humidity_2m": 93,
                "precipitation": 0.0,
                "wind_speed_10m": 2.4,
            },
        },
    }


def test_normalization(sample_data):
    df = transform_data(sample_data)

    assert len(df) == 1
    assert df.iloc[0]["battery_pct"] == 88.0
    assert df.iloc[0]["range_km"] == 67.562
    assert df.iloc[0]["battery_status"] == "good"
    assert bool(df.iloc[0]["is_available"])
    assert df.iloc[0]["temperature_c"] == 6.1

    assert "current_fuel_percent" not in df.columns
    assert "current_range_meters" not in df.columns


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, "critical"),
        (19.99, "critical"),
        (20, "low"),
        (39.99, "low"),
        (40, "good"),
        (100, "good"),
        (None, "unknown"),
        (float("nan"), "unknown"),
    ],
)
def test_battery_status(value, expected):
    assert battery_status(value) == expected


@pytest.mark.parametrize(
    "value",
    [-0.1, 1.5, None, "invalid", float("inf")],
)
def test_invalid_battery(sample_data, value):
    sample_data["vehicles"][0][
        "current_fuel_percent"
    ] = value

    df = transform_data(sample_data)

    assert pd.isna(df.iloc[0]["battery_pct"])
    assert df.iloc[0]["battery_status"] == "unknown"


@pytest.mark.parametrize(
    "value",
    [-100, None, "invalid", float("inf")],
)
def test_invalid_range(sample_data, value):
    sample_data["vehicles"][0][
        "current_range_meters"
    ] = value

    df = transform_data(sample_data)

    assert pd.isna(df.iloc[0]["range_km"])


@pytest.mark.parametrize(
    "column, value",
    [
        ("lat", 91),
        ("lat", -91),
        ("lat", None),
        ("lon", 181),
        ("lon", -181),
        ("lon", "invalid"),
        ("bike_id", None),
        ("bike_id", ""),
        ("bike_id", "   "),
    ],
)
def test_reject_invalid_vehicle(
    sample_data, column, value
):
    sample_data["vehicles"][0][column] = value

    df = transform_data(sample_data)

    assert df.empty


def test_duplicate_keeps_latest(sample_data):
    older = sample_data["vehicles"][0].copy()
    newer = older.copy()

    newer["last_reported"] += 60
    newer["current_fuel_percent"] = 0.50

    sample_data["vehicles"] = [older, newer]

    df = transform_data(sample_data)

    assert len(df) == 1
    assert df.iloc[0]["battery_pct"] == 50.0


@pytest.mark.parametrize(
    "disabled, reserved, expected",
    [
        (False, False, True),
        (True, False, False),
        (False, True, False),
        (True, True, False),
        (None, False, None),
        (False, None, None),
        (None, None, None),
        (True, None, False),
        (None, True, False),
    ],
)
def test_availability(disabled, reserved, expected):
    result = availability_status(disabled, reserved)

    if expected is None:
        assert pd.isna(result)
    else:
        assert result == expected


@pytest.mark.parametrize(
    "value",
    [None, "false", "true", 0, 1],
)
def test_invalid_boolean(value):
    assert pd.isna(clean_boolean(value))


def test_valid_boolean():
    assert clean_boolean(True) is True
    assert clean_boolean(False) is False


def test_invalid_status_in_pipeline(sample_data):
    sample_data["vehicles"][0]["is_disabled"] = "false"

    df = transform_data(sample_data)

    assert pd.isna(df.iloc[0]["is_disabled"])
    assert pd.isna(df.iloc[0]["is_available"])


def test_clean_text():
    assert clean_text("  bike-001  ") == "bike-001"
    assert pd.isna(clean_text(""))
    assert pd.isna(clean_text(None))
    assert pd.isna(clean_text(123))


def test_unknown_vehicle_type(sample_data):
    sample_data["vehicles"][0]["vehicle_type_id"] = None

    df = transform_data(sample_data)

    assert df.iloc[0]["vehicle_type_id"] == "unknown"


def test_numeric_bounds():
    values = pd.Series(
        ["10", "invalid", -1, 101, float("inf")]
    )

    result = clean_numeric(values, 0, 100)

    assert result.iloc[0] == 10
    assert result.isna().sum() == 4


def test_timestamp_conversion(sample_data):
    df = transform_data(sample_data)

    reported = df.iloc[0]["last_reported"]

    assert str(reported.tzinfo) == "UTC"
    assert df.iloc[0]["data_age_seconds"] >= 0


@pytest.mark.parametrize(
    "value",
    [None, "invalid", -1, 9999999999],
)
def test_invalid_timestamp(sample_data, value):
    sample_data["vehicles"][0]["last_reported"] = value

    df = transform_data(sample_data)

    assert pd.isna(df.iloc[0]["last_reported"])
    assert pd.isna(df.iloc[0]["data_age_seconds"])


def test_weather_timezone(sample_data):
    result = normalize_weather(sample_data["weather"])

    assert result["weather_at"] == pd.Timestamp(
        "2026-12-04T09:45:00Z"
    )
    assert result["humidity_pct"] == 93
    assert result["temperature_c"] == 6.1


def test_weather_aware_timestamp(sample_data):
    sample_data["weather"]["current"]["time"] = (
        "2026-12-04T10:45:00+01:00"
    )

    result = normalize_weather(sample_data["weather"])

    assert result["weather_at"] == pd.Timestamp(
        "2026-12-04T09:45:00Z"
    )


def test_invalid_weather_values(sample_data):
    current = sample_data["weather"]["current"]

    current["time"] = "invalid"
    current["relative_humidity_2m"] = 120
    current["precipitation"] = -1
    current["wind_speed_10m"] = -5

    result = normalize_weather(sample_data["weather"])

    assert pd.isna(result["weather_at"])
    assert pd.isna(result["humidity_pct"])
    assert pd.isna(result["precipitation_mm"])
    assert pd.isna(result["wind_speed_kmh"])


def test_invalid_weather_structure():
    with pytest.raises(ValueError):
        normalize_weather({})


def test_empty_vehicle_list(sample_data):
    sample_data["vehicles"] = []

    df = transform_data(sample_data)

    assert df.empty
    assert "battery_pct" in df.columns
    assert "is_available" in df.columns


@pytest.mark.parametrize("value", [None, {}, "invalid"])
def test_invalid_vehicle_list(sample_data, value):
    sample_data["vehicles"] = value

    with pytest.raises(ValueError):
        transform_data(sample_data)


def test_invalid_vehicle_structure(sample_data):
    sample_data["vehicles"] = ["invalid"]

    with pytest.raises(ValueError):
        transform_data(sample_data)


def test_invalid_ingestion_date(sample_data):
    sample_data["ingested_at"] = None

    with pytest.raises(ValueError):
        transform_data(sample_data)
