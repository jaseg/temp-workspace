"""Display-frame explainer: how a horizontal carriage path crosses the 45-degree brick rows.

Writes figures/display_frame.png.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon, FancyArrowPatch

from geom import Params, su_to_xy, SQ2

FIG = Path(__file__).resolve().parent.parent / "figures"
P = Params()
GAP_C = P.half + P.gap / 2  # gap centre, relative to a row's wire (6 mm)

# reset: carriage moving right, the finger enters in the gap above the row (u=+6) and runs to u=-1
# set:   carriage moving left, the finger enters in the gap below the row (u=-6) and runs to u=+1.5
RESET = (GAP_C, -1.0)
BOX = dict(fc="white", ec="none", alpha=0.85, pad=1.5)
SET = (-GAP_C, 1.5)


def rect_su(s0, u0, ls, lu):
    pts = [(s0 - ls / 2, u0 - lu / 2), (s0 + ls / 2, u0 - lu / 2), (s0 + ls / 2, u0 + lu / 2), (s0 - ls / 2, u0 + lu / 2)]
    return np.column_stack(su_to_xy(*np.array(pts).T))


def main():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(15, 7.6), gridspec_kw=dict(width_ratios=[1.45, 1]))

    # ---------------- left: the display face
    rng = np.random.default_rng(3)
    for j in range(-8, 9):
        u = j * P.pitch_u
        for i in range(-8, 9):
            s_c = i * P.pitch_s + (P.pitch_s / 2) * (j % 2)
            state_b = rng.random() < 0.35
            ax.add_patch(Polygon(rect_su(s_c, u, P.length, P.width), closed=True,
                                 fc="#3b6fb6" if state_b else "#f2f0ea", ec="#555", lw=0.6))
        x, y = su_to_xy(np.array([-200.0, 200.0]), np.full(2, u))
        ax.plot(x, y, color="#999", lw=0.6, ls=(0, (4, 3)), zorder=0)

    # the carriage path for one finger: a horizontal line y = Y
    Y = 33.0
    ax.axhline(Y, color="#2a9d8f", lw=1.2, ls="--", zorder=3)
    ax.text(-58, Y + 2, "finger path (carriage moves horizontally)", color="#1f7a6f", fontsize=9, bbox=BOX)
    for j in range(-2, 3):
        u_row = j * P.pitch_u
        for (u0, u1), col, dy in ((RESET, "#d1495b", 1.1), (SET, "#edae49", -1.1)):
            # along y = Y: s + u = sqrt2*Y, so u fixes x
            x0 = (SQ2 * Y - 2 * (u_row + u0)) / SQ2
            x1 = (SQ2 * Y - 2 * (u_row + u1)) / SQ2
            ax.plot([x0, x1], [Y + dy, Y + dy], color=col, lw=4, solid_capstyle="butt", zorder=4)
        xc = (SQ2 * Y - 2 * u_row) / SQ2
        ax.plot([xc], [Y], "o", ms=3.5, color="k", zorder=5)
    ax.annotate("", xy=(52, Y + 7), xytext=(30, Y + 7),
                arrowprops=dict(arrowstyle="-|>", color="#d1495b", lw=1.6))
    ax.text(30, Y + 9, "reset stroke (moving right)", color="#d1495b", fontsize=9, bbox=BOX)
    ax.annotate("", xy=(-30, Y - 7), xytext=(-8, Y - 7),
                arrowprops=dict(arrowstyle="-|>", color="#c98a1a", lw=1.6))
    ax.text(-52, Y - 11.5, "set stroke (moving left)", color="#c98a1a", fontsize=9, bbox=BOX)

    # axes glyph
    o = np.array([-55.0, -45.0])
    for v, lab in (((1, 1), "s (along wire)"), ((-1, 1), "u (across row)")):
        d = np.array(v) / SQ2 * 14
        ax.add_patch(FancyArrowPatch(o, o + d, arrowstyle="-|>", mutation_scale=12, color="k"))
        ax.text(*(o + d * 1.15), lab, fontsize=9, ha="center")
    ax.text(o[0] - 2, o[1] - 6, "w = out of the page", fontsize=9, bbox=BOX)

    ax.set_xlim(-65, 75)
    ax.set_ylim(-55, 85)
    ax.set_aspect("equal")
    ax.set_title("Display face. Bricks 20 x 10 mm at 45 deg, 2 mm gaps, rows offset by half a brick.\n"
                 "Black dots: where the finger path crosses a wire. Red/orange bars: where the finger is up.",
                 fontsize=10)
    ax.set_xlabel("x (mm, carriage direction)")
    ax.set_ylabel("y (mm)")

    # ---------------- right: the same path in the row frame (s, u)
    for k in (-1, 0, 1):
        u = k * P.pitch_u
        for i in (-1, 0, 1):
            s = i * P.pitch_s + (P.pitch_s / 2) * (k % 2)
            bx.add_patch(Polygon([(s - 10, u - 5), (s + 10, u - 5), (s + 10, u + 5), (s - 10, u + 5)],
                                 closed=True, fc="#f6c85f" if (k, i) == (0, 0) else "#e6e3da", ec="#555", lw=0.7))
        bx.plot([-40, 40], [u, u], color="#999", lw=0.6, ls=(0, (4, 3)))
    # path: s + u = const (here: crosses the target wire at s = e = 0)
    e = 0.0
    uu = np.array([16, -16])
    bx.plot(e - uu, uu, color="#2a9d8f", lw=1.2, ls="--")
    (u0, u1) = RESET
    bx.plot([e - u0, e - u1], [u0 + 0.0, u1 + 0.0], color="#d1495b", lw=5, solid_capstyle="butt")
    (u0, u1) = SET
    bx.plot([e - u0, e - u1], [u0, u1], color="#edae49", lw=5, solid_capstyle="butt", alpha=0.9)
    # delta-s = delta-u triangle
    a, b = e - 8, 8
    bx.plot([a, a + 4, a + 4], [b, b, b - 4], color="k", lw=0.9)
    bx.text(a + 2, b + 0.6, "Δs", ha="center", fontsize=9, bbox=BOX)
    bx.text(a + 4.5, b - 2, "Δu", va="center", fontsize=9, bbox=BOX)
    bx.text(e - 15, 13.5, "Δs = −Δu: the finger slides along the brick\nexactly as fast as it moves across it",
            fontsize=9, bbox=BOX)
    bx.annotate("e = crossing offset\n(shifts 1 mm per row)", xy=(e, 0), xytext=(e + 7, -9.5), fontsize=9,
                arrowprops=dict(arrowstyle="-", color="k", lw=0.8))
    bx.plot([e], [0], "o", color="k", ms=4)
    bx.text(-31, GAP_C, "gap above", fontsize=8, va="center", color="#555")
    bx.text(-31, -GAP_C, "gap below", fontsize=8, va="center", color="#555")
    bx.set_xlim(-32, 32)
    bx.set_ylim(-17, 17)
    bx.set_aspect("equal")
    bx.set_xlabel("s, along the wire (mm)")
    bx.set_ylabel("u, across the row (mm)")
    bx.set_title("The same path seen from the row frame (looking at the front face).\n"
                 "Red: reset contact stretch (u +6 → −1). Orange: set (u −6 → +1.5).", fontsize=10)

    fig.tight_layout()
    fig.savefig(FIG / "display_frame.png", dpi=130)


if __name__ == "__main__":
    main()
