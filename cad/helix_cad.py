"""SolidCraft model of the brick with a helical drive ridge, and renders of a reset stroke.

Row frame: X along the wire (s, brick from 0 to 20), Y = u, Z = w (towards the viewer).
The ridge is a loft through tangential-radial sections whose angle twists with s.

Writes cad/out/pixel_helix.json / .sc / .step / .stl and figures/helix_cad.png.
"""
from __future__ import annotations

import json
import math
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
from build_cad import Script, run  # noqa: E402
import helix as hx  # noqa: E402

OUT = ROOT / "cad" / "out"
FIG = ROOT / "figures"
TMP = OUT / "frames"
TMP.mkdir(parents=True, exist_ok=True)
P = hx.P
H = P.half
RG, F = hx.DESIGN, hx.FINGER


def brick(s: Script, name="Brick"):
    s("sketch.create", plane="YZ", name=f"{name}Sec")
    s("sketch.rectangle.two_point", p0=[-H, -H], p1=[H, H])
    s("sketch.finish")
    s("solid.extrude", distance=P.length, name=f"{name}Block", body_name=name)
    s("solid.fillet", edges=[[P.length / 2, H, -H], [P.length / 2, -H, H]], radius=round(P.corner_r, 4),
      name=f"{name}Rounds")
    s("solid.fillet", edges=[[P.length / 2, -H, -H]], radius=P.back_r, name=f"{name}BackRound")
    s("solid.cylinder", diameter=P.bore_d, height=P.length + 2, base=[-1, 0, 0], axis="X", operation="cut",
      targets=[name], name=f"{name}Bore")
    # the ridge: a loft through sections every ~0.8 mm, each a radial strip turned to phi(s)
    a, b = hx.ridge_span(RG)
    n = max(3, int(math.ceil((b - a) / 0.8)) + 1)
    secs = []
    for k, sv in enumerate(np.linspace(a, b, n)):
        ph = math.radians(RG.phi_mid + RG.k * (sv - P.length / 2))
        ro = hx.rho_top(RG, sv)
        c, sn = math.cos(ph), math.sin(ph)
        tx, ty = -sn * RG.t / 2, c * RG.t / 2
        pts = [[RG.rho_in * c + tx, RG.rho_in * sn + ty], [ro * c + tx, ro * sn + ty],
               [ro * c - tx, ro * sn - ty], [RG.rho_in * c - tx, RG.rho_in * sn - ty]]
        nm = f"{name}Ridge{k}"
        s("sketch.create", plane="YZ", name=nm, offset=round(float(sv), 4))
        s("sketch.line", points=[[round(x, 4), round(y, 4)] for x, y in pts], closed=True)
        s("sketch.finish")
        secs.append({"sketch": nm})
    s("solid.loft", sections=secs, operation="join", targets=[name], name=f"{name}Ridge")


def finger(s: Script, sx, u, w_top):
    s("solid.cylinder", diameter=2 * F.r, height=6.0, base=[sx, u, w_top - 6.0], axis="Z", operation="new",
      body_name="Finger", name="Finger")
    s("appearance.assign", bodies=["Finger"], color="#2a9d8f")


def design(theta=None, tip=None):
    s = Script()
    brick(s)
    s("solid.cylinder", diameter=P.wire_d, height=P.length + 6, base=[-3, 0, 0], axis="X", operation="new",
      body_name="Wire", name="Wire")
    s("appearance.assign", bodies=["Wire"], color="#9aa1a9")
    if theta:
        s("solid.move", bodies=["Brick"], axis=[1, 0, 0], origin=[0, 0, 0], angle=f"{theta} deg", name="Flip")
    s("appearance.assign", bodies=["Brick"], color="#f6c85f")
    if tip is not None:
        finger(s, *tip)
    return s


def main():
    s = design()
    s.save(OUT / "pixel_helix.json")
    run(["run", str(OUT / "pixel_helix.json"), "--out", str(OUT / "pixel_helix.step"), "--out",
         str(OUT / "pixel_helix.stl"), "--save", str(OUT / "pixel_helix.sc"), "--quiet"])

    # reset stroke at e = 0: frames at the simulated brick angles
    br = hx.Brick(RG)
    e = 0.0
    _, _, tr = hx.stroke(br, F, "right", 90.0, e, 9.0, -9.0)
    th = np.array([t[1] for t in tr])
    picks = [int(np.argmax(th < 89.9)) - 1, int(np.argmin(np.abs(th - 60))), int(np.argmin(np.abs(th - 30))),
             int(np.argmax(th < 0.01))]
    cam = {"target": [10, 0, -3], "yaw": 0.55, "pitch": -0.75, "distance": 52}
    imgs = []
    for k, i in enumerate(picks):
        u, t = tr[i][0], tr[i][1]
        js = TMP / f"helix_{k}.json"
        design(t, (hx.s_of(u, e), u, F.w_top)).save(js)
        png = TMP / f"helix_{k}.png"
        run(["snapshot", str(js), "--out", str(png), "--width", "900", "--height", "700", "--no-grid", "--no-axes",
             "--camera", json.dumps(cam)])
        imgs.append((png, t, u))
    fig, axs = plt.subplots(1, 4, figsize=(17, 4.6))
    for ax, (png, t, u), cap in zip(axs, imgs, ("tip meets the ridge", "pushing", "pushing", "on the stop (A)")):
        ax.imshow(mpimg.imread(png)[60:640, 80:830])
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"{cap}: brick at {t:.0f} deg\ntip at u={u:+.1f}, s={hx.s_of(u, e):.1f} mm", fontsize=10)
    fig.suptitle("Reset stroke seen from behind and below (carriage moving right). The tip stays 0.6 mm behind the "
                 "back faces and only touches the helical ridge.", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "helix_cad.png", dpi=110)
    for f in OUT.glob("*.bak"):
        f.unlink()


if __name__ == "__main__":
    main()
