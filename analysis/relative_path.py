"""Why the finger/brick contact is a planar problem (for a prismatic brick), shown with the simulated
reset stroke: the tip's path seen from the ROTATING brick is a 3-D curve, but the brick is the same
section at every s and only turns about the s axis, so the curve's projection onto the section
plane carries all the contact geometry.

Writes figures/relative_path.png.
"""
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import actuation as act
from geom import section

ROOT = Path(__file__).resolve().parent.parent
P = act.P
H = P.half
GAP_C = H + P.gap / 2


def main():
    tr = []
    w_ext = act.TIP_TOP - P.finger_r
    sec = section(P, with_bore=False)
    w_min = min(act.pose(sec, t).bounds[1] for t in act.THETAS)
    act.run_stroke(act.Pixel(P), 90.0, GAP_C, GAP_C - 7.0, w_ext, w_min - P.finger_r - 0.5, trace=tr)
    tr = np.array(tr)  # u, w, theta (display/row frame, tip centre)
    u, w, th = tr[:, 0], tr[:, 1], np.radians(tr[:, 2])
    s = P.length / 2 + (GAP_C - u)          # carriage path: s grows as fast as u falls (e = 0 here)
    # tip centre in the brick's own frame: undo the brick's rotation about the s axis
    ub = np.cos(-th) * u - np.sin(-th) * w
    wb = np.sin(-th) * u + np.cos(-th) * w

    fig = plt.figure(figsize=(15, 5.6))
    # (1) row frame: the tip goes in a straight line; the brick turns
    ax = fig.add_subplot(1, 3, 1)
    for t, a in ((90, 0.25), (60, 0.25), (30, 0.25), (0, 0.6)):
        q = act.pose(sec, t)
        x, y = q.exterior.xy
        ax.fill(x, y, color="#f6c85f", alpha=a, ec="#8a6d1f", lw=0.6)
    ax.plot(u, w, color="#2a9d8f", lw=2)
    ax.annotate("tip (moves in u,\nand along s, out of the page)", (u[0], w[0]), xytext=(1.5, -9.5), fontsize=9,
                arrowprops=dict(arrowstyle="-", lw=0.6))
    ax.set_aspect("equal"); ax.set_xlim(-8, 9); ax.set_ylim(-11, 8)
    ax.set_xlabel("u [mm]"); ax.set_ylabel("w [mm]")
    ax.set_title("1. Row frame (fixed): the brick turns 90 -> 0 deg,\nthe tip runs straight in u (and in s)", fontsize=10)

    # (2) brick frame, 3-D: the relative path is a space curve (it turns AND slides along s)
    ax = fig.add_subplot(1, 3, 2, projection="3d")
    x, y = sec.exterior.xy
    for sv in (0.0, P.length):
        ax.plot([sv] * len(x), x, y, color="#8a6d1f", lw=0.8)
    for k in range(0, len(x), max(1, len(x) // 12)):
        ax.plot([0, P.length], [x[k]] * 2, [y[k]] * 2, color="#8a6d1f", lw=0.4, alpha=0.6)
    ax.plot(s, ub, wb, color="#2a9d8f", lw=2.2, label="tip path relative to the brick")
    ax.plot([P.length + 6] * len(s), ub, wb, color="#d1495b", lw=1.4, ls="--", label="its projection on a section")
    for i in range(0, len(s), max(1, len(s) // 8)):
        ax.plot([s[i], P.length + 6], [ub[i]] * 2, [wb[i]] * 2, color="#d1495b", lw=0.4, alpha=0.5)
    ax.set_xlabel("s along wire"); ax.set_ylabel("u (brick)"); ax.set_zlabel("w (brick)")
    ax.view_init(elev=18, azim=-58)
    ax.set_title("2. Brick frame (turns with the brick): the tip's path\nis a 3-D curve, turning AND sliding along s",
                 fontsize=10)
    ax.legend(fontsize=8, loc="upper left")

    # (3) brick frame, section: projection + outline = the whole contact problem
    ax = fig.add_subplot(1, 3, 3)
    ax.fill(x, y, color="#f6c85f", alpha=0.6, ec="#8a6d1f")
    ax.plot(ub, wb, color="#d1495b", lw=2)
    for i in range(0, len(ub), max(1, len(ub) // 14)):
        ax.add_patch(plt.Circle((ub[i], wb[i]), P.finger_r, fill=False, color="#2a9d8f", lw=0.8))
    ax.set_aspect("equal"); ax.set_xlim(-8, 9); ax.set_ylim(-11, 8)
    ax.set_xlabel("u (brick frame) [mm]"); ax.set_ylabel("w (brick frame) [mm]")
    ax.set_title("3. The same path projected on the section: the tip\nrolls round the outline. s drops out because\n"
                 "the section is the same at every s", fontsize=10)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / "relative_path.png", dpi=130)


if __name__ == "__main__":
    main()
