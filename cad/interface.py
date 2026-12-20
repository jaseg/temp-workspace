"""Finger / brick interface: SolidCraft model and section-view renders.

Everything is modelled in the ROW FRAME, where the brick is axis-aligned:
    X  along the hinge wire (s)
    Y  across the row, in the display plane, up-left on the display (u)
    Z  out of the display, towards the viewer (w)
The 45 deg only enters through the carriage: moving right on the display is
the direction (+1, -1, 0)/sqrt2 in this frame, so the finger tip slides
along the brick (X) exactly as fast as it moves across it (Y). The brick is
a prism along X, so the contact is fully described in the YZ section, which
is SolidCraft's "right" view.

Writes:
  cad/out/finger_interface.json / .sc / .step   the interface model (open the .sc in SolidCraft)
  figures/interface_sequence.png                 section views of a reset and a set stroke
  figures/interface_iso.png                      3-D view of the interface model
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "cad"))
from geom import SQ2, stop_bar  # noqa: E402
import actuation as act  # noqa: E402
from build_cad import CLI, Script, poly_pts  # noqa: E402

P = act.P
H = P.half
OUT = ROOT / "cad" / "out"
FIG = ROOT / "figures"
TMP = OUT / "frames"
TMP.mkdir(parents=True, exist_ok=True)

GAP_C = H + P.gap / 2                          # centre of the gap above row j (row-j frame, Y)
TIP_TOP = act.TIP_TOP
W_EXT = TIP_TOP - P.finger_r                   # tip centre, extended
SEC = act.section(P, with_bore=False)
W_MIN = min(act.pose(SEC, t).bounds[1] for t in act.THETAS)
W_RET = W_MIN - P.finger_r - 0.5               # tip centre, retracted
NOSE_TOP = W_RET - P.finger_r - 0.3
X_F = P.length / 2                             # finger crossing point along the brick, for the pictures


def brick(s: Script, name, y_hinge, theta=0.0, color="#f2efe6"):
    """Jan's brick: 10 x 10 section, R 2.59 corners at (+Y,-Z) and (-Y,+Z), bore 1.55, 20 long."""
    s("sketch.create", plane="YZ", name=f"{name}Sec")
    s("sketch.rectangle.two_point", p0=[y_hinge - H, -H], p1=[y_hinge + H, H])
    s("sketch.finish")
    s("solid.extrude", distance=P.length, name=f"{name}Block", body_name=name)
    s("solid.fillet", edges=[[P.length / 2, y_hinge + H, -H], [P.length / 2, y_hinge - H, H]],
      radius=round(P.corner_r, 4), name=f"{name}Rounds")
    s("solid.cylinder", diameter=P.bore_d, height=P.length + 2, base=[-1, y_hinge, 0], axis="X",
      operation="cut", targets=[name], name=f"{name}Bore")
    if theta:
        # flip about the wire: right-hand turn about +X takes +Y (u) towards +Z (w)
        s("solid.move", bodies=[name], axis=[1, 0, 0], origin=[0, y_hinge, 0], angle=f"{theta} deg",
          name=f"{name}Turn")
    s("appearance.assign", bodies=[name], color=color)


def finger(s: Script, name, y, w_centre, x=X_F, color="#2a9d8f"):
    """Ø1.0 pin with a domed end; tip centre at (x, y, w_centre)."""
    s("solid.cylinder", diameter=2 * P.finger_r, height=w_centre - (NOSE_TOP - 6), base=[x, y, NOSE_TOP - 6],
      axis="Z", operation="new", body_name=name, name=f"{name}Pin")
    s("solid.sphere", radius=P.finger_r, center=[x, y, w_centre], operation="join", targets=[name],
      name=f"{name}Dome")
    s("appearance.assign", bodies=[name], color=color)


def nose(s: Script, y, x=X_F):
    """Finger guide on the carriage; its top stays below the retracted tip."""
    s("solid.cylinder", diameter=3.0, height=5.0, base=[x, y, NOSE_TOP - 5.0], axis="Z", operation="new",
      body_name="GuideNose", name="GuideNose")
    s("solid.cylinder", diameter=2 * P.finger_r + 0.1, height=7.0, base=[x, y, NOSE_TOP - 6.0], axis="Z",
      operation="cut", targets=["GuideNose"], name="GuideBore")
    s("appearance.assign", bodies=["GuideNose"], color="#5b6573")


