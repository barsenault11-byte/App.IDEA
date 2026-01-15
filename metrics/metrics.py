from __future__ import annotations

from dataclasses import asdict
from datetime import date
from statistics import mean, median
from typing import List, Optional, Dict, Tuple

from models import DailyLog, Metrics, UserProfile


def _linear_regression_slope(points: List[Tuple[int, float]]) -> float:
    if len(points) < 2:
        return 0.0
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_mean = mean(xs)
    y_mean = mean(ys)
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
    denominator = sum((x - x_mean) ** 2 for x in xs)
    if denominator == 0:
        return 0.0
    return numerator / denominator


def _rolling_median(values: List[float], window: int = 3) -> List[float]:
    if window <= 1:
        return values[:]
    smoothed = []
    for idx in range(len(values)):
        start = max(0, idx - window + 1)
        chunk = values[start : idx + 1]
        smoothed.append(median(chunk))
    return smoothed


def _last_n(logs: List[DailyLog], n: int) -> List[DailyLog]:
    return logs[-n:] if len(logs) >= n else logs[:]


def _count_missing(logs: List[DailyLog]) -> Dict[str, int]:
    fields = [
        "weight_kg",
        "calories",
        "protein_g",
        "steps",
        "sleep_hours",
        "hunger_1_10",
        "energy_1_10",
        "waist_cm",
    ]
    missing = {field: 0 for field in fields}
    for log in logs:
        for field in fields:
            if getattr(log, field) is None:
                missing[field] += 1
    return missing


def _data_quality_score(logs: List[DailyLog]) -> Tuple[float, Dict[str, int]]:
    if not logs:
        return 0.0, {}
    missing = _count_missing(logs)
    total_fields = len(missing) * len(logs)
    missing_total = sum(missing.values())
    score = max(0.0, 100.0 * (1 - missing_total / total_fields))
    return score, missing


def _weight_trend(logs: List[DailyLog], days: int) -> Dict[str, float]:
    recent = _last_n(logs, days)
    weights = [log.weight_kg for log in recent if log.weight_kg is not None]
    if len(weights) < 2:
        return {"slope_kg_per_day": 0.0, "smoothed_avg": weights[-1] if weights else 0.0}
    smoothed = _rolling_median(weights, window=3)
    points = list(enumerate(smoothed))
    slope = _linear_regression_slope(points)
    return {"slope_kg_per_day": slope, "smoothed_avg": mean(smoothed)}


def _rate_of_loss_percent_bw_per_week(profile: UserProfile, trend_14d: Dict[str, float]) -> float:
    if profile.start_weight_kg <= 0:
        return 0.0
    weekly_loss = -trend_14d["slope_kg_per_day"] * 7
    return (weekly_loss / profile.start_weight_kg) * 100


def _training_stress_score(logs: List[DailyLog]) -> float:
    recent = _last_n(logs, 7)
    if not recent:
        return 0.0
    stress = 0.0
    for log in recent:
        if not log.training:
            continue
        if log.training.session_type == "lift":
            lift_load = sum(lift.sets * lift.reps * lift.load_kg for lift in log.training.lifts)
            stress += min(30.0, lift_load / 500)
        if log.training.session_type == "cardio" and log.training.cardio_minutes:
            stress += min(20.0, log.training.cardio_minutes / 5)
    return min(100.0, stress)


def _recovery_score(logs: List[DailyLog], training_stress: float) -> float:
    recent = _last_n(logs, 7)
    if not recent:
        return 0.0
    sleep_vals = [log.sleep_hours for log in recent if log.sleep_hours is not None]
    energy_vals = [log.energy_1_10 for log in recent if log.energy_1_10 is not None]
    sleep_score = min(100.0, mean(sleep_vals) / 8 * 100) if sleep_vals else 50.0
    energy_score = min(100.0, mean(energy_vals) / 10 * 100) if energy_vals else 50.0
    stress_penalty = min(40.0, training_stress * 0.4)
    return max(0.0, (sleep_score * 0.5 + energy_score * 0.5) - stress_penalty)


