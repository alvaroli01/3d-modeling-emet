import copy
import os
import unittest

from plan.spots import grid_spots
from plan.validate import load_plan, validate

MINI = os.path.join(os.path.dirname(__file__), "fixtures", "mini.json")


class GridSpotsTest(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(MINI)
        self.plan["spots"] = []

    def test_fills_room_away_from_walls(self):
        spots = grid_spots(self.plan, step=1.0, clearance=0.45)
        self.assertGreaterEqual(len(spots), 4)
        for s in spots:
            x, y = s["pos"]
            self.assertTrue(0.45 <= x <= 3.55 and 0.45 <= y <= 2.55, s)

    def test_skips_furniture(self):
        self.plan["furniture"].append({"id": "big", "room": "salon", "asset": "proc:rug", "pos": [2, 1.5],
                                       "rot": 0, "size": [3.2, 2.2, 0.8]})
        self.assertEqual(grid_spots(self.plan, step=1.0, clearance=0.45), [])

    def test_low_furniture_does_not_block(self):
        self.plan["furniture"].append({"id": "rug", "room": "salon", "asset": "proc:rug", "pos": [2, 1.5],
                                       "rot": 0, "size": [3.2, 2.2, 0.012]})
        self.assertGreater(len(grid_spots(self.plan, step=1.0, clearance=0.45)), 0)

    def test_keeps_distance_from_existing_spots(self):
        self.plan["spots"] = [{"id": "s01", "room": "salon", "pos": [2, 1.5], "links": []}]
        for s in grid_spots(self.plan, step=1.0, clearance=0.45, min_gap=0.9):
            self.assertGreaterEqual(((s["pos"][0] - 2) ** 2 + (s["pos"][1] - 1.5) ** 2) ** 0.5, 0.9)

    def test_result_validates(self):
        p = copy.deepcopy(self.plan)
        p["spots"] = grid_spots(p, step=1.0, clearance=0.45)
        self.assertEqual(validate(p), [])


if __name__ == "__main__":
    unittest.main()
