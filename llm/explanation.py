from __future__ import annotations

import json
from typing import Dict, Any, List

from models import DailyPlan, Metrics, DailyLog


EXPLANATION_SCHEMA = {
    "type": "object",
    "required": ["summary", "confidence", "key_drivers", "warnings"],
}


def _validate_explanation(payload: Dict[str, Any]) -> None:
    missing = [key for key in EXPLANATION_SCHEMA["required"] if key not in payload]
    if missing:
        raise ValueError(f"Missing fields in explanation: {missing}")
    if not isinstance(payload["summary"], str):
        raise ValueError("Summary must be a string")
    if len(payload["summary"].split()) > 90:
        raise ValueError("Summary exceeds 90 words")
    if not isinstance(payload["confidence"], int):
        raise ValueError("Confidence must be int")
    if not isinstance(payload["key_drivers"], list):
        raise ValueError("Key drivers must be list")
    if not isinstance(payload["warnings"], list):
        raise ValueError("Warnings must be list")


def _build_key_drivers(metrics: Metrics) -> List[Dict[str, str]]:
    drivers = [
        {
            "signal": "weight_trend_7d",
            "value": f"{metrics.weight_trend_7d['slope_kg_per_day']:.3f} kg/day",
            "why_it_matters": "Shows short-term momentum.",
        },
        {
            "signal": "recovery_score",
            "value": f"{metrics.recovery_score:.1f}",
            "why_it_matters": "Guides training intensity and cardio load.",
        },
        {
            "signal": "adherence_score",
            "value": f"{metrics.adherence_score:.1f}",
            "why_it_matters": "Confirms if changes are needed or hold steady.",
        },
    ]
    return drivers


def generate_explanation(
    daily_plan: DailyPlan,
    metrics: Metrics,
    recent_logs: List[DailyLog],
) -> Dict[str, Any]:
    summary = (
        "Plan prioritizes steady fat loss with recovery protected. "
        f"Calories set at {daily_plan.nutrition['calorie_target']} and "
        f"protein at {daily_plan.nutrition['protein_target_g']} to support lean mass. "
        f"Training is {daily_plan.training['intensity']} with a {daily_plan.training['volume_modifier']}% volume change."
    )
    confidence = int(round((metrics.data_quality_score + metrics.recovery_score) / 2))
    warnings = daily_plan.recovery.get("warnings", [])

    payload = {
        "summary": summary,
        "confidence": confidence,
        "key_drivers": _build_key_drivers(metrics),
        "warnings": warnings,
    }
    _validate_explanation(payload)
    return payload
