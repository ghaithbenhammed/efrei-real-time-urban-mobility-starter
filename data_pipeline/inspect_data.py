"""Analyse exploratoire des données réelles."""

import json

import pandas as pd

from data_pipeline.extract import extract_data


def main():
    data = extract_data()
    df = pd.DataFrame(data["vehicles"])

    print("\n===== DATE DE COLLECTE UTC =====")
    print(data["ingested_at"])

    print("\n===== DIMENSIONS =====")
    print(f"Nombre de véhicules : {len(df)}")
    print(f"Nombre de colonnes : {len(df.columns)}")

    print("\n===== COLONNES =====")
    print(df.columns.tolist())

    print("\n===== TYPES DES DONNÉES =====")
    print(df.dtypes.to_string())

    print("\n===== VALEURS MANQUANTES =====")
    print(df.isna().sum().to_string())

    print("\n===== PREMIER VÉHICULE BRUT =====")
    if not df.empty:
        print(
            json.dumps(
                data["vehicles"][0],
                indent=2,
                ensure_ascii=False,
            )
        )

    print("\n===== DOUBLONS =====")
    if "bike_id" in df.columns:
        print(
            "Identifiants dupliqués :",
            df["bike_id"].duplicated().sum(),
        )

    print("\n===== STATISTIQUES NUMÉRIQUES =====")

    numeric_columns = [
        "current_fuel_percent",
        "current_range_meters",
        "lat",
        "lon",
        "last_reported",
    ]

    for column in numeric_columns:
        if column in df.columns:
            values = pd.to_numeric(
                df[column], errors="coerce"
            )
            print(f"\n{column}:")
            print(values.describe().to_string())

    print("\n===== TYPES DE VÉHICULES =====")
    if "vehicle_type_id" in df.columns:
        print(
            df["vehicle_type_id"]
            .value_counts(dropna=False)
            .to_string()
        )

    print("\n===== STATUTS =====")
    for column in ["is_disabled", "is_reserved"]:
        if column in df.columns:
            print(f"\n{column}:")
            print(
                df[column]
                .value_counts(dropna=False)
                .to_string()
            )

    print("\n===== MÉTÉO BRUTE =====")
    print(
        json.dumps(
            data["weather"],
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()