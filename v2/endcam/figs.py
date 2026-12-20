"""Figures for the end cam.  Run after run_analysis.py and windows.py."""
from __future__ import annotations

import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon as MPoly, Rectangle

from endcam import Cam, HERE, SQ2, rot, theta_of_u, x_of_u, section_masks
from geom2 import hinge_xyz, crossing_offset, E_S, E_U

R = json.load(open(HERE / "results.json"))
TR = json.load(open(HERE / "traces.json"))
cam = Cam()
C_A, C_B, C_F, C_CAM, C_BAD = "#3b6fb6", "#d1495b", "#2a9d8f", "#edae49", "#c0392b"


def disp(s, u, h):
    """row-frame (s, u) of a brick with hinge h (display xyz) -> display (X, Z)."""
    p = np.outer(s, E_S) + np.outer(u, E_U) + h
    return p[:, 0], p[:, 2]


def brick_outline(h, ax, fc="#e9e6dd", ec="#777", lw=0.6, z=1):
    s = np.array([-8, 8, 8, -8]); u = np.array([-4, -4, 4, 4])
    X, Z = disp(s, u, h)
    ax.add_patch(MPoly(np.column_stack([X, Z]), closed=True, fc=fc, ec=ec, lw=lw, zorder=z))


def cam_zone(h, ax, color=C_CAM, alpha=0.55, z=2):
    s = np.array([cam.s_lo, cam.s_hi, cam.s_hi, cam.s_lo]); u = np.array([-4.75, -4.75, 4.75, 4.75])
    X, Z = disp(s, u, h)
    ax.add_patch(MPoly(np.column_stack([X, Z]), closed=True, fc=color, ec="none", alpha=alpha, zorder=z))


E_C = 4.0   # centre of the functional window e in [1, 7] (post.py e-scan: correct turn AND idempotent ride-over)


def fig_display():
    W = 6.0
    fig, axs = plt.subplots(1, 2, figsize=(15, 7.2), gridspec_kw=dict(width_ratios=[1.15, 1]))
    ax = axs[0]
    zf = cam.e0 / SQ2
    for j in range(-3, 4):
        for i in range(-3, 4):
            h = hinge_xyz(j, i)
            if abs(h[0]) > 40 or abs(h[2]) > 30:
                continue
            e = crossing_offset(zf - 0.0, j)
            hit = abs((e - cam.e0)) <= W / 2 and abs(h[2] + (e - 0) / SQ2 * 0 - h[2]) < 99
            # is this the brick the path crosses in row j?
            s_cross = SQ2 * zf - j * 10.0 - ((i * 18.0) + 9.0 * (j % 2))
            crossed = abs(s_cross) <= 9.0
            brick_outline(h, ax, fc="#dfe9f5" if (crossed and abs(s_cross - E_C) <= W / 2) else "#eeebe3")
            cam_zone(h, ax, alpha=0.6 if (crossed and abs(s_cross - E_C) <= W / 2) else 0.25)
            ax.plot(h[0], h[2], ".", color="#555", ms=2, zorder=3)
    xs = np.linspace(-40, 40, 10)
    ax.plot(xs, np.full_like(xs, zf), color=C_F, lw=2, zorder=5, label=f"finger path, crossing e = {cam.e0} on row 0")
    ax.axhspan(zf + (E_C - cam.e0 - W / 2) / SQ2, zf + (E_C - cam.e0 + W / 2) / SQ2, color=C_F, alpha=0.12, zorder=0)
    w2 = R.get("windows2", {})
    for d, yoff, col in (("reset", 1.4, C_A), ("set", -1.8, C_B)):
        if d not in w2:
            continue
        r = [q for q in w2[d] if abs(q["dz"]) < 1e-9][0]
        x0, x1 = r["x_turn_start"], r["x_turn_end"]
        ax.annotate("", xy=(x1, zf + yoff), xytext=(x0, zf + yoff), arrowprops=dict(arrowstyle="->", color=col, lw=2), zorder=6)
        ax.text((x0 + x1) / 2, zf + yoff + (0.6 if yoff > 0 else -1.3), f"{d}: turn {r['turn_len']:.1f} mm", color=col,
                ha="center", fontsize=8, zorder=6)
        ax.plot([r["ext_from"], x0], [zf + yoff * 0.6] * 2, color=col, lw=5, alpha=0.35, solid_capstyle="butt")
        ax.plot([x1, r["ret_to"]], [zf + yoff * 0.6] * 2, color=col, lw=5, alpha=0.35, solid_capstyle="butt", ls=(0, (2, 1)))
    ax.set_xlim(-38, 38); ax.set_ylim(-26, 26); ax.set_aspect("equal")
    ax.set_xlabel("X [mm] (carriage travel)"); ax.set_ylabel("Z [mm]")
    ax.set_title("Display view (front). Orange: channel block at the TOP end of every brick (behind the faces).\n"
                 "Blue bricks: the ones whose cam this finger height reaches (functional window e = 1..7, W = %.0f mm).\n"
                 "Arrows: where the brick turns; thick bars: extend (solid) / retract (dashed) windows" % W, fontsize=9)
    ax.legend(loc="lower left", fontsize=8)
    # right: coverage along one finger line, drift vs zero-drift layouts
    ax = axs[1]
    rows = np.arange(-30, 31)
    for k, (lab, off, ps) in enumerate((("Jan's layout: pitch 18 along s, odd rows +9 (drift 1 mm/row)", 9.0, 18.0),
                                        ("zero-drift: pitch 20 along s (end gap 4) or 18x8x8 bricks", 10.0, 20.0))):
        e = []
        for j in rows:
            s = SQ2 * zf - j * 10.0
            s0 = off * (j % 2)
            q = (s - s0) % ps
            e.append(q - ps if q > ps / 2 else q)
        e = np.array(e)
        Xc = (np.array([SQ2 * zf - j * 10.0 for j in rows]) - rows * 10.0) / SQ2
        ok = np.abs(e - E_C) <= W / 2
        ax.scatter(Xc, e + 0 * k, s=14, c=np.where(ok, C_F, "#bbb"), marker="o" if k == 0 else "s",
                   label=lab, zorder=3, alpha=0.9 if k == 0 else 0.6)
    ax.axhspan(E_C - W / 2, E_C + W / 2, color=C_F, alpha=0.12)
    ax.set_xlabel("X where the finger line crosses row j [mm]")
    ax.set_ylabel("crossing offset e along the brick [mm]")
    ax.set_title("One horizontal finger line: where it crosses each row's brick.\nTeal = inside the cam window (finger can act); grey = it cannot", fontsize=9)
    ax.legend(fontsize=8, loc="lower right")
    ax.set_xlim(-450, 450); ax.set_ylim(-10, 10)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(HERE / "fig1_display_view.png", dpi=120)


