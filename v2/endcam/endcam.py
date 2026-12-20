"""End cam ("H2") for the 16x8x8 half-brick: a helical two-flanked channel at the top end, cut by the
finger's own swept volume along a chosen motion law (generated cam), then checked with a 3-D quasi-static
model in which the brick only turns continuously and the finger tip can only give way backwards (+Y).

Frames: v2/geom2.py.  Brick frame (s, u', w') = row frame of state A; a brick at angle theta maps a brick
point p' to the row frame by R(theta): (u, w) = (u' c - w' s, u' s + w' c).  Display: X = (s-u)/sqrt2,
Z = (s+u)/sqrt2 (relative to the hinge), Y = -w.

Finger = lever tip: a horizontal blade b (X) x t (Z) whose front face is at Y = y_tip; the lever continues
backwards (+Y), so the finger occupies Y >= y_tip in its X/Z footprint.  Path: Z = e/sqrt2 (e = crossing
offset along s of the target brick), X = x.  The finger centre is at u_f = (e - sqrt2 x)/2, s_f = e - u_f.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geom2 import L0, SQ2  # noqa: E402

H = L0.half          # 4
REACH = L0.corner_reach  # 4.75
SQ = 4.75            # never-visible (-u', -w') quadrant may fill the square up to this (its sweep stays in |u| <= 4.75)
T_WALL = 0.9         # visible walls (2 perimeters), as v2/brick
HUB_R = 1.7          # hub round the 1.6 bore
HYP = 1.7 * SQ2      # hypotenuse plane of the half brick: u' + w' >= -HYP (1.7 mm of plastic behind the wire)
VOX = 0.1


@dataclass
class Finger:
    b: float = 2.0       # along X (travel)
    t: float = 1.6       # along Z (lever plate thickness)
    y_tip: float = 3.0   # engaged depth of the front face behind the hinge plane (Y)
    give: float = 2.2    # how far the spring-loaded tip can be pushed back (to the retracted depth)


@dataclass
class Cam:
    e0: float = 4.5      # nominal crossing offset (s) the channel is cut for
    u1: float = 3.0      # finger centre u where the turn starts (B dwell for u >= u1)
    u2: float = -2.5     # ... and ends (A dwell for u <= u2)
    s_lo: float = -1.0   # channel block extent along s
    s_hi: float = 8.0
    tz: float = 0.15     # Z play (each side) in the turning part of the channel
    tz_mouth: float = 0.9  # Z play at the two mouths (funnels): path height tolerance, taken up by the lever bending in Z
    lead: float = 2.0    # funnel length (mm of u) outside [u2, u1]
    ty: float = 0.5      # the channel floor is cut this much deeper than y_tip
    cx: float = 0.15     # X clearance each side (printing)
    od: float = 3.0      # overdrive: the turn is cut as if it ran from 90+od to -od, clipped at the stops, so the brick
                         # reaches its stop with a small but non-zero rate and the flank pushes it onto the stop
    fin: Finger = field(default_factory=Finger)


def theta_of_u(u, cam: Cam):
    """Reset law (carriage +X, u decreasing): 90 deg for u >= u1, cycloidal to 0 at u <= u2. Degrees."""
    tau = np.clip((cam.u1 - np.asarray(u, float)) / (cam.u1 - cam.u2), 0.0, 1.0)
    th = -cam.od + (90.0 + 2 * cam.od) * (1.0 - (tau - np.sin(2 * np.pi * tau) / (2 * np.pi)))
    return np.clip(th, 0.0, 90.0)


def rot(uw, th_deg):
    c, s = math.cos(math.radians(th_deg)), math.sin(math.radians(th_deg))
    u, w = uw[..., 0], uw[..., 1]
    return np.stack([u * c - w * s, u * s + w * c], axis=-1)


# ---------------------------------------------------------------- voxel brick
def grid(s0=-8.2, s1=8.2, h=VOX):
    ss = np.arange(s0 + h / 2, s1, h)
    uu = np.arange(-SQ - 0.05 + h / 2, SQ + 0.05, h)
    return ss, uu


def section_masks(uu):
    U, W = np.meshgrid(uu, uu, indexing="ij")
    r = np.hypot(U, W)
    env = (U <= H) & (W <= H) & (U >= -SQ) & (W >= -SQ)
    allowed = env & ((r <= REACH) | ((U <= 0) & (W <= 0)) | ((U >= 0) & (W >= 0)))  # +,+ corner is the visible edge
    body = (U <= H) & (W <= H) & (U >= -H) & (W >= -H) & (U + W >= -HYP) & ((r <= REACH) | ((U >= 0) & (W >= 0)))
    essential = body & ((U >= H - T_WALL) | (W >= H - T_WALL) | (r <= HUB_R))
    bore = r < 0.8
    return dict(U=U, W=W, allowed=allowed & ~bore, body=body & ~bore, essential=essential & ~bore)


def build_brick(cam: Cam, cut=True, h=VOX):
    """Boolean voxels [s, u', w'] of one brick: half-brick body over |s| <= 8, channel block over
    [s_lo, s_hi] (the whole allowed section there), minus the finger's swept volume along the law."""
    ss, uu = grid(h=h)
    m = section_masks(uu)
    S = ss[:, None, None]
    solid = np.zeros((len(ss), len(uu), len(uu)), bool)
    inlen = (np.abs(ss) <= 8.0)
    solid[inlen] = m["body"][None]
    blk = (ss >= cam.s_lo) & (ss <= cam.s_hi)
    solid[blk] = m["allowed"][None]
    cutmask = np.zeros_like(solid)
    if cut:
        f = cam.fin
        hx, y0 = f.b / 2 + cam.cx, f.y_tip - cam.ty
        idx = np.argwhere(solid)
        P = np.column_stack([ss[idx[:, 0]], uu[idx[:, 1]], uu[idx[:, 2]]])
        hit = np.zeros(len(P), bool)
        for uf in np.arange(9.0, -9.0, -0.04):
            th = float(theta_of_u(uf, cam))
            out = max(uf - cam.u1, cam.u2 - uf, 0.0)
            hz = f.t / 2 + cam.tz + (cam.tz_mouth - cam.tz) * min(1.0, out / cam.lead)
            sf = cam.e0 - uf
            xf = (sf - uf) / SQ2
            zf = cam.e0 / SQ2
            near = np.abs(P[:, 0] - sf) < (hx + hz) * SQ2 + 0.2
            if not near.any():
                continue
            q = P[near]
            uw = rot(q[:, 1:], th)
            X = (q[:, 0] - uw[:, 0]) / SQ2
            Z = (q[:, 0] + uw[:, 0]) / SQ2
            Y = -uw[:, 1]
            ins = (np.abs(X - xf) <= hx) & (np.abs(Z - zf) <= hz) & (Y >= y0)
            hit[np.flatnonzero(near)[ins]] = True
        cutmask[tuple(idx[hit].T)] = True
        solid &= ~cutmask
    ess = np.zeros_like(solid)
    ess[inlen] = m["essential"][None]
    return dict(ss=ss, uu=uu, solid=solid, cut=cutmask, essential_cut=int((cutmask & ess).sum()), h=h)