def bars(s: Script, rows=(-1, 0, 1)):
    pts = poly_pts(stop_bar(P))
    for j in rows:  # bar in the gap above row j
        s.sketch_poly(f"Bar{j + 1}Sec", [[x + j * P.pitch_u, y] for x, y in pts], offset=-1.0)
        s("solid.extrude", distance=P.length + 2, name=f"Bar{j + 1}", body_name=f"Bar{j + 1}")
        s("appearance.assign", bodies=[f"Bar{j + 1}"], color="#2f353d")


def wires(s: Script, rows=(-1, 0, 1)):
    for j in rows:
        nm = f"Wire{j + 1}"
        s("solid.cylinder", diameter=P.wire_d, height=P.length + 4, base=[-2, j * P.pitch_u, 0], axis="X",
          operation="new", body_name=nm, name=nm)
        s("appearance.assign", bodies=[nm], color="#9aa1a9")


def frame_design(theta_j, tip_u, tip_w, show_nose=True):
    s = Script()
    brick(s, "BrickBelow", -P.pitch_u, 0.0, color="#d9d6cc")
    brick(s, "Brick", 0.0, theta_j, color="#f6c85f")
    brick(s, "BrickAbove", P.pitch_u, 0.0, color="#d9d6cc")
    bars(s)
    wires(s)
    finger(s, "Finger", tip_u, tip_w)
    if show_nose:
        nose(s, tip_u)
    return s


