"""Tests unitaires du service de collecte périodique."""

from unittest.mock import patch

import pandas as pd
import pytest

from data_pipeline.worker import run_once, main


def test_run_once():
    df = pd.DataFrame({
        "bike_id": ["bike-001", "bike-002"]
    })

    with patch(
        "data_pipeline.worker.run_pipeline",
        return_value=df,
    ), patch(
        "data_pipeline.worker.save_data"
    ) as save:

        assert run_once() == 2

        save.assert_called_once_with(df)


def test_run_once_extraction_failure():
    with patch(
        "data_pipeline.worker.run_pipeline",
        side_effect=RuntimeError("API unavailable"),
    ), patch(
        "data_pipeline.worker.save_data"
    ) as save:

        with pytest.raises(RuntimeError):
            run_once()

        save.assert_not_called()


def test_run_once_storage_failure():
    df = pd.DataFrame({"bike_id": ["bike-001"]})

    with patch(
        "data_pipeline.worker.run_pipeline",
        return_value=df,
    ), patch(
        "data_pipeline.worker.save_data",
        side_effect=RuntimeError("Storage unavailable"),
    ):

        with pytest.raises(RuntimeError):
            run_once()


def test_main_once_success(monkeypatch):
    monkeypatch.setattr("sys.argv", ["worker", "--once"])
    monkeypatch.setenv("INGESTION_INTERVAL_SECONDS", "300")

    with patch(
        "data_pipeline.worker.run_once"
    ) as run:

        assert main() == 0
        run.assert_called_once()


def test_main_once_failure(monkeypatch):
    monkeypatch.setattr("sys.argv", ["worker", "--once"])
    monkeypatch.setenv("INGESTION_INTERVAL_SECONDS", "300")

    with patch(
        "data_pipeline.worker.run_once",
        side_effect=RuntimeError("ETL failed"),
    ):

        assert main() == 1


@pytest.mark.parametrize("interval", ["0", "-1", "invalid"])
def test_invalid_interval(monkeypatch, interval):
    monkeypatch.setattr("sys.argv", ["worker"])

    monkeypatch.setenv(
        "INGESTION_INTERVAL_SECONDS", interval
    )

    with pytest.raises(ValueError):
        main()


def test_periodic_worker(monkeypatch):
    monkeypatch.setattr("sys.argv", ["worker"])
    monkeypatch.setenv("INGESTION_INTERVAL_SECONDS", "300")

    with patch(
        "data_pipeline.worker.run_once"
    ) as run, patch(
        "data_pipeline.worker.time.sleep",
        side_effect=KeyboardInterrupt,
    ) as sleep:

        assert main() == 0

        run.assert_called_once()
        sleep.assert_called_once_with(300)


def test_periodic_worker_recovers(monkeypatch):
    monkeypatch.setattr("sys.argv", ["worker"])
    monkeypatch.setenv("INGESTION_INTERVAL_SECONDS", "300")

    with patch(
        "data_pipeline.worker.run_once",
        side_effect=[RuntimeError("ETL failed"), 1],
    ) as run, patch(
        "data_pipeline.worker.time.sleep",
        side_effect=[None, KeyboardInterrupt],
    ) as sleep:

        assert main() == 0

        assert run.call_count == 2
        assert sleep.call_count == 2