def surface_points(B):
    s = B["solid"]
    inner = s.copy()
    for ax in range(3):
        inner &= np.roll(s, 1, ax) & np.roll(s, -1, ax)
    surf = s & ~inner
    idx = np.argwhere(surf)
    ss, uu = B["ss"], B["uu"]
    return np.column_stack([ss[idx[:, 0]], uu[idx[:, 1]], uu[idx[:, 2]]])


# ---------------------------------------------------------------- layout
def neighbours(off=9.0, pitch_s=18.0, pitch_u=10.0):
    """(ds, du) of neighbouring brick hinges relative to the target (row 0, even)."""
    out = [(-pitch_s, 0.0), (pitch_s, 0.0)]
    for du, o in ((pitch_u, off), (-pitch_u, off)):
        for k in (-1, 0, 1):
            out.append((o + k * pitch_s, du))
    for du in (2 * pitch_u, -2 * pitch_u):
        for k in (-1, 0, 1):
            out.append((k * pitch_s, du))
    return out


class Scene:
    def __init__(self, P, fin: Finger, e, nb=None, nb_states=(0.0, 90.0)):
        P = P[np.argsort(P[:, 0])]
        self.P = P
        self.Ps = P[:, 0].copy()
        self.fin = fin
        self.e = e
        self.zf = e / SQ2
        self.nb = neighbours() if nb is None else nb
        # neighbour clouds, both rest states, in the target's row frame
        clouds = []
        for ds, du in self.nb:
            if abs(du) > 15:
                continue
            for th in nb_states:
                uw = rot(P[:, 1:], th)
                clouds.append(np.column_stack([P[:, 0] + ds, uw[:, 0] + du, uw[:, 1]]))
        self.NB = np.vstack(clouds) if clouds else np.zeros((0, 3))
        self.NBX = (self.NB[:, 0] - self.NB[:, 1]) / SQ2
        self.NBZ = (self.NB[:, 0] + self.NB[:, 1]) / SQ2
        self.NBY = -self.NB[:, 2]
        self._cache = {}

    def _rotated(self, th):
        k = round(th * 4) / 4
        if k not in self._cache:
            uw = rot(self.P[:, 1:], k)
            s = self.P[:, 0]
            self._cache[k] = ((s - uw[:, 0]) / SQ2, (s + uw[:, 0]) / SQ2, -uw[:, 1])
            if len(self._cache) > 800:
                self._cache.pop(next(iter(self._cache)))
        return self._cache[k]

    def give_target(self, xf, th, y_tip, dz=0.0, sel=None):
        """How far the finger must be pushed back to clear the target brick at angle th."""
        X, Z, Y = self._rotated(th)
        f = self.fin
        sf = (SQ2 * (self.zf + dz) + SQ2 * xf) / 2
        r = (f.b + f.t) / SQ2 / 2 + 0.1
        i0, i1 = np.searchsorted(self.Ps, [sf - r, sf + r])
        X, Z, Y = X[i0:i1], Z[i0:i1], Y[i0:i1]
        m = (np.abs(X - xf) <= f.b / 2) & (np.abs(Z - self.zf - dz) <= f.t / 2) & (Y >= y_tip - 1e-9)
        return float(Y[m].max() - y_tip + 0.05) if m.any() else 0.0

    def give_nb(self, xf, y_tip, dz=0.0):
        f = self.fin
        m = (np.abs(self.NBX - xf) <= f.b / 2) & (np.abs(self.NBZ - self.zf - dz) <= f.t / 2) & (self.NBY >= y_tip - 1e-9)
        return float(self.NBY[m].max() - y_tip + 0.05) if m.any() else 0.0