def fig_brick():
    d = np.load(HERE / "brick_nom.npz")
    solid, ss, uu = d["solid"], d["ss"], d["uu"]
    m = section_masks(uu)
    svals = [-0.5, 1.5, 3.0, 4.5, 6.0, 7.5]
    fig, axs = plt.subplots(2, len(svals), figsize=(17, 6.6))
    ext = [uu[0], uu[-1], uu[0], uu[-1]]
    for c, sv in enumerate(svals):
        k = int(np.argmin(np.abs(ss - sv)))
        sec = solid[k]
        for r, th in enumerate((0.0, 90.0)):
            ax = axs[r, c]
            # show the section in the row (display-aligned) frame at the rest angle th: rotate the image
            U, Wm = np.meshgrid(uu, uu, indexing="ij")
            uw = rot(np.stack([U, Wm], -1), th)
            ax.scatter(uw[..., 0][sec], uw[..., 1][sec], s=0.6, c="#8c8c8c", marker="s", lw=0)
            ess = sec & m["essential"]
            ax.scatter(uw[..., 0][ess], uw[..., 1][ess], s=0.6, c="#444", marker="s", lw=0)
            # where the finger is (nominal path) when its centre crosses this s
            uf = cam.e0 - sv
            t = float(theta_of_u(uf, cam))
            f = cam.fin
            # finger footprint in this section: the blade box cut by the plane s = sv is a segment in u
            # (|X - xf| <= b/2, |Z - zf| <= t/2 with s fixed): u in [..]; draw it as a bar from y_tip backwards
            ax.add_patch(Rectangle((uf - (f.b + f.t) / SQ2 / 2, -9), (f.b + f.t) / SQ2, 9 - f.y_tip, fc=C_F, alpha=0.25, ec=C_F))
            ax.axhline(-f.y_tip, color=C_F, lw=0.8, ls=":")
            ax.add_patch(Rectangle((-4, -4), 8, 8, fill=False, ec="#bbb", lw=0.5, ls="--"))
            ax.set_xlim(-7, 7); ax.set_ylim(-7.5, 5); ax.set_aspect("equal")
            ax.set_title(f"s = {sv:+.1f}, brick at {th:.0f}" + (" (A)" if th == 0 else " (B)") +
                         f"\nfinger at u = {uf:+.1f} (law: {t:.0f} deg)", fontsize=8)
            if c == 0:
                ax.set_ylabel("w [mm] (front up)")
            if r == 1:
                ax.set_xlabel("u [mm]")
    fig.suptitle("Brick view: sections across the top end of the brick (row frame, viewer up, carriage below). Grey: cam/body, "
                 "dark: walls that must stay (visible faces, hub). Teal: the finger blade when its path crosses this section.",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "fig2_brick_sections.png", dpi=120)

    # 3-D view of the cam end (surface voxels), brick frame, state A
    from endcam import surface_points
    P = surface_points(dict(solid=solid, ss=ss, uu=uu))
    P = P[(P[:, 0] > cam.s_lo - 2.5)]
    P = P[np.random.default_rng(0).random(len(P)) < 0.35]
    fig = plt.figure(figsize=(13, 6))
    for k, (el, az, ttl) in enumerate(((25, -125, "from behind (-w side), state A"), (20, -35, "from the -u side"))):
        ax = fig.add_subplot(1, 2, k + 1, projection="3d")
        col = np.where(np.hypot(P[:, 1], P[:, 2]) <= 1.75, "#444", np.where((P[:, 1] >= 3.1) | (P[:, 2] >= 3.1), "#7a9cc6", "#c9a24a"))
        ax.scatter(P[:, 0], P[:, 1], P[:, 2], s=0.5, c=col, depthshade=True)
        # nominal finger path (tip-centre) in the brick frame for the reset law
        us = np.linspace(7, -6, 300)
        th = theta_of_u(us, cam)
        pts = np.array([[cam.e0 - u, *rot(np.array([u, -cam.fin.y_tip]), -t)] for u, t in zip(us, th)])
        ax.plot(pts[:, 0], pts[:, 1], pts[:, 2], color=C_F, lw=2.5)
        ax.set_xlabel("s"); ax.set_ylabel("u'"); ax.set_zlabel("w'")
        ax.view_init(elev=el, azim=az); ax.set_box_aspect((12, 9.5, 9.5))
        ax.set_title(ttl + "\nteal: finger-tip centre path in the brick frame (reset)", fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "fig3_cam_3d.png", dpi=120)


