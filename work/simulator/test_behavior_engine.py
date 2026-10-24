import unittest

from behavior_engine import BehaviorConfig, BehaviorState, LarvitarBehaviorEngine, PersonalityConfig


LARVITAR_ANIMATIONS = {
    "Idle", "Walk", "Sleep", "EventSleep", "LookUp", "Head", "Nod", "Rotate",
    "Hop", "Tumble", "Trip", "Swing", "Double", "Pose", "Wake", "Cringe", "Pain",
    "Hurt", "LostBalance", "DeepBreath", "Laying",
}


class BehaviorEngineTests(unittest.TestCase):
    def test_starts_in_idle_with_real_animation(self):
        engine = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=246)
        snapshot = engine.snapshot()
        self.assertEqual(snapshot.state, BehaviorState.IDLE)
        self.assertIn(snapshot.animation, LARVITAR_ANIMATIONS)
        self.assertEqual(snapshot.position_x, 80)

    def test_autonomous_transitions_are_reproducible(self):
        first = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=123)
        second = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=123)
        first_states = []
        second_states = []
        for _ in range(30):
            first_states.append(first.tick(1000).state)
            second_states.append(second.tick(1000).state)
        self.assertEqual(first_states, second_states)
        self.assertGreater(first.transition_count, 0)

    def test_walking_stays_inside_screen(self):
        engine = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=7)
        engine.force_state(BehaviorState.WALK, direction=engine.config.right_direction)
        for _ in range(600):
            snapshot = engine.tick(100)
            self.assertGreaterEqual(snapshot.position_x, engine.config.horizontal_margin)
            self.assertLessEqual(snapshot.position_x, engine.config.screen_width - engine.config.horizontal_margin)

    def test_larvitar_horizontal_directions_match_sprite_rows(self):
        engine = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=7)
        engine.force_state(BehaviorState.WALK, direction=engine.config.right_direction)
        self.assertEqual(engine.snapshot().direction, 2)
        engine.force_state(BehaviorState.WALK, direction=engine.config.left_direction)
        self.assertEqual(engine.snapshot().direction, 6)

    def test_missing_animation_uses_fallback(self):
        engine = LarvitarBehaviorEngine({"Idle", "Walk"}, seed=1)
        snapshot = engine.force_state(BehaviorState.PLAY)
        self.assertEqual(snapshot.animation, "Idle")

    def test_force_state_and_direction_are_debuggable(self):
        engine = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=246)
        snapshot = engine.force_state("LOOK", direction=7)
        self.assertEqual(snapshot.state, BehaviorState.LOOK)
        self.assertEqual(snapshot.direction, 7)
        self.assertIn("state=LOOK", engine.debug_status())

    def test_animation_choices_vary_inside_one_state(self):
        engine = LarvitarBehaviorEngine(LARVITAR_ANIMATIONS, seed=246)
        choices = {engine.force_state(BehaviorState.LOOK).animation for _ in range(8)}
        self.assertGreaterEqual(len(choices), 2)

    def test_personality_changes_sleep_duration(self):
        calm = PersonalityConfig(sleepiness=0.0)
        sleepy = PersonalityConfig(sleepiness=1.0)
        calm_engine = LarvitarBehaviorEngine(
            LARVITAR_ANIMATIONS,
            seed=246,
            config=BehaviorConfig(personality=calm),
        )
        sleepy_engine = LarvitarBehaviorEngine(
            LARVITAR_ANIMATIONS,
            seed=246,
            config=BehaviorConfig(personality=sleepy),
        )
        calm_duration = calm_engine.force_state(BehaviorState.SLEEP).state_duration_ms
        sleepy_duration = sleepy_engine.force_state(BehaviorState.SLEEP).state_duration_ms
        self.assertGreater(sleepy_duration, calm_duration)


if __name__ == "__main__":
    unittest.main()
