"""Tests du mécanisme de nouvelle tentative."""

from unittest.mock import Mock, patch

import pytest
import requests

from data_pipeline.retry import (
    call_with_retry,
    is_retryable,
)
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError


def make_error(cause, error_class=GBFSError):
    error = error_class("Erreur API")
    error.__cause__ = cause
    return error


def test_success_without_retry():
    function = Mock(return_value={"ok": True})

    assert call_with_retry(function) == {"ok": True}

    function.assert_called_once()


@patch("data_pipeline.retry.time.sleep")
def test_retry_then_success(mock_sleep):
    error = make_error(requests.Timeout())

    function = Mock(
        side_effect=[error, error, "success"]
    )

    assert call_with_retry(function) == "success"
    assert function.call_count == 3

    assert [
        call.args[0]
        for call in mock_sleep.call_args_list
    ] == [2, 4]


@patch("data_pipeline.retry.time.sleep")
def test_retry_exhausted(mock_sleep):
    error = make_error(requests.ConnectionError())

    function = Mock(side_effect=error)

    with pytest.raises(GBFSError):
        call_with_retry(function)

    assert function.call_count == 3
    assert mock_sleep.call_count == 2


@patch("data_pipeline.retry.time.sleep")
def test_permanent_error(mock_sleep):
    function = Mock(
        side_effect=GBFSError("Structure invalide")
    )

    with pytest.raises(GBFSError):
        call_with_retry(function)

    function.assert_called_once()
    mock_sleep.assert_not_called()


@pytest.mark.parametrize(
    "status, expected",
    [
        (400, False),
        (401, False),
        (403, False),
        (404, False),
        (429, True),
        (500, True),
        (502, True),
        (503, True),
        (504, True),
    ],
)
def test_http_retryable(status, expected):
    response = requests.Response()
    response.status_code = status

    cause = requests.HTTPError(response=response)

    assert is_retryable(make_error(cause)) == expected


def test_http_error_without_response():
    error = make_error(requests.HTTPError())

    assert not is_retryable(error)


def test_weather_retryable():
    error = make_error(
        requests.Timeout(),
        WeatherAPIError,
    )

    assert is_retryable(error)


def test_invalid_attempts():
    operation = Mock()

    with pytest.raises(ValueError):
        call_with_retry(operation, attempts=0)


def test_invalid_delay():
    operation = Mock()

    with pytest.raises(ValueError):
        call_with_retry(operation, initial_delay=-1)