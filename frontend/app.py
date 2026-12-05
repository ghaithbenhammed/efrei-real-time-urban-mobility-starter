
"""Dashboard métier Real-Time Urban Mobility Intelligence."""

import folium
import pandas as pd
import plotly.express as px
import streamlit as st

from html import escape
from folium.plugins import MarkerCluster
from streamlit_folium import st_folium

from frontend.api_client import APIError, get_data
from frontend.utils import (
    format_number,
    build_filters,
    availability_label,
)

st.set_page_config(
    page_title="Urban Mobility Intelligence",
    page_icon="🚲",
    layout="wide",
)

COLORS = {
    "critical": "#dc2626",
    "low": "#f59e0b",
    "good": "#16a34a",
    "unknown": "#64748b",
}

LABELS = {
    "critical": "Critique",
    "low": "Faible",
    "good": "Bonne",
    "unknown": "Inconnue",
}


@st.cache_data(ttl=60, show_spinner=False)
def fetch(endpoint, params=None):
    return get_data(endpoint, params)


def show_distribution(data, title, key):
    df = pd.DataFrame(data)

    if df.empty:
        st.info("Aucune donnée pour ces filtres.")
        return

    figure = px.bar(
        df,
        x="category",
        y="count",
        color="category",
        color_discrete_map=COLORS,
        labels={
            "category": "Catégorie",
            "count": "Véhicules",
        },
        title=title,
    )

    figure.update_layout(
        showlegend=False,
        height=330,
        margin={"l": 20, "r": 20, "t": 55, "b": 20},
    )

    st.plotly_chart(
        figure,
        use_container_width=True,
        key=key,
    )


st.title("🚲 Real-Time Urban Mobility Intelligence")

st.caption(
    "Paris · Flotte Dott · Supervision des batteries "
    "et de la disponibilité"
)

st.sidebar.header("Filtres de supervision")

if st.sidebar.button(
    "🔄 Actualiser les données",
    use_container_width=True,
):
    st.cache_data.clear()

auto_refresh = st.sidebar.checkbox(
    "Actualisation automatique (60 s)",
    value=True,
)

critical_only = st.sidebar.toggle(
    "🔴 Batteries critiques uniquement",
    value=False,
)

battery = st.sidebar.slider(
    "Niveau de batterie (%)",
    min_value=0,
    max_value=100,
    value=(0, 100),
)

minimum_range = st.sidebar.number_input(
    "Autonomie minimale (km)",
    min_value=0.0,
    value=0.0,
    step=5.0,
)

availability = st.sidebar.selectbox(
    "Disponibilité",
    ["Tous", "Disponibles", "Indisponibles"],
)

try:
    vehicle_types = fetch("/api/vehicle-types")
except APIError as exc:
    st.error(str(exc))
    st.stop()

vehicle_type = st.sidebar.selectbox(
    "Type de véhicule",
    ["Tous"] + vehicle_types,
)

hours = st.sidebar.selectbox(
    "Période historique",
    [1, 6, 12, 24, 48, 168, 720],
    index=3,
    format_func=lambda h: f"{h} dernières heures",
)

try:
    filters = build_filters(
        battery=battery,
        minimum_range=minimum_range,
        availability=availability,
        vehicle_type=vehicle_type,
        critical_only=critical_only,
    )
except ValueError as exc:
    st.warning(str(exc))
    st.stop()

st.sidebar.divider()

st.sidebar.caption(
    "Source : Dott GBFS et Open-Meteo. "
    "Collecte périodique toutes les 5 minutes "
    "après chaque traitement."
)


