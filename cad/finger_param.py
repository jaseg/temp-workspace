"""Parametric finger/brick model to scrub through a stroke in SolidCraft.

Row frame (X along the wire, Y across the row = u, Z towards the viewer = w).
Parameters:
    theta   brick angle, 0 deg = state A, 90 deg = state B
    t       carriage travel along the finger path [mm]; the tip moves (+t/sqrt2, -t/sqrt2, 0)
    w_tip   height of the tip centre [mm]  (-3.5 = extended, -8.07 = retracted)
    u0, x0  where the path starts (u0 = 6: the centre of the gap above the brick)

Open cad/out/finger_param.sc, change t and theta in the parameters panel, or from the CLI:
    solidcraft run --in cad/out/finger_param.sc --param t=3 --param theta=46 --out x.step

Writes cad/out/finger_param.json / .sc.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "cad"))
from build_cad import CLI, Script  # noqa: E402
from interface import GAP_C, H, P, W_EXT, bars, wires, NOSE_TOP  # noqa: E402

OUT = ROOT / "cad" / "out"
K = "0.70710678"  # 1/sqrt2


def main():
    s = Script()
    s("parameters.add", name="theta", expression="0 deg")
    s("parameters.add", name="t", expression="0 mm")
    s("parameters.add", name="w_tip", expression=f"{W_EXT} mm")
    s("parameters.add", name="u0", expression=f"{GAP_C} mm")
    s("parameters.add", name="x0", expression=f"{P.length / 2 - 3} mm")
    s("parameters.add", name="tip_r", expression=f"{P.finger_r} mm")

    # the brick, as in Jan's file but sketched on YZ and extruded along X
    s("sketch.create", plane="YZ", name="BrickSec")
    s("sketch.rectangle.two_point", p0=[-H, -H], p1=[H, H])
    s("sketch.finish")
    s("solid.extrude", distance=P.length, name="BrickBlock", body_name="Brick")
    s("solid.fillet", edges=[[P.length / 2, H, -H], [P.length / 2, -H, H]], radius=round(P.corner_r, 4),
      name="BrickRounds")
    s("solid.cylinder", diameter=P.bore_d, height=P.length + 2, base=[-1, 0, 0], axis="X", operation="cut",
      targets=["Brick"], name="BrickBore")
    # the flip: one Move feature whose angle is a parameter
    s("solid.move", bodies=["Brick"], axis=[1, 0, 0], origin=[0, 0, 0], angle="theta", name="Flip")
    s("appearance.assign", bodies=["Brick"], color="#f6c85f")

    bars(s, rows=(-1, 0))
    wires(s, rows=(0,))

    # the finger: its base point follows the carriage travel t along (+1, -1, 0)/sqrt2
    fx, fy = f"x0 + t*{K}", f"u0 - t*{K}"
    s("solid.cylinder", diameter="2*tip_r", height=f"w_tip - ({NOSE_TOP - 6} mm)",
      base=[fx, fy, f"{NOSE_TOP - 6} mm"], axis="Z", operation="new", body_name="Finger", name="FingerPin")
    s("solid.sphere", radius="tip_r", center=[fx, fy, "w_tip"], operation="join", targets=["Finger"],
      name="FingerDome")
    s("appearance.assign", bodies=["Finger"], color="#2a9d8f")
    s.save(OUT / "finger_param.json")
    run(["run", str(OUT / "finger_param.json"), "--save", str(OUT / "finger_param.sc"), "--quiet"])

    # cross-check of the 2-D simulation with the CAD kernel (reset stroke): at points along the simulated
    # trace, the brick at the simulated angle must clear the finger, and it must be in contact: turning the
    # brick 3 deg back towards B, or raising the (spring-loaded) tip by 0.15 mm, makes them overlap
    import actuation as act
    import numpy as np
    tr = []
    act.run_stroke(act.Pixel(P), 90.0, GAP_C, GAP_C - 7.0, W_EXT, act.TIP_TOP - P.finger_r - 4.57, trace=tr)
    check = [{"command": "inspect.interference", "params": {"bodies": ["Brick", "Finger"]}}]

    def hits(t, theta, w):
        r = subprocess.run(CLI + ["run", "-", "--in", str(OUT / "finger_param.sc"), "--param", f"t={t:.4f}",
                                  "--param", f"theta={theta:.3f}", "--param", f"w_tip={w:.4f}", "--results"],
                           input=json.dumps(check), capture_output=True, text=True)
        return json.loads(r.stdout)[0]["count"]

    print(" u_tip   w_tip  theta  clear  contact")
    for k in np.linspace(0, len(tr) - 1, 9).astype(int):
        u, w, th = tr[k][:3]
        if th <= 0.5 or th >= 89.5:
            continue
        t = (GAP_C - u) * 2 ** .5
        contact = hits(t, min(th + 3, 90), w) > 0 or hits(t, th, w + 0.15) > 0
        print(f"{u:+6.2f} {w:+7.2f} {th:6.1f}  {hits(t, th, w) == 0!s:6} {contact!s}")
    for f in OUT.glob("*.bak"):
        f.unlink()


def run(args):
    r = subprocess.run(CLI + args, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
