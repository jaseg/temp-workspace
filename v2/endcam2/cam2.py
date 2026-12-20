"""Clean, parametric end cam for the 16x8x8 half-brick, zero-drift layout (4 mm end gaps, pitch 20 along the row).

Concept (see README.md in this folder):
  * The finger tip is a round pin, axis along Y (row -w), extended to row depth W_T.
  * SET happens on the right-to-left pass (carriage -X) at the TOP end of each brick, RESET on the left-to-right pass
    (+X) at the BOTTOM end. In both cases the pin enters through the end face and leaves through the never-visible
    back corner, so no groove ever touches a visible face or edge.
  * Each end carries a cam block that fills the hidden (-u', -w') quadrant of the brick (from s = +-s_clip to the end
    face); the groove is the swept pin, with clearance, cut into it. The groove has three parts:
        entry line   : the pin slides in with the brick at its start state (theta const)
        turn         : the brick is driven through 90 deg on a cycloidal law (positive guidance both ways)
        bypass line  : the pin slides along with the brick at its end state; a brick that is already in the target
                       state is held by this groove for the whole pass, it is never pushed
  * The bottom cam is the top cam turned 180 deg about the body diagonal u' = w' (s -> -s, u' <-> w').

Frames: geom2.py. Body frame of the brick (s, u', w'), state A; row frame (s, u, w); p_body = R(-theta) p_row.
Finger on the -X pass: u increases, s = e - u decreases. Path of the pin centre in the row frame: s = E_T - u.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent / "brick"))
from sections import CAP_BOT, CAP_TOP, HOLE, RHO, designs, poly_I  # noqa: E402

SQ2 = math.sqrt(2.0)
H = 4.0
LEN = 16.0


@dataclass(frozen=True)
class P:
    r_pin: float = 1.0        # pin radius (Ø2.0)
    c: float = 0.15           # radial clearance of the groove
    tz: float = 0.4           # finger height (Z) tolerance, +-: groove is a stadium widened along Z
    w_t: float = -3.9         # nominal pin tip depth in the row frame (back face of the brick is w = -4)
    dy: float = 0.3           # finger depth (Y) tolerance, +-
    floor_gap: float = 0.1    # groove floor below the deepest tip
    env: float = 4.7          # sleeve stays in the hidden quadrant u', w' in [-env, 0]  (sweeps |u_row| <= env)
    r_env: float = 5.4        # ... and inside this radius (how far it reaches back mid-turn)
    t_w: float = 1.0          # sleeve wall
    u_a: float = -2.0         # turn starts (theta 0) at finger u = u_a ...
    u_b: float = 2.0          # ... and ends (theta 90) at u = u_b, top end, -X pass
    dwell: float = 0.5        # sleeve continues this far (in u) past the end of the turn
    s_clip: float = 1.0       # top block ends at s = +s_clip (bottom block at -s_clip)
    e_t: float = 4.5          # crossing offset of the SET finger line (top end); RESET line is at -e_t
    trim_w: float = -3.36     # ballast quadrant trimmed to w' >= trim_w (B silhouette = A silhouette)

    @property
    def R(self):
        return self.r_pin + self.c

    @property
    def w_floor(self):
        return self.w_t + self.dy + self.floor_gap


PP = P()


# ------------------------------------------------------------------ motion law (top end, -X pass)
def cyc(x):
    x = np.clip(x, 0.0, 1.0)
    return x - np.sin(2 * np.pi * x) / (2 * np.pi)


def theta_set(u, p: P = PP):
    """Brick angle (rad) while the SET pin is at row u, for a brick that starts in A."""
    return 0.5 * np.pi * cyc((np.asarray(u, float) - p.u_a) / (p.u_b - p.u_a))


def dtheta_set(u, p: P = PP):
    x = (np.asarray(u, float) - p.u_a) / (p.u_b - p.u_a)
    inside = (x > 0) & (x < 1)
    return np.where(inside, 0.5 * np.pi * (1 - np.cos(2 * np.pi * x)) / (p.u_b - p.u_a), 0.0)


def rot(v, th):
    """Rotate 2-D vector(s) (u, w) by th (rad, +u -> +w)."""
    c, s = math.cos(th), math.sin(th)
    v = np.asarray(v, float)
    return np.stack([c * v[..., 0] - s * v[..., 1], s * v[..., 0] + c * v[..., 1]], -1)


# ------------------------------------------------------------------ pin samples (top cam)
@dataclass(frozen=True)
class Sample:
    u: float      # finger position along the pass (row u of the pin centre at dz = 0)
    th: float     # brick angle (rad)


def samples_top(part: str, p: P = PP, du=0.04, dth=math.radians(1.5)):
    """part: 'entry' (A line up to u_a), 'turn', 'bypass' (B line, whole pass), 'sleeve' (what the wall wraps)."""
    def line(u0, u1, th):
        n = max(2, int(math.ceil((u1 - u0) / du)) + 1)
        return [Sample(float(u), th) for u in np.linspace(u0, u1, n)]
    if part == "entry":
        return line(-8.0, p.u_a, 0.0)
    if part == "bypass":
        return line(-8.0, 8.0, 0.5 * math.pi)
    if part == "turn":
        out = []
        u = p.u_a
        while u < p.u_b:
            out.append(Sample(u, float(theta_set(u, p))))
            d = float(dtheta_set(u, p))
            u += min(du, dth / d) if d > 0 else du
        out.append(Sample(p.u_b, 0.5 * math.pi))
        return out
    if part == "sleeve":
        return (samples_top("entry", p, du) + samples_top("turn", p, du, dth)
                + line(p.u_b, p.u_b + p.dwell, 0.5 * math.pi))
    raise ValueError(part)


def chord(sm: Sample, s: float, R: float, p: P = PP, tz=None, nt=9):
    """u-interval (row frame) that the pin stadium (radius R, widened +-tz along Z) covers in slice s, or None."""
    tz = p.tz if tz is None else tz
    s0 = p.e_t - sm.u
    lo, hi = np.inf, -np.inf
    for t in (np.linspace(-tz, tz, nt) if tz > 0 else [0.0]):
        ds = s - (s0 + t / SQ2)
        if abs(ds) < R:
            h = math.sqrt(R * R - ds * ds)
            uc = sm.u + t / SQ2
            lo, hi = min(lo, uc - h), max(hi, uc + h)
    return None if lo > hi else (lo, hi)


def strip(sm: Sample, iv, w_in: float, w_out: float = -30.0):
    """Row-frame strip u in iv, w in [w_out, w_in], turned into the body frame."""
    a, b = iv
    q = np.array([[a, w_out], [b, w_out], [b, w_in], [a, w_in]])
    return Polygon(rot(q, -sm.th))


def _union_slice(smps, s, R, w_in, p, tz=None):
    polys = []
    for sm in smps:
        iv = chord(sm, s, R, p, tz)
        if iv is not None:
            polys.append(strip(sm, iv, w_in))
    return unary_union(polys) if polys else Polygon()


ENV = None


def env_poly(p: P = PP):
    return box(-p.env, -p.env, 0, 0).intersection(Point(0, 0).buffer(p.r_env, 256))


@lru_cache(maxsize=None)
def _parts(p: P = PP):
    return {k: samples_top(k, p) for k in ("entry", "turn", "bypass", "sleeve")}


def top_cut(s, p: P = PP):
    sm = _parts(p)
    return _union_slice(sm["entry"] + sm["turn"] + sm["bypass"], s, p.R, p.w_floor, p)


def top_sleeve(s, p: P = PP):
    """Cam block of the top end in slice s: the whole hidden quadrant (clipped to r_env) from s_clip to the end face.
    (A block that only wraps the groove with a 1 mm wall and runs in to the hub weighs the same to within 3 mg, so
    the plain block is used: it is simpler to print and to read.)"""
    if s > LEN / 2 or s < p.s_clip:
        return Polygon()
    return env_poly(p)


def swap(g):
    """(u', w') -> (w', u'): together with s -> -s this is the 180 deg turn about the body diagonal."""
    return affinity.affine_transform(g, [0, 1, 1, 0, 0, 0])


def cut_all(s, p: P = PP):
    return unary_union([top_cut(s, p), swap(top_cut(-s, p))])


def sleeve_all(s, p: P = PP):
    return unary_union([top_sleeve(s, p), swap(top_sleeve(-s, p))])


# ------------------------------------------------------------------ brick body (S5 with the ballast quadrant trimmed)
@lru_cache(maxsize=None)
def s5s_sections(trim_w: float = PP.trim_w):
    d = designs()["S5 L walls + quadrant ballast (no web)"]
    mid = unary_union([g for g, f in d["parts"]])
    cut = box(0, -10, 10, trim_w)
    return mid.difference(cut), d["cap"].difference(cut), mid, d["cap"]


def base_section(s, trimmed=True):
    mid_t, cap_t, mid, cap = s5s_sections()
    if s < -LEN / 2 or s > LEN / 2:
        return Polygon()
    in_cap = s < -LEN / 2 + CAP_BOT or s > LEN / 2 - CAP_TOP
    if trimmed:
        return cap_t if in_cap else mid_t
    return cap if in_cap else mid


def section(s, p: P = PP, with_cam=True):
    b = base_section(s)
    if b.is_empty:
        return b
    if with_cam:
        b = b.union(sleeve_all(s, p)).difference(cut_all(s, p))
    return b.difference(HOLE)


# ------------------------------------------------------------------ mass properties
def mass_props(p: P = PP, ds=0.1, with_cam=True, trimmed=True):
    m = 0.0; mc = np.zeros(2); J = 0.0; ms = 0.0
    for s in np.arange(-LEN / 2 + ds / 2, LEN / 2, ds):
        if with_cam:
            g = section(s, p)
        else:
            g = base_section(s, trimmed).difference(HOLE)
        if g.is_empty:
            continue
        dm = RHO * g.area * ds
        m += dm; ms += dm * s
        mc += dm * np.array(g.centroid.coords[0])
        J += RHO * ds * poly_I(g)
    return dict(m_g=m, com_uw=(mc / m).tolist(), com_s=ms / m, J_gmm2=J)


if __name__ == "__main__":
    import time
    t = time.time()
    for s in (7.5, 6.0, 4.0, 2.0, 0.5):
        g = section(s)
        print(s, round(g.area, 2), round(top_sleeve(s).area, 2), round(top_cut(s).area, 2))
    print("time", time.time() - t)
