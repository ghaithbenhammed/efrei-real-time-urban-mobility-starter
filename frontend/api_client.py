
"""Client HTTP du dashboard Urban Mobility."""

import os

import requests


API_URL = os.getenv(
    "API_URL", "http://127.0.0.1:8000"
).rstrip("/")


class APIError(Exception):
    """Erreur de communication avec FastAPI."""


def get_data(endpoint, params=None):
    """Récupère les données JSON depuis le backend."""
    try:
        response = requests.get(
            f"{API_URL}{endpoint}",
            params=params,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    except (requests.RequestException, ValueError) as exc:
        raise APIError(
            f"Impossible de récupérer {endpoint}"
        ) from exc
