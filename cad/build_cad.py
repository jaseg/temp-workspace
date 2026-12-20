"""Build the flip-pixel prototype in SolidCraft (command scripts run by `solidcraft-cli`).

Parts (row frame: X = along the wire, Y = u across the row, Z = w towards the viewer):
  pixel            16 x 8 x 8 block, two rounded corners, wire bore, 2 mm dowel ballast hole
  ballast modifier volume for a 100 % infill modifier in the slicer (rest of the pixel at 15 %)
  grille           the pixel mount for a 3-row test coupon: front stop bars in the row gaps,
                   wire-bearing teeth in the gaps between pixels (with thrust rings), end cheeks
  actuator         carriage on two rods, solenoid envelope, spring-loaded Ø1.2 finger
The assembly turns the coupon 45 deg about Z into the display frame (X right, Y up) and puts the
carriage on a horizontal path that crosses one pixel in each of the three rows.

Run: python cad/build_cad.py   (needs `pip install solidcraft`; writes cad/out/)
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
from geom import SQ2, Params, light_pocket, section, stop_bar  # noqa: E402
from bistability import halfplane, regions  # noqa: E402

OUT = ROOT / "cad" / "out"
OUT.mkdir(parents=True, exist_ok=True)
CLI = [str(Path(sys.executable).with_name("solidcraft"))]  # console script from `pip install solidcraft`

P = Params()                             # Jan's brick: 10 x 10 x 20, centred hinge, no dowel
A = P.hinge_a
C = np.array([A, -A])                    # block centre relative to the hinge (state A)
H = P.half
N_ROWS, N_PIX = 3, 3
TOOTH_T = 1.0                            # tooth thickness (X)
RING_T, RING_D = 0.3, 2.6                # thrust rings on both faces of each tooth
WIRE_HOLE = 1.6                          # wire clearance in the teeth (wire is 1.5)
BOSS_R = 1.6                             # tooth boss around the wire; bottom at w = -1.6
FINGER_TOP = -P.half + 2.0               # extended finger tip top, 2 mm above the back faces (analysis/actuation.py)
TIP_R = P.finger_r
X0 = -3.0                                # grille extent along the rows
X1 = (N_PIX - 1) * P.pitch_s + P.pitch_s / 2 + P.length + P.gap + 1.0
CHEEK_T = 2.0
PATH_SQ2Y = P.pitch_s + P.length / 2 + 1.0  # carriage path sqrt2*y: crosses rows 0,1,2 at e = +1, 0, -1 mm from pixel centres
NOSE_TOP = -math.hypot(P.half, P.half) - 2 * P.finger_r - 1.0  # guide nose top: below the retracted tip, which clears the deepest sweep by 0.5 mm


def pix_x0(j, i):
    return i * P.pitch_s + (P.pitch_s / 2) * (j % 2)


def poly_pts(poly: Polygon, tol=0.04):
    q = poly.simplify(tol, preserve_topology=True)
    pts = list(q.exterior.coords)[:-1]
    return [[round(x, 4), round(y, 4)] for x, y in pts]


class Script:
    def __init__(self):
        self.cmds = []

    def __call__(self, command, **params):
        self.cmds.append({"command": command, "params": params})

    def sketch_poly(self, name, pts, offset=0.0):
        self("sketch.create", plane="YZ", name=name, offset=offset)
        self("sketch.line", points=pts, closed=True)
        self("sketch.finish")

    def save(self, path):
        Path(path).write_text(json.dumps({"commands": self.cmds}, indent=1))


def build_pixel(s: Script, name="Pixel", x0=0.0, du=0.0):
    """One pixel in state A, hinge on the X axis shifted by (0, du, 0)."""
    s("sketch.create", plane="YZ", name=f"{name}Sec", offset=x0)
    s("sketch.rectangle.two_point", p0=[C[0] - H + du, C[1] - H], p1=[C[0] + H + du, C[1] + H])
    s("sketch.finish")
    s("solid.extrude", distance=P.length, name=f"{name}Block", body_name=name)
    xm = x0 + P.length / 2
    s("solid.fillet", edges=[[xm, C[0] + H + du, C[1] - H], [xm, C[0] - H + du, C[1] + H]],
      radius=P.corner_r, name=f"{name}Rounds")
    s("solid.cylinder", diameter=P.bore_d, height=P.length + 2, base=[x0 - 1, du, 0], axis="X",
      operation="cut", targets=[name], name=f"{name}Bore")
    if P.pin_d > 0:
        px, pw = P.pin_pos
        s("solid.cylinder", diameter=P.pin_d, height=P.pin_len + 0.5 + 1, base=[x0 + P.length + 1, px + du, pw],
          axis=[-1, 0, 0], operation="cut", targets=[name], name=f"{name}DowelHole")


def tooth_profile():
    """Tooth section (row-j frame): wire boss + strut up to the stop bar in the gap above."""
    bar = stop_bar(P)
    gap_c = A + H + P.gap / 2
    strut = LineString([(0, 0), (gap_c - 0.2, 0.6 * H)]).buffer(0.9, cap_style=2)
    boss = Point(0, 0).buffer(BOSS_R, resolution=24)
    t = unary_union([boss, strut, bar.buffer(0)])
    # keep it above the finger zone and inside the gap/bar band
    from shapely.geometry import box
    t = t.intersection(box(-BOSS_R, -BOSS_R, bar.bounds[2], bar.bounds[3]))
    return t


def build_grille(s: Script):
    bar = stop_bar(P)
    bar_pts = poly_pts(bar)
    names = []
    for j in range(-1, N_ROWS):          # bar above row j (gap between j and j+1)
        pts = [[x + j * P.pitch_u, y] for x, y in bar_pts]
        s.sketch_poly(f"Bar{j + 1}Sec", pts, offset=X0)
        s("solid.extrude", distance=X1 - X0, name=f"Bar{j + 1}", body_name=f"Bar{j + 1}")
        names.append(f"Bar{j + 1}")
    tp = poly_pts(tooth_profile(), tol=0.03)
    k = 0
    for j in range(N_ROWS):
        xs = [pix_x0(j, 0) - P.gap / 2] + [pix_x0(j, i) + P.length + P.gap / 2 for i in range(N_PIX)]
        for xc in xs:
            k += 1
            nm = f"Tooth{k}"
            pts = [[x + j * P.pitch_u, y] for x, y in tp]
            s.sketch_poly(f"{nm}Sec", pts, offset=xc - TOOTH_T / 2)
            s("solid.extrude", distance=TOOTH_T, name=nm, body_name=nm)
            for side, x in (("L", xc - TOOTH_T / 2 - RING_T), ("R", xc + TOOTH_T / 2)):
                s("solid.cylinder", diameter=RING_D, height=RING_T, base=[x, j * P.pitch_u, 0], axis="X",
                  operation="join", targets=[nm], name=f"{nm}Ring{side}")
            names.append(nm)
    # end cheeks with the wire holes and two M3 mounting holes each
    y_lo, y_hi = -P.pitch_u + A + H, (N_ROWS - 1) * P.pitch_u + A + H + P.gap + 0.5
    z_lo, z_hi = -BOSS_R, bar.bounds[3]
    for nm, x in (("CheekL", X0 - CHEEK_T), ("CheekR", X1)):
        s("solid.box", length=CHEEK_T, width=y_hi - y_lo + 12, height=z_hi - z_lo, corner=[x, y_lo - 6, z_lo],
          body_name=nm, name=nm)
        for yy in (y_lo - 3, y_hi + 3):
            s("solid.cylinder", diameter=3.2, height=CHEEK_T + 2, base=[x - 1, yy, (z_lo + z_hi) / 2], axis="X",
              operation="cut", targets=[nm], name=f"{nm}Mount{int(yy)}")
        names.append(nm)
    s("solid.combine", target=names[0], tools=names[1:], operation="join", name="GrilleJoin")
    s("body.rename", body=names[0], name="Grille")
    # wire holes through everything
    for j in range(N_ROWS):
        s("solid.cylinder", diameter=WIRE_HOLE, height=X1 - X0 + 2 * CHEEK_T + 2, base=[X0 - CHEEK_T - 1, j * P.pitch_u, 0],
          axis="X", operation="cut", targets=["Grille"], name=f"WireHole{j}")
    return "Grille"


def ballast_modifier_pts():
    full, shell, interior = regions(P)
    bal = interior.intersection(halfplane(0.0))
    # the dowel sits inside the modifier; the slicer fills around it
    return poly_pts(bal, tol=0.03)


def main():
    # ---------------- single printable parts ----------------
    # pixel
    s = Script()
    build_pixel(s)
    s("appearance.assign", bodies=["Pixel"], color="#f2efe6")
    s("body.print_face", body="Pixel", point=[0, 0.5, -2.5])
    s.save(OUT / "pixel.json")
    run(["run", str(OUT / "pixel.json"), "--out", str(OUT / "pixel.step"), "--out", str(OUT / "pixel.stl"),
         "--save", str(OUT / "pixel.sc"), "--quiet"])

    # ballast modifier (for the slicer: 100 % infill inside, pixel at 15 %)
    s = Script()
    s.sketch_poly("BallastSec", ballast_modifier_pts(), offset=P.cap_t)
    s("solid.extrude", distance=P.length - 2 * P.cap_t, name="Ballast", body_name="BallastModifier")
    s.save(OUT / "pixel_ballast_modifier.json")
    run(["run", str(OUT / "pixel_ballast_modifier.json"), "--out", str(OUT / "pixel_ballast_modifier.stl"),
         "--quiet"])

    # cut-down variant: pocket on the never-visible side, 1.2 mm end caps left for stiffness
    cp = replace(P, cut_light=True, skin_t=0.9)
    sec_full = section(replace(cp, cut_light=False), with_bore=False)
    pocket = light_pocket(cp, sec_full)
    s = Script()
    build_pixel(s, name="PixelCut")
    parts = pocket.geoms if pocket.geom_type == "MultiPolygon" else [pocket]
    for k, part in enumerate(parts):
        s.sketch_poly(f"Pocket{k + 1}Sec", poly_pts(part, tol=0.03), offset=1.2)
        s("solid.extrude", distance=P.length - 2.4, operation="cut", targets=["PixelCut"], name=f"Pocket{k + 1}")
    s("appearance.assign", bodies=["PixelCut"], color="#f2efe6")
    s.save(OUT / "pixel_cutdown.json")
    run(["run", str(OUT / "pixel_cutdown.json"), "--out", str(OUT / "pixel_cutdown.step"),
         "--out", str(OUT / "pixel_cutdown.stl"), "--save", str(OUT / "pixel_cutdown.sc"), "--quiet"])

    # grille (pixel mount for a 3-row coupon)
    s = Script()
    g = build_grille(s)
    s("appearance.assign", bodies=[g], color="#2f353d")
    s.save(OUT / "grille.json")
    run(["run", str(OUT / "grille.json"), "--out", str(OUT / "grille.step"), "--out", str(OUT / "grille.stl"),
         "--save", str(OUT / "grille.sc"), "--quiet"])

    # ---------------- assembly ----------------
    s = Script()
    g = build_grille(s)
    coupon = [g]
    for j in range(N_ROWS):
        for i in range(N_PIX):
            nm = f"Pixel_r{j}_c{i}"
            build_pixel(s, nm, x0=pix_x0(j, i), du=j * P.pitch_u)
            coupon.append(nm)
            if P.pin_d > 0:
                px, pw = P.pin_pos
                s("solid.cylinder", diameter=P.pin_d, height=P.pin_len,
                  base=[pix_x0(j, i) + P.length - P.pin_len, px + j * P.pitch_u, pw], axis="X", operation="new",
                  body_name=f"Dowel_r{j}_c{i}", name=f"Dowel_r{j}_c{i}")
                coupon.append(f"Dowel_r{j}_c{i}")
        s("solid.cylinder", diameter=P.wire_d, height=X1 - X0 + 2 * CHEEK_T + 4, base=[X0 - CHEEK_T - 2, j * P.pitch_u, 0],
          axis="X", operation="new", body_name=f"Wire_r{j}", name=f"Wire_r{j}")
        coupon.append(f"Wire_r{j}")
    # into the display frame: rows rise to the top right at 45 deg
    s("solid.move", bodies=coupon, axis=[0, 0, 1], origin=[0, 0, 0], angle="45 deg", name="ToDisplayFrame")

    # actuator: the finger sits in the gap between rows 1 and 2, on the carriage path
    yd = PATH_SQ2Y / SQ2
    u_f = 1 * P.pitch_u + A + H + P.gap / 2
    s_f = PATH_SQ2Y - u_f
    xd = (s_f - u_f) / SQ2
    zc = FINGER_TOP - TIP_R                      # tip sphere centre, extended
    rod_z, rod_dy = -27.0, 9.0
    for k, dy in enumerate((-rod_dy, rod_dy)):
        s("solid.cylinder", diameter=4, height=130, base=[-55, yd + dy, rod_z], axis="X", operation="new",
          body_name=f"Rod{k}", name=f"Rod{k}")
    s("solid.box", length=28, width=2 * rod_dy + 8, height=8, center=[xd, yd, rod_z], body_name="Carriage",
      name="Carriage")
    for k, dy in enumerate((-rod_dy, rod_dy)):
        s("solid.cylinder", diameter=4.3, height=32, base=[xd - 16, yd + dy, rod_z], axis="X", operation="cut",
          targets=["Carriage"], name=f"CarriageBore{k}")
    # finger guide nose, top kept below the deepest pixel sweep (-5.7)
    s("solid.cylinder", diameter=3.2, height=NOSE_TOP - (rod_z + 4), base=[xd, yd, rod_z + 4], axis="Z",
      operation="join", targets=["Carriage"], name="GuideNose")
    s("solid.cylinder", diameter=1.35, height=40, base=[xd, yd, rod_z - 10], axis="Z", operation="cut",
      targets=["Carriage"], name="GuideBore")
    # solenoid envelope under the carriage (generic 5 mm stroke push solenoid; swap for the part you buy)
    s("solid.box", length=12, width=11, height=20, corner=[xd - 6, yd - 5.5, rod_z - 4 - 20], body_name="Solenoid",
      name="Solenoid")
    # plunger runs up a bore in the carriage and lifts the finger through the compliance spring
    s("solid.cylinder", diameter=3.4, height=6, base=[xd, yd, rod_z - 4 - 0.01], axis="Z", operation="cut",
      targets=["Carriage"], name="PlungerBore")
    s("solid.cylinder", diameter=3, height=5.5, base=[xd, yd, rod_z - 4], axis="Z", operation="new",
      body_name="Plunger", name="Plunger")
    # spring-loaded finger: Ø1.2 pin with a round tip, collar, and the compliance spring envelope
    s("solid.cylinder", diameter=2 * TIP_R, height=zc - (rod_z + 2), base=[xd, yd, rod_z + 2], axis="Z",
      operation="new", body_name="Finger", name="FingerPin")
    s("solid.sphere", radius=TIP_R, center=[xd, yd, zc], operation="join", targets=["Finger"], name="FingerTip")
    for b, col in (("Rod0", "#9aa1a9"), ("Rod1", "#9aa1a9"), ("Carriage", "#5b6573"), ("Solenoid", "#b87333"),
                   ("Plunger", "#9aa1a9"), ("Finger", "#2a9d8f")):
        s("appearance.assign", bodies=[b], color=col)
    pix = [b for b in coupon if b.startswith("Pixel")]
    s("appearance.assign", bodies=pix, color="#f2efe6")
    s("appearance.assign", bodies=[g], color="#2f353d")
    s("appearance.assign", bodies=[b for b in coupon if b.startswith(("Wire", "Dowel"))], color="#9aa1a9")
    s.save(OUT / "assembly.json")
    run(["run", str(OUT / "assembly.json"), "--out", str(OUT / "assembly.step"), "--save", str(OUT / "assembly.sc"),
         "--quiet"])
    print("actuator finger at display x=%.2f y=%.2f" % (xd, yd))

    # ---------------- renders for the report ----------------
    fig = ROOT / "figures"
    shots = [("pixel.sc", "cad_pixel.png", "iso"), ("pixel_cutdown.sc", "cad_pixel_cutdown.png",
              {"target": [10, 0, 0], "yaw": 0.6, "pitch": 0.5, "distance": 45}),
             ("grille.sc", "cad_grille.png", "iso"), ("assembly.sc", "cad_assembly_iso.png", "iso"),
             ("assembly.sc", "cad_assembly_top.png", "top"), ("assembly.sc", "cad_assembly_rear.png", "bottom")]
    for src, png, view in shots:
        cam = ["--camera", json.dumps(view)] if isinstance(view, dict) else ["--view", view]
        run(["snapshot", "--in", str(OUT / src), "--out", str(fig / png), "--width", "1200", "--height", "900",
             "--no-grid", "--no-axes"] + cam)
    for f in OUT.glob("*.bak"):
        f.unlink()


def run(args):
    print("solidcraft", " ".join(a if len(a) < 60 else "…" + a[-40:] for a in args))
    r = subprocess.run(CLI + args, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(r.returncode)
    return r


if __name__ == "__main__":
    main()
