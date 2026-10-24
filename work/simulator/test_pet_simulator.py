import unittest
from pathlib import Path

from pet_simulator import AnimationBank, AnimationPlayer, PetStateMachine


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "assets" / "mascota" / "animaciones" / "exportadas" / "Groudon" / "manifest.json"
LARVITAR_MANIFEST = ROOT / "assets" / "mascota" / "animaciones" / "exportadas" / "Larvitar" / "manifest.json"


class PetSimulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = AnimationBank(MANIFEST)
        cls.larvitar_bank = AnimationBank(LARVITAR_MANIFEST)

    def test_display_frames_fit_target(self):
        for name in self.bank.names():
            for direction in range(self.bank.animations[name]["directions"]):
                for frame in self.bank.frames(name, direction):
                    with self.subTest(animation=name, direction=direction, frame=frame.number):
                        self.assertLessEqual(frame.x + frame.width, 160)
                        self.assertLessEqual(frame.y + frame.height, 80)

    def test_idle_has_expected_direction_frames(self):
        self.assertEqual(len(self.bank.frames("Idle", 0)), 14)
        self.assertEqual(len(self.bank.frames("Idle", 7)), 14)

    def test_player_advances_and_loops(self):
        player = AnimationPlayer(self.bank, tick_ms=16)
        player.set_animation("Walk", direction=0, loop=True)
        first = player.current.number
        player.update(16 * 10)
        self.assertNotEqual(player.current.number, first)
        player.update(16 * 1000)
        self.assertFalse(player.finished)

    def test_eat_animation_advances_beyond_front_frame(self):
        player = AnimationPlayer(self.larvitar_bank, tick_ms=16)
        player.set_animation("Eat", direction=0, loop=True)
        first = player.current.number
        player.update(16 * 8)
        self.assertNotEqual(player.current.number, first)

    def test_one_shot_returns_to_idle(self):
        player = AnimationPlayer(self.bank, tick_ms=16)
        machine = PetStateMachine(player)
        machine.trigger("Hurt")
        machine.update(16 * 1000)
        self.assertEqual(machine.state, "Idle")

    def test_render_is_160x80(self):
        frame = self.bank.frames("Attack", 0)[0]
        rendered = self.bank.render(frame)
        try:
            self.assertEqual(rendered.size, (160, 80))
        finally:
            rendered.close()


if __name__ == "__main__":
    unittest.main()
