
"""API REST Real-Time Urban Mobility Intelligence."""

import logging
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from cassandra import DriverException
from psycopg import Error as PostgresError

from backend import repository
from backend.database import check_databases
from backend.schemas import FleetKPIs, VehicleFilters


logger = logging.getLogger(__name__)

app = FastAPI(
    title="Real-Time Urban Mobility Intelligence",
    description=(
        "API REST de suivi des véhicules Dott, "
        "des batteries, des autonomies et des historiques."
    ),
    version="0.3.0",
)


@app.exception_handler(PostgresError)
@app.exception_handler(DriverException)
async def database_error_handler(request, exc):
    logger.error("Database error: %s", type(exc).__name__)

    return JSONResponse(
        status_code=503,
        content={"detail": "Database temporarily unavailable"},
    )


def validated_filters(
    filters: Annotated[VehicleFilters, Query()],
):
    if (
        filters.battery_min is not None
        and filters.battery_max is not None
        and filters.battery_min > filters.battery_max
    ):
        raise HTTPException(
            status_code=422,
            detail="battery_min must not exceed battery_max",
        )

    if (
        filters.range_min is not None
        and filters.range_max is not None
        and filters.range_min > filters.range_max
    ):
        raise HTTPException(
            status_code=422,
            detail="range_min must not exceed range_max",
        )

    return filters


Filters = Annotated[
    VehicleFilters, Depends(validated_filters)
]


@app.get("/", tags=["System"])
def root():
    return {
        "service": "Urban Mobility API",
        "version": "0.3.0",
        "documentation": "/docs",
    }


@app.get("/health", tags=["System"])
def health():
    return {"status": "ok"}


@app.get("/ready", tags=["System"])
def ready():
    return {
        "status": "ready",
        "databases": check_databases(),
    }


@app.get(
    "/api/kpis",
    response_model=FleetKPIs,
    tags=["Dashboard"],
)
def kpis(filters: Filters):
    return repository.get_kpis(filters)


@app.get("/api/vehicles", tags=["Vehicles"])
def vehicles(
    filters: Filters,
    limit: int = Query(10000, ge=1, le=20000),
    offset: int = Query(0, ge=0),
):
    return repository.get_vehicles(
        filters, limit, offset
    )


@app.get("/api/vehicles/critical", tags=["Vehicles"])
def critical_vehicles(
    filters: Filters,
    limit: int = Query(10000, ge=1, le=20000),
):
    return repository.get_critical_vehicles(
        filters, limit
    )


@app.get("/api/vehicle-types", tags=["Vehicles"])
def vehicle_types():
    return repository.get_vehicle_types()


@app.get("/api/charts/battery", tags=["Charts"])
def battery_chart(filters: Filters):
    return repository.get_battery_distribution(filters)


@app.get("/api/charts/range", tags=["Charts"])
def range_chart(filters: Filters):
    return repository.get_range_distribution(filters)


@app.get("/api/charts/status", tags=["Charts"])
def status_chart(filters: Filters):
    return repository.get_status_distribution(filters)


@app.get("/api/history/metrics", tags=["History"])
def metrics_history(
    hours: int = Query(24, ge=1, le=720),
):
    return repository.get_metrics_history(hours)


@app.get(
    "/api/history/vehicles/{bike_id}",
    tags=["History"],
)
def vehicle_history(
    bike_id: str,
    snapshot_day: date,
    limit: int = Query(1000, ge=1, le=10000),
):
    return repository.get_vehicle_history(
        bike_id, snapshot_day, limit
    )


@app.get("/api/map", tags=["Map"])
def map_data(
    filters: Filters,
    limit: int = Query(10000, ge=1, le=20000),
):
    return repository.get_map_data(filters, limit)
