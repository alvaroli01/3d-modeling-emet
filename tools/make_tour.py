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


def build_tour(plan, ids=None):
    rooms = {r["id"]: r["name"] for r in plan["rooms"]}
    kept = [s for s in plan["spots"] if ids is None or s["id"] in ids]
    spots = {s["id"]: s for s in kept}
    nodes = []
    for s in kept:
        nodes.append({
            "id": s["id"],
            "name": s.get("name") or rooms[s["room"]],
            "room": s["room"],
            "panorama": f"media/panos/{s['id']}.jpg",
            "panorama_small": f"media/panos/{s['id']}_2k.jpg",
            "plan_xy": s["pos"],
            "yaw": math.radians(s.get("yaw", 0)),  # the view the room opens on
            "links": [{"nodeId": o, "position": {"yaw": link_yaw(s["pos"], spots[o]["pos"]), "pitch": LINK_PITCH}}
                      for o in s["links"] if o in spots],
        })
    start = next((s["id"] for s in kept if s["room"] == "salon"), kept[0]["id"])
    return {"name": plan.get("name", ""), "start": start, "nodes": nodes, "blockers": blockers(plan),
            "rooms": [{"id": r["id"], "name": r["name"], "polygon": r["polygon"]} for r in plan["rooms"]]}


if __name__ == "__main__":
    tour = build_tour(load_plan(sys.argv[1]), sys.argv[3:] or None)
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(tour, f, ensure_ascii=False, indent=1)
    print("wrote", sys.argv[2], len(tour["nodes"]), "nodes")