def _adherence_score(logs: List[DailyLog]) -> float:
    recent = _last_n(logs, 7)
    if not recent:
        return 0.0
    logged_weight = sum(1 for log in recent if log.weight_kg is not None)
    logged_calories = sum(1 for log in recent if log.calories is not None)
    logged_steps = sum(1 for log in recent if log.steps is not None)
    training_done = sum(1 for log in recent if log.training is not None)
    adherence = (logged_weight + logged_calories + logged_steps + training_done) / (4 * len(recent))
    return min(100.0, adherence * 100)


def _water_retention_index(logs: List[DailyLog], training_stress: float) -> float:
    recent = _last_n(logs, 7)
    if len(recent) < 2:
        return 0.2
    sleep_vals = [log.sleep_hours for log in recent if log.sleep_hours is not None]
    hunger_vals = [log.hunger_1_10 for log in recent if log.hunger_1_10 is not None]
    energy_vals = [log.energy_1_10 for log in recent if log.energy_1_10 is not None]
    calories = [log.calories for log in recent if log.calories is not None]
    weights = [log.weight_kg for log in recent if log.weight_kg is not None]
    sleep_penalty = 0.0 if not sleep_vals else max(0.0, (7 - mean(sleep_vals)) / 3)
    stress_proxy = 0.0
    if hunger_vals and energy_vals:
        stress_proxy = max(0.0, (mean(hunger_vals) - mean(energy_vals)) / 10)
    calorie_swings = 0.0
    if len(calories) >= 2:
        calorie_swings = min(0.4, (max(calories) - min(calories)) / 2000)
    weight_spike = 0.0
    if len(weights) >= 2:
        weight_spike = min(0.4, max(0.0, weights[-1] - min(weights)) / 2)
    training_component = min(0.4, training_stress / 200)
    index = sleep_penalty + stress_proxy + calorie_swings + weight_spike + training_component
    return min(1.0, max(0.0, index))


def _plateau_probability(trend_7d: Dict[str, float], adherence_score: float) -> float:
    slope = trend_7d["slope_kg_per_day"]
    if adherence_score < 60:
        return 0.2
    if abs(slope) < 0.01:
        return 0.7
    if slope < 0:
        return 0.3
    return 0.6


def _muscle_retention_risk(rate_of_loss: float, protein_g: Optional[float], profile: UserProfile, recovery: float) -> float:
    risk = 0.0
    if rate_of_loss > 0.75:
        risk += 0.4
    if protein_g is not None:
        target = profile.goal_weight_kg * 1.8
        if protein_g < target * 0.8:
            risk += 0.3
    if recovery < 50:
        risk += 0.3
    return min(1.0, risk)


def _metabolic_slowdown_score(rate_of_loss: float, adherence: float) -> float:
    if adherence < 50:
        return 0.2
    if rate_of_loss < 0.2:
        return 0.6
    if rate_of_loss > 0.75:
        return 0.5
    return 0.3


def compute_metrics(logs: List[DailyLog], profile: UserProfile) -> Metrics:
    trend_7d = _weight_trend(logs, 7)
    trend_14d = _weight_trend(logs, 14)
    rate_of_loss = _rate_of_loss_percent_bw_per_week(profile, trend_14d)
    training_stress = _training_stress_score(logs)
    recovery = _recovery_score(logs, training_stress)
    adherence = _adherence_score(logs)
    water = _water_retention_index(logs, training_stress)
    plateau = _plateau_probability(trend_7d, adherence)
    last_protein = None
    for log in reversed(logs):
        if log.protein_g is not None:
            last_protein = log.protein_g
            break
    muscle_risk = _muscle_retention_risk(rate_of_loss, last_protein, profile, recovery)
    metabolic_slowdown = _metabolic_slowdown_score(rate_of_loss, adherence)
    data_quality_score, missing = _data_quality_score(_last_n(logs, 7))
    return Metrics(
        weight_trend_7d=trend_7d,
        weight_trend_14d=trend_14d,
        rate_of_loss_percent_bw_per_week=rate_of_loss,
        water_retention_index=water,
        plateau_probability=plateau,
        adherence_score=adherence,
        recovery_score=recovery,
        training_stress_score=training_stress,
        muscle_retention_risk=muscle_risk,
        metabolic_slowdown_score=metabolic_slowdown,
        data_quality_score=data_quality_score,
        missingness=missing,
    )
