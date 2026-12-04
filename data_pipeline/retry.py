"""Mécanisme de nouvelle tentative pour les erreurs réseau."""

import logging
import time

import requests

from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError


logger = logging.getLogger(__name__)


def is_retryable(error):
    """Identifie les erreurs réseau temporaires."""
    cause = error.__cause__

    if isinstance(
        cause,
        (requests.ConnectionError, requests.Timeout),
    ):
        return True

    if isinstance(cause, requests.HTTPError):
        response = cause.response

        if response is not None:
            return (
                response.status_code == 429
                or 500 <= response.status_code < 600
            )

    return False


def call_with_retry(
    function,
    attempts=3,
    initial_delay=2,
):
    """Relance un appel en cas d'erreur temporaire."""
    if attempts < 1:
        raise ValueError("attempts doit être supérieur à zéro.")

    if initial_delay < 0:
        raise ValueError("Le délai ne peut pas être négatif.")

    for attempt in range(1, attempts + 1):
        try:
            return function()

        except (GBFSError, WeatherAPIError) as error:
            if (
                attempt == attempts
                or not is_retryable(error)
            ):
                raise

            delay = initial_delay * (2 ** (attempt - 1))

            logger.warning(
                "Tentative %s/%s échouée. "
                "Nouvel essai dans %s secondes.",
                attempt,
                attempts,
                delay,
            )

            time.sleep(delay)