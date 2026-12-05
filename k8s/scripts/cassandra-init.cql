CREATE KEYSPACE IF NOT EXISTS urban_mobility
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 3
}
AND durable_writes = true;


CREATE TABLE IF NOT EXISTS urban_mobility.vehicle_history (
    bike_id TEXT,
    snapshot_day DATE,
    ingested_at TIMESTAMP,

    vehicle_type_id TEXT,
    lat DOUBLE,
    lon DOUBLE,
    battery_pct DOUBLE,
    range_km DOUBLE,
    battery_status TEXT,

    is_disabled BOOLEAN,
    is_reserved BOOLEAN,
    is_available BOOLEAN,

    last_reported TIMESTAMP,
    data_age_seconds DOUBLE,

    weather_at TIMESTAMP,
    temperature_c DOUBLE,
    humidity_pct DOUBLE,
    precipitation_mm DOUBLE,
    wind_speed_kmh DOUBLE,

    PRIMARY KEY ((bike_id, snapshot_day), ingested_at)
)
WITH CLUSTERING ORDER BY (ingested_at DESC);