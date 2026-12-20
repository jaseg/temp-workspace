"""Half-brick sections for the 16x8x8 brick (2 mm gaps), mass properties and gravity hold.

Conventions from v2/geom2.py: section in the (u, w) plane of the row frame, hinge (wire centre) at the
origin, state A (theta = 0, +w face shows); B = turned +90 deg about +s (the +u face shows).
Gravity in the (u, w) plane: g/sqrt2 along -u; along the wire g/sqrt2 along -s.

Run: /root/venv/bin/python v2/brick/sections.py  -> v2/brick/results_sections.json, fig_sections.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geom2 import L0, SQ2  # noqa: E402

G = 9.81
RHO = 1.24e-3            # g/mm^3 PLA
H = L0.half              # 4
LEN = L0.length          # 16
REACH = L0.corner_reach  # 4.75: the two non-visible corners are cut by the hinge-centred circle of this radius
T = 0.9                  # wall: 2 perimeters of 0.45 mm
BORE = 1.6               # effective bore (printed 1.7-1.75, reamed 1.6) on 1.5 wire
HUB_R = BORE / 2 + T     # 1.7
CAP_BOT = 1.4            # bottom end cap (carries the detent pockets, 0.6 deep)
CAP_TOP = 0.8
R_BORE_FRIC = 0.8        # radial friction radius (bore on wire)
R_THRUST = 1.15          # plain thrust boss ri 0.85 / ro 1.4 (no detent)
MUS = (0.2, 0.35, 0.5)


def poly_I(poly) -> float:
    """∫∫ (u^2 + w^2) dA about the origin."""
    if poly.is_empty:
        return 0.0
    if isinstance(poly, MultiPolygon) or poly.geom_type == "GeometryCollection":
        return sum(poly_I(g) for g in poly.geoms if g.geom_type in ("Polygon", "MultiPolygon"))

    def ring(coords):
        x = np.array([c[0] for c in coords]); y = np.array([c[1] for c in coords])
        x1, y1 = np.roll(x, -1), np.roll(y, -1)
        cr = x * y1 - x1 * y
        return np.sum(cr * (y * y + y * y1 + y1 * y1)) / 12 + np.sum(cr * (x * x + x * x1 + x1 * x1)) / 12
    return abs(ring(poly.exterior.coords)) - sum(abs(ring(r.coords)) for r in poly.interiors)


DISK = Point(0, 0).buffer(REACH, resolution=128)
HUB = Point(0, 0).buffer(HUB_R, resolution=64)
HOLE = Point(0, 0).buffer(BORE / 2, resolution=64)
SQUARE = box(-H, -H, H, H)
TRI = Polygon([(H, H), (-H, H), (H, -H)])


def square_section():
    """Jan's full 8x8 brick: tangent fillets on (+u,-w) and (-u,+w) reaching REACH."""
    r = L0.corner_r
    sq = SQUARE
    for su, sw in ((1, -1), (-1, 1)):
        cu, cw = su * (H - r), sw * (H - r)
        cb = box(min(cu, cu + su * r), min(cw, cw + sw * r), max(cu, cu + su * r), max(cw, cw + sw * r))
        sq = sq.difference(cb).union(Point(cu, cw).buffer(r, resolution=64).intersection(cb))
    return sq


def tri_outer():
    # the two non-visible (acute) corners are cut by the REACH circle; the sharp visible corner (+u,+w) stays
    return TRI.intersection(DISK.union(box(0, 0, H, H))).union(HUB)


def strip_diag(t):
    """Web from the hub to the sharp (+u,+w) corner along the diagonal u = w."""
    n = np.array([1, -1]) / SQ2
    a = np.array([0, 0]); b = np.array([H, H])
    pts = [a + n * t / 2, b + n * t / 2, b - n * t / 2, a - n * t / 2]
    return Polygon(pts)


def visible_walls(outer):
    front = outer.intersection(box(-10, H - T, 10, H))
    side = outer.intersection(box(H - T, -10, H, 10))
    return front, side


