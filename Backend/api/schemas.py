"""Response models (documented in the OpenAPI schema at /docs)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PriorityBand = Literal["Critical", "High", "Watch", "Routine"]
RiskLevel = Literal["High", "Moderate", "Low"]


class Detection(BaseModel):
    """One satellite fire detection with features, classification and alert priority."""

    model_config = ConfigDict(extra="allow")

    id: str = Field(description="Stable detection ID")
    latitude: float
    longitude: float
    acq_date: str | None = Field(None, description="Acquisition date (UTC)")
    detected_at: str | None = Field(None, description="Acquisition timestamp, ISO 8601 UTC")
    satellite: str | None = None
    instrument: str | None = None
    confidence: str | float | None = None
    daynight: str | None = None
    frp: float | None = Field(None, description="Fire radiative power (MW)")
    bright_ti4: float | None = Field(None, description="Brightness temperature, I-4 band (K)")
    bright_ti5: float | None = Field(None, description="Brightness temperature, I-5 band (K)")

    active_days_30d: int | None = Field(None, description="Days with detections within 1 km in the last 30 days")
    total_detections_30d: int | None = None
    recent_active_days_7d: int | None = None
    max_frp_30d: float | None = None
    mean_frp_30d: float | None = None

    nearest_industrial_km: float | None = None
    nearest_power_plant_km: float | None = None
    nearest_storage_tank_km: float | None = None
    nearest_chimney_km: float | None = None
    storage_tank_count_2km: float | None = None
    chimney_count_2km: float | None = None
    substation_count_2km: float | None = None
    osm_data_available: int | None = None

    probability_industrial: float | None = Field(None, description="Model probability of an industrial source")
    probability_industrial_osm_blind: float | None = Field(
        None, description="Probability from the OSM-blind model (thermal intensity only)"
    )
    probability_source: Literal["context", "osm_blind"] | None = Field(
        None, description="Which model produced probability_industrial"
    )
    prediction: int | None = Field(None, description="1 = industrial / persistent source")
    risk_level: RiskLevel | None = Field(None, description="Band of probability_industrial (legacy)")

    alert_priority: float | None = Field(None, description="0-100, higher = needs attention sooner")
    priority_band: PriorityBand | None = None
    priority_non_routine: float | None = None
    priority_novelty: float | None = None
    priority_intensity: float | None = None
    priority_hazard: float | None = None


class PriorityCounts(BaseModel):
    Critical: int = 0
    High: int = 0
    Watch: int = 0
    Routine: int = 0


class Summary(BaseModel):
    total: int
    industrial: int
    non_industrial: int
    priority: PriorityCounts
    high: int = Field(description="Legacy: risk_level == High")
    moderate: int
    low: int
    max_frp: float
    avg_frp: float
    first_date: str | None = None
    last_date: str | None = None


class Site(BaseModel):
    id: str
    latitude: float
    longitude: float
    detections: int
    active_days_30d: int
    mean_frp: float
    max_frp: float
    mean_probability_industrial: float
    max_alert_priority: float
    nearest_industrial_km: float | None = None
    storage_tank_count_2km: int
    first_seen: str
    last_seen: str
    latest_detection_id: str


class DailyStat(BaseModel):
    date: str
    total: int
    industrial: int
    non_industrial: int
    priority: PriorityCounts
    max_frp: float


class Health(BaseModel):
    status: Literal["ok", "no_data"]
    detections: int
    data_updated_at: str | None = None
    data_age_hours: float | None = None
    latest_detection_at: str | None = None
    latest_detection_age_hours: float | None = None
    first_date: str | None = None
    last_date: str | None = None


class ModelCard(BaseModel):
    model: dict | None = None
    osm_blind_model: dict | None = None
    metrics: dict | None = None
    alert_priority: dict


class Message(BaseModel):
    detail: str


DetectionList = list[Detection]
