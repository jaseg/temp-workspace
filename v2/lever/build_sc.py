"""SolidCraft command script: one lever finger (engaged) + one neighbour (retracted, mirrored group) with flat solenoid
envelopes, pivot wires, comb segments, a carriage plate and a few half-bricks (placeholder sections, no cams)."""
import sys, json, numpy as np
sys.path.insert(0, '..')
from geom2 import SQ2, E_S, E_U, E_W, hinge_xyz
from lever import LeverP
from figs import lever_outline, end_faces_X, ZF

P = LeverP(); p = 7.0
cmds = []
def c(cmd, **kw): cmds.append({"command": cmd, "params": kw})
def box(name, lo, hi, color):
    lo, hi = np.array(lo, float), np.array(hi, float)
    c("solid.box", length=float(hi[0]-lo[0]), width=float(hi[1]-lo[1]), height=float(hi[2]-lo[2]), corner=lo.round(3).tolist(), body_name=name)
    c("appearance.assign", bodies=[name], color=color)
def poly_extrude(name, pts, z0, h, color):
    c("sketch.create", plane="XY", offset=f"{z0:.3f} mm", name=name + "_sk")
    c("sketch.line", points=[[round(float(x), 3), round(float(y), 3)] for x, y in pts], closed=True)
    c("sketch.finish")
    c("solid.extrude", distance=h, body_name=name, name=name + "_ex")
    c("appearance.assign", bodies=[name], color=color)

X_end0 = float(np.mean([x for x, j in end_faces_X(ZF) if j == 0]) + 0.4)
Yp = P.Y_r + P.d
levers = [("LeverA_engaged", ZF, 1.0, +1, X_end0 - P.r_t, "#dd6b20"),
          ("LeverB_retracted", ZF + p, 0.0, -1, X_end0 - P.r_t - 12, "#2b6cb0")]
for name, Z, frac, sgn, Xp, col in levers:
    pts, _ = lever_outline(P, frac, 0, 0)
    pts = [(Xp + sgn*x, Yp + y) for x, y in pts]
    if sgn < 0: pts = pts[::-1]
    # simplify: drop near-duplicate points
    q = [pts[0]]
    for pt in pts[1:]:
        if np.hypot(pt[0]-q[-1][0], pt[1]-q[-1][1]) > 0.05: q.append(pt)
    poly_extrude(name, q, Z - 2.5, 5.0, col)
    c("solid.cylinder", diameter=3.0, height=60.0, base=[Xp, Yp, -20.0], body_name=name.replace("Lever", "Pivot"))
    c("appearance.assign", bodies=[name.replace("Lever", "Pivot")], color="#222222")
    xs = Xp + sgn*P.r_s; yb = Yp + P.b/2
    rod_len = 4.0 - (frac*P.S/P.R)   # rod sticks out further when engaged
    box(name.replace("Lever", "Solenoid"), [xs - 7, yb + 4.0, Z - 6], [xs + 7, yb + 31, Z + 6], "#a0aec0")
    c("solid.cylinder", diameter=2.0, height=4.0 + frac*P.S/P.R, base=[xs, yb + 4.0, Z], axis=[0, -1, 0], body_name=name.replace("Lever", "Rod"))
    c("appearance.assign", bodies=[name.replace("Lever", "Rod")], color="#555555")
    # comb segment around the pivot (behind the hub, X-disjoint from the other group)
    box(name.replace("Lever", "Segment"), [Xp - 5 if sgn > 0 else Xp - 5, Yp + 4.6, -20], [Xp + 5, 58, 40], "#cbd5e0")
box("CarriagePlate", [-100, 58, -20], [20, 62, 40], "#e2e8f0")
# half-bricks: triangle (u,w) = (4,4),(-4,4),(4,-4), extruded 16 along s
k = 0
for j in range(-4, 3):
    for i in range(-3, 4):
        h = hinge_xyz(j, i)
        if not (-95 < h[0] < 20 and -15 < h[2] < 30): continue
        k += 1; nm = f"Brick_{k}"
        o = h - 8*E_S
        c("sketch.create", plane={"origin": o.round(4).tolist(), "x_dir": E_U.round(6).tolist(), "y_dir": E_W.round(6).tolist()}, name=nm + "_sk")
        c("sketch.line", points=[[4, 4], [-4, 4], [4, -4]], closed=True)
        c("sketch.finish")
        c("solid.extrude", distance=16.0, body_name=nm, name=nm + "_ex")
        c("appearance.assign", bodies=[nm], color="#bdbdbd")
json.dump({"commands": cmds}, open("lever_assembly.json", "w"), indent=1)
print(len(cmds), "commands,", k, "bricks")
