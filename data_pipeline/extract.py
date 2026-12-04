"""Extraction des données réelles Dott et Open-Meteo."""

from datetime import datetime, timezone

from starter.api.dott_api import get_vehicles
from starter.api.weather_api import get_current_weather
from data_pipeline.retry import call_with_retry


def extract_data() -> dict:
    """Collecte les véhicules et la météo de Paris."""
    vehicles = call_with_retry(get_vehicles)
    weather = call_with_retry(get_current_weather)

    return {
        "ingested_at": datetime.now(timezone.utc),
        "vehicles": vehicles,
        "weather": weather,
    }