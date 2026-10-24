import unittest

from behavior_engine import BehaviorState, LarvitarBehaviorEngine
from spontaneous_interactions import PromptResponse, SpontaneousConfig, SpontaneousInteractionScheduler


ANIMATIONS = {
    "Idle", "Walk", "Sleep", "EventSleep", "LookUp", "Head", "Nod", "Rotate",
    "Hop", "Tumble", "Trip", "Swing", "Double", "Pose", "Wake", "Cringe", "Pain",
    "Hurt", "LostBalance", "DeepBreath", "Laying",
}


def scheduler_for_test() -> SpontaneousInteractionScheduler:
    behavior = LarvitarBehaviorEngine(ANIMATIONS, seed=246)
    config = SpontaneousConfig(
        initial_delay_ms=(0, 0),
        opportunity_interval_ms=(1000, 1000),
        prompt_timeout_ms=100,
        global_cooldown_ms=200,
        prompt_cooldown_ms=500,
        later_cooldown_ms=1000,
    )
    return SpontaneousInteractionScheduler(behavior, seed=247, config=config)


class SpontaneousInteractionTests(unittest.TestCase):
    def test_prompt_appears_after_delay(self):
        scheduler = scheduler_for_test()
        event = scheduler.update(1)
        self.assertIsNotNone(event)
        self.assertEqual(event.event_type, "PROMPT_STARTED")
        self.assertIsNotNone(scheduler.active_prompt)

    def test_yes_closes_prompt_and_starts_response(self):
        scheduler = scheduler_for_test()
        scheduler.update(1)
        event = scheduler.respond(PromptResponse.YES)
        self.assertEqual(event.event_type, "PROMPT_RESOLVED")
        self.assertIsNone(scheduler.active_prompt)
        self.assertNotEqual(scheduler.behavior.state, BehaviorState.INTERACT)

    def test_later_uses_longer_cooldown(self):
        scheduler = scheduler_for_test()
        scheduler.update(1)
        scheduler.respond(PromptResponse.LATER)
        self.assertGreaterEqual(scheduler.prompt_cooldowns[next(iter(scheduler.prompt_cooldowns))], 1000)

    def test_no_response_times_out_without_penalty(self):
        scheduler = scheduler_for_test()
        scheduler.update(1)
        event = scheduler.update(101)
        self.assertEqual(event.event_type, "PROMPT_RESOLVED")
        self.assertIsNone(scheduler.active_prompt)
        self.assertEqual(scheduler.behavior.state, BehaviorState.IDLE)

    def test_sleep_blocks_new_prompt(self):
        scheduler = scheduler_for_test()
        scheduler.behavior.force_state(BehaviorState.SLEEP)
        scheduler.next_prompt_in_ms = 0
        event = scheduler.update(1)
        self.assertIsNone(event)
        self.assertIsNone(scheduler.active_prompt)

    def test_recent_prompts_are_not_immediately_repeated(self):
        scheduler = scheduler_for_test()
        keys = []
        for _ in range(3):
            event = scheduler.update(1001)
            if event is not None:
                keys.append(event.prompt.key)
                scheduler.respond(PromptResponse.NO)
                scheduler.global_cooldown_ms = 0
                scheduler.next_prompt_in_ms = 0
        self.assertEqual(len(keys), len(set(keys)))


if __name__ == "__main__":
    unittest.main()
