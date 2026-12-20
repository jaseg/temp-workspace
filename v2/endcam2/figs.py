"""Figures for the clean end cam. Run after analysis.py: /root/venv/bin/python v2/endcam2/figs.py"""
from __future__ import annotations

import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Polygon as MPoly, Rectangle, FancyArrowPatch  # noqa: E402
from shapely import affinity  # noqa: E402

from cam2 import HERE, PP, SQ2, base_section, section, swap, theta_set  # noqa: E402
from sections import HOLE  # noqa: E402

INK = "#1d2430"
BRICK = "#e9e4d8"
EDGE = "#4a4f57"
CAM = "#1240e0"
PIN = "#d4502a"
FRONT = "#f2b134"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#9aa0a6"})


def fill(ax, g, **kw):
    for gg in getattr(g, "geoms", [g]):
        if gg.is_empty or gg.geom_type != "Polygon":
            continue
        ax.add_patch(MPoly(np.array(gg.exterior.coords), closed=True, **kw))
        for r in gg.interiors:
            ax.add_patch(MPoly(np.array(r.coords), closed=True, fc="white", ec=kw.get("ec", "none"), lw=kw.get("lw", 0)))


def visible_edges(ax, th):
    """Mark the two visible faces (+w' front in A, +u' front in B) in orange, wherever they are."""
    for (a, b) in (((-2.56, 4.0), (4.0, 4.0)), ((4.0, -2.56), (4.0, 4.0))):
        p = affinity.rotate(__import__("shapely.geometry", fromlist=["LineString"]).LineString([a, b]), math.degrees(th), origin=(0, 0))
        x, y = p.xy
        ax.plot(x, y, color=FRONT, lw=2.4, solid_capstyle="butt", zorder=5)


def frame(ax, u, th, end="top", title=""):
    """Row-frame view along the wire at the slice through the pin centre. Viewer at the top (+w), carriage below."""
    if end == "top":
        s_c = PP.e_t - u
        g = section(s_c)
        gb = base_section(s_c).difference(HOLE)
    else:
        s_c = -PP.e_t - u
        g = section(s_c)
        gb = base_section(s_c).difference(HOLE)
    g = affinity.rotate(g, math.degrees(th), origin=(0, 0))
    gb = affinity.rotate(gb, math.degrees(th), origin=(0, 0))
    fill(ax, g, fc=BRICK, ec=EDGE, lw=0.8, zorder=2)
    cam = g.difference(gb)
    fill(ax, cam, fc="#c9d4f7", ec="none", zorder=3)
    from cam2 import env_poly
    if (end == "top" and PP.s_clip <= s_c <= 8) or (end != "top" and -8 <= s_c <= -PP.s_clip):
        envp = affinity.rotate(env_poly() if end == "top" else swap(env_poly()), math.degrees(th), origin=(0, 0))
        x, y = envp.exterior.xy
        ax.plot(x, y, color=CAM, lw=0.7, ls=(0, (2, 2)), zorder=4)
    visible_edges(ax, th)
    ax.add_patch(plt.Circle((0, 0), 0.75, fc="#9aa0a6", ec="none", zorder=4))
    # neighbour rows (their outline at u = +-10 is outside the window: show the row band edges)
    for uu in (-5.0, 5.0):
        ax.axvline(uu, color="#c3c7cc", lw=0.6, ls=(0, (3, 3)), zorder=0)
    # pin and lever
    r = PP.r_pin
    ax.add_patch(Rectangle((u - r, -9.0), 2 * r, 9.0 + PP.w_t, fc=PIN, ec="none", alpha=0.85, zorder=6))
    ax.add_patch(Rectangle((u - 2.6, -9.6), 5.2, 9.6 + PP.w_t - 2.2, fc="#8a9099", ec="none", zorder=6))
    ax.set_xlim(-6.2, 6.2); ax.set_ylim(-8.4, 5.6)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(title, fontsize=8.5, color=INK)


