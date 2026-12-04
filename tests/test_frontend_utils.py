
"""Tests de la logique métier du dashboard."""

import pytest

from frontend.utils import (
    format_number,
    build_filters,
    availability_label,
)


def test_format_missing():
    assert format_number(None) == "N/D"


def test_format_battery():
    assert format_number(54.421, " %") == "54.42 %"


def test_format_range():
    assert format_number(40, " km") == "40.00 km"


def test_format_zero():
    assert format_number(0) == "0.00"


def test_default_filters():
    assert build_filters(
        (0, 100), 0, "Tous", "Tous"
    ) == {}


def test_battery_filters():
    result = build_filters(
        (10, 80), 0, "Tous", "Tous"
    )

    assert result == {
        "battery_min": 10,
        "battery_max": 80,
    }


def test_critical_filter():
    result = build_filters(
        (0, 100), 0, "Tous", "Tous", True
    )

    assert result["battery_max"] == 19.99


def test_critical_with_lower_threshold():
    result = build_filters(
        (0, 10), 0, "Tous", "Tous", True
    )

    assert result["battery_max"] == 10


def test_incompatible_filters():
    with pytest.raises(ValueError):
        build_filters(
            (50, 100), 0, "Tous", "Tous", True
        )


def test_range_filter():
    result = build_filters(
        (0, 100), 20, "Tous", "Tous"
    )

    assert result["range_min"] == 20


@pytest.mark.parametrize(
    "label,expected",
    [
        ("Disponibles", True),
        ("Indisponibles", False),
    ],
)
def test_availability_filter(label, expected):
    result = build_filters(
        (0, 100), 0, label, "Tous"
    )

    assert result["available"] is expected


def test_vehicle_type_filter():
    result = build_filters(
        (0, 100), 0, "Tous", "dott_bicycle"
    )

    assert result["vehicle_type"] == "dott_bicycle"


def test_combined_filters():
    result = build_filters(
        (5, 80),
        10,
        "Disponibles",
        "dott_bicycle",
        True,
    )

    assert result == {
        "battery_min": 5,
        "battery_max": 19.99,
        "range_min": 10,
        "available": True,
        "vehicle_type": "dott_bicycle",
    }


@pytest.mark.parametrize(
    "value,expected",
    [
        (True, "Oui"),
        (False, "Non"),
        (None, "Inconnue"),
    ],
)
def test_availability_label(value, expected):
    assert availability_label(value) == expected
