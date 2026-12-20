"""Extend / retract windows along X for the nominal cam, over the path height error dz.

Extend window: the X stretch that ends where the brick starts to turn, over which the fully extended tip
(Y = y_tip, lever allowed to bend up to zc in Z) touches neither the target in its start state nor any neighbour
in either rest state.  Retract window: the stretch that starts where the brick has finished turning (final
angle of the quasi-static stroke) with the same test against the target at its final angle.
Run after run_analysis.py (uses brick_nom.npz); updates results.json["windows2"].
"""
from __future__ import annotations

import json

import numpy as np

from endcam import Cam, Scene, stroke, surface_points, x_of_u, HERE

V = 500.0


def clear(sc, x, th, y, dz, zc=0.6, nb=True):
    for zz in sorted(np.arange(dz - zc, dz + zc + 1e-9, 0.1), key=lambda q: abs(q - dz)):
        if sc.give_target(x, th, y, zz) <= 0 and (not nb or sc.give_nb(x, y, zz) <= 0):
            return True
    return False


def windows(sc, cam, d, dz, dx=0.04):
    e = cam.e0
    if d == "reset":
        th0, ua, ub = 90.0, 7.5, -6.5
    else:
        th0, ua, ub = 0.0, -6.5, 7.5
    xs, th, g, z = stroke(sc, th0, x_of_u(ua, e), x_of_u(ub, e), dz=dz, trace_z=True)
    sgn = np.sign(xs[-1] - xs[0])
    i0 = np.flatnonzero(np.abs(th - th0) > 1.0)[0]           # turn starts
    fin = th[-1]
    i1 = np.flatnonzero(np.abs(th - fin) <= 0.5)
    i1 = i1[i1 > i0][0]                                     # turn finished
    y = sc.fin.y_tip
    k = i0
    while k - 1 >= 0 and g[k - 1] <= 0 and sc.give_nb(xs[k - 1], y, z[k - 1]) <= 0:
        k -= 1
    ext = abs(xs[i0] - xs[k])
    k2 = i1
    while k2 + 1 < len(xs) and g[k2 + 1] <= 0 and sc.give_nb(xs[k2 + 1], y, z[k2 + 1]) <= 0:
        k2 += 1
    ret = abs(xs[k2] - xs[i1])
    return dict(dz=dz, x_turn_start=float(xs[i0]), x_turn_end=float(xs[i1]), turn_len=float(abs(xs[i1] - xs[i0])),
                ext_mm=float(ext), ret_mm=float(ret), ext_ms=float(ext / V * 1e3), ret_ms=float(ret / V * 1e3),
                ext_from=float(xs[k]), ret_to=float(xs[k2]), final=float(fin))


def main():
    cam = Cam()
    d = np.load(HERE / "brick_nom.npz")
    P = surface_points(dict(solid=d["solid"], ss=d["ss"], uu=d["uu"]))
    sc = Scene(P, cam.fin, cam.e0)
    out = {}
    for dd in ("reset", "set"):
        out[dd] = [windows(sc, cam, dd, dz) for dz in (-0.6, -0.45, -0.3, -0.15, 0.0, 0.15, 0.3, 0.45, 0.6)]
        for r in out[dd]:
            print(dd, {k: round(v, 2) for k, v in r.items()})
    R = json.load(open(HERE / "results.json"))
    R["windows2"] = out
    json.dump(R, open(HERE / "results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
