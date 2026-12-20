"""SolidCraft model of one brick end with the end cam: a plain 8x8 host (the two sweeping corners trimmed to the
4.75 reach circle, never-visible quadrant filled to 4.75 over the cam block), minus the finger's swept blade
along the cut law (one box cut per step).  Brick frame as v2/brick: X = u', Y = w', Z = s.

Run: /root/venv/bin/python v2/endcam/build_sc.py && /root/venv/bin/solidcraft run v2/endcam/endcam_brick.json \
        --out v2/endcam/endcam_brick.step --save v2/endcam/endcam_brick.sc
"""
from __future__ import annotations

import json
import math

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from endcam import Cam, HERE, REACH, SQ, SQ2, H, rot, theta_of_u

cam = Cam()
STEP = 0.25


def sections():
    sq = box(-H, -H, H, H)
    disk = Point(0, 0).buffer(REACH, 256)
    keep = unary_union([disk, box(0, 0, H, H), box(-H, -H, 0, 0)])
    host = sq.intersection(keep)
    camsec = unary_union([host, box(-SQ, -SQ, 0, 0)])
    return host, camsec


def ring(p, tol=0.003):
    p = p.simplify(tol, preserve_topology=True)
    return [[round(x, 4), round(y, 4)] for x, y in list(p.exterior.coords)[:-1]]


def steps():
    host, camsec = sections()
    s = []

    def prism(name, z0, dist, poly, op):
        s.append({"command": "sketch.create", "params": {"plane": "XY", "offset": f"{z0} mm", "name": name}})
        s.append({"command": "sketch.line", "params": {"points": ring(poly), "closed": True}})
        s.append({"command": "sketch.circle.center", "params": {"center": [0, 0], "diameter": 1.6}})
        s.append({"command": "sketch.finish", "params": {}})
        p = {"distance": f"{dist} mm", "operation": op, "name": name + "X"}
        if op == "new":
            p["body_name"] = "Brick"
        else:
            p["targets"] = ["Brick"]
        s.append({"command": "solid.extrude", "params": p})

    prism("Host", -8.0, 8.0 + cam.s_lo, host, "new")
    prism("CamBlock", cam.s_lo, 8.0 - cam.s_lo, camsec, "join")
    f = cam.fin
    hx, y0 = f.b / 2 + cam.cx, f.y_tip - cam.ty
    n = 0
    for uf in np.arange(7.5, -6.5 - 1e-9, -STEP):
        th = float(theta_of_u(uf, cam))
        out = max(uf - cam.u1, cam.u2 - uf, 0.0)
        hz = f.t / 2 + cam.tz + (cam.tz_mouth - cam.tz) * min(1.0, out / cam.lead)
        sf = cam.e0 - uf
        if sf + (hx + hz) / SQ2 * 2 < cam.s_lo - 0.5 or sf - (hx + hz) * SQ2 > 8.0:
            continue
        # finger axes in the row frame (s, u, w) -> brick frame -> SolidCraft (u', w', s)
        def tob(v):
            uw = rot(np.array([v[1], v[2]]), -th)
            return [float(uw[0]), float(uw[1]), float(v[0])]
        eX = tob(np.array([1, -1, 0]) / SQ2)
        eZ = tob(np.array([1, 1, 0]) / SQ2)
        o = tob(np.array([sf, uf, -y0]))
        nm = f"F{n:03d}"
        s.append({"command": "sketch.create", "params": {"plane": {"origin": [round(c, 5) for c in o],
                                                                    "x_dir": [round(c, 6) for c in eZ],
                                                                    "y_dir": [round(c, 6) for c in eX]}, "name": nm + "Sk"}})
        s.append({"command": "sketch.line", "params": {"points": [[-hz, -hx], [hz, -hx], [hz, hx], [-hz, hx]], "closed": True}})
        s.append({"command": "sketch.finish", "params": {}})
        s.append({"command": "solid.extrude", "params": {"distance": "9 mm", "operation": "cut", "targets": ["Brick"], "name": nm}})
        n += 1
    s.append({"command": "appearance.assign", "params": {"bodies": ["Brick"], "color": "#c9a24a"}})
    return s, n


if __name__ == "__main__":
    st, n = steps()
    json.dump({"commands": st}, open(HERE / "endcam_brick.json", "w"), indent=0)
    print("cuts", n, "steps", len(st))
