from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Dict, Any


@dataclass
class LiftEntry:
    name: str
    sets: int
    reps: int
    load_kg: float
    rpe_1_10: int


@dataclass
class TrainingSession:
    session_type: str
    lifts: List[LiftEntry] = field(default_factory=list)
    cardio_minutes: Optional[int] = None
    cardio_intensity: Optional[str] = None


@dataclass
class DailyLog:
    date: date
    weight_kg: Optional[float] = None
    calories: Optional[int] = None
    protein_g: Optional[int] = None
    steps: Optional[int] = None
    sleep_hours: Optional[float] = None
    hunger_1_10: Optional[int] = None
    energy_1_10: Optional[int] = None
    waist_cm: Optional[float] = None
    training: Optional[TrainingSession] = None


@dataclass
class WeeklyLog:
    progress_photo_url: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class UserProfile:
    sex: str
    age: int
    height_cm: float
    start_weight_kg: float
    goal_weight_kg: float
    baseline_calories_estimate: Optional[int] = None
    training_experience: str = "beginner"
    diet_preference: str = "balanced"
    constraints: Optional[str] = None
    safety_flags: Dict[str, bool] = field(default_factory=dict)


@dataclass
class Metrics:
    weight_trend_7d: Dict[str, float]
    weight_trend_14d: Dict[str, float]
    rate_of_loss_percent_bw_per_week: float
    water_retention_index: float
    plateau_probability: float
    adherence_score: float
    recovery_score: float
    training_stress_score: float
    muscle_retention_risk: float
    metabolic_slowdown_score: float
    data_quality_score: float
    missingness: Dict[str, int]


@dataclass
class DailyPlan:
    date: date
    nutrition: Dict[str, Any]
    training: Dict[str, Any]
    recovery: Dict[str, Any]
    explanation: Dict[str, Any]