@st.fragment(run_every=60 if auto_refresh else None)
def dashboard():
    try:
        kpis = fetch("/api/kpis", filters)

        battery_data = fetch(
            "/api/charts/battery", filters
        )

        range_data = fetch(
            "/api/charts/range", filters
        )

        status_data = fetch(
            "/api/charts/status", filters
        )

        history_data = fetch(
            "/api/history/metrics",
            {"hours": hours},
        )

        map_data = fetch(
            "/api/map",
            {**filters, "limit": 20000},
        )

    except APIError as exc:
        st.error(str(exc))
        return

    ingestion = kpis.get("last_ingestion")

    if ingestion:
        timestamp = pd.to_datetime(
            ingestion, utc=True
        ).tz_convert("Europe/Paris")

        st.caption(
            "Dernière ingestion des véhicules affichés : "
            + timestamp.strftime("%d/%m/%Y %H:%M:%S")
            + " — heure de Paris"
        )
    else:
        st.warning(
            "Aucune donnée correspondant aux filtres."
        )

    if critical_only:
        st.warning(
            "Mode critique actif : batteries inférieures à 20 %."
        )

    st.subheader("Indicateurs clés")

    cols = st.columns(4)

    cols[0].metric(
        "Total véhicules",
        kpis["total_vehicles"],
    )

    cols[1].metric(
        "Disponibles",
        kpis["available_vehicles"],
    )

    cols[2].metric(
        "Batterie moyenne",
        format_number(kpis["avg_battery_pct"], " %"),
    )

    cols[3].metric(
        "🔴 Batteries critiques",
        kpis["critical_vehicles"],
    )

    cols = st.columns(3)

    cols[0].metric(
        "Désactivés",
        kpis["disabled_vehicles"],
    )

    cols[1].metric(
        "Réservés",
        kpis["reserved_vehicles"],
    )

    cols[2].metric(
        "Autonomie moyenne",
        format_number(kpis["avg_range_km"], " km"),
    )

    st.caption(
        "La disponibilité est estimée à partir "
        "des indicateurs GBFS, et ne garantit pas "
        "la possibilité commerciale de louer un véhicule."
    )

    st.divider()

    st.subheader("Analyse de la flotte actuelle")

    left, right = st.columns(2)

    with left:
        show_distribution(
            battery_data,
            "Distribution des batteries",
            "battery_chart",
        )

    with right:
        show_distribution(
            range_data,
            "Distribution des autonomies",
            "range_chart",
        )

    status_df = pd.DataFrame(status_data)

    if not status_df.empty:
        figure = px.pie(
            status_df,
            names="category",
            values="count",
            hole=0.45,
            title="Répartition des statuts",
            color="category",
            color_discrete_map={
                "Available": "#16a34a",
                "Disabled": "#dc2626",
                "Reserved": "#f59e0b",
                "Unknown": "#64748b",
            },
        )

        figure.update_layout(height=330)

        st.plotly_chart(
            figure,
            use_container_width=True,
            key="status_chart",
        )

    st.divider()

    st.subheader("Évolution historique")

    st.caption(
        "Historique global de la flotte. "
        "Seul le filtre de période s'applique "
        "à ces deux graphiques."
    )

    history = pd.DataFrame(history_data)

    if not history.empty:
        history["ingested_at"] = pd.to_datetime(
            history["ingested_at"],
            utc=True,
        ).dt.tz_convert("Europe/Paris")

        history = history.sort_values("ingested_at")

        left, right = st.columns(2)

        with left:
            figure = px.line(
                history,
                x="ingested_at",
                y="avg_battery_pct",
                markers=True,
                title="Évolution de la batterie moyenne",
                labels={
                    "ingested_at": "Date",
                    "avg_battery_pct": "Batterie (%)",
                },
            )

            st.plotly_chart(
                figure,
                use_container_width=True,
                key="history_battery",
            )

        with right:
            figure = px.line(
                history,
                x="ingested_at",
                y="critical_vehicles",
                markers=True,
                title="Évolution des batteries critiques",
                labels={
                    "ingested_at": "Date",
                    "critical_vehicles": "Véhicules",
                },
            )

            figure.update_traces(
                line_color="#dc2626"
            )

            st.plotly_chart(
                figure,
                use_container_width=True,
                key="history_critical",
            )

    else:
        st.info(
            "Aucune collecte enregistrée sur cette période."
        )

    st.divider()

    st.subheader("📍 Carte interactive des véhicules")

    st.markdown(
        "🔴 Critique : moins de 20 % · "
        "🟠 Faible : 20 à moins de 40 % · "
        "🟢 Bonne : 40 % et plus · "
        "⚪ Inconnue"
    )

    st.caption(
        f"{len(map_data)} véhicules affichés. "
        "Clique sur un marqueur pour consulter ses détails."
    )

    if len(map_data) < kpis["total_vehicles"]:
        st.info(
            "La carte est limitée à 20 000 véhicules "
            "ou les données ont changé pendant le chargement."
        )

    mobility_map = folium.Map(
        location=[48.8566, 2.3522],
        zoom_start=11,
        tiles="OpenStreetMap",
        prefer_canvas=True,
    )

    cluster = MarkerCluster(
        name="Véhicules Dott"
    ).add_to(mobility_map)

    for vehicle in map_data:
        status = vehicle.get(
            "battery_status", "unknown"
        )

        color = COLORS.get(
            status, COLORS["unknown"]
        )

        bike_id = escape(str(vehicle["bike_id"]))
        kind = escape(str(vehicle["vehicle_type_id"]))

        available_text = availability_label(
            vehicle.get("is_available")
        )

        popup = f"""
        <b>Véhicule Dott</b><br>
        ID : {bike_id}<br>
        Type : {kind}<br>
        Batterie :
        {format_number(vehicle.get('battery_pct'), ' %')}<br>
        Autonomie :
        {format_number(vehicle.get('range_km'), ' km')}<br>
        Statut : {LABELS.get(status, 'Inconnu')}<br>
        Disponible : {available_text}<br>
        Latitude : {vehicle['lat']}<br>
        Longitude : {vehicle['lon']}
        """

        folium.CircleMarker(
            location=[
                vehicle["lat"],
                vehicle["lon"],
            ],
            radius=5,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            weight=1,
            popup=folium.Popup(
                popup, max_width=350
            ),
        ).add_to(cluster)

    st_folium(
        mobility_map,
        height=550,
        use_container_width=True,
        returned_objects=[],
        key="mobility_map",
    )

    with st.expander("Données détaillées des véhicules"):
        st.dataframe(
            pd.DataFrame(map_data),
            use_container_width=True,
            hide_index=True,
        )

    st.divider()

    st.caption(
        "Real-Time Urban Mobility Intelligence — "
        "EFREI · Master 2 · Projet CI/CD"
    )


dashboard()