def run(args):
    r = subprocess.run(CLI + args, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit(r.returncode)


def render(s: Script, path, view="right", w=900, h=760, camera=None):
    js = TMP / (Path(path).stem + ".json")
    s.save(js)
    args = ["snapshot", str(js), "--out", str(path), "--width", str(w), "--height", str(h), "--no-grid",
            "--no-axes"]
    args += ["--camera", json.dumps(camera)] if camera else ["--view", view]
    run(args)


def key_frames(start, u0, u1):
    tr = []
    act.run_stroke(act.Pixel(P), start, u0, u1, W_EXT, W_RET, trace=tr)
    th = np.array([t[2] for t in tr])
    target = 0.0 if start == 90.0 else 90.0
    i_mid = int(np.argmin(np.abs(th - 45.0)))
    i_end = int(np.argmax(th == target)) if np.any(th == target) else len(tr) - 1
    return [
        ("finger retracted, under the gap", start, u0, W_RET),
        ("finger up in the gap", tr[0][2], tr[0][0], tr[0][1]),
        (f"pushing: brick at {th[i_mid]:.0f}°", tr[i_mid][2], tr[i_mid][0], tr[i_mid][1]),
        (f"brick on its stop ({target:.0f}°): retract", tr[i_end][2], tr[i_end][0], tr[i_end][1]),
    ]


def main():
    cases = [
        ("RESET  (carriage moving right, finger enters from the gap ABOVE the row)", 90.0, GAP_C, GAP_C - 7.0),
        ("SET  (carriage moving left, finger enters from the gap BELOW the row)", 0.0, -GAP_C, -GAP_C + 7.5),
    ]
    rows = []
    for title, start, u0, u1 in cases:
        frames = key_frames(start, u0, u1)
        imgs = []
        for k, (cap, th, u, w) in enumerate(frames):
            png = TMP / f"{'reset' if start == 90 else 'set'}_{k}.png"
            render(frame_design(th, u, w), png)
            imgs.append((cap, png, th, u, w))
        rows.append((title, imgs))

    # all frames share one camera: crop them to the union of their content
    pics = {png: mpimg.imread(png)[..., :3] for _, imgs in rows for _, png, *_ in imgs}
    mask = np.zeros(next(iter(pics.values())).shape[:2], bool)
    for im in pics.values():
        mask |= np.abs(im - im[:, :1, :]).max(axis=2) > 0.06  # background is a vertical gradient
    ys, xs = np.nonzero(mask)
    m = 25
    y0, y1 = max(ys.min() - m, 0), min(ys.max() + m, mask.shape[0])
    x0, x1 = max(xs.min() - m, 0), min(xs.max() + m, mask.shape[1])
    fig, axs = plt.subplots(2, 4, figsize=(16, 7.4))
    for r, (title, imgs) in enumerate(rows):
        for c, (cap, png, th, u, w) in enumerate(imgs):
            ax = axs[r, c]
            ax.imshow(pics[png][y0:y1, x0:x1])
            ax.set_xticks([]); ax.set_yticks([])
            ax.set_title(f"{c + 1}. {cap}\ntip at u={u:+.1f}, w={w:+.1f} mm", fontsize=9)
        axs[r, 0].set_ylabel(title.split("(")[0].strip(), fontsize=12, fontweight="bold")
        axs[r, 0].annotate(title, xy=(0, 1.30), xycoords="axes fraction", fontsize=11, fontweight="bold")
    fig.suptitle("Section along the wire (SolidCraft 'right' view: u to the right, w up = towards the viewer). "
                 "Yellow: the brick being flipped; dark: stop bars; teal: finger.", fontsize=11)
    fig.subplots_adjust(left=0.03, right=0.99, top=0.84, bottom=0.01, wspace=0.05, hspace=0.62)
    fig.savefig(FIG / "interface_sequence.png", dpi=110)

    # ---- the interface model to open in SolidCraft: one row pair, ghost poses, finger path
    s = Script()
    s("parameters.add", name="gap", expression=f"{P.gap} mm")
    s("parameters.add", name="tip_d", expression=f"{2 * P.finger_r} mm")
    brick(s, "BrickBelow", -P.pitch_u, 0.0, color="#d9d6cc")
    brick(s, "Brick", 0.0, 0.0, color="#f6c85f")
    brick(s, "BrickAbove", P.pitch_u, 0.0, color="#d9d6cc")
    # ghost poses of the flipping brick: copies turned about the wire
    for th in (30, 60, 90):
        s("solid.move", bodies=["Brick"], copy=True, axis=[1, 0, 0], origin=[0, 0, 0], angle=f"{th} deg",
          body_name=f"Brick_{th}deg", name=f"Ghost{th}")
        s("appearance.assign", bodies=[f"Brick_{th}deg"], color="#f6c85f", opacity=0.25)
    bars(s)
    wires(s)
    # finger path for a reset stroke: the carriage moves right = (+1, -1, 0)/sqrt2 in the row frame.
    # It starts in the gap above the row and slides 7 mm across it (and 7 mm along it).
    d = 7.0
    x_start = X_F - d / 2
    s("sketch.create", plane="XY", name="FingerPath", offset=W_EXT)
    s("sketch.line", points=[[x_start, GAP_C], [x_start + d, GAP_C - d]])
    s("sketch.finish")
    finger(s, "Finger", GAP_C, W_EXT, x=x_start)
    nose(s, GAP_C, x=x_start)
    for k, f in enumerate((0.5, 1.0)):  # ghost fingers further along the path (pixel geometry ignored here)
        s("solid.move", bodies=["Finger"], copy=True, translate=[f * d, -f * d, 0], body_name=f"Finger_{k + 1}",
          name=f"FingerAlong{k + 1}")
        s("appearance.assign", bodies=[f"Finger_{k + 1}"], color="#2a9d8f", opacity=0.3)
    s.save(OUT / "finger_interface.json")
    run(["run", str(OUT / "finger_interface.json"), "--out", str(OUT / "finger_interface.step"),
         "--save", str(OUT / "finger_interface.sc"), "--quiet"])
    run(["snapshot", "--in", str(OUT / "finger_interface.sc"), "--out", str(FIG / "interface_iso.png"),
         "--camera", json.dumps({"target": [10, 2, -3], "yaw": 0.75, "pitch": -0.45, "distance": 52}),
         "--width", "1400", "--height", "950", "--no-grid", "--no-axes"])
    for f in OUT.glob("*.bak"):
        f.unlink()
    print("tip extended at w=%.2f, retracted at w=%.2f, guide nose top at w=%.2f, stroke %.2f mm"
          % (W_EXT, W_RET, NOSE_TOP, W_EXT - W_RET))


if __name__ == "__main__":
    main()
