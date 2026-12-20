import sys, math, numpy as np
sys.path.insert(0, '..')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection
from geom2 import L0, SQ2, E_S, E_U, E_W, hinge_xyz
from lever import LeverP
from figs import lever_outline, ZF

P = LeverP()

def prism(poly2d_xy, z0, z1):
    """extrude XY polygon between z0 and z1 -> faces"""
    n = len(poly2d_xy); faces = []
    bot = [(x, y, z0) for x, y in poly2d_xy]; top = [(x, y, z1) for x, y in poly2d_xy]
    faces += [bot, top]
    for k in range(n):
        a, b = poly2d_xy[k], poly2d_xy[(k+1) % n]
        faces.append([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])
    return faces

def box(c, size):
    x, y, z = c; dx, dy, dz = size
    pts = [(x-dx/2, y-dy/2), (x+dx/2, y-dy/2), (x+dx/2, y+dy/2), (x-dx/2, y+dy/2)]
    return prism(pts, z-dz/2, z+dz/2)

def half_brick(j, i):
    h = hinge_xyz(j, i)
    tri = [(4, 4), (-4, 4), (4, -4)]
    faces = []
    for s0, s1 in [(-8, 8)]:
        ends = []
        for s in (s0, s1):
            ends.append([h + s*E_S + u*E_U + w*E_W for u, w in tri])
        faces += [ends[0], ends[1]]
        for k in range(3):
            a, b = k, (k+1) % 3
            faces.append([ends[0][a], ends[0][b], ends[1][b], ends[1][a]])
    return faces

fig = plt.figure(figsize=(13, 9))
ax = fig.add_subplot(111, projection='3d', computed_zorder=False)
bf = []
for j in range(-3, 4):
    for i in range(-3, 4):
        h = hinge_xyz(j, i)
        if -100 < h[0] < 25 and -25 < h[2] < 40:
            bf += half_brick(j, i)
ax.add_collection3d(Poly3DCollection(bf, fc='#d9d9d9', ec='#666', lw=0.3, alpha=1.0, zorder=1))

p = 7.0
items = []
# two fingers: group 0 (arm to +X, engaged) at ZF, group 1 (arm to -X, retracted) at ZF + p
xe0 = 8/SQ2*0  # reuse plan-view placement for group 0
from figs import end_faces_X
X_end0 = np.mean([x for x, j in end_faces_X(ZF) if j == 0]) + 0.4
for g, (Z, frac, col) in enumerate([(ZF, 1.0, '#dd6b20'), (ZF + p, 0.0, '#2b6cb0')]):
    sgn = 1 if g != 1 else -1
    Xp = X_end0 - P.r_t if sgn > 0 else X_end0 - P.r_t - 12   # odd group faces -X, X-disjoint
    Yp = P.Y_r + P.d
    pts, _ = lever_outline(P, frac, 0, 0)
    pts = np.array([(Xp + sgn*x, Yp + y) for x, y in pts])
    ax.add_collection3d(Poly3DCollection(prism(pts, Z - 2.5, Z + 2.5), fc=col, ec='k', lw=0.3, alpha=0.95, zorder=3 + g))
    # solenoid
    xs = Xp + sgn*P.r_s
    ax.add_collection3d(Poly3DCollection(box((xs, Yp + P.b/2 + 4 + 13.5, Z), (14, 27, 12)), fc='#a0aec0', ec='k', lw=0.3, alpha=0.9, zorder=6 + g))
    ax.plot([Xp, Xp], [Yp, Yp], [ZF - 12, ZF + 3*p + 6], color='k', lw=2, zorder=10)
ax.quiver(X_end0 - 3, P.Y_r + 10, ZF + 2.5, 0, -9, 0, color='#c53030', lw=2.5, arrow_length_ratio=0.35, zorder=12)
fig.text(0.62, 0.70, 'red arrow: the engaged (orange) tip has swung -Y,\nINTO the bricks\' space at a brick end.\nThe blue lever (next finger, Z + p) is retracted:\nits tip stays behind every brick and cam.', fontsize=9, color='#c53030')
fig.text(0.62, 0.62, 'Carriage (not drawn) is behind (+Y); it moves along X.\nView from behind and above: +X runs to the LEFT here.', fontsize=9)
ax.set_xlim(-100, 25); ax.set_ylim(-15, 65); ax.set_zlim(-25, 45)
ax.set_box_aspect((125, 80, 70))
ax.set_xlabel('X'); ax.set_ylabel('Y (back)'); ax.set_zlabel('Z')
ax.view_init(elev=32, azim=66); ax.grid(False)
ax.set_title('Isometric from behind/above: half-bricks (grey, long axis 45 deg), two lever fingers (neighbouring Z, mirrored groups) in horizontal planes on VERTICAL pivots.\n'
             'Orange: engaged (tip dipped into the cam zone at a brick end). Blue: retracted. Solenoids (grey boxes, 27x14x12) lie flat behind the arms; black lines = vertical pivot wires.', fontsize=10)
fig.tight_layout(); fig.savefig('fig2_iso_lever.png', dpi=120); plt.close(fig)
