
"""Fonctions métier du dashboard."""


def format_number(value, unit=""):
    if value is None:
        return "N/D"

    return f"{value:,.2f}{unit}".replace(",", " ")


def build_filters(
    battery,
    minimum_range,
    availability,
    vehicle_type,
    critical_only=False,
):
    filters = {}

    if battery[0] > 0:
        filters["battery_min"] = battery[0]

    if battery[1] < 100:
        filters["battery_max"] = battery[1]

    if critical_only:
        filters["battery_max"] = min(
            battery[1], 19.99
        )

    if minimum_range > 0:
        filters["range_min"] = minimum_range

    if availability != "Tous":
        filters["available"] = (
            availability == "Disponibles"
        )

    if vehicle_type != "Tous":
        filters["vehicle_type"] = vehicle_type

    if (
        filters.get("battery_min", 0)
        > filters.get("battery_max", 100)
    ):
        raise ValueError(
            "Les filtres batterie sont incompatibles."
        )

    return filters


def availability_label(value):
    if value is True:
        return "Oui"

    if value is False:
        return "Non"

    return "Inconnue"
