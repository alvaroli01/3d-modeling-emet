import math
import unittest

from plan.geometry import joint_ext, offset_polygon, piece_box, wall_pieces

WALL = {"id": "w", "a": [0, 0], "b": [4, 0], "thickness": 0.1}


def door(offset, width=0.8, head=2.1):
    return {"id": "d", "wall": "w", "type": "door", "offset": offset, "width": width, "sill": 0, "head": head}


def spans(pieces):
    return sorted((round(p["start"], 3), round(p["end"], 3), round(p["z0"], 3), round(p["z1"], 3)) for p in pieces)


class WallPiecesTest(unittest.TestCase):
    def test_no_openings(self):
        self.assertEqual(spans(wall_pieces(WALL, [], 2.6)), [(0, 4, 0, 2.6)])

    def test_door_middle(self):
        self.assertEqual(spans(wall_pieces(WALL, [door(1)], 2.6)),
                         [(0, 1, 0, 2.6), (1, 1.8, 2.1, 2.6), (1.8, 4, 0, 2.6)])

    def test_window_has_sill(self):
        win = {"id": "v", "wall": "w", "type": "window", "offset": 1, "width": 1, "sill": 0.9, "head": 2.2}
        self.assertIn((1, 2, 0, 0.9), spans(wall_pieces(WALL, [win], 2.6)))
        self.assertIn((1, 2, 2.2, 2.6), spans(wall_pieces(WALL, [win], 2.6)))

    def test_door_at_wall_end(self):
        for p in wall_pieces(WALL, [door(3.2)], 2.6):
            self.assertGreater(p["end"] - p["start"], 0)

    def test_slanted_wall_box(self):
        wall = {"id": "s", "a": [0, 0], "b": [3, 4], "thickness": 0.3}
        box = piece_box(wall, wall_pieces(wall, [], 2.6)[0])
        self.assertAlmostEqual(box["size"][0], 5)
        self.assertAlmostEqual(box["size"][1], 0.3)
        self.assertAlmostEqual(box["rot_z"], math.atan2(4, 3))
        for got, want in zip(box["center"], [1.5, 2, 1.3]):
            self.assertAlmostEqual(got, want)


class OffsetPolygonTest(unittest.TestCase):
    def test_square_grows_outward_either_winding(self):
        sq = [[0, 0], [4, 0], [4, 3], [0, 3]]
        want = [(-0.1, -0.1), (4.1, -0.1), (4.1, 3.1), (-0.1, 3.1)]
        for poly, expect in ((sq, want), (sq[::-1], want[::-1])):
            got = [tuple(round(c, 6) for c in p) for p in offset_polygon(poly, 0.1)]
            self.assertEqual(got, [tuple(round(c, 6) for c in p) for p in expect])

    def test_concave_corner_moves_inward_of_notch(self):
        ell = [[0, 0], [2, 0], [2, 1], [1, 1], [1, 2], [0, 2]]
        self.assertEqual([round(c, 6) for c in offset_polygon(ell, 0.1)[3]], [1.1, 1.1])


if __name__ == "__main__":
    unittest.main()


class JointExtTest(unittest.TestCase):
    def test_l_corner_closes_and_free_end_stays(self):
        a = {"id": "a", "a": [0, 0], "b": [4, 0], "thickness": 0.2}
        b = {"id": "b", "a": [4, 0], "b": [4, 3], "thickness": 0.1}
        self.assertEqual(joint_ext(a, [a, b]), (0.0, 0.05))  # free start, reaches half of b at the corner
        self.assertEqual(joint_ext(b, [a, b]), (0.1, 0.0))
        self.assertEqual(spans(wall_pieces(a, [], 2.6, (0.0, 0.05))), [(0, 4.05, 0, 2.6)])

    def test_t_junction(self):
        main = {"id": "m", "a": [0, 0], "b": [4, 0], "thickness": 0.25}
        stub = {"id": "s", "a": [2, 0], "b": [2, 2], "thickness": 0.1}
        self.assertEqual(joint_ext(stub, [main, stub]), (0.125, 0.0))
