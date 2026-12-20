"""Builds the nominal end cam, runs set/reset/idempotent strokes, tolerance maps, timing windows,
dynamics, and writes results.json.  Figures: figs.py.   Run: /root/venv/bin/python v2/endcam/run_analysis.py
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict

import numpy as np

from endcam import Cam, Scene, analyse, build_brick, stroke, surface_points, x_of_u, theta_of_u, SQ2, HERE

V = 500.0      # carriage speed, mm/s
J = 10e-9      # brick inertia about the wire, kg m^2 (S5 half brick ~10 g mm^2; +cam end ~ +2)
GOAL_TOL = 8.0  # deg: the frame detent (v2/brick, capture 13.8 deg) finishes the last degrees


def ok_of(th, g, goal, tol=GOAL_TOL, give_lim=0.3):
    """Stroke succeeded: ends within tol of the goal and the tip never lifted (> give_lim) before getting there."""
    near = np.flatnonzero(np.abs(th - goal) <= tol)
    if not len(near) or abs(th[-1] - goal) > tol:
        return False
    return bool(g[:near[0] + 1].max() <= give_lim)


def main():
    t0 = time.time()
    cam = Cam()
    B = build_brick(cam)
    np.savez_compressed(HERE / "brick_nom.npz", solid=B["solid"], ss=B["ss"], uu=B["uu"])
    P = surface_points(B)
    sc = Scene(P, cam.fin, cam.e0)          # with neighbours (both rest states)
    sc0 = Scene(P, cam.fin, cam.e0, nb=[])  # target only
    res = dict(cam=asdict(cam), essential_voxels_cut=B["essential_cut"],
               cam_volume_mm3=float(B["solid"][(B["ss"] >= cam.s_lo) & (B["ss"] <= cam.s_hi)].sum() * B["h"] ** 3))
    U = dict(reset=(7.5, -6.5), set=(-6.5, 7.5))

    # ---- nominal strokes, with traces
    tr = {}
    for d, th0, goal in (("reset", 90.0, 0.0), ("set", 0.0, 90.0), ("reset_on_A", 0.0, 0.0), ("set_on_B", 90.0, 90.0)):
        ua, ub = U["reset"] if d.startswith("reset") else U["set"]
        xs, th, g, z = stroke(sc0, th0, x_of_u(ua, cam.e0), x_of_u(ub, cam.e0), trace_z=True)
        tr[d] = dict(x=xs.tolist(), th=th.tolist(), g=g.tolist(), z=z.tolist())
        res.setdefault("nominal", {})[d] = dict(final=float(th[-1]), give_max=float(g.max()), ok=ok_of(th, g, goal),
                                                lever_bend_max=float(np.abs(z).max()),
                                                max_excursion_from_start=float(np.abs(th - th0).max()))
    json.dump(tr, open(HERE / "traces.json", "w"))
    print("nominal", res["nominal"], round(time.time() - t0), flush=True)

    # ---- windows, nominal and over dz (neighbours included)
    res["windows"] = {}
    for d in ("reset", "set"):
        rows = []
        for dz in (-0.6, -0.3, 0.0, 0.3, 0.6):
            r, _ = analyse(sc, cam, d, dz=dz, span=U["reset"])
            rows.append({k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in r.items()})
        res["windows"][d] = rows
        print(d, [(r["dz"], round(r.get("ext_window", -1), 2), round(r.get("ret_window", -1), 2), r.get("nb_give_in_turn")) for r in rows], flush=True)

    # ---- tolerance map dz x dy
    dzs = np.round(np.arange(-1.05, 1.051, 0.15), 3)
    dys = np.array([-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25])
    tm = {}
    for d, th0, goal in (("reset", 90.0, 0.0), ("set", 0.0, 90.0)):
        ua, ub = U[d]
        M = np.zeros((len(dys), len(dzs)), int)
        F = np.zeros_like(M, dtype=float)
        for i, dy in enumerate(dys):
            for k, dz in enumerate(dzs):
                xs, th, g = stroke(sc0, th0, x_of_u(ua, cam.e0), x_of_u(ub, cam.e0), y_tip=cam.fin.y_tip + dy, dz=dz)
                M[i, k] = ok_of(th, g, goal)
                F[i, k] = th[-1]
        tm[d] = dict(ok=M.tolist(), final=F.tolist())
        print(d, "\n", M, flush=True)
    res["tol_map"] = dict(dz=dzs.tolist(), dy=dys.tolist(), **tm)
    both = np.array(tm["reset"]["ok"]) & np.array(tm["set"]["ok"])
    j0 = list(dys).index(0.0)
    row = both[j0]
    # contiguous dz run around 0
    k0 = list(dzs).index(0.0)
    a = k0
    while a - 1 >= 0 and row[a - 1]:
        a -= 1
    b = k0
    while b + 1 < len(row) and row[b + 1]:
        b += 1
    col = both[:, k0]
    c0 = j0
    while c0 - 1 >= 0 and col[c0 - 1]:
        c0 -= 1
    c1 = j0
    while c1 + 1 < len(col) and col[c1 + 1]:
        c1 += 1
    res["tolerance"] = dict(dz_window=[float(dzs[a]), float(dzs[b])], dy_window=[float(dys[c0]), float(dys[c1])],
                            e_window_mm=float((dzs[b] - dzs[a]) * SQ2))
    print(res["tolerance"], flush=True)

    # ---- dynamics from the nominal law and the quasi-static trace
    dyn = {}
    for d in ("reset", "set"):
        xs, th = np.array(tr[d]["x"]), np.array(tr[d]["th"])
        rate = np.gradient(th, xs)  # deg per mm of X
        rate_s = np.convolve(np.abs(rate), np.ones(9) / 9, mode="same")
        w = np.radians(rate_s) * V  # rad/s at V
        goal = 0.0 if d == "reset" else 90.0
        i_arr = np.flatnonzero(np.abs(th - goal) <= 1.0)
        dyn[d] = dict(peak_rate_deg_per_mm=float(rate_s.max()), peak_omega_rad_s=float(w.max()),
                      omega_entering_last_8deg=float(w[np.flatnonzero(np.abs(th - goal) <= GOAL_TOL)[0]]))
    uu = np.linspace(cam.u2 - 0.5, cam.u1 + 0.5, 2001)
    thl = theta_of_u(uu, cam)
    xl = x_of_u(uu, cam.e0)
    r_law = np.gradient(thl, xl)
    w_law = np.abs(np.radians(r_law)) * V
    acc = np.gradient(np.radians(thl), xl) * V
    alpha = np.gradient(acc, xl) * V   # rad/s^2
    i_stop = np.argmin(np.abs(thl - 0.0))
    dyn["law"] = dict(turn_x_mm=float(abs(x_of_u(cam.u1, cam.e0) - x_of_u(cam.u2, cam.e0))),
                      turn_ms=float(abs(x_of_u(cam.u1, cam.e0) - x_of_u(cam.u2, cam.e0)) / V * 1e3),
                      peak_omega_rad_s=float(w_law.max()), omega_at_stop_rad_s=float(w_law[i_stop]),
                      peak_alpha_rad_s2=float(np.abs(alpha).max()),
                      peak_torque_Nmm=float(np.abs(alpha).max() * J * 1e3),
                      ke_peak_J=float(0.5 * J * w_law.max() ** 2),
                      free_coast_after_release_rad_at_peak=float(w_law.max() ** 2 / (2 * (5e-6 / J))))
    res["dynamics"] = dyn
    print(dyn, flush=True)
    res["runtime_s"] = time.time() - t0
    json.dump(res, open(HERE / "results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
