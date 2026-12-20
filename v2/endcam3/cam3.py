"""End cam v3: printable, wear-friendly groove in a one-piece wedge brick (16x8x8, zero-drift layout).

Changes from v2/endcam2 (Jan, 2026-12-20):
  * Printability. The brick prints standing on its top end, layers square to the wire (s). A groove wall made by the
    round pin is an overhang of angle atan|v_b / v_s|, where v_s = 1 is the pin's speed along s per mm of finger travel
    and v_b = 1 + theta'(u) * w is the speed, square to the pin, of the pin point at row depth w (w < 0, behind the
    hinge). Every wall stays within 45 deg if 0 <= theta' <= 2 / |w_max|, with |w_max| = R_ENV (no brick material lies
    further from the wire). The motion law is therefore a modified trapezoid capped at THD_MAX rad per mm of u
    (sine-squared ramps), not a cycloid: 41.7 deg worst wall, straight parts exactly 45 deg.
  * No knife edge at the end of the turn: where the turn converges onto the bypass groove (the last part of the turn,
    theta >= THETA_FAN) the groove is opened to a fan that lets the brick be anywhere between the law angle and the
    stop. The wall between the two grooves, which tapered to nothing, is gone; the remaining shoulder is >= 0.9 mm.
  * One continuous cam carrier along the whole brick, and the brick is one solid prism ("wedge"): the two visible
    faces, their R4.75 bevels, two straight flanks running back to the carrier in the never-visible quadrant. Printed
    with two perimeters and sparse infill, this is lighter than the L walls + separate blocks (every cut-in adds two
    more perimeters). The outline is symmetric about the body diagonal u' = w', so A and B look the same.

Frames as geom2.py. Body frame (s, u', w') in state A; row frame (s, u, w); p_body = R(-theta) p_row.
SET finger on the -X pass meets the top end (path s = e_t - u, u increasing); RESET finger on the +X pass meets the
bottom end; the bottom cam is the top cam turned 180 deg about the body diagonal (s -> -s, u' <-> w').
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parent / "brick"))
from sections import poly_I  # noqa: E402

SQ2 = math.sqrt(2.0)
LEN = 16.0
RHO = 1.24e-3          # g/mm^3 PLA
BORE = 1.6


@dataclass(frozen=True)
class P:
    r_pin: float = 1.0          # pin radius (Ø2.0, steel dowel pressed into the printed lever)
    c: float = 0.15             # radial clearance
    tz: float = 0.4             # finger height tolerance +-
    w_t: float = -3.9           # nominal tip depth (row w)
    dy: float = 0.3             # finger depth tolerance +-
    floor_gap: float = 0.1
    env: float = 4.7            # carrier: |u'|, |w'| <= env in the hidden quadrant
    r_env: float = 5.4          # ... and within this radius
    thd_max: float = 0.35       # max dtheta/du (rad/mm): 2/r_env = 0.370 is the 45 deg limit
    ramp: float = 1.2           # length (mm of u) of each sine-squared ramp of the law
    theta_fan: float = 90.0     # deg: from here to the stop the groove is a fan; 90 = off (the opening does the job)
    e_margin: float = 0.0       # extra push of the finger line away from the end face
    flank: tuple = (-3.4, 0.3, -1.0)   # outline: (u', w') where the flank leaves the bevel line, w' where it meets u' = -env

    @property
    def R(self):
        return self.r_pin + self.c

    @property
    def w_floor(self):
        return self.w_t + self.dy + self.floor_gap

    @property
    def turn_len(self):
        return 0.5 * math.pi / self.thd_max + self.ramp

    @property
    def u_a(self):
        return -0.5 * self.turn_len

    @property
    def u_b(self):
        return 0.5 * self.turn_len

    @property
    def e_t(self):
        # pin (with its Z widening) fully inside the end face when the turn starts
        return 8.0 - (self.R + self.tz / SQ2) + self.u_a - self.e_margin


PP = P()


# ------------------------------------------------------------------ motion law: modified trapezoid on dtheta/du
def _thd_unit(x, p: P = PP):
    """dtheta/du as a function of x = u - u_a (mm), capped at thd_max, sine-squared ramps of length ramp."""
    L, a, m = p.turn_len, p.ramp, p.thd_max
    x = np.asarray(x, float)
    up = m * np.sin(0.5 * np.pi * np.clip(x / a, 0, 1)) ** 2
    dn = m * np.sin(0.5 * np.pi * np.clip((L - x) / a, 0, 1)) ** 2
    return np.where((x <= 0) | (x >= L), 0.0, np.minimum(up, dn))


@lru_cache(maxsize=None)
def _table(p: P = PP):
    x = np.linspace(0, p.turn_len, 4001)
    d = _thd_unit(x, p)
    th = np.concatenate([[0], np.cumsum(0.5 * (d[1:] + d[:-1]) * np.diff(x))])
    th *= (0.5 * np.pi) / th[-1]          # exact 90 deg
    return x, th, d * (0.5 * np.pi) / np.trapezoid(d, x)


def theta_set(u, p: P = PP):
    x, th, _ = _table(p)
    return np.interp(np.asarray(u, float) - p.u_a, x, th, left=0.0, right=0.5 * np.pi)


def dtheta_set(u, p: P = PP):
    x, _, d = _table(p)
    return np.interp(np.asarray(u, float) - p.u_a, x, d, left=0.0, right=0.0)


def u_of_theta(th, p: P = PP):
    x, t, _ = _table(p)
    return float(np.interp(th, t, x)) + p.u_a


def rot(v, th):
    c, s = math.cos(th), math.sin(th)
    v = np.asarray(v, float)
    return np.stack([c * v[..., 0] - s * v[..., 1], s * v[..., 0] + c * v[..., 1]], -1)


# ------------------------------------------------------------------ pin samples (top cam)
@dataclass(frozen=True)
class Sample:
    u: float
    th: float


def samples_top(part: str, p: P = PP, du=0.04, dth=math.radians(1.0)):
    def line(u0, u1, th):
        n = max(2, int(math.ceil((u1 - u0) / du)) + 1)
        return [Sample(float(u), th) for u in np.linspace(u0, u1, n)]
    if part == "entry":
        return line(-9.0, p.u_a, 0.0)
    if part == "bypass":
        return line(-9.0, 9.0, 0.5 * math.pi)
    if part == "turn":
        out, u = [], p.u_a
        while u < p.u_b:
            out.append(Sample(u, float(theta_set(u, p))))
            d = float(dtheta_set(u, p))
            u += min(du, dth / d) if d > 0 else du
        out.append(Sample(p.u_b, 0.5 * math.pi))
        return out
    if part == "fan":
        # for every angle phi in [theta_fan, 90]: the pin slid at constant phi from where the law reaches phi to u_b
        out = []
        for phi in np.radians(np.arange(p.theta_fan, 90.0 + 1e-9, 1.0)):
            out += line(u_of_theta(phi, p), p.u_b, float(phi))
        return out
    raise ValueError(part)


def chord(sm: Sample, s: float, R: float, p: P = PP, tz=None, nt=9):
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
    a, b = iv
    q = np.array([[a, w_out], [b, w_out], [b, w_in], [a, w_in]])
    return Polygon(rot(q, -sm.th))


def _union_slice(smps, s, R, w_in, p, tz=None):
    polys = [strip(sm, iv, w_in) for sm in smps if (iv := chord(sm, s, R, p, tz)) is not None]
    return unary_union(polys) if polys else Polygon()


@lru_cache(maxsize=None)
def _parts(p: P = PP):
    return {k: samples_top(k, p) for k in ("entry", "turn", "bypass", "fan")}


def top_cut(s, p: P = PP):
    sm = _parts(p)
    return _union_slice(sm["entry"] + sm["turn"] + sm["fan"] + sm["bypass"], s, p.R, p.w_floor, p)


def swap(g):
    return affinity.affine_transform(g, [0, 1, 1, 0, 0, 0])


@lru_cache(maxsize=4096)
def cut_all(s, p: P = PP):
    return unary_union([top_cut(s, p), swap(top_cut(-s, p))])


# ------------------------------------------------------------------ wedge outline (one prism, whole length)
def arc(r, a0, a1, n=24):
    return [(r * math.cos(t), r * math.sin(t)) for t in np.radians(np.linspace(a0, a1, n))]


@lru_cache(maxsize=None)
def outline(p: P = PP):
    """Body-frame wedge outline, symmetric about u' = w'. From the visible corner (4, 4): the +w' face to -2.56, its
    R4.75 bevel to the diagonal point (-3.36, 3.36), a flank down at u' = -3.4 (just inside the pin's free pass),
    a straight flank out to the carrier (-env, -1), the carrier corner (clipped to r_env), and the mirror image."""
    H, RE = 4.0, 4.75
    a_face = math.degrees(math.acos(-2.56 / RE))
    wc = -math.sqrt(p.r_env ** 2 - p.env ** 2)
    fu, fw, cw = p.flank
    half = [(-2.56, H)] + arc(RE, a_face, 135.0)[1:] + [(fu, fw)] + ([(-p.env, cw)] if cw > wc + 1e-6 else []) + [(-p.env, wc)]
    a0, a1 = math.degrees(math.atan2(wc, -p.env)), math.degrees(math.atan2(-p.env, wc))
    corner = arc(p.r_env, a0, 0.5 * (a0 + a1), 12)[1:]              # up to the diagonal
    half = half + corner
    other = [(y, x) for x, y in reversed(half)]
    pts = [(H, H)] + half + other[1:]
    return Polygon(pts)


HOLE = Point(0, 0).buffer(BORE / 2, 64)


OPEN_R = 0.45                       # no material thinner than 2 x 0.45 mm (two perimeters) next to a groove
CLEAN_ZONE = box(-10, -10, 3.0, 3.0)  # cleanup only away from the visible faces and their bevel edges


@lru_cache(maxsize=4096)
def _raw_section(s, p: P = PP, with_cut=True, clean=True):
    if abs(s) > LEN / 2:
        return Polygon()
    g = outline(p)
    if with_cut:
        g = g.difference(cut_all(s, p))
        if clean:
            # morphological opening: drops slivers and knife edges, rounds every groove mouth to >= OPEN_R
            o = g.buffer(-OPEN_R, join_style=1).buffer(OPEN_R, join_style=1)
            g = g.difference(g.difference(o).intersection(CLEAN_ZONE))
            g = _largest(g)
    return g.difference(HOLE)


def _largest(g):
    return max(getattr(g, "geoms", [g]), key=lambda x: x.area) if g.geom_type != "Polygon" else g


STACK_DS = 0.05                     # slice pitch of the printable stack (half a 0.1 mm layer)


@lru_cache(maxsize=8)
def stack(p: P = PP):
    """The cleaned slices, made printable in either build direction: material in a slice must lie within STACK_DS
    (45 deg) of the slice before it, going up from either end face. The per-slice opening alone can leave a lobe that
    is cut off in one slice and kept in the next (an island hanging in air); this pass removes those."""
    ss = np.round(np.arange(-LEN / 2 + STACK_DS / 2, LEN / 2, STACK_DS), 4)
    gs = [_raw_section(float(s), p).buffer(0) for s in ss]
    hole = HOLE
    for _ in range(4):
        changed = 0.0
        for order in (range(1, len(gs)), range(len(gs) - 2, -1, -1)):
            for k in order:
                nb = gs[k - 1] if order.step == 1 else gs[k + 1]
                g = gs[k].intersection(nb.union(hole).buffer(STACK_DS + 1e-3, join_style=1))
                g = _largest(g.buffer(0)) if not g.is_empty else g
                changed += gs[k].area - g.area
                gs[k] = g
        if changed < 1e-3:
            break
    return ss, gs


def section(s, p: P = PP, with_cut=True, clean=True):
    if not (with_cut and clean):
        return _raw_section(round(float(s), 4), p, with_cut, clean)
    if abs(s) > LEN / 2:
        return Polygon()
    ss, gs = stack(p)
    k = int(np.clip(np.floor((s + LEN / 2) / STACK_DS), 0, len(ss) - 1))
    return gs[k]


# ------------------------------------------------------------------ printed mass model
def printed_slice(g, perim=0.9, infill=0.15, dense=None):
    """Mass per mm of a printed slice: solid within `perim` of every edge (outline, bore, grooves), infill elsewhere.
    dense = (polygon, fraction) or a list of them: slicer modifier regions with their own infill (first match wins)."""
    inner = g.buffer(-perim, join_style=2)
    shell = g.difference(inner)
    items = [(shell, 1.0)]
    mods = [] if dense is None else ([dense] if not isinstance(dense, list) else dense)
    rest = inner
    for dp, df in mods:
        items.append((rest.intersection(dp), df))
        rest = rest.difference(dp)
    items.append((rest, infill))
    return items


def mass_props(p: P = PP, ds=0.1, infill=0.15, dense=None, skin=0.6, solid=False):
    m = 0.0; mc = np.zeros(2); J = 0.0
    for s in np.arange(-LEN / 2 + ds / 2, LEN / 2, ds):
        g = section(s, p)
        if g.is_empty:
            continue
        cap = (LEN / 2 - abs(s)) < skin
        items = [(g, 1.0)] if (solid or cap) else printed_slice(g, infill=infill, dense=dense)
        for poly, f in items:
            if poly.is_empty or f == 0:
                continue
            dm = RHO * f * poly.area * ds
            m += dm
            mc += dm * np.array(poly.centroid.coords[0])
            J += RHO * f * ds * poly_I(poly)
    return dict(m_g=m, com_uw=(mc / m).tolist(), J_gmm2=J)


if __name__ == "__main__":
    print("turn", PP.turn_len, "u_a", PP.u_a, "e_t", PP.e_t, "outline area", outline().area)
    for s in (7.5, 5.0, 2.0, 0.0):
        print(s, round(section(s).area, 2))
