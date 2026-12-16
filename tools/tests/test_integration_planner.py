"""The route planner of the integration play-through (tests/integration/planner.py) and the pilot on the model."""
import os
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(ROOT, "tests", "integration"))
import planner  # noqa: E402
from model import level as lv  # noqa: E402


def small(rows):
    """24 x 24 map from a few text rows ('#' stone, '.' empty, 'C' crystal, 'G' gate) in the top-left corner."""
    cells = [1] * 576
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            cells[y * 24 + x] = {"#": 1, ".": 0, "C": 5, "G": 6}[ch]
    return cells


class PlannerTest(unittest.TestCase):
    def test_straight_corridor(self):
        cells = small(["#######", "#.C..G#", "#######"])
        order, path = planner.plan_route(cells, (1, 1))
        self.assertEqual(order, [(2, 1)])
        self.assertEqual(path, [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1)])
        self.assertEqual(planner.simulate_mining(cells, path)[-1], 1)
        self.assertEqual(planner.legs(path), [(0, [(2, 1), (3, 1), (4, 1), (5, 1)])])

    def test_crystals_in_the_cheapest_order(self):
        cells = small(["#########", "#C.....C#", "#.#####.#", "#...G...#", "#########"])
        order, path = planner.plan_route(cells, (1, 3))
        self.assertEqual(order, [(1, 1), (7, 1)])                    # 2 + 6 + 5 steps; the other order takes 8 + 6 + 5
        self.assertEqual(len(path) - 1, 13)
        self.assertEqual(path[-1], (4, 3))
        self.assertEqual(planner.simulate_mining(cells, path)[-1], 2)

    def test_gate_is_never_walked_through(self):
        cells = small(["#####", "#.G.#", "#.#.#", "#...#", "#####"])
        _crystals, gate = planner.things(cells)
        self.assertEqual(gate, (2, 1))
        dist, _parent = planner.bfs(cells, (1, 1))
        self.assertEqual(dist[(3, 1)], 6)             # round the bottom, not through the gate

    def test_unreachable_crystal(self):
        cells = small(["#####", "#.#C#", "#.#G#", "#####"])
        with self.assertRaises(planner.PlanError):
            planner.plan_route(cells, (1, 1))

    def test_route_that_walks_into_a_wall_is_refused(self):
        cells = small(["#####", "#.C.G", "#####"])
        with self.assertRaises(planner.PlanError):
            planner.simulate_mining(cells, [(1, 1), (1, 0)])
        with self.assertRaises(planner.PlanError):
            planner.simulate_mining(cells, [(1, 1), (2, 1), (3, 1), (4, 1), (3, 1)])
        with self.assertRaises(planner.PlanError):                  # the gate before every crystal is mined
            planner.simulate_mining(small(["#####", "#.G.C#", "#####"]), [(1, 1), (2, 1)])

    def test_turns(self):
        self.assertEqual(planner.turn_direction(0, 0), (None, 0))
        self.assertEqual(planner.turn_direction(0, 256), ("Right", 32))
        self.assertEqual(planner.turn_direction(0, 768), ("Left", 32))
        self.assertEqual(planner.turn_direction(768, 0), ("Right", 32))
        self.assertEqual(planner.turn_direction(256, 768), ("Right", 64))
        self.assertEqual(planner.turn_direction(8, 1016), ("Left", 2))

    def test_the_game_maze(self):
        with open(os.path.join(ROOT, "tests", "level", "game.txt"), encoding="utf-8") as f:
            level = lv.parse_level(f.read())
        order, path = planner.plan_route(level.cells, (5, 21))
        self.assertEqual(sorted(order), sorted(planner.things(level.cells)[0]))
        self.assertEqual(path[-1], (21, 0))
        self.assertEqual(planner.simulate_mining(level.cells, path)[-1], 7)
        self.assertLess(len(path) - 1, 190)                          # the maze README: about 190 steps for one greedy order
        runs = planner.legs(path)
        self.assertEqual(sum(len(c) for _a, c in runs), len(path) - 1)
        self.assertTrue(all(a != b for (a, _c), (b, _d) in zip(runs, runs[1:])))


class PilotOnTheModelTest(unittest.TestCase):
    def test_the_pilot_plays_the_whole_game_on_the_model(self):
        import playthrough
        img, gm, notes, facts = playthrough.build_image()
        self.assertEqual(facts["total"], 7)
        for name, ok, text in playthrough.model_checks(img, gm, notes, facts):
            self.assertTrue(ok, "%s: %s" % (name, text))
        self.assertEqual(len(img._shotnames), 13)


if __name__ == "__main__":
    unittest.main()
