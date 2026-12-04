"""Modèles de validation de l'API."""

from datetime import datetime

from pydantic import BaseModel, Field


class VehicleFilters(BaseModel):
    battery_max: float | None = Field(
        default=None, ge=0, le=100
    )
    battery_min: float | None = Field(
        default=None, ge=0, le=100
    )
    range_min: float | None = Field(
        default=None, ge=0
    )
    range_max: float | None = Field(
        default=None, ge=0
    )
    available: bool | None = None
    vehicle_type: str | None = None


class FleetKPIs(BaseModel):
    total_vehicles: int
    available_vehicles: int
    disabled_vehicles: int
    reserved_vehicles: int
    critical_vehicles: int
    unknown_availability: int
    avg_battery_pct: float | None
    avg_range_km: float | None
    last_ingestion: datetime | None