def stroke(sc: Scene, th0, x_from, x_to, y_tip=None, dz=0.0, dx=0.04, dth_max=4.0, th_lim=(0.0, 90.0), zc=0.6,
           dzs=0.04, trace_z=False):
    """Quasi-static stroke of the extended finger from x_from to x_to.  At each step the brick turns
    continuously (at most dth_max per step, 0.25 deg grid) to the nearest angle that clears the tip; if no
    angle within reach clears it, the tip gives way backwards by the least amount over the reachable angles.
    Returns arrays x, theta, give."""
    y_tip = sc.fin.y_tip if y_tip is None else y_tip
    n = int(round(abs(x_to - x_from) / dx))
    xs = x_from + np.sign(x_to - x_from) * dx * np.arange(n + 1)
    th = th0
    z = dz
    out_t, out_g, out_z = [], [], []
    grid_d = np.arange(0.0, dth_max + 1e-9, 0.25)
    for x in xs:
        cands = []
        for d in grid_d:
            for sg in ((0,) if d == 0 else (1, -1)):
                t = th + sg * d
                if th_lim[0] - 1e-9 <= t <= th_lim[1] + 1e-9:
                    cands.append(t)
        # the lever bends in Z (stiff compared with the free brick): try the tip height nearest the path first,
        # and only bend it (continuously, <= dzs per step, |z - dz| <= zc) if no reachable brick angle clears it
        zs = sorted({round(min(max(z + k * dzs, dz - zc), dz + zc), 4) for k in (-1, 0, 1)}, key=lambda q: abs(q - dz))
        best = None
        for zz in zs:
            for t in cands:  # ordered by |dtheta|
                g = sc.give_target(x, t, y_tip, zz)
                if g <= 0:
                    best = (t, 0.0, zz)
                    break
                if best is None or g < best[1] - 1e-6:
                    best = (t, g, zz)
            if best[1] <= 0:
                break
        th, z = best[0], best[2]
        out_t.append(th)
        out_g.append(best[1])
        out_z.append(z)
    if trace_z:
        return xs, np.array(out_t), np.array(out_g), np.array(out_z)
    return xs, np.array(out_t), np.array(out_g)


