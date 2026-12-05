"""Orchestration du pipeline de collecte et de transformation."""

import logging

from data_pipeline.extract import extract_data
from data_pipeline.transform import transform_data
from starter.api.dott_api import GBFSError
from starter.api.weather_api import WeatherAPIError


logger = logging.getLogger(__name__)


def run_pipeline():
    """Exécute les étapes Extract et Transform."""
    logger.info("Démarrage du pipeline.")

    data = extract_data()
    raw_count = len(data["vehicles"])

    logger.info("Véhicules collectés : %s", raw_count)

    df = transform_data(data)

    logger.info("Véhicules normalisés : %s", len(df))
    logger.info(
        "Enregistrements retirés : %s",
        raw_count - len(df),
    )

    return df


def print_report(df):
    """Affiche les indicateurs métier et de qualité."""
    print("\n===== RAPPORT DE TRANSFORMATION =====")

    print(f"Nombre total de véhicules : {len(df)}")

    print(
        f"Véhicules disponibles : "
        f"{df['is_available'].sum()}"
    )

    print(
        f"Véhicules désactivés : "
        f"{df['is_disabled'].sum()}"
    )

    print(
        f"Véhicules réservés : "
        f"{df['is_reserved'].sum()}"
    )

    print(
        f"Disponibilité inconnue : "
        f"{df['is_available'].isna().sum()}"
    )

    print(
        f"Batterie moyenne : "
        f"{df['battery_pct'].mean():.2f} %"
    )

    print(
        f"Autonomie moyenne : "
        f"{df['range_km'].mean():.2f} km"
    )

    critical = df["battery_pct"] < 20

    print(f"Véhicules critiques : {critical.sum()}")

    print("\n===== RÉPARTITION DES BATTERIES =====")
    print(df["battery_status"].value_counts().to_string())

    print("\n===== VALEURS MANQUANTES =====")
    print(df.isna().sum().to_string())

    print("\n===== DOUBLONS RESTANTS =====")
    print(df["bike_id"].duplicated().sum())

    print("\n===== FRAÎCHEUR DES DONNÉES =====")
    print(df["data_age_seconds"].describe().to_string())

    print("\n===== APERÇU DES DONNÉES NORMALISÉES =====")

    columns = [
        "bike_id",
        "battery_pct",
        "range_km",
        "battery_status",
        "is_available",
        "temperature_c",
    ]

    print(df[columns].head().to_string(index=False))

    print("\n===== VÉHICULES CRITIQUES : BATTERIE < 20 % =====")

    print(
        df.loc[critical, columns]
        .sort_values("battery_pct")
        .head(10)
        .to_string(index=False)
    )


def main():
    """Point d'entrée du pipeline."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    try:
        df = run_pipeline()
        print_report(df)

        logger.info("Transformation terminée avec succès.")
        return 0

    except (GBFSError, WeatherAPIError, ValueError) as exc:
        logger.exception("Échec du pipeline : %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())