def ballast_quadrant():
    return box(0, -H, H, 0).intersection(DISK)


# ------------------------------------------------------------------ designs
# each design: list of (polygon, infill fraction) for the mid length, cap polygon (solid) and cap lengths
def designs():
    out = {}
    sq = square_section()
    sq_in = sq.buffer(-T, join_style=2)
    hub_sq = HUB.intersection(sq)
    # v1-style reference: full 8x8, 100 % below the (1,-1) diagonal, 0 % above
    below = Polygon([(-20, -20 - 1e-9), (20, 20 - 1e-9), (20, -20)])  # u - w >= 0 half (contains (+u,-w))
    inter = sq_in.difference(hub_sq)
    out["S0 square 8x8, 15% infill"] = dict(
        parts=[(sq.difference(sq_in).union(hub_sq), 1.0), (inter, 0.15)], cap=sq, caps=(0.6, 0.6), outer=sq)
    out["S0b square, ballast half 100/0%"] = dict(
        parts=[(sq.difference(sq_in).union(hub_sq), 1.0), (inter.intersection(below), 1.0)],
        cap=sq, caps=(0.6, 0.6), outer=sq)

    to = tri_outer()
    out["S1 solid triangle"] = dict(parts=[(to, 1.0)], cap=to, caps=(0.0, 0.0), outer=to)

    shell = to.difference(to.buffer(-T, join_style=2)).union(HUB)
    out["S2 hollow triangle"] = dict(parts=[(shell, 1.0)], cap=to, caps=(CAP_BOT, CAP_TOP), outer=to)

    front, side = visible_walls(to)
    # arc ends: the short wall along each cut corner (keep, it closes the visible wall end)
    arcs = to.difference(to.buffer(-T, join_style=2)).difference(
        Polygon([(-20, 20), (20, -20), (-20, -20)]).buffer(-T * SQ2 / 2 + 1e-6)).difference(HUB)
    arcs = arcs.intersection(DISK.difference(Point(0, 0).buffer(REACH - T)))
    web = strip_diag(T).intersection(to)
    vee = unary_union([front, side, arcs, HUB, web])
    out["S3 open V (walls+hub+web)"] = dict(parts=[(vee, 1.0)], cap=to, caps=(CAP_BOT, CAP_TOP), outer=to)

    q = ballast_quadrant()
    vq = unary_union([vee, q])
    out["S4 open V + quadrant ballast"] = dict(parts=[(vq, 1.0)], cap=to.union(q), caps=(CAP_BOT, CAP_TOP),
                                               outer=to.union(q))
    # S4 without the web (lighter front, better A hold)
    vq2 = unary_union([front, side, arcs, HUB, q])
    out["S5 L walls + quadrant ballast (no web)"] = dict(parts=[(vq2, 1.0)], cap=to.union(q),
                                                         caps=(CAP_BOT, CAP_TOP), outer=to.union(q))
    return out


def mass_props(d):
    m = 0.0; mc = np.zeros(2); J = 0.0
    lmid = LEN - sum(d["caps"])
    items = [(p.difference(HOLE), f, lmid) for p, f in d["parts"]]
    for c in d["caps"]:
        if c > 0:
            items.append((d["cap"].difference(HOLE), 1.0, c))
    for poly, f, ln in items:
        if poly.is_empty or f == 0:
            continue
        a = poly.area
        dm = RHO * f * a * ln
        m += dm
        mc += dm * np.array(poly.centroid.coords[0])
        J += RHO * f * ln * poly_I(poly)
    return m, mc / m, J


