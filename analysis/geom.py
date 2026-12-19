"""Shared geometry of the flip-pixel display.

Frames
------
Display frame (x, y): x to the right, y up, viewed from the front.
Row frame (s, u, w), right-handed:
    s  along the pixel row / hinge wire, pointing top right   e_s = ( 1, 1)/sqrt2
    u  across the row, in the display plane, pointing top left e_u = (-1, 1)/sqrt2
    w  out of the display, towards the viewer
The pixel cross-section lives in the (u, w) plane. Angles are measured
counter-clockwise from +u towards +w. The pixel flips from state A
(theta = 0, front face +w visible) to state B (theta = +90 deg, the face
that was +u is now at the front).

Gravity is -y. In the (u, w) plane its component is -g/sqrt2 along u;
along the wire it is -g/sqrt2 along s.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely import affinity as _aff

SQ2 = math.sqrt(2.0)
G = 9.81  # m/s^2


@dataclass
class Params:
    # pixel block
    length: float = 16.0         # along the wire (s)
    width: float = 8.0           # across the row (u); also the depth (w): square section
    gap: float = 2.0             # between pixels and between rows
    corner_r: float = 2.5        # radius of the two rounded corners (+u,-w) and (-u,+w)
    back_r: float = 0.0          # radius of the never-visible back corner (-u,-w); 0 = sharp
    # hinge
    wire_d: float = 1.5
    bore_d: float = 1.8          # printed bore, as drawn (prints ~1.65-1.7)
    hinge_a: float = 0.5         # hinge = block centre + (-a, +a); 0.5 mm recommended
    # steel dowel ballast pressed into the (+u,-w) corner, at the centre of its rounding
    pin_d: float = 0.0           # 0 = none; 2.0 recommended (ISO 2338 2x12 dowel)
    pin_len: float = 12.0
    rho_steel: float = 7.85e-3
    # printing (pixel stands on its end face)
    rho: float = 1.24e-3         # g/mm^3, PLA
    perim_t: float = 0.90        # 2 perimeters of 0.45 mm
    cap_t: float = 0.60          # bottom/top solid layers at each end face
    # friction
    mu: float = 0.35
    thrust_ro: float = 1.3       # end-face thrust ring outer radius (small = low friction)
    # actuator
    finger_r: float = 0.6        # finger tip radius (rounded tip, 1.2 mm wide, fits the 2 mm row gap)

    @property
    def half(self) -> float:
        return self.width / 2

    @property
    def pitch_u(self) -> float:
        return self.width + self.gap

    @property
    def pitch_s(self) -> float:
        return self.length + self.gap

    @property
    def pin_pos(self) -> np.ndarray:
        """Pin axis position relative to the hinge (state A): centre of the (+u,-w) rounding."""
        c = -self.hinge
        return c + np.array([self.half - self.corner_r, -self.half + self.corner_r])

    @property
    def pin_mass(self) -> float:
        return self.rho_steel * math.pi * (self.pin_d / 2) ** 2 * self.pin_len

    @property
    def hinge(self) -> np.ndarray:
        """Hinge position relative to the block centre, state A."""
        return np.array([-self.hinge_a, self.hinge_a])


def section(p: Params, with_bore: bool = True, res: int = 32) -> Polygon:
    """Pixel cross-section in state A, in hinge-centred (u, w) coordinates."""
    h = p.half
    sq = box(-h, -h, h, h)
    # round corners (+u,-w) and (-u,+w), and optionally the back corner (-u,-w)
    corners = [(p.corner_r, 1, -1), (p.corner_r, -1, 1)]
    if p.back_r > 0:
        corners.append((p.back_r, -1, -1))
    for r, su, sw in corners:
        cu, cw = su * (h - r), sw * (h - r)
        sgn_u, sgn_w = su, sw
        corner_box = box(min(cu, cu + sgn_u * r), min(cw, cw + sgn_w * r),
                         max(cu, cu + sgn_u * r), max(cw, cw + sgn_w * r))
        keep = Point(cu, cw).buffer(r, resolution=res)
        sq = sq.difference(corner_box).union(keep.intersection(corner_box))
    sq = affinity.translate(sq, -p.hinge[0], -p.hinge[1])
    if with_bore:
        sq = sq.difference(Point(0, 0).buffer(p.bore_d / 2, resolution=res))
    return sq


def pose(poly: Polygon, theta_deg: float, du: float = 0.0, dw: float = 0.0) -> Polygon:
    """Rotate a hinge-centred section about its hinge, then move the hinge to (du, dw)."""
    q = affinity.rotate(poly, theta_deg, origin=(0, 0), use_radians=False)
    return affinity.translate(q, du, dw)


def sweep(poly: Polygon, th0: float = 0.0, th1: float = 90.0, n: int = 91) -> Polygon:
    return unary_union([pose(poly, t) for t in np.linspace(th0, th1, n)])


def rot(v, theta_deg):
    t = math.radians(theta_deg)
    c, s = math.cos(t), math.sin(t)
    v = np.asarray(v, float)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


# --- display lattice -------------------------------------------------------

def pixel_centres(p: Params, n_rows: int, n_cols: int):
    """Hinge positions in the display (x, y) frame for a brick layout.

    Row j has its wire at u = j * pitch_u; odd rows are offset by half a pitch along s.
    """
    out = []
    for j in range(n_rows):
        for i in range(n_cols):
            s = i * p.pitch_s + (p.pitch_s / 2) * (j % 2)
            u = j * p.pitch_u
            out.append((j, i, s, u))
    return out


def su_to_xy(s, u):
    return (np.asarray(s) - np.asarray(u)) / SQ2, (np.asarray(s) + np.asarray(u)) / SQ2


# --- stops ------------------------------------------------------------------

STOP_CLR = 0.15  # running clearance between a sweep and the stop bar


def stop_bar(p: Params, w_lo: float | None = None, w_hi: float | None = None):
    """Stop bar between row j (hinge u=0) and row j+1 (hinge u=pitch), in row-j coordinates."""
    sec = section(p, with_bore=False)
    sw = unary_union([sweep(sec), sweep(sec).buffer(0)]).buffer(STOP_CLR)
    sw1 = _aff.translate(sw, p.pitch_u, 0)
    c = -p.hinge  # block centre rel. hinge in A
    gap_lo, gap_hi = c[0] + p.half, c[0] + p.half + p.gap
    # front of the bar flush with the B-state front faces
    w_hi = w_hi if w_hi is not None else p.half + p.hinge_a
    w_lo = w_lo if w_lo is not None else w_hi - 3.0
    strip = box(gap_lo - 0.6, w_lo, gap_hi + 0.6, w_hi)
    bar = strip.difference(sw).difference(sw1)
    # keep the piece inside the gap
    if bar.geom_type == "MultiPolygon":
        bar = max(bar.geoms, key=lambda g: g.area)
    return bar


def free_play(p: Params, bar):
    """How far row j can turn past A (CW) and row j+1 past B (CCW) before touching the bar."""
    sec = section(p, with_bore=False)
    out = {}
    for name, du, start, sgn in (("row j beyond A (CW)", 0.0, 0.0, -1), ("row j+1 beyond B (CCW)", p.pitch_u, 90.0, +1)):
        play = None
        for k in np.arange(0, 15.01, 0.05):
            if pose(sec, start + sgn * k, du=du).intersects(bar):
                play = float(k)
                break
        out[name] = play
    # and the flip itself never touches the bar
    hits = [t for t in np.arange(0, 90.01, 0.5) if pose(sec, t).intersects(bar) or pose(sec, t, du=p.pitch_u).intersects(bar)]
    out["flip touches bar"] = bool(hits)
    return out


