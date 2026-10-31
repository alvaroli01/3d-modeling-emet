import math
import os
import unittest

from plan.validate import load_plan
from tools.make_tour import build_tour, link_yaw

MINI = os.path.join(os.path.dirname(__file__), "fixtures", "mini.json")


class LinkYawTest(unittest.TestCase):
    def test_yaw_north(self):
        self.assertAlmostEqual(link_yaw([0, 0], [0, 1]), 0)

    def test_yaw_east(self):
        self.assertAlmostEqual(link_yaw([0, 0], [1, 0]), math.pi / 2)

    def test_yaw_west_wraps(self):
        self.assertAlmostEqual(link_yaw([0, 0], [-1, 0]), -math.pi / 2)

    def test_yaw_south(self):
        self.assertAlmostEqual(link_yaw([0, 0], [0, -1]), math.pi)


class BuildTourTest(unittest.TestCase):
    def test_build_tour_links(self):
        tour = build_tour(load_plan(MINI))
        nodes = {n["id"]: n for n in tour["nodes"]}
        link = nodes["s01"]["links"][0]
        self.assertEqual(link["nodeId"], "s02")
        self.assertAlmostEqual(link["position"]["yaw"], link_yaw([1, 1.5], [3, 1.5]))
        self.assertEqual(link["position"]["pitch"], -0.25)
        self.assertEqual(nodes["s01"]["panorama"], "media/panos/s01.jpg")
        self.assertEqual(nodes["s01"]["panorama_small"], "media/panos/s01_2k.jpg")
        self.assertEqual(nodes["s01"]["name"], "Salón")
        self.assertEqual(nodes["s01"]["plan_xy"], [1, 1.5])
        self.assertEqual(tour["start"], "s01")

    def test_blockers_leave_door_gap(self):
        tour = build_tour(load_plan(MINI))
        # mini: wall w1 (0,0)-(4,0) has a door from x=1.6 to 2.4, so it blocks only 0-1.6 and 2.4-4
        bottom = sorted(round(b[0], 2) for b in tour["blockers"] if b[1] == 0 and b[3] == 0)
        self.assertEqual(bottom, [0, 2.4])
        self.assertEqual(len(tour["blockers"]), 5)


if __name__ == "__main__":
    unittest.main()
