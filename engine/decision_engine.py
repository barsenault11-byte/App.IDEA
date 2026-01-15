from __future__ import annotations

from datetime import date
from typing import List, Optional, Dict, Any

from models import DailyLog, DailyPlan, Metrics, UserProfile


MIN_SAFE_CALORIES = {
    "female": 1200,
    "male": 1500,
}


def _estimate_maintenance(logs: List[DailyLog], profile: UserProfile) -> int:
    recent = [log for log in logs[-14:] if log.calories is not None]
    if recent:
        return int(sum(log.calories for log in recent) / len(recent))
    if profile.baseline_calories_estimate:
        return profile.baseline_calories_estimate
    return 2200


def _protein_target(profile: UserProfile, muscle_risk: float, rate_of_loss: float) -> int:
    base = 1.6
    if muscle_risk > 0.6 or rate_of_loss > 0.5:
        base = 2.1
    return int(round(profile.goal_weight_kg * base))


def _macro_split(calories: int, protein_g: int, preference: str) -> Dict[str, int]:
    protein_cals = protein_g * 4
    remaining = max(0, calories - protein_cals)
    if preference == "low_carb":
        fat_cals = int(remaining * 0.6)
        carb_cals = remaining - fat_cals
    elif preference == "low_fat":
        carb_cals = int(remaining * 0.6)
        fat_cals = remaining - carb_cals
    else:
        carb_cals = int(remaining * 0.5)
        fat_cals = remaining - carb_cals
    return {
        "carb_target_g": max(0, int(carb_cals / 4)),
        "fat_target_g": max(0, int(fat_cals / 9)),
    }


def _steps_target(logs: List[DailyLog]) -> int:
    recent_steps = [log.steps for log in logs[-7:] if log.steps is not None]
    if not recent_steps:
        return 7000
    avg_steps = sum(recent_steps) / len(recent_steps)
    return int(round(avg_steps + min(1500, avg_steps * 0.05)))


def _sleep_target(logs: List[DailyLog]) -> float:
    recent_sleep = [log.sleep_hours for log in logs[-2:] if log.sleep_hours is not None]
    if recent_sleep and sum(recent_sleep) / len(recent_sleep) < 5.5:
        return 8.5
    return 8.0


def decide_plan(
    metrics: Metrics,
    recent_logs: List[DailyLog],
    profile: UserProfile,
    last_plan: Optional[DailyPlan] = None,
) -> DailyPlan:
    today = recent_logs[-1].date if recent_logs else date.today()
    maintenance = _estimate_maintenance(recent_logs, profile)
    deficit = 0.2 * maintenance
    target_rate = metrics.rate_of_loss_percent_bw_per_week
    calorie_target = int(round(maintenance - deficit))
    refeed = {"enabled": False, "reason": ""}

    if target_rate > 0.75 or metrics.muscle_retention_risk > 0.7:
        calorie_target = int(round(maintenance * 0.95))
        refeed = {"enabled": True, "reason": "Loss rate or muscle retention risk too high"}
    elif target_rate < 0.25 and metrics.adherence_score > 75 and metrics.plateau_probability > 0.6:
        if metrics.recovery_score >= 50:
            calorie_target = int(round(maintenance * 0.9))
        else:
            calorie_target = int(round(maintenance * 0.95))

    if metrics.plateau_probability > 0.6 and metrics.water_retention_index > 0.6:
        calorie_target = maintenance
        refeed = {"enabled": False, "reason": ""}

    if profile.safety_flags.get("history_of_eating_disorder", False):
        calorie_target = int(round(maintenance * 0.98))
        refeed = {"enabled": False, "reason": ""}

    minimum_safe = MIN_SAFE_CALORIES.get(profile.sex, 1300)
    if calorie_target < minimum_safe:
        calorie_target = minimum_safe

    protein_target = _protein_target(profile, metrics.muscle_retention_risk, target_rate)
    macros = _macro_split(calorie_target, protein_target, profile.diet_preference)

    steps_target = _steps_target(recent_logs)

    training_rec = "lift"
    intensity = "moderate"
    volume_modifier = -10
    cardio_target = 20

    avg_sleep_recent = [log.sleep_hours for log in recent_logs[-2:] if log.sleep_hours is not None]
    avg_sleep = sum(avg_sleep_recent) / len(avg_sleep_recent) if avg_sleep_recent else 7

    if metrics.recovery_score < 45 or avg_sleep < 5.5:
        training_rec = "rest"
        intensity = "deload"
        volume_modifier = -30
        cardio_target = 0
    elif metrics.training_stress_score > 70 and metrics.recovery_score < 65:
        training_rec = "lift"
        intensity = "moderate"
        volume_modifier = -20
        cardio_target = 10
    elif metrics.recovery_score > 70 and metrics.adherence_score > 70:
        training_rec = "lift"
        intensity = "push"
        volume_modifier = 10
        cardio_target = 20

    if metrics.recovery_score < 50:
        cardio_target = min(cardio_target, 15)

    if profile.training_experience == "beginner" and cardio_target > 0:
        cardio_target = min(cardio_target, 20)

    warnings = []
    if profile.safety_flags.get("history_of_eating_disorder", False):
        warnings.append("Requires professional guidance before aggressive deficits.")

    if metrics.data_quality_score < 60:
        warnings.append("Data quality is low; log weight, calories, and sleep tomorrow.")

    plan = DailyPlan(
        date=today,
        nutrition={
            "calorie_target": calorie_target,
            "protein_target_g": protein_target,
            "carb_target_g": macros["carb_target_g"],
            "fat_target_g": macros["fat_target_g"],
            "refeed": refeed,
        },
        training={
            "recommendation": training_rec,
            "intensity": intensity,
            "volume_modifier": volume_modifier,
            "cardio_target_minutes": cardio_target,
            "steps_target": steps_target,
        },
        recovery={
            "sleep_target_hours": _sleep_target(recent_logs),
            "warnings": warnings,
        },
        explanation={
            "summary": "",
            "confidence": 0,
            "key_drivers": [],
        },
    )
    return plan
