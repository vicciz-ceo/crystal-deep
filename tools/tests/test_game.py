"""MAIN's model (tools/model/game.py) and the frame-synchronous test images of tools/model/tests/m01.py."""
import os
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import layout  # noqa: E402
from model import game, tests  # noqa: E402
from model import level as lv  # noqa: E402
from model.testrun import TestError, hex_text  # noqa: E402

G = layout.GLOBAL_ADDR
M01 = tests.load("M01")


def run_model(img, draw):
    """Run the image's key script on the model; returns (GameModel, serial text)."""
    m = img.new_machine()
    gm = game.GameModel(m, draw=draw)

    def wait_tick(frame):
        if frame >= img.limit:
            return False
        m.keys.extend(img._keys.get(frame, ()))
        return True

    gm.start()
    while gm.frame(wait_tick):
        pass
    return gm, m


class StateIsIndependentOfDrawingTest(unittest.TestCase):
    def test_lazy_and_full_drawing_agree_on_every_global(self):
        img = M01.keys_image()
        lazy, ml = run_model(img, set())
        full, mf = run_model(img, None)
        self.assertEqual(lazy.changes, full.changes)
        self.assertEqual(lazy.trace, full.trace)
        self.assertEqual(ml.sound, mf.sound)
        # the globals the game itself owns (the render and HUD scratch globals differ: they are not drawn in lazy mode)
        for name in ("FRAME", "STATE", "CRYSTALS", "CRYSTALS_TOTAL", "GATE_OPEN", "SHOW_MAP", "SOUND_LEFT", "POS_X",
                     "POS_Y", "ANGLE", "DIR_X", "DIR_Y", "PLANE_X", "PLANE_Y"):
            self.assertEqual(ml.g(name), mf.g(name), name)
        self.assertEqual(ml.read(G["KEYS"], 0x100), mf.read(G["KEYS"], 0x100))
        self.assertEqual(ml.read(layout.TABLES["MAP"], 576), mf.read(layout.TABLES["MAP"], 576))


class ImagesTest(unittest.TestCase):
    def test_every_image_simulates_and_matches_its_plan(self):
        for img in M01.images():
            exp = img.simulate()
            self.assertEqual(len(exp.sync_numbers), img.limit, img.name)
            self.assertEqual(exp.sync_numbers, list(range(img.limit)))
            self.assertTrue(exp.segments[-1].text.endswith("HALT\n"))
            self.assertEqual(len(exp.speaker), img.limit + 1)
            self.assertEqual(exp.speaker[0], [("off",)])
            plan = img.plan()
            self.assertEqual({int(k) for k, v in plan["syncs"].items() if any("screenshot" in s for s in v)},
                             {s.sync for s in exp.shots})
            self.assertGreater(plan["timeout_ms"], 60000)
            self.assertEqual(plan["stop"]["text"], "HALT\n")

    def test_first_sync_line_follows_the_breadcrumbs(self):
        exp = M01.title_image().simulate()
        self.assertEqual(exp.segments[0].text, "S 00000000\n")
        self.assertTrue(exp.boot)

    def test_title_camera_turns_one_per_frame(self):
        exp = M01.title_image().simulate()
        self.assertEqual([exp.trace[f]["angle"] for f in range(4)], [1, 2, 3, 4])
        self.assertEqual(exp.changes, [])

    def test_keys_image_rules(self):
        exp = M01.keys_image().simulate()
        tr = exp.trace
        # the frame of the title's Enter runs no MOVE: the player has not moved yet, and the stale tap of M is gone
        self.assertEqual(tr[5]["pos"], tr[4]["pos"])
        self.assertEqual(tr[6]["show_map"], 1)
        self.assertEqual(tr[9]["show_map"], 0)
        self.assertEqual(tr[13]["show_map"], 1)
        # an Enter tapped in the frame the gate is touched does not skip the escaped screen
        self.assertEqual(tr[26]["state"], 2)
        self.assertEqual(tr[30]["state"], 2)
        # an Enter held across escaped -> title does not start the game again
        self.assertEqual([tr[f]["state"] for f in (32, 33, 36)], [0, 0, 0])
        self.assertEqual(tr[37]["state_end"], 1)

    def test_wrong_plan_is_a_test_error(self):
        img = M01.keys_image()
        img.expect_changes([(5, 0, 1)])
        with self.assertRaises(TestError) as cm:
            img.simulate()
        self.assertIn("planned in the test", str(cm.exception))

    def test_sync_outside_the_run_is_refused(self):
        img = M01.keys_image()
        img.keys_at(45, "Enter")
        with self.assertRaises(TestError):
            img.simulate()

    def test_unfinished_pilot_is_refused(self):
        img = game.FrameImage("t", "x", limit=3)

        def pilot(d):
            yield from game.wait(10)

        with self.assertRaises(TestError):
            img.play(pilot)

    def test_hold_gives_up(self):
        def pilot(d):
            yield from game.hold("Up", until=lambda: False, limit=5)

        img = game.FrameImage("t", "x", limit=20)
        with self.assertRaises(TestError):
            img.play(pilot)

    def test_two_screenshots_at_one_sync_refused(self):
        def pilot(d):
            d.shoot("a")
            d.shoot("b")
            yield []

        with self.assertRaises(TestError):
            game.FrameImage("t", "x", limit=5).play(pilot)

    def test_build_arguments_patch_and_fixture(self):
        img = M01.title_image()
        with tempfile.TemporaryDirectory() as d:
            args = img.build_args(d, os.path.join(d, "i.img"), None, "M01")
            self.assertIn("--patch", args)
            self.assertTrue(args[args.index("--patch") + 1].startswith("0x8310="))
            self.assertIn("--use", args)
            self.assertIn("M01", args)
            self.assertNotIn("T01", args)
            with open(os.path.join(d, "fixture.bin"), "rb") as f:
                fx = f.read()
        self.assertEqual(fx[0], 0xA1)                                   # the frame-sync fixture starts at 0xA700
        self.assertEqual(int.from_bytes(fx[0xF8:0xFC], "little"), img.limit)

    def test_dependencies_name_every_other_module(self):
        deps = M01.cycle_image().dependencies("M01")
        self.assertEqual(deps[0], "M00")
        self.assertIn("D01", deps)
        self.assertIn("M31", deps)
        self.assertNotIn("M01", deps)
        self.assertEqual(len(deps), len(layout.GAME_MODULES) - 1)

    def test_test_levels_are_valid_maps(self):
        for level in (M01.cycle_level(), M01.keys_level()):
            self.assertEqual(len(lv.level_bytes(level)), 16 + 576)
            self.assertEqual(sum(1 for c in level.cells if c == 5), level.crystals_total)
        self.assertTrue(hex_text(lv.level_bytes(M01.cycle_level())))


if __name__ == "__main__":
    unittest.main()
