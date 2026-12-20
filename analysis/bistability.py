"""Hinge location and infill-weighted gravity bistability.

The display is vertical; the wire runs at 45 deg, so the pixel sees g/sqrt2
in its (u, w) plane, pointing along -u. A pixel is bistable when its centre
of mass (CoM) passes over the hinge between the two states: in state A the
CoM must sit behind the hinge (w < 0, torque into the A stop) and in state B,
after a +90 deg turn, it must sit in front (u > 0 in the A frame).
Both conditions hold when the CoM lies in the (+u, -w) quadrant of the A
frame; holding torque is equal in both states on the diagonal (1, -1).

Run: python analysis/bistability.py   (writes figures/ and analysis/results_bistability.json)
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely import affinity

sys.path.insert(0, str(Path(__file__).parent))
from geom import BAL_HI, BAL_LO, G, SQ2, Params, free_play, pose, rot, section, stop_bar, sweep  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

DIAG = np.array([1.0, -1.0]) / SQ2  # ballast direction in the A frame


def halfplane(c: float, phi_deg: float = -45.0, extent: float = 50) -> Polygon:
    """Region {x . n >= c} with n = (cos phi, sin phi) (hinge-centred). phi = -45 deg is the diagonal."""
    n = np.array([math.cos(math.radians(phi_deg)), math.sin(math.radians(phi_deg))])
    t = np.array([-n[1], n[0]])
    o = n * c
    DIAG = n
    pts = [o + t * extent, o + t * extent + DIAG * extent, o - t * extent + DIAG * extent, o - t * extent]
    return Polygon(pts)


def regions(p: Params):
    outer = section(p, with_bore=False)
    inner = outer.buffer(-p.perim_t, join_style=2)
    bore_ring = Point(0, 0).buffer(p.bore_d / 2 + p.perim_t, resolution=32)
    bore = Point(0, 0).buffer(p.bore_d / 2, resolution=32)
    shell = outer.difference(inner).union(bore_ring.intersection(outer)).difference(bore)
    interior = inner.difference(bore_ring)
    return outer.difference(bore), shell, interior


def mass_props(p: Params, ballast_c: float | None, d_hi: float, d_lo: float):
    """Mass (g), CoM (u, w) relative to the hinge (mm), polar inertia about hinge (g mm^2).

    ballast_c: the ballast region is interior ∩ {x . DIAG >= ballast_c}; None = no ballast.
    d_hi/d_lo: infill fraction in the ballast / remaining interior.
    The end caps (cap_t at each end) are solid over the full section.
    """
    full, shell, interior = regions(p)
    if ballast_c is None:
        bal = Polygon()
    else:
        bal = interior.intersection(halfplane(*np.atleast_1d(ballast_c)))
    rest = interior.difference(bal)
    Lmid = p.length - 2 * p.cap_t
    parts = [  # (area polygon, density fraction, length)
        (full, 1.0, 2 * p.cap_t),
        (shell, 1.0, Lmid),
        (bal, d_hi, Lmid),
        (rest, d_lo, Lmid),
    ]
    m = 0.0
    mc = np.zeros(2)
    J = 0.0
    for poly, frac, ln in parts:
        if poly.is_empty or frac == 0:
            continue
        a = poly.area
        dm = p.rho * frac * a * ln
        c = np.array(poly.centroid.coords[0])
        m += dm
        mc += dm * c
        J += dm * polar_second_moment(poly) / a  # per-area polar moment about origin
    if p.pin_d > 0:
        pm, pc = p.pin_mass, p.pin_pos
        # the pin replaces printed material of the ballast region (100 % there)
        pv = math.pi * (p.pin_d / 2) ** 2 * p.pin_len
        m += pm - p.rho * pv
        mc += (pm - p.rho * pv) * pc
        J += (pm - p.rho * pv) * float(pc @ pc)
    com = mc / m
    return m, com, J, bal


def polar_second_moment(poly) -> float:
    """∫∫ (u^2 + w^2) dA about the origin, by triangulating polygon rings."""
    from shapely.geometry import MultiPolygon
    if isinstance(poly, MultiPolygon):
        return sum(polar_second_moment(g) for g in poly.geoms)
    def ring_I(coords):
        x = np.array([c[0] for c in coords])
        y = np.array([c[1] for c in coords])
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        cr = x * y1 - x1 * y
        Ix = np.sum(cr * (y * y + y * y1 + y1 * y1)) / 12
        Iy = np.sum(cr * (x * x + x * x1 + x1 * x1)) / 12
        return Ix + Iy
    I = abs(ring_I(poly.exterior.coords))
    for r in poly.interiors:
        I -= abs(ring_I(r.coords))
    return I


def friction_torque(p: Params, m_g: float) -> float:
    """Static friction torque in N*mm: bore on wire + end-face thrust boss."""
    W = m_g * 1e-3 * G / SQ2  # N, both the radial and the axial component of the weight
    ri, ro = p.bore_d / 2, p.thrust_ro
    r_thrust = 2 / 3 * (ro ** 3 - ri ** 3) / (ro ** 2 - ri ** 2)
    return p.mu * W * (p.wire_d / 2) + p.mu * W * r_thrust


def gravity_torque(m_g: float, com_A, theta_deg) -> np.ndarray:
    """Gravity torque about the hinge (N*mm, + = CCW = towards B) at angle theta."""
    th = np.radians(np.atleast_1d(theta_deg))
    u, w = com_A
    w_th = np.sin(th) * u + np.cos(th) * w
    return m_g * 1e-3 * (G / SQ2) * w_th


def evaluate(p: Params, ballast_c, d_hi, d_lo):
    m, com, J, bal = mass_props(p, ballast_c, d_hi, d_lo)
    tf = friction_torque(p, m)
    th = np.linspace(0, 90, 901)
    tg = gravity_torque(m, com, th)
    hold_A = -tg[0]          # must be > 0 (CW into stop A)
    hold_B = tg[-1]          # must be > 0 (CCW into stop B)
    # top dead centre and dead band (where gravity cannot beat static friction)
    tdc = float(np.degrees(np.arctan2(-com[1], com[0])))  # angle where CoM is directly "up" in u
    dead = th[np.abs(tg) < tf]
    return dict(
        mass_g=m, com_u=com[0], com_w=com[1], r_com=float(np.hypot(*com)),
        J_gmm2=J, hold_A_Nmm=float(hold_A), hold_B_Nmm=float(hold_B),
        friction_Nmm=tf, tdc_deg=tdc,
        dead_band_deg=(float(dead.min()), float(dead.max())) if dead.size else None,
        hold_over_friction=float(min(hold_A, hold_B) / tf),
        bistable=bool(hold_A > tf and hold_B > tf),
    )


def best_ballast(p: Params, d_hi, d_lo):
    """Pick the ballast cut that maximises min(hold_A, hold_B)."""
    best = None
    phis = (-45.0,) if not p.cut_light else tuple(np.arange(-90.0, 0.01, 7.5))
    for phi in phis:
        for c in np.linspace(-3.0, 4.0, 29):
            r = evaluate(p, (c, phi), d_hi, d_lo)
            key = min(r["hold_A_Nmm"], r["hold_B_Nmm"])
            if best is None or key > best[0]:
                best = (key, (float(c), float(phi)), r)
    return best[1], best[2]


def sweep_metrics(p: Params):
    """Geometry figures for a hinge offset: sweep radius, face shift, row-to-row clearance."""
    sec = section(p)
    # max radius of any point during the flip
    rmax = max(math.hypot(x, y) for x, y in sec.exterior.coords)
    # visible face moves by R90(c-h) - (c-h) between states; c - h = -hinge
    d = -p.hinge
    shift = rot(d, 90) - d
    # neighbour clearance: rows j (hinge at u=0) and j+1 (u=pitch) at any pair of angles
    angs = np.linspace(0, 90, 19)
    poses0 = [pose(sec, t) for t in angs]
    poses1 = [pose(sec, t, du=p.pitch_u) for t in angs]
    clr = min(a.distance(b) for a in poses0 for b in poses1)
    # deepest point behind the hinge during the flip -> retracted finger must stay below it
    w_min = min(pose(sec, t).bounds[1] for t in np.linspace(0, 90, 91))
    w_max = max(pose(sec, t).bounds[3] for t in np.linspace(0, 90, 91))
    fp = free_play(p, stop_bar(p))
    stops_ok = (fp["row j beyond A (CW)"] is not None and fp["row j+1 beyond B (CCW)"] is not None
                and not fp["flip touches bar"])
    back_A, back_B = -p.hinge_a - p.half, p.hinge_a - p.half
    return dict(r_sweep=rmax, face_shift_u=float(shift[0]), face_shift_w=float(shift[1]),
                row_clearance=clr, w_min=w_min, w_max=w_max, front_stops_ok=stops_ok,
                stop_free_play_deg=fp, back_face_A=back_A, back_face_B=back_B)


REC_A = 0.0    # chosen hinge offset [mm]: centred
REC_PIN = 0.0  # chosen steel dowel diameter [mm]: none
CUT_SKIN = 0.9  # wall left on the cut-down (light) side [mm]

STRATS = {  # name: (ballast cut, ballast infill, rest infill, pin diameter)
    "uniform 15%": (None, 0.15, 0.15, 0.0),
    "infill ballast 100/15%": ("opt", 1.0, 0.15, 0.0),
    "infill ballast 100/0%": ("opt", 1.0, 0.0, 0.0),
}
COLS = {"uniform 15%": "#8a8f98", "infill ballast 100/15%": "#2f6fb4", "infill ballast 100/0%": "#6fa8dc",
        "infill ballast + 2 mm pin": "#d1495b", "infill ballast + 3 mm pin": "#f2a541"}


def main():
    base = replace(Params(), hinge_a=0.0, pin_d=0.0)
    a_vals = np.round(np.arange(0.0, 1.51, 0.25), 2)
    table = []
    for a in a_vals:
        p = replace(base, hinge_a=float(a))
        row = dict(hinge_a=float(a), **sweep_metrics(p))
        for name, (c, dh, dl, pin) in STRATS.items():
            pp = replace(p, pin_d=pin)
            if c == "opt":
                c_best, r = best_ballast(pp, dh, dl)
                r["ballast_c"] = list(c_best)
            else:
                r = evaluate(pp, None, dh, dl)
            row[name] = r
        table.append(row)
        print(f"a={a:4.2f} stops_ok={row['front_stops_ok']} row_clr={row['row_clearance']:.2f} "
              f"shift_w={row['face_shift_w']:.2f}  "
              + "  ".join(f"[{k}] {v['hold_over_friction']:.2f}x m={v['mass_g']:.2f}g"
                          for k, v in row.items() if isinstance(v, dict) and 'mass_g' in v))

    # sensitivity to the corner radius at the recommended hinge
    corner = []
    for reach in (5.5, 5.75, 6.0, 6.25):
        p = replace(base, corner_reach=reach, hinge_a=REC_A, pin_d=REC_PIN)
        sm = sweep_metrics(p)
        c_best, r = best_ballast(p, BAL_HI, BAL_LO)
        corner.append(dict(corner_reach=reach, corner_r=p.corner_r, **sm, hold=r["hold_A_Nmm"],
                           friction=r["friction_Nmm"]))

    # friction sensitivity: mu x thrust ring radius x hinge offset
    fric = []
    for ro in (1.3, 1.9):
        for mu in (0.2, 0.35, 0.5):
            for a in (0.0, 0.5):
                for pin in (0.0,):
                    p = replace(base, hinge_a=a, mu=mu, thrust_ro=ro, pin_d=pin)
                    _, r = best_ballast(p, BAL_HI, BAL_LO)
                    fric.append(dict(thrust_ro=ro, mu=mu, hinge_a=a, pin_d=pin, ratio=r["hold_over_friction"],
                                     dead_band_deg=r["dead_band_deg"]))
    rec_p = replace(base, hinge_a=REC_A, pin_d=REC_PIN)
    c_rec, rec = best_ballast(rec_p, BAL_HI, BAL_LO)
    rec["ballast_c"] = list(c_rec)
    # cut-down variant: only the front (+w) and +u faces are ever seen, so hollow out the light side
    cut = []
    for mu in (0.2, 0.35, 0.5):
        for p in (replace(rec_p, mu=mu), replace(rec_p, mu=mu, cut_light=True, skin_t=CUT_SKIN)):
            c_b, r = best_ballast(p, BAL_HI, BAL_LO)
            cut.append(dict(cut_light=p.cut_light, mu=mu, ballast=list(c_b), mass_g=r["mass_g"],
                            hold_A_Nmm=r["hold_A_Nmm"], hold_B_Nmm=r["hold_B_Nmm"],
                            ratio=r["hold_over_friction"]))
            print(f"cut={p.cut_light} mu={mu}: {r['hold_over_friction']:.2f}x m={r['mass_g']:.3f} g c={c_b}")
    out = dict(params=asdict(base), recommended=dict(hinge_a=REC_A, **rec, **sweep_metrics(rec_p)),
               table=table, corner_sensitivity=corner, friction_sensitivity=fric, cut_down=cut)
    (ROOT / "analysis" / "results_bistability.json").write_text(json.dumps(out, indent=1))
    plot(base, a_vals, table)


def plot(base, a_vals, table):
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.4))
    cols = {k: COLS[k] for k in STRATS}
    bad = [r["hinge_a"] for r in table if not r["front_stops_ok"]]
    ax = axs[0]
    for name, col in cols.items():
        hold = [min(r[name]["hold_A_Nmm"], r[name]["hold_B_Nmm"]) * 1e3 for r in table]
        fr = [r[name]["friction_Nmm"] * 1e3 for r in table]
        ax.plot(a_vals, hold, "-o", color=col, label=f"{name}")
        ax.plot(a_vals, fr, ":", color=col, lw=1)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("hinge offset a [mm] (hinge = centre + (-a, +a))")
    ax.set_ylabel("holding torque at stop [µN·m]  (dotted: static friction)")
    for axx in axs:
        if bad:
            axx.axvspan(min(bad) - 0.125, max(bad) + 0.125, color="#000", alpha=0.06, lw=0)
    ax.set_title("Gravity holding torque vs hinge offset")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = axs[1]
    for name, col in cols.items():
        ax.plot(a_vals, [r[name]["hold_over_friction"] for r in table], "-o", color=col, label=name)
    ax.axhline(1, color="k", lw=0.8, ls="--")
    ax.axhline(2, color="k", lw=0.5, ls=":")
    ax.set_xlabel("hinge offset a [mm]")
    ax.set_ylabel("holding torque / friction torque")
    ax.set_title("Bistability margin (>1 needed, >1.5 wanted)\nshaded: front stops impossible")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)

    ax = axs[2]
    ax.plot(a_vals, [r["face_shift_w"] for r in table], "-o", color="#2f6fb4", label="face depth shift A→B [mm]")
    ax.plot(a_vals, [r["row_clearance"] for r in table], "-o", color="#d1495b", label="worst row-to-row clearance [mm]")
    ax.plot(a_vals, [r["r_sweep"] for r in table], "-o", color="#8a8f98", label="sweep radius [mm]")
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlabel("hinge offset a [mm]")
    ax.set_title("Geometric cost of an off-centre hinge")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "bistability_vs_hinge.png", dpi=130)

    # cross-section diagram at the recommended offset
    p = replace(base, hinge_a=REC_A, pin_d=REC_PIN)
    c_best, r = best_ballast(p, BAL_HI, BAL_LO)
    full, shell, interior = regions(p)
    bal = interior.intersection(halfplane(*c_best))
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.2))
    ax = axs[0]
    draw(ax, shell, "#2f353d", 0.9)
    draw(ax, bal, "#d1495b", 0.8)
    draw(ax, interior.difference(bal), "#2f6fb4", 0.25)
    ax.plot(0, 0, "k+", ms=12)
    ax.add_patch(plt.Circle((0, 0), p.wire_d / 2, color="#999", zorder=5))
    if p.pin_d > 0:
      ax.add_patch(plt.Circle(tuple(p.pin_pos), p.pin_d / 2, color="#555", zorder=5))
      ax.annotate(f"Ø{p.pin_d:g} steel dowel", tuple(p.pin_pos), xytext=(10, -28), textcoords="offset points",
                arrowprops=dict(arrowstyle="-", lw=0.6))
    ax.plot(r["com_u"], r["com_w"], "o", color="#f2a541", ms=8, zorder=6)
    ax.annotate("CoM", (r["com_u"], r["com_w"]), xytext=(6, -12), textcoords="offset points")
    yy = -p.half - 1.6
    ax.annotate("", xy=(-3.5, yy), xytext=(-1, yy), arrowprops=dict(arrowstyle="->"))
    ax.text(-2.4, yy - 0.7, "g/√2", ha="center")
    ax.set_title(f"Section, state A, hinge offset a={p.hinge_a} mm\nred: 100% infill, blue: 0% (hollow), dark: walls")
    ax.set_xlabel("u [mm] (display plane, up-left)")
    ax.set_ylabel("w [mm] (towards viewer)")
    ax.set_aspect("equal")
    L = p.half + 2.5
    ax.set_xlim(-L, L); ax.set_ylim(-L, L)
    ax.grid(alpha=0.3)

    ax = axs[1]
    sec = section(p)
    for t, col in ((0, "#2f6fb4"), (45, "#bbbbbb"), (90, "#d1495b")):
        draw(ax, pose(sec, t), col, 0.35 if t != 45 else 0.2)
        draw(ax, pose(sec, t, du=p.pitch_u), col, 0.35 if t != 45 else 0.2)
    ax.set_title("Rows j and j+1: A (blue), mid-flip (grey), B (red)")
    ax.set_aspect("equal")
    ax.set_xlim(-p.half - 3, p.pitch_u + p.half + 3); ax.set_ylim(-p.half - 3, p.half + 3)
    ax.set_xlabel("u [mm]")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "section_ballast.png", dpi=130)

    # the cut-down variant next to the full brick
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 5.2))
    for ax, pp, ttl in ((axs[0], p, "Full brick"),
                        (axs[1], replace(p, cut_light=True, skin_t=CUT_SKIN), "Cut-down back faces")):
        c_b, rr = best_ballast(pp, BAL_HI, BAL_LO)
        full, shell, interior = regions(pp)
        bal = interior.intersection(halfplane(*c_b))
        draw(ax, shell, "#2f353d", 0.9)
        draw(ax, bal, "#d1495b", 0.8)
        draw(ax, interior.difference(bal), "#2f6fb4", 0.25)
        ax.add_patch(plt.Circle((0, 0), pp.wire_d / 2, color="#999", zorder=5))
        ax.plot(rr["com_u"], rr["com_w"], "o", color="#f2a541", ms=8, zorder=6)
        ax.set_title(f"{ttl}: {rr['mass_g']:.2f} g, hold/friction {rr['hold_over_friction']:.2f}x "
                     f"(mu={pp.mu})", fontsize=10)
        ax.set_aspect("equal")
        L = pp.half + 1.5
        ax.set_xlim(-L, L); ax.set_ylim(-L, L)
        ax.set_xlabel("u [mm]  (+u face = visible in state B)")
        ax.grid(alpha=0.3)
    axs[0].set_ylabel("w [mm]  (+w face = visible in state A)")
    fig.suptitle("Red: 100 % infill ballast, blue: 0 %, dark: walls. Orange dot: centre of mass.", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "section_cutdown.png", dpi=130)


def draw(ax, geom, color, alpha):
    from shapely.geometry import MultiPolygon
    geoms = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    for g in geoms:
        if g.is_empty:
            continue
        x, y = g.exterior.xy
        ax.fill(x, y, color=color, alpha=alpha, lw=0)
        ax.plot(x, y, color=color, lw=0.8)
        for r in g.interiors:
            x, y = r.xy
            ax.fill(x, y, color="white", lw=0)
            ax.plot(x, y, color=color, lw=0.8)


if __name__ == "__main__":
    main()
