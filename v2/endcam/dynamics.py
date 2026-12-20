"""1-DOF dynamics of the brick in the channel at carriage speed V.

From the voxel cam, for each carriage position x on the nominal path, the set of brick angles at which the
extended tip is clear of the brick is found; the interval that contains the angle reached by the quasi-static
stroke is the 'channel band' [lo(x), hi(x)].  The brick (inertia J, Coulomb friction torque Tf on the wire,
detent ignored = conservative) moves freely inside the band and inside the stops [0, 90]; at a band edge or a
stop it bounces with restitution e (the band edge itself moves with the finger).
Writes results.json["dyn_sim"] and fig6_dynamics.png.
"""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from endcam import Cam, Scene, surface_points, x_of_u, HERE

J = 10e-9        # kg m^2
TF = 4e-6        # N m friction torque (few uN m)
REST = 0.3       # restitution PLA-PLA impacts


def band(sc, xs, th_qs, step=0.5):
    lo, hi = np.zeros(len(xs)), np.zeros(len(xs))
    y = sc.fin.y_tip
    grid = np.arange(0.0, 90.0 + 1e-9, step)
    for k, (x, tq) in enumerate(zip(xs, th_qs)):
        free = np.array([sc.give_target(x, t, y) <= 0 for t in grid])
        i = int(np.argmin(np.abs(grid - tq)))
        if not free[i]:
            j = np.flatnonzero(free)
            i = j[np.argmin(np.abs(j - i))]
        a = i
        while a - 1 >= 0 and free[a - 1]:
            a -= 1
        b = i
        while b + 1 < len(grid) and free[b + 1]:
            b += 1
        lo[k], hi[k] = grid[a], grid[b]
    return lo, hi


def simulate(xs, lo, hi, th0, V, dt=2e-6):
    """xs increasing in time order; V in mm/s. Angles in deg internally converted to rad."""
    T = abs(xs[-1] - xs[0]) / V
    t_arr = np.abs(xs - xs[0]) / V
    th, om = np.radians(th0), 0.0
    out_t, out_th, out_om = [], [], []
    hit_stop = []
    t = 0.0
    while t < T:
        L = np.radians(np.interp(t, t_arr, lo)); Hh = np.radians(np.interp(t, t_arr, hi))
        dL = (np.radians(np.interp(t + dt, t_arr, lo)) - L) / dt
        dH = (np.radians(np.interp(t + dt, t_arr, hi)) - Hh) / dt
        acc = -np.sign(om) * TF / J if abs(om) > 1e-6 else 0.0
        om += acc * dt
        th += om * dt
        if th < L:            # pushed by the lower flank (moving at dL)
            th = L
            if om < dL:
                om = dL + REST * (dL - om)
        if th > Hh:
            th = Hh
            if om > dH:
                om = dH - REST * (om - dH)
        if th < 0.0:
            hit_stop.append((t, om)); th = 0.0; om = -REST * om
        if th > np.pi / 2:
            hit_stop.append((t, om)); th = np.pi / 2; om = -REST * om
        out_t.append(t); out_th.append(th); out_om.append(om)
        t += dt
    return np.array(out_t), np.degrees(np.array(out_th)), np.array(out_om), hit_stop


def main():
    cam = Cam()
    d = np.load(HERE / "brick_nom.npz")
    P = surface_points(dict(solid=d["solid"], ss=d["ss"], uu=d["uu"]))
    sc = Scene(P, cam.fin, cam.e0, nb=[])
    tr = json.load(open(HERE / "traces.json"))
    R = json.load(open(HERE / "results.json"))
    out = {}
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.8))
    for ax, k, th0 in ((axs[0], "reset", 90.0), (axs[1], "set", 0.0)):
        xs = np.array(tr[k]["x"])[::2]
        tq = np.array(tr[k]["th"])[::2]
        lo, hi = band(sc, xs, tq)
        res = {}
        for V in (100.0, 250.0, 500.0, 750.0):
            t, th, om, hits = simulate(xs, lo, hi, th0, V)
            goal = 0.0 if k == "reset" else 90.0
            first_hit = hits[0][1] if hits else None
            res[str(V)] = dict(final=float(th[-1]), peak_omega=float(np.abs(om).max()),
                               omega_first_stop_hit=(float(abs(first_hit)) if first_hit is not None else None),
                               n_stop_hits=len(hits), ok=bool(abs(th[-1] - goal) <= 3.0))
            if V == 500.0:
                u = (cam.e0 - 1.41421356 * (xs[0] + np.sign(xs[-1] - xs[0]) * t * V)) / 2
                ax.plot(u, th, color="#2a9d8f", lw=1.6, label="brick at 0.5 m/s (dynamic)")
                ax2 = ax.twinx(); ax2.plot(u, np.abs(om), color="#d1495b", lw=0.8, alpha=0.7)
                ax2.set_ylabel("|omega| [rad/s]", color="#d1495b")
        uu = (cam.e0 - 1.41421356 * xs) / 2
        ax.fill_between(uu, lo, hi, color="#bbb", alpha=0.5, label="channel band (angles the tip allows)")
        ax.plot(uu, tq, color="k", lw=0.8, ls="--", label="quasi-static")
        ax.set_xlabel("finger centre u [mm]"); ax.set_ylabel("brick angle [deg]")
        if k == "reset":
            ax.invert_xaxis()
        ax.set_title(f"{k}: J = 10 g mm^2, friction 4 uN m, restitution 0.3, no detent\n"
                     f"final {res['500.0']['final']:.1f} deg, peak {res['500.0']['peak_omega']:.0f} rad/s, "
                     f"stop hit at {res['500.0']['omega_first_stop_hit'] or 0:.0f} rad/s", fontsize=9)
        ax.legend(fontsize=7, loc="center left"); ax.grid(alpha=0.3)
        out[k] = dict(band_width_deg_median=float(np.median(hi - lo)), **res)
        print(k, out[k], flush=True)
    fig.tight_layout(); fig.savefig(HERE / "fig6_dynamics.png", dpi=120)
    R["dyn_sim"] = out
    json.dump(R, open(HERE / "results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