def gravity_metrics(m, com):
    """Per state hold torque (N mm, + = into the stop) and ratio to static friction (plain thrust boss)."""
    W = m * 1e-3 * G / SQ2  # N, the radial and also the axial weight component
    holdA = -com[1] * W     # in A, CoM behind the hinge (w<0) turns CW into the A stop
    holdB = com[0] * W      # in B, CoM (A frame) u>0 turns CCW into the B stop
    res = dict(W_N=W, hold_A_Nmm=holdA, hold_B_Nmm=holdB)
    for mu in MUS:
        tf = mu * W * (R_BORE_FRIC + R_THRUST)
        res[f"friction_mu{mu}"] = tf
        res[f"ratio_A_mu{mu}"] = holdA / tf
        res[f"ratio_B_mu{mu}"] = holdB / tf
    return res


# ------------------------------------------------------------------ best possible gravity hold (LP)
def allowed(p, th_list=np.radians(np.arange(0, 90.1, 3))):
    """Can brick-fixed point p (state-A coords) carry material without hitting neighbours, stops or the
    front plane?  Mid-flip it must stay inside the REACH disk or the own column |u|<=4; in A and B it must
    stay in the own column and behind the front plane."""
    x, y = p
    for k, th in enumerate(th_list):
        c, s = math.cos(th), math.sin(th)
        u, w = c * x - s * y, s * x + c * y
        r = math.hypot(u, w)
        in_col = abs(u) <= H
        if not (r <= REACH or in_col):
            return False
        if k in (0, len(th_list) - 1) and not (in_col and w <= H and w >= -6.0):
            return False
    return True


def lp_best(mandatory, step=0.2):
    """Maximise d = min(CoM_u, -CoM_w) by choosing infill 0..1 in each grid cell of the allowed region."""
    from scipy.optimize import linprog
    xs = np.arange(-6, 6, step) + step / 2
    cells = []
    for x in xs:
        for y in xs:
            if Point(x, y).distance(Point(0, 0)) < BORE / 2:
                continue
            if mandatory.contains(Point(x, y)):
                continue
            if allowed((x, y)):
                cells.append((x, y))
    cells = np.array(cells)
    a = step * step
    m0 = mandatory.difference(HOLE)
    M0 = m0.area; C0 = np.array(m0.centroid.coords[0])

    def feasible(dd):
        # sum x_i a (u_i - d) + M0 (C0u - d) >= 0 ; sum x_i a (-w_i - d) + M0(-C0w - d) >= 0
        A = np.vstack([-(cells[:, 0] - dd) * a, -(-cells[:, 1] - dd) * a])
        b = np.array([M0 * (C0[0] - dd), M0 * (-C0[1] - dd)])
        r = linprog(c=np.zeros(len(cells)), A_ub=A, b_ub=b, bounds=(0, 1), method="highs")
        return r.status == 0, r.x
    lo, hi = -3.0, 3.0
    best = None
    for _ in range(30):
        mid = (lo + hi) / 2
        ok, x = feasible(mid)
        if ok:
            lo, best = mid, x
        else:
            hi = mid
    return lo, cells, best, step


def main():
    ds = designs()
    res = {}
    for name, d in ds.items():
        m, com, J = mass_props(d)
        r = dict(mass_g=m, com_u=com[0], com_w=com[1], J_gmm2=J, area_mid_mm2=sum(p.area for p, f in d["parts"]),
                 **gravity_metrics(m, com))
        res[name] = r
        print(f"{name:42s} m={m:.3f} g CoM=({com[0]:+.2f},{com[1]:+.2f}) J={J:5.1f} gmm2  "
              f"A/fr@.35={r['ratio_A_mu0.35']:+.2f}  B/fr@.35={r['ratio_B_mu0.35']:+.2f}")
    # LP bound with only the visible walls + hub mandatory
    to = tri_outer()
    front, side = visible_walls(to)
    mand = unary_union([front, side, HUB])
    dbest, cells, x, step = lp_best(mand)
    print(f"LP bound: best min(CoM_u, -CoM_w) = {dbest:.3f} mm (walls+hub mandatory, any infill elsewhere)")
    res["LP_bound"] = dict(d_best_mm=dbest, ratio_mu0_35=dbest / (0.35 * (R_BORE_FRIC + R_THRUST)))
    (HERE / "results_sections.json").write_text(json.dumps(res, indent=1, default=float))
    np.save(HERE / "lp_cells.npy", np.column_stack([cells, x]))
    plot(ds, res, cells, x, step, mand)


