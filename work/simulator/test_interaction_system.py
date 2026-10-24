import unittest

from behavior_engine import BehaviorState, LarvitarBehaviorEngine
from interaction_system import LarvitarInteractionController, UserAction


ANIMATIONS = {
    "Idle", "Walk", "Sleep", "EventSleep", "LookUp", "Head", "Nod", "Rotate",
    "Hop", "Tumble", "Trip", "Swing", "Double", "Pose", "Wake", "Cringe", "Pain",
    "Hurt", "LostBalance", "DeepBreath", "Laying",
}


class InteractionSystemTests(unittest.TestCase):
    def setUp(self):
        self.engine = LarvitarBehaviorEngine(ANIMATIONS, seed=246)
        self.interactions = LarvitarInteractionController(self.engine)

    def test_greet_reacts(self):
        result = self.interactions.handle(UserAction.GREET)
        self.assertTrue(result.accepted)
        self.assertEqual(result.state, BehaviorState.REACT)
        self.assertEqual(result.animation, "Nod")

    def test_pet_reacts_with_real_animation(self):
        result = self.interactions.handle(UserAction.PET)
        self.assertTrue(result.accepted)
        self.assertIn(result.animation, {"Nod", "Pose", "Idle", "DeepBreath"})

    def test_play_starts_play_state(self):
        result = self.interactions.handle(UserAction.PLAY)
        self.assertTrue(result.accepted)
        self.assertEqual(result.state, BehaviorState.PLAY)

    def test_rest_and_wake(self):
        rest = self.interactions.handle(UserAction.REST)
        self.assertTrue(rest.accepted)
        self.assertEqual(rest.state, BehaviorState.SLEEP)
        wake = self.interactions.handle(UserAction.WAKE)
        self.assertTrue(wake.accepted)
        self.assertEqual(wake.state, BehaviorState.REACT)
        self.assertEqual(wake.animation, "Wake")

    def test_sleep_rejects_other_actions_without_penalty(self):
        self.interactions.handle(UserAction.REST)
        result = self.interactions.handle(UserAction.PLAY)
        self.assertFalse(result.accepted)
        self.assertEqual(result.state, BehaviorState.SLEEP)

    def test_wake_when_awake_is_safe(self):
        result = self.interactions.handle(UserAction.WAKE)
        self.assertFalse(result.accepted)
        self.assertEqual(result.state, BehaviorState.IDLE)

    def test_play_sequence_contains_portrait_and_required_random_actions(self):
        result = self.interactions.handle(UserAction.PLAY)
        self.assertEqual(result.steps[0].portrait, "Happy")
        self.assertEqual(set(step.animation for step in result.steps[1:]), {"Swing", "Rotate", "Hop"})
        self.assertEqual(len(result.steps[1:]), 3)
        self.assertTrue(all(step.duration_ms == 5000 for step in result.steps[1:]))

    def test_pet_is_a_ten_second_joyous_portrait(self):
        result = self.interactions.handle(UserAction.PET)
        self.assertEqual(result.steps[0].portrait, "Joyous")
        self.assertEqual(result.steps[0].duration_ms, 10000)

    def test_walk_is_a_three_second_random_direction(self):
        result = self.interactions.handle(UserAction.WALK)
        self.assertEqual(result.steps[0].animation, "Walk")
        self.assertEqual(result.steps[0].duration_ms, 3000)
        self.assertIn(result.steps[0].direction, range(8))


if __name__ == "__main__":
    unittest.main()
