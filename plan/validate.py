"""Load and check plan/flat.json. validate() returns a list of error strings; empty means valid."""
import json
import math

MIN_SPOT_WALL_DIST = 0.40


def load_plan(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def wall_length(wall):
    return math.dist(wall["a"], wall["b"])


def point_in_polygon(p, poly):
    x, y = p
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def dist_to_segment(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
    return math.dist(p, (ax + t * dx, ay + t * dy))


def room_width(room):
    # shortcut: axis-aligned bbox, upgrade if a checked room is rotated
    xs = [p[0] for p in room["polygon"]]
    ys = [p[1] for p in room["polygon"]]
    return min(max(xs) - min(xs), max(ys) - min(ys))


def validate(plan):
    errors = []
    walls = {w["id"]: w for w in plan["walls"]}
    rooms = {r["id"]: r for r in plan["rooms"]}
    furniture = {f["id"]: f for f in plan.get("furniture", [])}
    spots = {s["id"]: s for s in plan.get("spots", [])}

    for o in plan.get("openings", []):
        wall = walls.get(o["wall"])
        if wall is None:
            errors.append(f"opening {o['id']}: unknown wall {o['wall']}")
        elif o["offset"] < 0 or o["offset"] + o["width"] > wall_length(wall) + 1e-6:
            errors.append(f"opening {o['id']}: does not fit on wall {o['wall']}")

    for f in furniture.values():
        if f["room"] not in rooms:
            errors.append(f"furniture {f['id']}: unknown room {f['room']}")

    for s in spots.values():
        room = rooms.get(s["room"])
        if room is None:
            errors.append(f"spot {s['id']}: unknown room {s['room']}")
        elif not point_in_polygon(s["pos"], room["polygon"]):
            errors.append(f"spot {s['id']}: outside room {s['room']}")
        near = [w["id"] for w in walls.values() if dist_to_segment(s["pos"], w["a"], w["b"]) < MIN_SPOT_WALL_DIST]
        if near:
            errors.append(f"spot {s['id']}: closer than {MIN_SPOT_WALL_DIST} m to wall {near[0]}")
        for other in s["links"]:
            if other not in spots:
                errors.append(f"spot {s['id']}: unknown link {other}")
            elif s["id"] not in spots[other]["links"]:
                errors.append(f"spot {other}: missing back-link to {s['id']}")

    for c in plan.get("checks", []):
        kind, target, value, tol = c["kind"], c["target"], c["value"], c.get("tol", 0.01)
        if target in rooms:
            actual = room_width(rooms[target])
        elif target in furniture:
            actual = furniture[target]["size"][1 if kind == "depth" else 0]
        else:
            errors.append(f"check {kind}: unknown target {target}")
            continue
        ok = actual >= value - tol if kind == "min_width" else abs(actual - value) <= tol
        if not ok:
            errors.append(f"check {kind} on {target}: {actual:.2f} vs {value:.2f}")
    return errors
