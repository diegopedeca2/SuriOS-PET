import unittest
from datetime import datetime

from routine_system import LarvitarRoutineScheduler, MealResponse


ANIMATIONS = {
    "Idle", "Walk", "Sleep", "Wake", "EventSleep", "Eat", "Swing", "Rotate", "Hop", "Attack",
}


def finish_startup(scheduler: LarvitarRoutineScheduler) -> None:
    now = datetime(2026, 10, 24, 8, 0)
    scheduler.update(10_000, now)
    scheduler.update(1_500, now)
    scheduler.update(3_000, now)


class RoutineSystemTests(unittest.TestCase):
    def test_startup_sleep_wake_and_morning_portrait(self):
        scheduler = LarvitarRoutineScheduler(ANIMATIONS, seed=1)
        self.assertEqual(scheduler.current_step.animation, "Sleep")
        scheduler.update(10_000, datetime(2026, 10, 24, 8, 0))
        self.assertEqual(scheduler.current_step.animation, "Wake")
        scheduler.update(1_500, datetime(2026, 10, 24, 8, 0))
        self.assertEqual(scheduler.current_step.portrait, "Inspired")

    def test_meal_no_shows_worried_and_reasks_after_thirty_minutes(self):
        scheduler = LarvitarRoutineScheduler(ANIMATIONS, seed=1)
        finish_startup(scheduler)
        now = datetime(2026, 10, 24, 14, 0)
        event = scheduler.update(0, now)
        self.assertEqual(event.event_type, "MEAL_PROMPT")
        resolved = scheduler.resolve_meal(MealResponse.NO, now)
        self.assertEqual(resolved.response, MealResponse.NO)
        self.assertEqual(scheduler.current_step.portrait, "Worried")
        scheduler.update(2_500, now)
        retry = scheduler.update(0, datetime(2026, 10, 24, 14, 29))
        self.assertIsNone(retry)
        retry = scheduler.update(0, datetime(2026, 10, 24, 14, 30))
        self.assertEqual(retry.event_type, "MEAL_PROMPT")

    def test_meal_yes_shows_joyous_then_eat(self):
        scheduler = LarvitarRoutineScheduler(ANIMATIONS, seed=1)
        finish_startup(scheduler)
        now = datetime(2026, 10, 24, 14, 0)
        scheduler.update(0, now)
        scheduler.resolve_meal(MealResponse.YES, now)
        self.assertEqual(scheduler.current_step.portrait, "Joyous")
        scheduler.update(2_500, now)
        self.assertEqual(scheduler.current_step.animation, "Eat")

    def test_night_routine_has_sigh_and_event_sleep(self):
        scheduler = LarvitarRoutineScheduler(ANIMATIONS, seed=1)
        finish_startup(scheduler)
        event = scheduler.update(0, datetime(2026, 10, 24, 23, 0))
        self.assertEqual(event.event_type, "NIGHT_STARTED")
        self.assertEqual(scheduler.current_step.portrait, "Sigh")
        scheduler.update(2_500, datetime(2026, 10, 24, 23, 0))
        self.assertEqual(scheduler.current_step.animation, "EventSleep")

    def test_random_block_excludes_reserved_routine_animations(self):
        scheduler = LarvitarRoutineScheduler(ANIMATIONS, seed=1)
        finish_startup(scheduler)
        scheduler.update(60_000, datetime(2026, 10, 24, 8, 2))
        self.assertEqual(scheduler.mode, "RANDOM")
        self.assertNotIn(scheduler.current_step.animation, {"Eat", "Wake", "Sleep", "EventSleep"})


if __name__ == "__main__":
    unittest.main()