def x_of_u(u, e):
    """Carriage X of the finger centre when it is at u on the path of crossing e."""
    return (e - 2 * np.asarray(u, float)) / SQ2


def analyse(sc: Scene, cam: Cam, direction: str, dz=0.0, dy=0.0, th_start=None, span=(7.5, -6.5), dx=0.04):
    """One stroke with the path offset dz (Z) and the tip depth offset dy (+ = shallower).
    reset = carriage +X (u decreasing) from B; set = carriage -X from A.  Returns a dict with the final angle,
    max give, the X range of the turn, the extend window (x range ending at the first contact where the
    extended tip is clear of the target in its start state and of every neighbour in either state), and the
    retract window (from the point the brick reaches its goal, while clear of the target at goal and of the
    neighbours)."""
    e = cam.e0
    y = sc.fin.y_tip + dy
    if direction == "reset":
        th0, goal, ua, ub = 90.0, 0.0, span[0], span[1]
    else:
        th0, goal, ua, ub = 0.0, 90.0, span[1], span[0]
    if th_start is not None:
        th0 = th_start
    xa, xb = x_of_u(ua, e), x_of_u(ub, e)
    xs, th, g = stroke(sc, th0, xa, xb, y_tip=y, dz=dz, dx=dx)
    sgn = np.sign(xb - xa)
    moved = np.flatnonzero((np.abs(th - th0) > 1e-6) | (g > 0))
    res = dict(direction=direction, dz=dz, dy=dy, th0=th0, final=float(th[-1]), give_max=float(g.max()),
               ok=bool(abs(th[-1] - goal) <= 8.0))
    if len(moved) == 0:
        res.update(ok=bool(abs(th0 - goal) <= 1.0), first=None)
        return res, (xs, th, g)
    i0 = moved[0]
    fin = th[-1]
    near_goal = np.flatnonzero(np.abs(th - fin) <= 0.5)
    i1 = near_goal[near_goal > i0][0] if np.any(near_goal > i0) else len(xs) - 1
    res.update(x_first=float(xs[i0]), x_goal=float(xs[i1]), turn_len=float(abs(xs[i1] - xs[i0])))
    # neighbours along the engaged stretch
    res["nb_give_in_turn"] = max(sc.give_nb(x, y, dz) for x in xs[i0:i1 + 1:5])
    # extend window: back from first contact while tip clear (target at th0, neighbours any state)
    k, ext = i0 - 1, 0.0
    while k >= 0 and sc.give_target(xs[k], th0, y, dz) <= 0 and sc.give_nb(xs[k], y, dz) <= 0:
        ext += dx; k -= 1
    k, ret = i1 + 1, 0.0
    while k < len(xs) and sc.give_target(xs[k], fin, y, dz) <= 0 and sc.give_nb(xs[k], y, dz) <= 0:
        ret += dx; k += 1
    res.update(ext_window=ext, ret_window=ret, ext_hit_end=bool(k >= len(xs)))
    # angular rate along the stroke, deg per mm of carriage travel
    dth = np.abs(np.diff(th)) / dx
    res["max_rate_deg_per_mm"] = float(dth.max())
    return res, (xs, th, g)
