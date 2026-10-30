"""Top-down SVG of plan/flat.json, for checking the layout against the blueprint.

Usage: python3 -m plan.preview plan/flat.json out/plan.svg
"""
import math
import os
import sys

from plan.validate import load_plan, validate

MARGIN_M = 0.5


def render_svg(plan, px_per_m=80):
    pts = [p for w in plan["walls"] for p in (w["a"], w["b"])]
    x0 = min(p[0] for p in pts) - MARGIN_M
    y1 = max(p[1] for p in pts) + MARGIN_M
    width = round((max(p[0] for p in pts) + MARGIN_M - x0) * px_per_m)
    height = round((y1 - (min(p[1] for p in pts) - MARGIN_M)) * px_per_m)

    def xy(p):  # plan metres (y up) -> svg pixels (y down)
        return f"{(p[0] - x0) * px_per_m:.1f},{(y1 - p[1]) * px_per_m:.1f}"

    out = [f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg" '
           'font-family="Helvetica" font-size="12">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    for r in plan["rooms"]:
        out.append(f'<polygon points="{" ".join(xy(p) for p in r["polygon"])}" fill="#f4efe6" stroke="#ccc"/>')
    for f in plan.get("furniture", []):
        w, d = f["size"][0], f["size"][1]
        fill, stroke = ("#888", "#222") if f["asset"] == "proc:column" else ("none", "#d33")
        out.append(f'<rect x="{-w / 2 * px_per_m:.1f}" y="{-d / 2 * px_per_m:.1f}" width="{w * px_per_m:.1f}" '
                   f'height="{d * px_per_m:.1f}" fill="{fill}" stroke="{stroke}" '
                   f'transform="translate({xy(f["pos"])}) rotate({-f.get("rot", 0)})"><title>{f["id"]}</title></rect>')
    walls = {w["id"]: w for w in plan["walls"]}
    for w in plan["walls"]:
        out.append(f'<line x1="{xy(w["a"]).split(",")[0]}" y1="{xy(w["a"]).split(",")[1]}" '
                   f'x2="{xy(w["b"]).split(",")[0]}" y2="{xy(w["b"]).split(",")[1]}" '
                   f'stroke="#222" stroke-width="{max(w["thickness"] * px_per_m, 2):.1f}"/>')
    for o in plan.get("openings", []):
        w = walls[o["wall"]]
        length = math.dist(w["a"], w["b"])
        ux, uy = (w["b"][0] - w["a"][0]) / length, (w["b"][1] - w["a"][1]) / length
        s = (w["a"][0] + ux * o["offset"], w["a"][1] + uy * o["offset"])
        e = (s[0] + ux * o["width"], s[1] + uy * o["width"])
        colour = "#3a8ee6" if o["type"] == "window" else "white"
        out.append(f'<polyline points="{xy(s)} {xy(e)}" stroke="{colour}" '
                   f'stroke-width="{max(w["thickness"] * px_per_m, 2) + 1:.1f}"/>')
        if o["type"] != "window":  # swing arc, hinged at the start
            tip = (s[0] - uy * o["width"], s[1] + ux * o["width"])
            r = o["width"] * px_per_m
            out.append(f'<path d="M {xy(e)} A {r:.1f} {r:.1f} 0 0 0 {xy(tip)} L {xy(s)}" fill="none" stroke="#888"/>')
    for r in plan["rooms"]:
        # L-shaped rooms put the vertex average outside the room, so label just above the room's first spot
        spot = next((s["pos"] for s in plan.get("spots", []) if s["room"] == r["id"]), None)
        cx, cy = (spot[0], spot[1] + 0.35) if spot else (
            sum(p[0] for p in r["polygon"]) / len(r["polygon"]), sum(p[1] for p in r["polygon"]) / len(r["polygon"]))
        x, y = xy((cx, cy)).split(",")
        out.append(f'<text x="{x}" y="{y}" text-anchor="middle" fill="#333">{r["name"]}</text>')
    for i, s in enumerate(plan.get("spots", []), 1):
        x, y = xy(s["pos"]).split(",")
        out.append(f'<circle cx="{x}" cy="{y}" r="9" fill="#1f6feb"/>'
                   f'<text x="{x}" y="{float(y) + 4:.1f}" text-anchor="middle" fill="white" font-size="10">{i}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    plan = load_plan(sys.argv[1])
    for err in validate(plan):
        print("WARN", err)
    os.makedirs(os.path.dirname(sys.argv[2]) or ".", exist_ok=True)
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(render_svg(plan))
    print("wrote", sys.argv[2])
