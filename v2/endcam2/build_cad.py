"""SolidCraft model of the 16x8x8 brick with the clean end cams (cam2.py).

CAD frame = brick body frame in state A: X = u', Y = w', Z = s (hinge on the Z axis, Z = +8 is the top end).
Every groove is built from the finger pin itself: a stadium (pin radius + clearance, widened +-tz along the finger's
Z) extruded along the pin axis, placed at the pin positions of the motion law. Straight parts (entry line, bypass
line) are a single rounded-rectangle prism each; the turn is one prism per 3 deg of brick rotation.
The cam block is the hidden quadrant itself (clipped to r_env) from s_clip to the end face. The bottom block and groove are the top ones turned 180 deg about the body diagonal (u' = w').

Run: /root/venv/bin/python v2/endcam2/build_cad.py && /root/venv/bin/solidcraft run v2/endcam2/brick_cam.json \
        --out v2/endcam2/brick_cam.step --out v2/endcam2/brick_cam.stl --save v2/endcam2/brick_cam.sc
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

from cam2 import HERE, PP, SQ2, Sample, s5s_sections, samples_top, theta_set

sys.path.insert(0, str(HERE.parent / "brick"))
import gen_cad  # noqa: E402

DTH_CAD = math.radians(3.0)


def r6(v):
    return [round(float(x), 6) for x in v]


def frame(sm: Sample, w_plane: float):
    """Sketch plane at the pin centre (row depth w_plane); x = along the finger path, y = finger Z, normal = outwards."""
    th = sm.th
    c, s = math.cos(th), math.sin(th)
    R = lambda a, b: np.array([c * a + s * b, -s * a + c * b])     # R(-th)
    s_c = PP.e_t - sm.u
    uv = R(sm.u, w_plane)
    o = np.array([uv[0], uv[1], s_c])
    xd = np.r_[R(-1 / SQ2, 0.0), 1 / SQ2]
    yd = np.r_[R(1 / SQ2, 0.0), 1 / SQ2]
    out = np.r_[R(0.0, -1.0), 0.0]
    if np.dot(np.cross(xd, yd), out) < 0:
        return o, yd, xd, out, True
    return o, xd, yd, out, False


def _unused_outline(x0, x1, half_y, rad, n=24):
    """Rounded rectangle: segment box [x0,x1] x [-half_y, half_y] grown by rad (n points per quarter)."""
    pts = []
    for cx, cy, a0 in ((x1, half_y, 0), (x0, half_y, 90), (x0, -half_y, 180), (x1, -half_y, 270)):
        for a in np.linspace(a0, a0 + 90, n):
            t = math.radians(a)
            pts.append((cx + rad * math.cos(t), cy + rad * math.sin(t)))
    clean = []
    for p in pts:
        if not clean or math.dist(p, clean[-1]) > 1e-4:
            clean.append(p)
    if math.dist(clean[0], clean[-1]) < 1e-4:
        clean.pop()
    return [[round(a, 5), round(b, 5)] for a, b in clean]


class Builder:
    def __init__(self):
        self.s = []
        self.n = 0

    def add(self, command, **params):
        self.s.append({"command": command, "params": params})

    def prism(self, body, u0, u1, th, rad, w_plane, length, symmetric, first):
        """Pin stadium swept from finger position u0 to u1 at constant brick angle th, extruded along the pin axis."""
        self.n += 1
        nm = f"{body}_{self.n}"
        sm = Sample(u0, th)
        o, xd, yd, out, swapped = frame(sm, w_plane)
        x1 = -(u1 - u0) * SQ2            # path coordinate of u1 relative to u0 (x_dir points to decreasing u)
        xa, xb = min(0.0, x1), max(0.0, x1)
        sw = (lambda x, y: [round(y, 6), round(x, 6)]) if swapped else (lambda x, y: [round(x, 6), round(y, 6)])
        self.add("sketch.create", plane={"origin": r6(o), "x_dir": r6(xd), "y_dir": r6(yd)}, name=nm + "Sk")
        if xb - xa < 1e-6:     # one pin position: a stadium (exact arcs)
            self.add("sketch.slot.center_to_center", p0=sw(0.0, -PP.tz), p1=sw(0.0, PP.tz), width=round(2 * rad, 6))
        else:                  # the pin slid along a straight line: rounded rectangle
            a, c = sw(xa - rad, -PP.tz - rad), sw(xb + rad, PP.tz + rad)
            self.add("sketch.rectangle.rounded", p0=[min(a[0], c[0]), min(a[1], c[1])],
                     p1=[max(a[0], c[0]), max(a[1], c[1])], radius=round(rad, 6))
        self.add("sketch.finish")
        p = {"distance": f"{length} mm", "name": nm}
        if symmetric:
            p["direction"] = "symmetric"
        if first:
            p["operation"] = "new"; p["body_name"] = body
        else:
            p["operation"] = "join"; p["targets"] = [body]
        self.add("solid.extrude", **p)


def turn_samples(dth=math.radians(3.0), du_min=0.12):
    """Pin positions for the turn prisms: at most dth of brick rotation apart, but at least du_min of finger travel
    (prisms that nearly coincide make the kernel's boolean fail)."""
    out = [PP.u_a]
    u = PP.u_a
    while True:
        x = (u - PP.u_a) / (PP.u_b - PP.u_a)
        d = 0.5 * math.pi * (1 - math.cos(2 * math.pi * x)) / (PP.u_b - PP.u_a)
        u += max(du_min, min(0.5, dth / d if d > 1e-9 else 0.5))
        if u >= PP.u_b - 1e-9:
            break
        out.append(u)
    out.append(PP.u_b)
    return out


def top_cam(b: Builder, body, rad, w_plane, length, symmetric, bypass_to):
    """Entry line (A), turn, and the B line up to bypass_to. The straight lines run on (at theta 0 / 90) while the
    law is within EDGE of its end values, so no turn prism coincides with a line prism (coincident faces break the
    boolean); the error is EDGE * |w_t| = 0.03 mm."""
    us = turn_samples()
    ths = [float(theta_set(u)) for u in us]
    EDGE = math.radians(0.5)
    inner = [(u, t) for u, t in zip(us, ths) if EDGE < t < 0.5 * math.pi - EDGE]
    u_lo = max(u for u, t in zip(us, ths) if t <= EDGE)
    u_hi = min(u for u, t in zip(us, ths) if t >= 0.5 * math.pi - EDGE)
    b.prism(body, -8.0, u_lo, 0.0, rad, w_plane, length, symmetric, True)
    for u, t in inner:
        b.prism(body, u, u, t, rad, w_plane, length, symmetric, False)
    lo = -8.0 if bypass_to > 5 else u_hi
    b.prism(body, lo, bypass_to, 0.5 * math.pi, rad, w_plane, length, symmetric, False)


ROT180_DIAG = [[0, 1, 0, 0], [1, 0, 0, 0], [0, 0, -1, 0]]


def steps():
    b = Builder()
    # 1. brick: S5 with the ballast quadrant trimmed to w' >= -3.36 (same face-on outline in A and B)
    mid_t, cap_t, _, _ = s5s_sections()
    gen_cad.section_polys = lambda: (mid_t, cap_t)
    b.s += gen_cad.brick_steps("Brick")
    # 2. top cam block: the hidden quadrant, clipped to r_env, from s_clip to the end face
    b.add("solid.box", corner=[-PP.env, -PP.env, PP.s_clip], length=PP.env, width=PP.env, height=8.0 - PP.s_clip,
          operation="new", body_name="BlockT", name="BlockTBox")
    b.add("solid.cylinder", radius=PP.r_env, height=20.0, base=[0, 0, -10.0], operation="new", body_name="EnvCyl",
          name="EnvCyl")
    b.add("solid.combine", target="BlockT", tools=["EnvCyl"], operation="intersect", name="BlockTClip")
    # 3. top groove: the pin with clearance, from the floor outwards; the B line runs the whole pass (bypass)
    top_cam(b, "CutT", PP.R, PP.w_floor, 7.0, False, 8.0)
    # 4. bottom = top turned 180 deg about the body diagonal
    b.add("solid.move", bodies=["BlockT"], matrix=ROT180_DIAG, copy=True, body_name="BlockB", name="BlockBRot")
    b.add("solid.move", bodies=["CutT"], matrix=ROT180_DIAG, copy=True, body_name="CutB", name="CutBRot")
    b.add("solid.combine", target="Brick", tools=["BlockT", "BlockB"], operation="join", name="AddBlocks")
    b.add("solid.combine", target="Brick", tools=["CutT", "CutB"], operation="cut", name="CutGrooves")
    b.add("appearance.assign", bodies=["Brick"], color="#e9e4d8")
    return b.s


def main():
    st = steps()
    (HERE / "brick_cam.json").write_text(json.dumps({"commands": st}, indent=0))
    print(len(st), "steps")


if __name__ == "__main__":
    main()
