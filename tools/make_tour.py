"""Write web/data/tour.json (nodes, links, plan positions) from plan/flat.json.

Usage: python3 tools/make_tour.py plan/flat.json web/data/tour.json [s01 s02 ...]
Spot ids after the output path keep only those spots (links to dropped spots are removed).
Panos are rendered with yaw 0 facing +y (plan up); yaw grows clockwise, so east is +pi/2.
"""
import json
import math
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from plan.geometry import wall_pieces  # noqa: E402
from plan.validate import load_plan  # noqa: E402

LINK_PITCH = -0.25  # arrows sit on the floor, a little below the horizon


def link_yaw(a, b):
    """Viewer yaw (radians, in (-pi, pi]) from spot a towards spot b."""
    yaw = math.atan2(b[0] - a[0], b[1] - a[1])
    return math.pi if abs(yaw + math.pi) < 1e-12 else yaw


def blockers(plan):
    """Wall segments [ax, ay, bx, by] at floor level (door gaps left open), so the viewer never moves through a wall."""
    out = []
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["a"], w["b"]
        length = math.dist(w["a"], w["b"])
        for p in wall_pieces(w, plan["openings"], plan["ceiling"]):
            if p["z0"] == 0:
                s, e = p["start"] / length, p["end"] / length
                out.append([ax + (bx - ax) * s, ay + (by - ay) * s, ax + (bx - ax) * e, ay + (by - ay) * e])
    return out


def _cross(p, q, a, b):
    d = lambda u, v, w: (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    return d(p, q, a) * d(p, q, b) < 0 and d(a, b, p) * d(a, b, q) < 0


def _clear(p, q, walls, ext=0.2):
    """No wall in the way; wall pieces are lengthened by ext so a route cannot slip through the gap at a corner."""
    for w in walls:
        L = math.dist((w[0], w[1]), (w[2], w[3])) or 1e-9
        ux, uy = (w[2] - w[0]) / L * ext, (w[3] - w[1]) / L * ext
        if _cross(p, q, (w[0] - ux, w[1] - uy), (w[2] + ux, w[3] + uy)):
            return False
    return True


def _seg_dist(p, w):
    ax, ay, bx, by = w
    L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-9
    t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / L2))
    return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))


