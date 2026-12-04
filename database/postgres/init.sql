CREATE TABLE IF NOT EXISTS vehicles_current (
    bike_id TEXT PRIMARY KEY,
    vehicle_type_id TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,

    battery_pct DOUBLE PRECISION
        CHECK (battery_pct BETWEEN 0 AND 100),

    range_km DOUBLE PRECISION
        CHECK (range_km >= 0),

    battery_status TEXT NOT NULL
        CHECK (battery_status IN (
            'critical', 'low', 'good', 'unknown'
        )),

    is_disabled BOOLEAN,
    is_reserved BOOLEAN,
    is_available BOOLEAN,

    last_reported TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL,
    data_age_seconds DOUBLE PRECISION,

    weather_at TIMESTAMPTZ,
    temperature_c DOUBLE PRECISION,
    humidity_pct DOUBLE PRECISION,
    precipitation_mm DOUBLE PRECISION,
    wind_speed_kmh DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_vehicles_battery
ON vehicles_current (battery_pct);

CREATE INDEX IF NOT EXISTS idx_vehicles_availability
ON vehicles_current (is_available);

CREATE INDEX IF NOT EXISTS idx_vehicles_type
ON vehicles_current (vehicle_type_id);


CREATE TABLE IF NOT EXISTS fleet_metrics (
    ingested_at TIMESTAMPTZ PRIMARY KEY,
    total_vehicles INTEGER NOT NULL,
    available_vehicles INTEGER NOT NULL,
    disabled_vehicles INTEGER NOT NULL,
    reserved_vehicles INTEGER NOT NULL,
    critical_vehicles INTEGER NOT NULL,
    unknown_availability INTEGER NOT NULL,
    avg_battery_pct DOUBLE PRECISION,
    avg_range_km DOUBLE PRECISION
);