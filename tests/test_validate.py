import copy
import os
import unittest

from plan.validate import load_plan, validate

MINI = os.path.join(os.path.dirname(__file__), "fixtures", "mini.json")


def has(errors, needle):
    return any(needle in e for e in errors)


class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.plan = load_plan(MINI)

    def test_mini_is_valid(self):
        self.assertEqual(validate(self.plan), [])

    def test_opening_longer_than_wall(self):
        self.plan["openings"][0].update(offset=3.5, width=0.8)
        self.assertTrue(has(validate(self.plan), "d1"))

    def test_unknown_wall_ref(self):
        self.plan["openings"][0]["wall"] = "nope"
        self.assertTrue(has(validate(self.plan), "nope"))

    def test_links_must_be_symmetric(self):
        self.plan["spots"][1]["links"] = []
        self.assertTrue(has(validate(self.plan), "s02"))

    def test_spot_outside_room(self):
        self.plan["spots"][0]["pos"] = [5, 1]
        self.assertTrue(has(validate(self.plan), "s01"))

    def test_spot_too_close_to_wall(self):
        self.plan["spots"][0]["pos"] = [0.2, 1.5]
        self.assertTrue(has(validate(self.plan), "s01"))

    def test_min_width_check(self):
        def with_bath(width):
            p = copy.deepcopy(self.plan)
            p["rooms"].append({"id": "bath", "name": "Baño", "floor": "tile",
                               "polygon": [[0, 0], [width, 0], [width, 2], [0, 2]]})
            p["checks"].append({"kind": "min_width", "target": "bath", "value": 1.20})
            return validate(p)
        self.assertTrue(has(with_bath(1.10), "bath"))
        self.assertFalse(has(with_bath(1.25), "bath"))

    def test_depth_check_on_furniture(self):
        self.plan["furniture"].append({"id": "wr1", "room": "salon", "asset": "proc:wardrobe",
                                       "pos": [2, 2.6], "rot": 0, "size": [1.2, 0.55, 2.4]})
        self.plan["checks"].append({"kind": "depth", "target": "wr1", "value": 0.60, "tol": 0.01})
        self.assertTrue(has(validate(self.plan), "wr1"))


if __name__ == "__main__":
    unittest.main()