def fig_strip():
    us_set = [-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.5]
    rows = [
        ("SET, brick starts in A (top end; carriage moving right to left, finger moves to +u)", "top",
         lambda u: float(theta_set(u)), us_set),
        ("SET, brick already in B: the pin only slides along the bypass groove, the brick does not move", "top",
         lambda u: math.pi / 2, us_set),
        ("RESET, brick starts in B (bottom end; carriage moving left to right, finger moves to -u)", "bot",
         lambda u: math.pi / 2 - float(theta_set(-u)), [-x for x in us_set]),
    ]
    fig = plt.figure(figsize=(14.0, 8.9))
    gs = fig.add_gridspec(3, 7, left=0.01, right=0.99, top=0.93, bottom=0.06, hspace=0.42, wspace=0.06)
    for k, (lab, end, thf, us) in enumerate(rows):
        for i, u in enumerate(us):
            ax = fig.add_subplot(gs[k, i])
            if i == 0:
                y = ax.get_position().y1 + 0.032
            th = thf(u)
            frame(ax, u, th, end, f"finger u = {u:+.1f} mm, brick {math.degrees(th):.0f}°")
        fig.text(0.012, y, lab, fontsize=10.5, color=INK, fontweight="bold", ha="left", va="bottom")
    fig.text(0.5, 0.008, "Each panel looks along the wire at the slice through the pin centre (row frame, hinge in the middle). "
             "Viewer above, carriage below.\nBeige: brick; blue: cam block (dashed: block before the groove is cut); "
             "orange: the two visible faces; red: pin; grey: lever.", ha="center", fontsize=8.8, color="#555")
    fig.savefig(HERE / "fig2_stroke_strip.png", dpi=150)
    plt.close(fig)


def fig_layout():
    """Front view of a patch of the display: bricks, and the two finger lines with the end each one meets."""
    from geom2 import E_S, E_U
    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    pitch_s = 20.0
    L, Wd = 16.0, 8.0
    for j in range(-8, 9):
        for i in range(-8, 9):
            s0 = i * pitch_s + (pitch_s / 2) * (j % 2)
            c = s0 * E_S + (j * 10.0) * E_U
            corners = []
            for a, b in ((-L / 2, -Wd / 2), (L / 2, -Wd / 2), (L / 2, Wd / 2), (-L / 2, Wd / 2)):
                p = c + a * E_S + b * E_U
                corners.append((p[0], p[2]))
            ax.add_patch(MPoly(corners, closed=True, fc=BRICK, ec=EDGE, lw=0.7, clip_on=True))
            for se, col in ((L / 2, CAM), (-L / 2, "#2a9d6f")):
                q = [c + (se - math.copysign(3.5, se)) * E_S + b * E_U for b in (-Wd / 2, Wd / 2)]
                q += [c + se * E_S + b * E_U for b in (Wd / 2, -Wd / 2)]
                ax.add_patch(MPoly([(p[0], p[2]) for p in q], closed=True, fc=col, alpha=0.35, ec="none"))
    ax.text(58, -38, "blue: top-end cam (set)   green: bottom-end cam (reset)", ha="right", fontsize=8,
            bbox=dict(fc="white", ec="none", alpha=0.85))
    # finger lines: horizontal Z with sqrt2 Z = e (mod 20)
    for e, col, lab in ((PP.e_t, CAM, "SET finger: meets every top end at e = +4.5 (pass right to left)"),
                        (-PP.e_t, "#2a9d6f", "RESET finger: meets every bottom end at e = -4.5 (pass left to right)")):
        z = e / SQ2
        ax.axhline(z, color=col, lw=1.6)
        ax.text(-58, z + 0.8, lab, color=col, fontsize=8.5, va="bottom", bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
    ax.annotate("", xy=(-25, 7.8), xytext=(-5, 7.8), arrowprops=dict(arrowstyle="-|>", color=CAM, lw=1.6))
    ax.annotate("", xy=(5, -7.8), xytext=(25, -7.8), arrowprops=dict(arrowstyle="<|-", color="#2a9d6f", lw=1.6))
    ax.set_xlim(-60, 60); ax.set_ylim(-40, 40); ax.set_aspect("equal")
    ax.set_xlabel("X (mm), carriage travel"); ax.set_ylabel("Z (mm)")
    ax.set_title("Zero-drift layout (16x8x8, 4 mm end gaps): one set and one reset finger per 14.1 mm of height", fontsize=10)
    fig.tight_layout(); fig.savefig(HERE / "fig1_layout.png", dpi=150); plt.close(fig)


def fig_law():
    res = json.loads((HERE / "results.json").read_text())
    g = res["guidance"]["set_from_A"]
    u = np.array([r["u"] for r in g]); th = np.array([r["theta_deg"] for r in g])
    pm = np.array([r["play_minus"] for r in g]); pp = np.array([r["play_plus"] for r in g])
    pp = np.minimum(pp, 25); pm = np.minimum(pm, 25)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 4.0), gridspec_kw=dict(width_ratios=[1.1, 1]))
    uu = np.linspace(-5, 4, 400)
    a1.fill_between(u, np.clip(th - pm, 0, 90), np.clip(th + pp, 0, 90), color=CAM, alpha=0.15, lw=0,
                    label="angles the groove lets the brick take (pin nominal)")
    a1.plot(uu, np.degrees(theta_set(uu)), color=CAM, lw=2, label="motion law (cycloidal)")
    a1.axvspan(PP.u_a, PP.u_b, color="#f4f4f4", zorder=0)
    a1.set_xlabel("finger position u across the row (mm); X travel = u x 1.41")
    a1.set_ylabel("brick angle (deg), 0 = A, 90 = B")
    a1.set_title("SET stroke, brick starting in A", fontsize=10)
    a1.legend(loc="upper left", fontsize=8, frameon=False); a1.set_ylim(-5, 100)
    tm = res["timing"]; dv = res["drive"]
    per = tm["row_period_ms"]
    a2.set_xlim(0, per); a2.set_ylim(0, 4)
    # timeline of one row period, measured from the moment the previous row's turn ends
    t_ext0 = 0.0; t_ext1 = tm["extend_window"]["ms"]
    t_turn0 = (PP.u_a - (PP.u_b - 10.0)) * SQ2 / 500 * 1e3
    a2.barh(3, t_ext1 - t_ext0, left=t_ext0, color="#2a9d6f", alpha=0.6)
    a2.text(t_ext0 + 0.3, 3, f"extend window {t_ext1:.1f} ms", va="center", fontsize=8.5)
    a2.barh(2, dv["turn_ms"], left=t_turn0, color=CAM, alpha=0.6)
    a2.text(t_turn0 + 0.3, 2, f"turn {dv['turn_ms']:.1f} ms", va="center", fontsize=8.5, color="white")
    a2.barh(1, 6.5, left=t_ext1 - 6.5, color="#8a9099", alpha=0.5)
    a2.text(0.3, 1, f"24 V lever engage 6.5 ms,\nlatest start ({t_ext1 - 6.5:.1f} ms of slack)", va="center", fontsize=8.5)
    a2.barh(0.2, per, left=0, color="#eee")
    a2.set_yticks([]); a2.set_xlabel(f"time within one row period ({per:.1f} ms at 0.5 m/s), from the end of the previous turn")
    a2.set_title("Timing per row at 0.5 m/s (retract window is the same length)", fontsize=10)
    fig.tight_layout(); fig.savefig(HERE / "fig4_law_timing.png", dpi=150); plt.close(fig)


