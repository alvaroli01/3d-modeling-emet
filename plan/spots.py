"""Extra tour spots on a regular grid, so the viewer can move (almost) wherever you click.

Usage: python3 -m plan.spots plan/flat.json   (adds/replaces the auto spots "a01", "a02"... in place)
"""
import json
import math
import sys

from plan.validate import dist_to_segment, load_plan, point_in_polygon

BLOCKING_HEIGHT = 0.3  # rugs and low trays don't stop you standing there
FURNITURE_MARGIN = 0.2


def _in_furniture(p, f):
    w, d, h = f["size"]
    if h < BLOCKING_HEIGHT:
        return False
    a = math.radians(f.get("rot", 0))
    dx, dy = p[0] - f["pos"][0], p[1] - f["pos"][1]
    lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    return abs(lx) <= w / 2 + FURNITURE_MARGIN and abs(ly) <= d / 2 + FURNITURE_MARGIN


def grid_spots(plan, step=0.5, clearance=0.42, min_gap=0.95):
    """New spots (id "aNN", no links) on a step-metre grid inside every room, clear of walls and furniture."""
    taken = [s["pos"] for s in plan.get("spots", [])]
    out = []
    for room in plan["rooms"]:
        xs = [p[0] for p in room["polygon"]]
        ys = [p[1] for p in room["polygon"]]
        y = min(ys) + step / 2
        while y < max(ys):
            x = min(xs) + step / 2
            while x < max(xs):
                p = [round(x, 2), round(y, 2)]
                ok = (point_in_polygon(p, room["polygon"])
                      and all(dist_to_segment(p, w["a"], w["b"]) >= clearance for w in plan["walls"])
                      and not any(_in_furniture(p, f) for f in plan.get("furniture", []))
                      and all(math.dist(p, q) >= min_gap for q in taken))
                if ok:
                    taken.append(p)
                    out.append({"id": f"a{len(out) + 1:02d}", "name": room["name"], "room": room["id"], "pos": p, "links": []})
                x += step
            y += step
    return out


if __name__ == "__main__":
    path = sys.argv[1]
    plan = load_plan(path)
    plan["spots"] = [s for s in plan["spots"] if not s["id"].startswith("a")]
    new = grid_spots(plan)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    start = text.index('  "spots": [')
    end = text.index("  ]", start) + 3
    rows = ",\n".join("    " + json.dumps(s, ensure_ascii=False) for s in plan["spots"] + new)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text[:start] + '  "spots": [\n' + rows + "\n  ]" + text[end:])
    print(f"{len(new)} auto spots added ({len(plan['spots']) + len(new)} total)")
