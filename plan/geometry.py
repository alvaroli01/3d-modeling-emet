"""Wall geometry from plan/flat.json, in pure Python so it is testable without Blender."""
import math

EPS = 1e-6


def wall_pieces(wall, openings, ceiling, ext=(0.0, 0.0)):
    """Split a wall into boxes around its openings.

    Each piece is {"start", "end"} metres along the wall from `a`, and {"z0", "z1"} heights.
    ext = (metres before a, metres past b): the first and last pieces reach into the walls they meet (see joint_ext).
    """
    length = math.dist(wall["a"], wall["b"])
    pieces = []

    def add(start, end, z0, z1):
        if end - start > EPS and z1 - z0 > EPS:
            pieces.append({"start": start, "end": end, "z0": z0, "z1": z1})

    cursor = -ext[0]
    for o in sorted((o for o in openings if o["wall"] == wall["id"]), key=lambda o: o["offset"]):
        start, end = o["offset"], o["offset"] + o["width"]
        add(cursor, start, 0, ceiling)
        add(start, end, 0, o["sill"])
        add(start, end, o["head"], ceiling)
        cursor = end
    add(cursor, length + ext[1], 0, ceiling)
    return pieces


def _dist_to_segment(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def joint_ext(wall, walls):
    """How far each end of `wall` must reach into the walls it meets, so a corner closes as one edge.

    Walls are drawn on their centre lines; stopping exactly at the joint leaves a half-thickness notch at
    every outside corner. A free end (a door jamb, a wall end in a room) gets 0."""
    out = []
    for p in (wall["a"], wall["b"]):
        e = 0.0
        for o in walls:
            if o is not wall and _dist_to_segment(p, o["a"], o["b"]) <= o["thickness"] / 2 + 0.03:
                e = max(e, o["thickness"] / 2)
        out.append(e)
    return tuple(out)


def offset_polygon(poly, d):
    """Grow a simple polygon outward by d metres (mitred corners), keeping its vertex order."""
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]))
    sign = 1 if area > 0 else -1  # outward normal of edge (dx, dy) is (dy, -dx) for counter-clockwise polygons
    out = []
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        normals = []
        for a, b in ((p0, p1), (p1, p2)):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            normals.append((sign * dy / length, -sign * dx / length))
        (ax, ay), (bx, by) = normals
        k = d / (1 + ax * bx + ay * by)
        out.append([p1[0] + (ax + bx) * k, p1[1] + (ay + by) * k])
    return out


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
