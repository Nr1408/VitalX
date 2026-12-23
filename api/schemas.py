from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class WorkoutSetOut(BaseModel):
    id: int
    exercise_name: str
    muscle_group: str
    set_index: int
    set_type: str
    weight_kg: float
    reps: int
    rpe: float | None = None
    is_pr: bool = False

    model_config = {"from_attributes": True}


class WorkoutOut(BaseModel):
    id: int
    source: str
    title: str
    started_at: datetime
    duration_minutes: float
    total_volume_kg: float
    total_sets: int
    avg_rpe: float | None = None
    muscle_groups: list[str] = Field(default_factory=list)
    notes: str | None = None
    workout_url: str | None = None
    is_demo: bool = False
    sets: list[WorkoutSetOut] = Field(default_factory=list)


class CardioOut(BaseModel):
    id: int
    source: str
    name: str
    activity_type: str
    started_at: datetime
    duration_minutes: float
    distance_km: float
    elevation_m: float
    avg_hr: float | None = None
    max_hr: float | None = None
    avg_pace_min_km: float | None = None
    calories: float | None = None
    suffer_score: float | None = None
    is_demo: bool = False

    model_config = {"from_attributes": True}


class BodyMetricCreate(BaseModel):
    weight_kg: float = Field(gt=20, lt=350)
    body_fat_pct: float | None = Field(default=None, ge=2, le=70)
    measured_at: datetime | None = None
    source: str = "manual"
    notes: str | None = None


class BodyMetricOut(BaseModel):
    id: int
    measured_at: datetime
    source: str
    weight_kg: float
    body_fat_pct: float | None = None
    bmi: float | None = None
    notes: str | None = None
    moving_avg_7d: float | None = None
    is_demo: bool = False


class DailyBiometricOut(BaseModel):
    id: int
    day: date
    source: str
    sleep_hours: float | None = None
    nap_minutes: float | None = None
    deep_sleep_min: float | None = None
    rem_sleep_min: float | None = None
    light_sleep_min: float | None = None
    awake_min: float | None = None
    sleep_score: float | None = None
    resting_hr: float | None = None
    avg_hr: float | None = None
    max_hr: float | None = None
    hrv_ms: float | None = None
    steps: int | None = None
    active_calories: float | None = None
    is_demo: bool = False

    model_config = {"from_attributes": True}


class MobileBiometricItem(BaseModel):
    day: date
    sleep_hours: float | None = None
    nap_minutes: float | None = None
    deep_sleep_min: float | None = None
    rem_sleep_min: float | None = None
    light_sleep_min: float | None = None
    awake_min: float | None = None
    sleep_score: float | None = None
    resting_hr: float | None = None
    avg_hr: float | None = None
    max_hr: float | None = None
    hrv_ms: float | None = None
    steps: int | None = None
    active_calories: float | None = None


class MobileWeightItem(BaseModel):
    external_id: str | None = Field(default=None, max_length=100)
    measured_at: datetime
    weight_kg: float = Field(gt=20, lt=350)
    body_fat_pct: float | None = None
    notes: str | None = None
    source: str = "health_connect"


class MobileNutritionItem(BaseModel):
    day: date
    meal_name: str = "Daily Total"
    calories: float = Field(ge=0, le=15000)
    protein_g: float = Field(default=0.0, ge=0, le=1000)
    carbs_g: float = Field(default=0.0, ge=0, le=2000)
    fat_g: float = Field(default=0.0, ge=0, le=800)
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None
    water_ml: float | None = None
    source: str = "myfitnesspal"


class MobileCardioItem(BaseModel):
    external_id: str | None = None
    name: str = "Watch Cardio Session"
    activity_type: str = "Run"
    started_at: datetime
    duration_minutes: float = Field(ge=0, le=1440)
    distance_km: float = Field(default=0.0, ge=0, le=500)
    avg_hr: float | None = None
    calories: float | None = None
    source: str = "gadgetbridge"


class MobileHevySession(BaseModel):
    record_id: str = Field(min_length=1, max_length=100)
    title: str = Field(default="Hevy Workout", max_length=180)
    started_at: datetime
    ended_at: datetime
    timezone_offset_minutes: int = Field(default=0, ge=-840, le=840)
    workout_url: str | None = Field(default=None, max_length=250)


class MobileSyncPayload(BaseModel):
    device_name: str = "Android Device"
    source: str = "health_connect"
    sync_slot: str | None = None
    trigger_cloud_sync: bool = False
    biometrics: list[MobileBiometricItem] = Field(default_factory=list)
    weights: list[MobileWeightItem] = Field(default_factory=list)
    nutrition: list[MobileNutritionItem] = Field(default_factory=list)
    cardio: list[MobileCardioItem] = Field(default_factory=list)
    hevy_sessions: list[MobileHevySession] = Field(default_factory=list, max_length=2000)
    origins: list[str] = Field(default_factory=list, max_length=100)


class NutritionEntryCreate(BaseModel):
    day: date | None = None
    meal_name: str = "Lunch"
    calories: float = Field(ge=0, le=15000)
    protein_g: float = Field(default=0.0, ge=0, le=1000)
    carbs_g: float = Field(default=0.0, ge=0, le=2000)
    fat_g: float = Field(default=0.0, ge=0, le=800)
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None
    water_ml: float | None = None
    notes: str | None = None
    source: str = "myfitnesspal"


class NutritionEntryOut(BaseModel):
    id: int
    day: date
    meal_name: str
    source: str
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None
    water_ml: float | None = None
    notes: str | None = None
    is_demo: bool = False

    model_config = {"from_attributes": True}


class SyncScheduleUpdate(BaseModel):
    enabled: bool = True
    slots: list[str] = Field(default_factory=lambda: ["07:30", "12:30", "18:00", "22:30"])
    auto_analyze_after_sync: bool = True


class ConnectorUpdate(BaseModel):
    config: dict[str, Any]


class AIChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AIChatResponse(BaseModel):
    provider: str
    answer: str
    highlights: list[str] = Field(default_factory=list)
    context_snapshot: dict[str, Any] = Field(default_factory=dict)


class RecoveryBreakdown(BaseModel):
    score: int | None
    status: str
    headline: str
    sleep_component: float | None
    rhr_component: float | None
    load_component: float | None
    acwr: float | None
    sleep_hours_latest: float | None
    sleep_baseline: float | None
    rhr_latest: float | None
    rhr_baseline: float | None
    acute_load: float
    chronic_load: float
    readiness_advice: str
    provider: str
    summary: str
    recommendations: list[str]
    risks: list[str]
    wins: list[str]
    generated_at: datetime | None = None
