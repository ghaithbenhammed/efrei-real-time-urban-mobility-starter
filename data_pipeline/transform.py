"""Nettoyage, validation et enrichissement des données de mobilité."""

import pandas as pd


VEHICLE_COLUMNS = [
    "bike_id",
    "vehicle_type_id",
    "lat",
    "lon",
    "current_fuel_percent",
    "current_range_meters",
    "is_disabled",
    "is_reserved",
    "last_reported",
]


def clean_numeric(series, minimum=None, maximum=None):
    """Convertit les valeurs numériques et invalide les valeurs hors bornes."""
    values = pd.to_numeric(series, errors="coerce")
    values = values.replace(
        [float("inf"), float("-inf")], float("nan")
    )

    if minimum is not None:
        values = values.where(values >= minimum)

    if maximum is not None:
        values = values.where(values <= maximum)

    return values


def clean_boolean(value):
    """Accepte uniquement les véritables valeurs booléennes."""
    if isinstance(value, bool):
        return value

    return pd.NA


def battery_status(value):
    """Classe un niveau de batterie selon les seuils métier."""
    if pd.isna(value):
        return "unknown"

    if value < 20:
        return "critical"

    if value < 40:
        return "low"

    return "good"


def availability_status(disabled, reserved):
    """Estime la disponibilité à partir des statuts GBFS."""
    if not pd.isna(disabled) and bool(disabled):
        return False

    if not pd.isna(reserved) and bool(reserved):
        return False

    if pd.isna(disabled) or pd.isna(reserved):
        return pd.NA

    return True


def clean_text(value):
    """Normalise les champs textuels sans inventer de valeur."""
    if not isinstance(value, str):
        return pd.NA

    value = value.strip()
    return value if value else pd.NA


def normalize_weather(weather):
    """Normalise les conditions météo et leur date en UTC."""
    current = weather.get("current")

    if not isinstance(current, dict):
        raise ValueError("Données météo invalides.")

    weather_time = pd.to_datetime(
        current.get("time"), errors="coerce"
    )

    if pd.isna(weather_time):
        weather_time = pd.NaT
    elif weather_time.tzinfo is None:
        weather_time = weather_time.tz_localize(
            weather.get("timezone", "Europe/Paris"),
            ambiguous="NaT",
            nonexistent="NaT",
        ).tz_convert("UTC")
    else:
        weather_time = weather_time.tz_convert("UTC")

    def metric(name, minimum=None, maximum=None):
        values = pd.Series([current.get(name)])
        return clean_numeric(
            values, minimum, maximum
        ).iloc[0]

    return {
        "weather_at": weather_time,
        "temperature_c": metric("temperature_2m"),
        "humidity_pct": metric(
            "relative_humidity_2m", 0, 100
        ),
        "precipitation_mm": metric("precipitation", 0),
        "wind_speed_kmh": metric("wind_speed_10m", 0),
    }


def transform_data(data):
    """Transforme les données brutes en données métier normalisées."""
    vehicles = data["vehicles"]

    if not isinstance(vehicles, list):
        raise ValueError("La liste des véhicules est invalide.")

    if any(not isinstance(row, dict) for row in vehicles):
        raise ValueError("Structure de véhicule invalide.")

    ingested_at = pd.to_datetime(
        data["ingested_at"], utc=True, errors="raise"
    )

    if pd.isna(ingested_at):
        raise ValueError("Date d'ingestion invalide.")

    df = pd.DataFrame(vehicles)
    df = df.reindex(columns=VEHICLE_COLUMNS)

    # 1. Identifiants et types de véhicules
    df["bike_id"] = df["bike_id"].map(clean_text)

    df["vehicle_type_id"] = (
        df["vehicle_type_id"]
        .map(clean_text)
        .fillna("unknown")
    )

    # 2. Validation des coordonnées
    df["lat"] = clean_numeric(df["lat"], -90, 90)
    df["lon"] = clean_numeric(df["lon"], -180, 180)

    # Les véhicules sans identifiant ou position valide
    # ne peuvent pas être exploités correctement.
    df = df.dropna(
        subset=["bike_id", "lat", "lon"]
    ).copy()

    # 3. Normalisation de la batterie : fraction -> %
    df["battery_pct"] = (
        clean_numeric(
            df["current_fuel_percent"], 0, 1
        ) * 100
    ).round(2)

    # 4. Normalisation de l'autonomie : mètres -> km
    df["range_km"] = (
        clean_numeric(
            df["current_range_meters"], 0
        ) / 1000
    ).round(3)

    # 5. Validation des statuts
    for column in ["is_disabled", "is_reserved"]:
        df[column] = (
            df[column]
            .map(clean_boolean)
            .astype("boolean")
        )

    # 6. Conversion des dates Unix en UTC
    timestamps = clean_numeric(df["last_reported"], 0)

    df["last_reported"] = pd.to_datetime(
        timestamps,
        unit="s",
        utc=True,
        errors="coerce",
    )

    # Une date postérieure à la collecte est invalide.
    df["last_reported"] = df["last_reported"].where(
        df["last_reported"] <= ingested_at
    )

    # 7. Déduplication : conserver la remontée la plus récente
    df = (
        df.sort_values(
            "last_reported",
            ascending=False,
            na_position="last",
            kind="stable",
        )
        .drop_duplicates(subset=["bike_id"], keep="first")
        .reset_index(drop=True)
    )

    # 8. Classification des niveaux de batterie
    df["battery_status"] = df["battery_pct"].map(
        battery_status
    )

    # 9. Calcul de la disponibilité
    df["is_available"] = pd.array(
        [
            availability_status(disabled, reserved)
            for disabled, reserved in zip(
                df["is_disabled"],
                df["is_reserved"],
            )
        ],
        dtype="boolean",
    )

    # 10. Fraîcheur des données
    df["ingested_at"] = ingested_at

    df["data_age_seconds"] = (
        ingested_at - df["last_reported"]
    ).dt.total_seconds()

    # 11. Enrichissement météorologique
    weather = normalize_weather(data["weather"])

    for column, value in weather.items():
        df[column] = value

    # 12. Suppression des colonnes brutes converties
    df = df.drop(
        columns=[
            "current_fuel_percent",
            "current_range_meters",
        ]
    )

    return df