import os
import unittest

from plan.preview import render_svg
from plan.validate import load_plan

MINI = os.path.join(os.path.dirname(__file__), "fixtures", "mini.json")


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(MINI)

    def test_svg_contains_every_room_name(self):
        svg = render_svg(self.plan)
        for room in self.plan["rooms"]:
            self.assertIn(room["name"], svg)

    def test_svg_size(self):
        # 4x3 m at 80 px/m plus a 0.5 m margin on every side
        self.assertIn('<svg width="400" height="320"', render_svg(self.plan, px_per_m=80))


if __name__ == "__main__":
    unittest.main()
