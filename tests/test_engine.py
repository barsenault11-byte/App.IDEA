import unittest
from datetime import date, timedelta

from engine.decision_engine import decide_plan
from metrics.metrics import compute_metrics
from models import DailyLog, TrainingSession, LiftEntry, UserProfile


def _make_profile() -> UserProfile:
    return UserProfile(
        sex="male",
        age=30,
        height_cm=180,
        start_weight_kg=90,
        goal_weight_kg=82,
        baseline_calories_estimate=2300,
        training_experience="intermediate",
        diet_preference="balanced",
        safety_flags={"history_of_eating_disorder": False},
    )


def _make_log(day: date, **kwargs) -> DailyLog:
    defaults = dict(
        weight_kg=90.0,
        calories=2200,
        protein_g=160,
        steps=8000,
        sleep_hours=7.5,
        hunger_1_10=4,
        energy_1_10=7,
        waist_cm=80.0,
        training=TrainingSession(session_type="lift", lifts=[LiftEntry("Squat", 3, 5, 100, 7)]),
    )
    defaults.update(kwargs)
    return DailyLog(date=day, **defaults)


class DecisionEngineTests(unittest.TestCase):
    def test_plateau_low_water_retention_reduces_calories(self) -> None:
        profile = _make_profile()
        start = date.today() - timedelta(days=14)
        logs = []
        for i in range(14):
            logs.append(_make_log(start + timedelta(days=i), weight_kg=90.0))
        metrics = compute_metrics(logs, profile)
        plan = decide_plan(metrics, logs, profile)
        self.assertLess(plan.nutrition["calorie_target"], profile.baseline_calories_estimate)

    def test_scale_stall_high_water_retention_no_cut(self) -> None:
        profile = _make_profile()
        start = date.today() - timedelta(days=14)
        logs = []
        for i in range(14):
            logs.append(
                _make_log(
                    start + timedelta(days=i),
                    weight_kg=90.0,
                    sleep_hours=5.0,
                    hunger_1_10=8,
                    energy_1_10=3,
                    calories=2300,
                )
            )
        metrics = compute_metrics(logs, profile)
        plan = decide_plan(metrics, logs, profile)
        self.assertEqual(plan.nutrition["calorie_target"], 2300)

    def test_rapid_loss_increases_calories_and_refeed(self) -> None:
        profile = _make_profile()
        start = date.today() - timedelta(days=14)
        logs = []
        for i in range(14):
            logs.append(
                _make_log(
                    start + timedelta(days=i),
                    weight_kg=90.0 - i * 1.0,
                    protein_g=100,
                    sleep_hours=6.0,
                )
            )
        metrics = compute_metrics(logs, profile)
        plan = decide_plan(metrics, logs, profile)
        self.assertTrue(plan.nutrition["refeed"]["enabled"])
        self.assertGreaterEqual(plan.nutrition["calorie_target"], 2090)

    def test_low_recovery_triggers_deload(self) -> None:
        profile = _make_profile()
        start = date.today() - timedelta(days=7)
        logs = []
        for i in range(7):
            logs.append(
                _make_log(
                    start + timedelta(days=i),
                    sleep_hours=4.5,
                    energy_1_10=2,
                )
            )
        metrics = compute_metrics(logs, profile)
        plan = decide_plan(metrics, logs, profile)
        self.assertEqual(plan.training["recommendation"], "rest")
        self.assertEqual(plan.training["intensity"], "deload")

    def test_missing_data_conservative_targets(self) -> None:
        profile = _make_profile()
        start = date.today() - timedelta(days=7)
        logs = []
        for i in range(7):
            logs.append(
                DailyLog(
                    date=start + timedelta(days=i),
                    weight_kg=None,
                    calories=None,
                    protein_g=None,
                    steps=None,
                    sleep_hours=None,
                    hunger_1_10=None,
                    energy_1_10=None,
                    waist_cm=None,
                    training=None,
                )
            )
        metrics = compute_metrics(logs, profile)
        plan = decide_plan(metrics, logs, profile)
        self.assertTrue(any("Data quality" in warning for warning in plan.recovery["warnings"]))
        self.assertGreaterEqual(plan.nutrition["calorie_target"], 1600)
        self.assertLessEqual(plan.nutrition["calorie_target"], 2000)


if __name__ == "__main__":
    unittest.main()
