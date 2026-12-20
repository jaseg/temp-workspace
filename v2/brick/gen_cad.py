"""Generate SolidCraft command scripts for the recommended brick (S5) and a 3x3 frame coupon.

Brick local frame: X = u, Y = w, Z = s (hinge at the origin, state A, Z from -8 = lower end to +8 = upper end).
Coupon: Jan's display frame (X right, Y away from the viewer, Z up), rows from geom2.hinge_xyz.

Run: /root/venv/bin/python v2/brick/gen_cad.py   (writes brick.json, coupon_<pose>.json)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
from geom2 import E_S, E_U, E_W, hinge_xyz  # noqa: E402
from sections import CAP_BOT, CAP_TOP, H, designs  # noqa: E402
from detent import ALPHA, HDEPTH, OVER, R as NUB_R  # noqa: E402

BORE_PRINT = 1.7
LEN = 16.0
RUNG_T = 1.1
RUNG_S0 = 8.75 - 9.0      # rung starts 0.25 below the gap centre (s), ends 0.85 above
NUB_H, NUB_D, NUB_TIP = 0.75, 1.5, 0.5
LIFT = {0: 0.41, 45: 0.63, 90: 0.41}   # brick rides up the wire on the nub: at the stops the edge of the nub's 0.5 mm flat tip sits 0.38 up the 45 deg ramp; on the flat face 0.60; +0.03 margin


def ring(poly, tol=0.004):
    p = poly.simplify(tol, preserve_topology=True)
    assert p.geom_type == "Polygon" and not list(p.interiors), p.geom_type
    c = [[round(x, 4), round(y, 4)] for x, y in list(p.exterior.coords)[:-1]]
    return c


def section_polys():
    d = designs()["S5 L walls + quadrant ballast (no web)"]
    mid = unary_union([p for p, f in d["parts"]])
    return mid, d["cap"]


def brick_steps(name="Brick"):
    mid, cap = section_polys()
    s = []

    def prism(sk, z0, dist, poly, op):
        s.append({"command": "sketch.create", "params": {"plane": "XY", "offset": f"{z0} mm", "name": sk}})
        s.append({"command": "sketch.line", "params": {"points": ring(poly), "closed": True}})
        s.append({"command": "sketch.circle.center", "params": {"center": [0, 0], "diameter": BORE_PRINT}})
        s.append({"command": "sketch.finish", "params": {}})
        p = {"distance": f"{dist} mm", "operation": op, "name": sk + "X"}
        if op == "new":
            p["body_name"] = name
        s.append({"command": "solid.extrude", "params": p})
    prism("MidSk", -8 + CAP_BOT, LEN - CAP_BOT - CAP_TOP, mid, "new")
    prism("CapBotSk", -8, CAP_BOT, cap, "join")
    prism("CapTopSk", 8 - CAP_TOP, CAP_TOP, cap, "join")
    # detent pockets in the lower end face: bottom at psi_A = 90+OVER, psi_B = -OVER; capture flank (ALPHA) on the
    # side the nub comes from, a steep 70 deg back flank beyond the bottom
    run = HDEPTH / math.tan(math.radians(ALPHA))
    back = HDEPTH / math.tan(math.radians(70))
    for nm, psi, sgn in (("PocketA", 90 + OVER, +1), ("PocketB", -OVER, -1)):
        ps = math.radians(psi)
        o = [NUB_R * math.cos(ps), NUB_R * math.sin(ps), -8.0]
        xd = [sgn * math.sin(ps), -sgn * math.cos(ps), 0.0]   # towards the capture side
        prof = [[run, 0], [0, HDEPTH], [-back, 0], [-back, -0.4], [run + 0.4, -0.4]]
        s.append({"command": "sketch.create", "params": {"plane": {"origin": o, "x_dir": xd, "y_dir": [0, 0, 1]}, "name": nm + "Sk"}})
        s.append({"command": "sketch.line", "params": {"points": [[round(a, 4), round(b, 4)] for a, b in prof], "closed": True}})
        s.append({"command": "sketch.finish", "params": {}})
        s.append({"command": "solid.extrude", "params": {"distance": "1.4 mm", "direction": "symmetric", "operation": "cut",
                                                         "name": nm, "targets": [name]}})
    return s


def matrix(theta_deg, origin):
    t = math.radians(theta_deg)
    c0 = math.cos(t) * E_U + math.sin(t) * E_W
    c1 = -math.sin(t) * E_U + math.cos(t) * E_W
    M = np.column_stack([c0, c1, E_S])
    return [[round(float(M[r, 0]), 9), round(float(M[r, 1]), 9), round(float(M[r, 2]), 9), round(float(origin[r]), 6)] for r in range(3)]


def plane(origin, xd=E_U, yd=E_W):
    return {"origin": [round(float(v), 6) for v in origin], "x_dir": [float(v) for v in xd], "y_dir": [float(v) for v in yd]}


def coupon_steps(poses):
    """poses: dict row j -> angle (deg). 3 rows x 3 bricks."""
    s = brick_steps("Brick")
    rung = np.load(HERE / "rung_outline.npy")
    from shapely.geometry import Polygon
    rung_pts = ring(Polygon(rung), 0.01)
    s_min, s_max = -10.5, 55.5
    # front stop bars in the u-gaps (row-0 coordinates), w 3..4, along s
    for k in (-1, 0, 1, 2):
        u0, u1 = 4.05 + 10 * k, 5.95 + 10 * k
        o = s_min * E_S
        s.append({"command": "sketch.create", "params": {"plane": plane(o), "name": f"Bar{k}Sk"}})
        s.append({"command": "sketch.line", "params": {"points": [[u0, 3.0], [u1, 3.0], [u1, 4.0], [u0, 4.0]], "closed": True}})
        s.append({"command": "sketch.finish", "params": {}})
        p = {"distance": f"{s_max - s_min} mm", "operation": "new" if k == -1 else "join", "name": f"Bar{k}"}
        if k == -1:
            p["body_name"] = "Frame"
        else:
            p["targets"] = ["Frame"]
        s.append({"command": "solid.extrude", "params": p})
    # rungs + nubs
    for j in range(3):
        for i in range(-1, 3):
            sg = i * 18 + 9 * (j % 2) + 9          # gap centre, along s
            if not (s_min + 1 < sg < s_max - 1):
                continue
            o = hinge_xyz(j, 0) - hinge_xyz(j, 0) @ E_S * E_S + (sg + RUNG_S0) * E_S
            # hinge_xyz(j,0) has an s part (odd rows); rebuild from u only:
            o = (j * 10.0) * E_U + (sg + RUNG_S0) * E_S
            nm = f"Rung{j}_{i}"
            s.append({"command": "sketch.create", "params": {"plane": plane(o), "name": nm + "Sk"}})
            s.append({"command": "sketch.line", "params": {"points": rung_pts, "closed": True}})
            s.append({"command": "sketch.finish", "params": {}})
            s.append({"command": "solid.extrude", "params": {"distance": f"{RUNG_T} mm", "operation": "join", "targets": ["Frame"], "name": nm}})
            base = o + RUNG_T * E_S + NUB_R * E_W
            s.append({"command": "solid.cone", "params": {"diameter": NUB_D, "top_diameter": NUB_TIP, "height": NUB_H,
                                                         "base": [round(float(v), 6) for v in base], "axis": [float(v) for v in E_S],
                                                         "operation": "join", "targets": ["Frame"], "name": nm + "Nub"}})
    # wires
    for j in range(3):
        b = (j * 10.0) * E_U + s_min * E_S
        s.append({"command": "solid.cylinder", "params": {"diameter": 1.5, "height": s_max - s_min, "base": [round(float(v), 6) for v in b],
                                                         "axis": [float(v) for v in E_S], "operation": "new", "body_name": f"Wire{j}", "name": f"Wire{j}"}})
    # bricks
    names = []
    for j in range(3):
        th = poses[j]
        for i in range(3):
            sc = i * 18 + 9 * (j % 2)
            org = (j * 10.0) * E_U + (sc + LIFT[th]) * E_S
            nm = f"B{j}{i}"
            s.append({"command": "solid.move", "params": {"bodies": ["Brick"], "matrix": matrix(th, org), "copy": True,
                                                         "body_name": nm, "name": "Place" + nm}})
            names.append(nm)
    s.append({"command": "solid.remove", "params": {"bodies": ["Brick"]}})
    for nm in names:
        s.append({"command": "appearance.assign", "params": {"bodies": [nm], "color": "#e9e4d8"}})
    s.append({"command": "appearance.assign", "params": {"bodies": ["Frame"], "color": "#2f353d"}})
    for j in range(3):
        s.append({"command": "appearance.assign", "params": {"bodies": [f"Wire{j}"], "color": "#9aa0a6"}})
    s.append({"command": "inspect.interference", "params": {}})
    return s


def main():
    b = brick_steps()
    b.append({"command": "appearance.assign", "params": {"bodies": ["Brick"], "color": "#e9e4d8"}})
    (HERE / "brick.json").write_text(json.dumps({"commands": b}, indent=1))
    for tag, poses in (("p0", {0: 0, 1: 0, 2: 0}), ("p45", {0: 45, 1: 45, 2: 45}), ("p90", {0: 90, 1: 90, 2: 90}),
                       ("mixed", {0: 90, 1: 45, 2: 0})):
        (HERE / f"coupon_{tag}.json").write_text(json.dumps({"commands": coupon_steps(poses)}, indent=1))
    print("written")


if __name__ == "__main__":
    main()