def fig_sections():
    """Body-frame sections along the top end, groove clearly marked: brick in state A orientation."""
    ss = [7.6, 6.6, 5.6, 4.5, 3.4, 2.4, 1.4]
    fig, axs = plt.subplots(1, len(ss), figsize=(13.5, 2.9))
    for ax, s in zip(axs, ss):
        g = section(s); gb = base_section(s).difference(HOLE)
        fill(ax, gb, fc="#f3f1ec", ec="#c9c4b8", lw=0.5, zorder=1)
        fill(ax, g, fc=BRICK, ec=EDGE, lw=0.8, zorder=2)
        fill(ax, g.difference(gb), fc="#c9d4f7", ec="none", zorder=3)
        visible_edges(ax, 0.0)
        u = PP.e_t - s
        ax.set_title(f"s = {s:+.1f}\n(pin centre here at finger u = {u:+.1f})", fontsize=8)
        ax.set_xlim(-5.5, 4.8); ax.set_ylim(-5.5, 4.8); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        ax.axhline(0, color="#ddd", lw=0.5, zorder=0); ax.axvline(0, color="#ddd", lw=0.5, zorder=0)
    fig.suptitle("Top end, cut square to the wire (brick frame, drawn in state A: front up, back down). "
                 "Blue tint: cam block; white bite: the groove", fontsize=9.5)
    fig.tight_layout(); fig.savefig(HERE / "fig3_sections.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    fig_layout()
    fig_strip()
    fig_sections()
    fig_law()
    print("figures written")
