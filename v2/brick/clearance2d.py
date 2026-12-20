"""2-D clearance checks in the (u, w) plane: recommended brick (S5) in rows j-1, j, j+1 at any pair of angles,
front stop bars, and the frame rung (which lives in the s-gaps, where the NEIGHBOUR rows have bricks).

Run: /root/venv/bin/python v2/brick/clearance2d.py -> results_clearance.json, fig_clearance.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sections import BORE, H, HUB, REACH, designs  # noqa: E402
from detent import R as NUB_R  # noqa: E402

PITCH = 10.0
BAR = dict(u0=4.05, u1=5.95, w0=3.0, w1=4.0)   # front stop bar between row j (u=0) and j+1 (u=10)
RUNG_BACK = -2.4
RUNG_CLR = 0.15
NOTCH_W = 1.35   # snap mouth of the back-opening wire notch (wire 1.5)


def brick_outline():
    d = designs()["S5 L walls + quadrant ballast (no web)"]
    return d["outer"].difference(Point(0, 0).buffer(BORE / 2, resolution=64))


def pose(p, th, du=0.0):
    return affinity.translate(affinity.rotate(p, th, origin=(0, 0)), du, 0)


def bars():
    return [box(BAR["u0"] + k * PITCH, BAR["w0"], BAR["u1"] + k * PITCH, BAR["w1"]) for k in (-2, -1, 0, 1)]


def sweep(p, du=0.0, n=91):
    return unary_union([pose(p, t, du) for t in np.linspace(0, 90, n)])


def rung(brick):
    """Rung of row j in its s-gap: must clear rows j-1 and j+1 (bricks there at any angle)."""
    band = box(-BAR["u1"], RUNG_BACK, BAR["u1"], BAR["w1"])
    keep_out = unary_union([sweep(brick, du).buffer(RUNG_CLR) for du in (-PITCH, PITCH)])
    r = band.difference(keep_out)
    notch = unary_union([Point(0, 0).buffer(0.8, resolution=48), box(-NOTCH_W / 2, RUNG_BACK - 1, NOTCH_W / 2, 0)])
    r = r.difference(notch)
    if r.geom_type == "MultiPolygon":
        r = max(r.geoms, key=lambda g: g.area)
    return r


def stop_angle(brick, du, start, sgn, obst):
    for k in np.arange(0, 10, 0.02):
        if pose(brick, start + sgn * k, du).intersects(obst):
            return float(k)
    return None


def main():
    b = brick_outline()
    bs = unary_union(bars())
    res = {}
    # pairwise adjacent-row clearance over all angle pairs
    angs = np.arange(0, 90.1, 5)
    P0 = [pose(b, t) for t in angs]
    P1 = [pose(b, t, PITCH) for t in angs]
    D = np.array([[a.distance(c) for c in P1] for a in P0])
    i, k = np.unravel_index(np.argmin(D), D.shape)
    res["row_row_min_clearance_mm"] = float(D.min())
    res["row_row_worst_angles"] = [float(angs[i]), float(angs[k])]
    res["row_row_at_0_45_90"] = {f"{a}/{c}": float(pose(b, a).distance(pose(b, c, PITCH))) for a in (0, 45, 90) for c in (0, 45, 90)}
    # bars vs bricks during the flip (excluding the intended stop contacts at 0 / 90)
    res["bar_clearance_during_flip_mm"] = float(min(pose(b, t, du).distance(bs) for t in np.arange(1, 89.1, 1) for du in (0, PITCH)))
    res["bar_clearance_at_45_mm"] = float(min(pose(b, 45, du).distance(bs) for du in (0, PITCH)))
    # where the stops act
    res["A_stop_free_play_deg"] = stop_angle(b, 0.0, 0.0, -1, bs)
    res["B_stop_free_play_deg"] = stop_angle(b, 0.0, 90.0, +1, bs)
    # radius / forward protrusion during the flip
    sw = sweep(b)
    res["sweep_w_max_mm"] = float(sw.bounds[3])
    res["sweep_w_min_mm"] = float(sw.bounds[1])
    res["sweep_u_extent_mm"] = [float(sw.bounds[0]), float(sw.bounds[2])]
    # rung
    rg = rung(b)
    res["rung_area_mm2"] = float(rg.area)
    res["rung_u_extent"] = [float(rg.bounds[0]), float(rg.bounds[2])]
    res["rung_clear_of_neighbour_sweeps_mm"] = float(min(rg.distance(sweep(b, du)) for du in (-PITCH, PITCH)))
    res["nub_inside_rung"] = bool(rg.contains(Point(0, NUB_R).buffer(0.7)))
    (HERE / "results_clearance.json").write_text(json.dumps(res, indent=1))
    for k_, v in res.items():
        print(k_, v)
    np.save(HERE / "rung_outline.npy", np.array(rg.exterior.coords))
    plot(b, bs, rg)


def plot(b, bs, rg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP

    def draw(ax, g, **kw):
        for gg in (g.geoms if hasattr(g, "geoms") else [g]):
            ax.add_patch(MP(np.array(gg.exterior.coords), closed=True, **kw))
            for r in gg.interiors:
                ax.add_patch(MP(np.array(r.coords), closed=True, fc="white", ec="none"))

    fig, axs = plt.subplots(1, 4, figsize=(19, 5.4))
    for ax, (t0, t1, t2) in zip(axs[:3], ((0, 0, 0), (45, 45, 45), (90, 0, 90))):
        for du, t in ((-PITCH, t0), (0, t1), (PITCH, t2)):
            draw(ax, sweep(b, du), fc="#2f6fb4", alpha=0.07, ec="none")
            draw(ax, pose(b, t, du), fc="#2f353d", alpha=0.9, ec="none")
            ax.add_patch(plt.Circle((du, 0), 0.75, fc="#aaa", ec="k", lw=0.4, zorder=5))
        draw(ax, bs, fc="#e07a2f", ec="none")
        ax.axhline(H, color="#999", lw=0.6, ls=":")
        ax.set_title(f"rows j-1, j, j+1 at {t0}° / {t1}° / {t2}°\n(light: full 0-90° sweep; orange: front stop bars)", fontsize=9)
        ax.set_xlim(-16, 16); ax.set_ylim(-7, 7); ax.set_aspect("equal")
        ax.set_xlabel("u [mm] (across rows)"); ax.set_ylabel("w [mm] (viewer at +w)")
        ax.text(0, 6.2, "viewer ↑  /  carriage behind ↓", ha="center", fontsize=8)
    ax = axs[3]
    for du in (-PITCH, PITCH):
        draw(ax, sweep(b, du), fc="#2f6fb4", alpha=0.15, ec="none")
        draw(ax, pose(b, 0, du), fc="#2f353d", alpha=0.6, ec="none")
    draw(ax, rg, fc="#e07a2f", alpha=0.9, ec="k", lw=0.4)
    ax.add_patch(plt.Circle((0, 0), 0.75, fc="#aaa", ec="k", lw=0.4, zorder=5))
    ax.add_patch(plt.Circle((0, NUB_R), 0.35, fc="#7b2cbf", zorder=6))
    ax.annotate("detent nub (on the +s face)", (0, NUB_R), xytext=(2.5, 5.5), fontsize=8, arrowprops=dict(arrowstyle="-", lw=0.6))
    ax.annotate("wire notch, snap-in from the back", (0, -1.5), xytext=(1.2, -5.5), fontsize=8, arrowprops=dict(arrowstyle="-", lw=0.6))
    ax.set_title("frame rung of row j (sits in row j's 2 mm s-gap,\nbeside the MIDDLE of row j±1 bricks; free back: w < -2.4)", fontsize=9)
    ax.set_xlim(-16, 16); ax.set_ylim(-7, 7); ax.set_aspect("equal")
    ax.set_xlabel("u [mm]")
    fig.tight_layout()
    fig.savefig(HERE / "fig_clearance.png", dpi=115)


if __name__ == "__main__":
    main()
