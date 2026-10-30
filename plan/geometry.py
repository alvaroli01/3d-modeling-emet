"""Wall geometry from plan/flat.json, in pure Python so it is testable without Blender."""
import math

EPS = 1e-6


def wall_pieces(wall, openings, ceiling):
    """Split a wall into boxes around its openings.

    Each piece is {"start", "end"} metres along the wall from `a`, and {"z0", "z1"} heights.
    """
    length = math.dist(wall["a"], wall["b"])
    pieces = []

    def add(start, end, z0, z1):
        if end - start > EPS and z1 - z0 > EPS:
            pieces.append({"start": start, "end": end, "z0": z0, "z1": z1})

    cursor = 0.0
    for o in sorted((o for o in openings if o["wall"] == wall["id"]), key=lambda o: o["offset"]):
        start, end = o["offset"], o["offset"] + o["width"]
        add(cursor, start, 0, ceiling)
        add(start, end, 0, o["sill"])
        add(start, end, o["head"], ceiling)
        cursor = end
    add(cursor, length, 0, ceiling)
    return pieces


def piece_box(wall, piece):
    """Box for one piece: centre [x, y, z], size [length, thickness, height], rotation about z in radians."""
    (ax, ay), (bx, by) = wall["a"], wall["b"]
    length = math.dist(wall["a"], wall["b"])
    ux, uy = (bx - ax) / length, (by - ay) / length
    mid = (piece["start"] + piece["end"]) / 2
    return {
        "center": [ax + ux * mid, ay + uy * mid, (piece["z0"] + piece["z1"]) / 2],
        "size": [piece["end"] - piece["start"], wall["thickness"], piece["z1"] - piece["z0"]],
        "rot_z": math.atan2(by - ay, bx - ax),
    }
