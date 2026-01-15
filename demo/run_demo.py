from __future__ import annotations

import random
from datetime import date, timedelta

from engine.decision_engine import decide_plan
from llm.explanation import generate_explanation
from metrics.metrics import compute_metrics
from models import DailyLog, TrainingSession, LiftEntry, UserProfile


def _fake_logs(start_date: date, days: int) -> list[DailyLog]:
    logs = []
    weight = 90.0
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        weight -= random.uniform(0.0, 0.15)
        calories = random.randint(1900, 2300)
        protein = random.randint(140, 190)
        steps = random.randint(6000, 9000)
        sleep = random.uniform(6.0, 8.0)
        hunger = random.randint(3, 7)
        energy = random.randint(4, 8)
        if offset % 3 == 0:
            training = TrainingSession(
                session_type="lift",
                lifts=[LiftEntry(name="Squat", sets=3, reps=5, load_kg=100, rpe_1_10=7)],
            )
        else:
            training = TrainingSession(session_type="rest")
        logs.append(
            DailyLog(
                date=day,
                weight_kg=round(weight + random.uniform(-0.2, 0.2), 2),
                calories=calories,
                protein_g=protein,
                steps=steps,
                sleep_hours=round(sleep, 1),
                hunger_1_10=hunger,
                energy_1_10=energy,
                waist_cm=80.0 - offset * 0.05,
                training=training,
            )
        )
    return logs


def main() -> None:
    profile = UserProfile(
        sex="male",
        age=32,
        height_cm=180,
        start_weight_kg=90,
        goal_weight_kg=82,
        baseline_calories_estimate=2300,
        training_experience="intermediate",
        diet_preference="balanced",
        safety_flags={"history_of_eating_disorder": False},
    )

    logs = _fake_logs(date.today() - timedelta(days=30), 30)
    for idx in range(14, len(logs)):
        recent = logs[: idx + 1]
        metrics = compute_metrics(recent, profile)
        plan = decide_plan(metrics, recent, profile)
        plan.explanation = generate_explanation(plan, metrics, recent)
        print(f"{plan.date} -> calories {plan.nutrition['calorie_target']}, steps {plan.training['steps_target']}")


if __name__ == "__main__":
    main()
