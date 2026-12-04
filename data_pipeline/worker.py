"""Service de collecte périodique."""

import argparse
import logging
import os
import time

from dotenv import load_dotenv

from data_pipeline.pipeline import run_pipeline
from data_pipeline.storage import save_data


load_dotenv()

logger = logging.getLogger(__name__)


def run_once():
    """Exécute un cycle ETL complet."""
    df = run_pipeline()

    save_data(df)

    logger.info(
        "Cycle ETL terminé : %s véhicules.",
        len(df),
    )

    return len(df)


def main():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--once",
        action="store_true",
        help="Exécuter une seule collecte.",
    )

    args = parser.parse_args()

    interval = int(
        os.getenv("INGESTION_INTERVAL_SECONDS", "300")
    )

    if interval <= 0:
        raise ValueError("Intervalle de collecte invalide.")

    try:
        while True:
            try:
                run_once()

                if args.once:
                    return 0

            except Exception:
                logger.exception("Échec du cycle ETL.")

                if args.once:
                    return 1

            logger.info(
                "Prochaine collecte dans %s secondes.",
                interval,
            )

            time.sleep(interval)

    except KeyboardInterrupt:
        logger.info("Arrêt du service de collecte.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
