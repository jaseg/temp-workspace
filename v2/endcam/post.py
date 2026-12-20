"""Post-processing: law dynamics (clean), tolerance windows for two end criteria, and the 'extended finger passes
a brick at any crossing offset' scan (can a finger stay extended outside its window?).  Updates results.json.
"""
from __future__ import annotations

import json

import numpy as np

from endcam import Cam, Scene, stroke, surface_points, theta_of_u, x_of_u, SQ2, HERE

V, J = 500.0, 10e-9
cam = Cam()
R = json.load(open(HERE / "results.json"))

# ---- law dynamics, analytic
u = np.linspace(cam.u2, cam.u1, 20001)
th = np.radians(theta_of_u(u, cam))
x = x_of_u(u, cam.e0)
dthdx = np.gradient(th, x)
om = np.abs(dthdx) * V                       # rad/s
i_clamp = np.flatnonzero(th <= 1e-9)
i_hit = i_clamp[-1] + 1 if len(i_clamp) else 0  # first point off the A stop, going towards u1
acc = np.gradient(dthdx, x) * V * V
inner = slice(i_hit + 5, None)
law = dict(turn_x_mm=float(abs(x[0] - x[-1])), turn_ms=float(abs(x[0] - x[-1]) / V * 1e3),
           peak_omega_rad_s=float(om.max()), omega_at_stop_rad_s=float(om[i_hit]),
           peak_alpha_rad_s2=float(np.abs(acc[inner]).max()),
           peak_torque_mNm=float(np.abs(acc[inner]).max() * J * 1e3),
           finger_force_at_r3_N=float(np.abs(acc[inner]).max() * J / 3e-3),
           ke_peak_uJ=float(0.5 * J * om.max() ** 2 * 1e6),
           free_coast_rad_if_released_at_peak=float(om.max() ** 2 / (2 * 4e-6 / J)))
R["dynamics"]["law"] = law
print("law", law)

# ---- tolerance windows for two criteria
T = R["tol_map"]
dz, dy = np.array(T["dz"]), np.array(T["dy"])


def window(tol, give_ok):
    Mr = np.abs(np.array(T["reset"]["final"]) - 0.0) <= tol
    Ms = np.abs(np.array(T["set"]["final"]) - 90.0) <= tol
    both = Mr & Ms & give_ok
    j0, k0 = list(dy).index(0.0), list(dz).index(0.0)
    row = both[j0]
    a = b = k0
    while a - 1 >= 0 and row[a - 1]:
        a -= 1
    while b + 1 < len(row) and row[b + 1]:
        b += 1
    col = both[:, k0]
    c0 = c1 = j0
    while c0 - 1 >= 0 and col[c0 - 1]:
        c0 -= 1
    while c1 + 1 < len(col) and col[c1 + 1]:
        c1 += 1
    return dict(dz=[float(dz[a]), float(dz[b])], dy=[float(dy[c0]), float(dy[c1])], e_window_mm=float((dz[b] - dz[a]) * SQ2))


lift_ok = np.array(T["reset"]["ok"], bool) | (np.abs(np.array(T["reset"]["final"])) <= 99)  # placeholder
# 'ok' in tol_map = within 8 deg AND tip never lifted before; recompute lift-only from ok & final
okR, okS = np.array(T["reset"]["ok"], bool), np.array(T["set"]["ok"], bool)
nolift = ~(((np.abs(np.array(T["reset"]["final"])) <= 8.0) & ~okR) | ((np.abs(np.array(T["set"]["final"]) - 90) <= 8.0) & ~okS))
R["tolerance_criteria"] = {"strict_3deg": window(3.0, nolift), "stop_8deg": window(8.0, nolift),
                           "detent_12deg": window(12.0, nolift)}
print(R["tolerance_criteria"])

# ---- extended finger crossing a brick at any offset e (both states, both directions)
d = np.load(HERE / "brick_nom.npz")
P = surface_points(dict(solid=d["solid"], ss=d["ss"], uu=d["uu"]))
rows = []
for e in np.arange(-9.0, 9.01, 1.0):
    sc = Scene(P, cam.fin, e, nb=[])
    for direction, ua, ub in (("+X", 7.5, -6.5), ("-X", -6.5, 7.5)):
        for th0 in (0.0, 90.0):
            xs, th, g = stroke(sc, th0, x_of_u(ua, e), x_of_u(ub, e), zc=0.0)
            fin = th[-1]
            if g.max() > cam.fin.give + 1e-6:
                cls = "jam"
            elif abs(fin - th0) <= 3 and np.abs(th - th0).max() <= 12:
                cls = "pass" if g.max() <= 0 else "ride-over"
            elif abs(fin - (90 - th0)) <= 12:
                cls = "turn"
            else:
                cls = "partial"
            rows.append(dict(e=float(e), dir=direction, th0=th0, final=float(fin), give_max=float(g.max()),
                             max_excursion=float(np.abs(th - th0).max()), cls=cls))
    print(e, [(r["dir"], r["th0"], r["cls"], round(r["final"]), round(r["give_max"], 1)) for r in rows[-4:]], flush=True)
R["e_scan"] = rows
json.dump(R, open(HERE / "results.json", "w"), indent=1)