def fig_strokes():
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
    for ax, keys, ttl in ((axs[0], ("reset", "reset_on_A"), "Carriage +X: reset (B->A), and a brick already in A"),
                          (axs[1], ("set", "set_on_B"), "Carriage -X: set (A->B), and a brick already in B")):
        for k, col in zip(keys, (C_A if "reset" in keys[0] else C_B, "#888")):
            t = TR[k]
            x = np.array(t["x"]); u = (cam.e0 - SQ2 * x) / 2
            ax.plot(u, t["th"], color=col, lw=1.6, label=f"{k}: brick angle")
            ax.plot(u, np.array(t["g"]) * 20, color=col, lw=1, ls=":", label=f"{k}: tip pushed back x20 [mm]")
        uu = np.linspace(-6.5, 7.5, 400)
        ax.plot(uu, theta_of_u(uu, cam), color="k", lw=0.8, ls="--", label="cut law")
        ax.set_xlabel("finger centre u across the row [mm]  (X = (e - 2u)/sqrt2)")
        ax.set_ylabel("deg"); ax.set_title(ttl, fontsize=9); ax.grid(alpha=0.3); ax.legend(fontsize=7)
        ax.invert_xaxis() if "reset" in keys[0] else None
    ax = axs[2]
    D = R["dynamics"]["law"]
    uu = np.linspace(cam.u2 - 0.6, cam.u1 + 0.6, 800)
    xl = x_of_u(uu, cam.e0)
    om = np.abs(np.radians(np.gradient(theta_of_u(uu, cam), xl))) * 500.0
    ax.plot(xl - xl.min(), om, color=C_F)
    ax.set_xlabel("carriage travel through the turn [mm]"); ax.set_ylabel("brick angular velocity at 0.5 m/s [rad/s]")
    ax.set_title(f"Law at 0.5 m/s: turn {D['turn_ms']:.1f} ms, peak {D['peak_omega_rad_s']:.0f} rad/s,\n"
                 f"0 at the stops (positive guidance; detent takes the last ~3 deg)", fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(HERE / "fig4_strokes.png", dpi=120)


def fig_tol():
    T = R["tol_map"]
    dz, dy = np.array(T["dz"]), np.array(T["dy"])
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
    for ax, d in zip(axs[:2], ("reset", "set")):
        M = np.array(T[d]["ok"])
        ax.imshow(M, origin="lower", cmap="RdYlGn", vmin=0, vmax=1, aspect="auto",
                  extent=[dz[0] - 0.075, dz[-1] + 0.075, dy[0] - 0.125, dy[-1] + 0.125])
        F = np.array(T[d]["final"])
        for i in range(len(dy)):
            for k in range(len(dz)):
                ax.text(dz[k], dy[i], f"{F[i, k]:.0f}", ha="center", va="center", fontsize=6)
        ax.set_xlabel("finger height error dz [mm]  (= crossing error / sqrt2)")
        ax.set_ylabel("tip depth error dy [mm]  (+ = shallower)")
        ax.set_title(f"{d}: green = ends within 8 deg of the stop without the tip lifting\n(numbers: final angle)", fontsize=9)
    ax = axs[2]
    w2 = R.get("windows2", {})
    for d, col in (("reset", C_A), ("set", C_B)):
        if d not in w2:
            continue
        z = [r["dz"] for r in w2[d]]
        ax.plot(z, [r["ext_ms"] for r in w2[d]], "-o", color=col, label=f"{d}: extend window")
        ax.plot(z, [r["ret_ms"] for r in w2[d]], "--s", color=col, label=f"{d}: retract window")
    ax.set_xlabel("dz [mm]"); ax.set_ylabel("ms at 0.5 m/s"); ax.grid(alpha=0.3); ax.legend(fontsize=7)
    ax.set_title("Time the solenoid has to move the tip in / out", fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "fig5_tolerance.png", dpi=120)


if __name__ == "__main__":
    fig_display()
    fig_brick()
    fig_strokes()
    fig_tol()