def _inside(p, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def walk_path(plan, walls, a, b):
    """Shortest walking route a -> b that never crosses a wall: waypoints are both sides of every door and points
    just inside room corners. Returns the list of points after a, or None."""
    pts = []
    for o in plan["openings"]:
        if o["type"] != "door":
            continue
        w = next(w for w in plan["walls"] if w["id"] == o["wall"])
        L = math.dist(w["a"], w["b"]); ux, uy = (w["b"][0] - w["a"][0]) / L, (w["b"][1] - w["a"][1]) / L
        m = o["offset"] + o["width"] / 2
        cx, cy = w["a"][0] + ux * m, w["a"][1] + uy * m
        pts += [(cx - uy * 0.45, cy + ux * 0.45), (cx + uy * 0.45, cy - ux * 0.45)]
    for r in plan["rooms"]:
        for x, y in r["polygon"]:
            for dx in (-0.4, 0.4):
                for dy in (-0.4, 0.4):
                    q = (x + dx, y + dy)
                    if any(_inside(q, rr["polygon"]) for rr in plan["rooms"]) and min(_seg_dist(q, w) for w in walls) > 0.3:
                        pts.append(q)
    nodes = [tuple(a)] + pts + [tuple(b)]
    dist = {0: 0.0}; prev = {}; todo = set(range(len(nodes)))
    while todo:
        i = min(todo, key=lambda k: dist.get(k, 1e9)); todo.discard(i)
        if i not in dist or i == len(nodes) - 1:
            break
        for j in todo:
            if _clear(nodes[i], nodes[j], walls):
                d = dist[i] + math.dist(nodes[i], nodes[j])
                if d < dist.get(j, 1e9):
                    dist[j] = d; prev[j] = i
    end = len(nodes) - 1
    if end not in dist:
        return None
    path = [end]
    while path[-1] != 0:
        path.append(prev[path[-1]])
    return [nodes[k] for k in reversed(path[:-1])]


def first_door(plan, path):
    """(door id, door centre) of the first door the walking path goes through, or None (open-plan passage)."""
    for p, q in zip(path, path[1:]):
        best = None
        for o in plan["openings"]:
            if o["type"] != "door":
                continue
            w = next(w for w in plan["walls"] if w["id"] == o["wall"])
            L = math.dist(w["a"], w["b"]); ux, uy = (w["b"][0] - w["a"][0]) / L, (w["b"][1] - w["a"][1]) / L
            a = (w["a"][0] + ux * o["offset"], w["a"][1] + uy * o["offset"])
            b = (a[0] + ux * o["width"], a[1] + uy * o["width"])
            if _cross(p, q, a, b):
                c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                if best is None or math.dist(p, c) < best[0]:
                    best = (math.dist(p, c), o["id"], c)
        if best:
            return best[1], best[2]
    return None


def build_tour(plan, ids=None):
    rooms = {r["id"]: r["name"] for r in plan["rooms"]}
    kept = [s for s in plan["spots"] if ids is None or s["id"] in ids]
    spots = {s["id"]: s for s in kept}
    walls = blockers(plan)
    nodes = []
    for s in kept:
        first, door_of, walk, in_view = {}, {}, {}, set()
        for o in s["links"]:
            if o not in spots:
                continue
            path = [tuple(s["pos"])] + (walk_path(plan, walls, s["pos"], spots[o]["pos"]) or [tuple(spots[o]["pos"])])
            walk[o] = sum(math.dist(p, q) for p, q in zip(path, path[1:]))
            seen = [p for p in path[1:] if _clear(path[0], p, walls, 0)]
            first[o] = seen[-1] if seen else path[1]  # furthest point of the route you can see from here
            hit = first_door(plan, path)
            if hit:
                door_of[o] = hit[0]
                if _clear(path[0], hit[1], walls, 0):
                    first[o] = hit[1]  # the doorway itself, when it is in view
                    in_view.add(o)
        # floor dots: one per way out (rooms behind the same door share it: the shortest walk wins); a room you
        # can also reach through another dot's room gets no dot of its own when its doorway is out of sight
        groups = {}
        for o in first:
            k = door_of.get(o) or o
            if k not in groups or walk[o] < walk[groups[k]]:
                groups[k] = o
        dots = set(groups.values())
        for o in list(dots):
            if door_of.get(o) and o not in in_view and any(o in spots[x]["links"] for x in dots if x != o):
                dots.discard(o)
        for o in sorted(dots, key=lambda o: walk[o]):  # two dots on the same spot: keep the nearer room
            if any(x != o and walk[x] <= walk[o] and math.dist(first[x], first[o]) < 0.3 for x in dots):
                dots.discard(o)
        nodes.append({
            "id": s["id"],
            "name": s.get("name") or rooms[s["room"]],
            "room": s["room"],
            "panorama": f"media/panos/{s['id']}.jpg",
            "panorama_small": f"media/panos/{s['id']}_2k.jpg",
            "plan_xy": s["pos"],
            "yaw": math.radians(s.get("yaw", 0)),  # the view the room opens on
            "links": [{"nodeId": o, "via": [round(first[o][0], 3), round(first[o][1], 3)], "door": door_of.get(o), "dot": o in dots,
                       "position": {"yaw": link_yaw(s["pos"], first[o]), "pitch": LINK_PITCH}}
                      for o in s["links"] if o in spots],
        })
    start = next((s["id"] for s in kept if s["room"] == "salon"), kept[0]["id"])
    return {"name": plan.get("name", ""), "start": start, "nodes": nodes, "blockers": walls,
            "rooms": [{"id": r["id"], "name": r["name"], "polygon": r["polygon"]} for r in plan["rooms"]]}


if __name__ == "__main__":
    tour = build_tour(load_plan(sys.argv[1]), sys.argv[3:] or None)
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(tour, f, ensure_ascii=False, indent=1)
    print("wrote", sys.argv[2], len(tour["nodes"]), "nodes")
