"""SolidCraft model of the v3 brick (cam3.py): one wedge prism with both end cams, as it will be printed.

CAD frame = brick body frame in state A: X = u', Y = w', Z = s (hinge on the Z axis, Z = +8 is the top end).
The model is the printable slice stack itself: SLAB-thick layers, each the cleaned section (wedge outline minus both
grooves, opened so no wall is thinner than two perimeters, every layer within 45 deg of the next) at the layer's
mid-height, extruded and joined into one body. That is exactly what the slicer will lay down at SLAB layer height; the
groove walls show as 0.2 mm terraces, as on the print.

Run: /root/venv/bin/python v2/endcam3/build_cad.py && /root/venv/bin/solidcraft run v2/endcam3/brick_v3.json \
        --out v2/endcam3/brick_v3.step --out v2/endcam3/brick_v3.stl --save v2/endcam3/brick_v3.sc
"""
from __future__ import annotations

import json
import sys

import numpy as np

from cam3 import BORE, HERE, LEN, PP, section

SLAB = 0.2
CHAMFER = 0.5        # 45 deg lead-in chamfer at both ends of the wire bore (mm, radial = axial)


def ring(poly, tol=0.004):
    pts = list(poly.simplify(tol).exterior.coords)[:-1]
    return [[round(float(x), 4), round(float(y), 4)] for x, y in pts]


def steps(bore=BORE):
    s = []
    n = int(round(LEN / SLAB))
    for k in range(n):
        z0 = -LEN / 2 + k * SLAB
        g = section(z0 + SLAB / 2, PP)
        d_end = min(z0 + LEN / 2, LEN / 2 - (z0 + SLAB))          # distance of the slab from the nearer end face
        dia = bore + 2 * max(0.0, CHAMFER - d_end - SLAB / 2)    # chamfer sampled at the slab's mid-height
        nm = f"L{k:03d}"
        s.append({"command": "sketch.create", "params": {"plane": "XY", "offset": f"{z0:.4f} mm", "name": nm + "Sk"}})
        s.append({"command": "sketch.line", "params": {"points": ring(g), "closed": True}})
        s.append({"command": "sketch.circle.center", "params": {"center": [0, 0], "diameter": round(dia, 4)}})
        s.append({"command": "sketch.finish", "params": {}})
        p = {"distance": f"{SLAB} mm", "name": nm}
        if k == 0:
            p.update(operation="new", body_name="Brick")
        else:
            p.update(operation="join", targets=["Brick"])
        s.append({"command": "solid.extrude", "params": p})
    s.append({"command": "appearance.assign", "params": {"bodies": ["Brick"], "color": "#e9e4d8"}})
    s.append({"command": "inspect.measure", "params": {"body": "Brick"}})
    return s


def main():
    # `print`: the bore modelled at 1.7 mm, to be reamed to 1.6 (v2/brick findings); the analysis model keeps 1.6
    if len(sys.argv) > 1 and sys.argv[1] == "print":
        st = steps(1.7)
        (HERE.parent / "print" / "brick_v3_print.json").write_text(json.dumps({"commands": st}, indent=0))
        print(len(st), "steps"); return
    st = steps()
    (HERE / "brick_v3.json").write_text(json.dumps({"commands": st}, indent=0))
    print(len(st), "steps")


if __name__ == "__main__":
    main()