def plot(ds, res, cells, x, step, mand):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP, Rectangle

    names = [n for n in ds]
    fig, axs = plt.subplots(2, 4, figsize=(17, 8.6))
    axs = axs.ravel()

    def draw(ax, g, fc, alpha=1.0, ec="none", lw=0.0):
        geoms = g.geoms if hasattr(g, "geoms") else [g]
        for gg in geoms:
            if gg.geom_type != "Polygon" or gg.is_empty:
                continue
            ax.add_patch(MP(np.array(gg.exterior.coords), closed=True, fc=fc, alpha=alpha, ec=ec, lw=lw))
            for r in gg.interiors:
                ax.add_patch(MP(np.array(r.coords), closed=True, fc="white", ec="none"))

    for ax, n in zip(axs, names + ["LP"]):
        ax.add_patch(Rectangle((-H, -H), 2 * H, 2 * H, fill=False, ls=":", ec="#999", lw=0.8))
        ax.add_patch(plt.Circle((0, 0), REACH, fill=False, ls="--", ec="#bbb", lw=0.7))
        if n == "LP":
            for (cx, cy), xi in zip(cells, x):
                if xi > 0.02:
                    ax.add_patch(Rectangle((cx - step / 2, cy - step / 2), step, step, fc="#d1495b", alpha=float(xi), ec="none"))
            draw(ax, mand, "#2f353d")
            ax.set_title(f"LP bound: best gravity CoM\n min(u,-w) = {res['LP_bound']['d_best_mm']:.2f} mm", fontsize=9)
        else:
            d = ds[n]
            draw(ax, d["outer"], "#2f6fb4", 0.12)
            for p, f in d["parts"]:
                draw(ax, p, "#2f353d" if f >= 1 else "#2f6fb4", 0.85 if f >= 1 else 0.35)
            r = res[n]
            ax.plot(r["com_u"], r["com_w"], "o", color="#f2a541", ms=8, mec="k", zorder=5)
            ax.set_title(f"{n}\nm={r['mass_g']:.2f} g  J={r['J_gmm2']:.1f} g·mm²  CoM ({r['com_u']:+.2f},{r['com_w']:+.2f})\n"
                         f"hold/friction μ.35: A {r['ratio_A_mu0.35']:+.2f}  B {r['ratio_B_mu0.35']:+.2f}", fontsize=8.5)
        ax.add_patch(plt.Circle((0, 0), BORE / 2, fc="white", ec="k", lw=0.5, zorder=6))
        ax.plot([0], [0], "k+", ms=6, zorder=7)
        ax.annotate("", xy=(-5.6, -5.2), xytext=(-3.6, -5.2), arrowprops=dict(arrowstyle="->", lw=0.8))
        ax.text(-4.6, -5.8, "g/√2", fontsize=7, ha="center")
        ax.text(0, H + 0.3, "+w face (A)", fontsize=7, ha="center")
        ax.text(H + 0.2, 0, "+u face (B)", fontsize=7, rotation=90, va="center")
        ax.set_xlim(-6.2, 6.2); ax.set_ylim(-6.2, 6.2); ax.set_aspect("equal")
        ax.set_xlabel("u [mm]", fontsize=7); ax.set_ylabel("w [mm] (viewer ↑)", fontsize=7)
        ax.tick_params(labelsize=6)
    fig.suptitle("Half-brick sections (state A, hinge at origin). Gravity hold needs the CoM (orange) in the (+u,−w) quadrant.", fontsize=11)
    fig.tight_layout()
    fig.savefig(HERE / "fig_sections.png", dpi=120)


if __name__ == "__main__":
    main()
