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

# chosen infill: 100 % in the ballast half, 0 % (hollow) in the other half
BAL_HI, BAL_LO = 1.0, 0.0
G = 9.81  # m/s^2


@dataclass
class Params:
    # pixel block
    # brick geometry from Jan's flipblock.sc: 10 x 10 section, 20 long, rounded corners
    # tangent to a circle 1 mm outside the inscribed circle (R6 about the hinge)
    length: float = 20.0         # along the wire (s)
    width: float = 10.0          # across the row (u); also the depth (w): square section
    gap: float = 2.0             # between pixels and between rows
    corner_reach: float = 6.0    # the rounded corners stay inside this radius about the hinge
    corner_r_override: float = 0.0  # >0: use this corner radius instead of the reach rule
    back_r: float = 0.0          # radius of the never-visible back corner (-u,-w); 0 = sharp
    # cut-down brick: hollow out the half of the section on the front/lower-right (-u) side of
    # the diagonal through the hinge, leaving the visible front face as a skin, a rib to the
    # hinge, and an opening in the never-visible -u face. Everything left is printed solid.
    cut_light: bool = False
    skin_t: float = 1.2          # front skin, rib and diagonal wall thickness for the cut-down brick
    # hinge
    wire_d: float = 1.5
    bore_d: float = 1.55         # bore as drawn in flipblock.sc
    hinge_a: float = 0.0         # hinge = block centre + (-a, +a); centred (no offset) by decision
    # steel dowel ballast pressed into the (+u,-w) corner, at the centre of its rounding
    pin_d: float = 0.0           # 0 = none (decision: no steel dowels); kept for the comparison table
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
    finger_r: float = 0.5        # finger tip radius: Ø1.0 music-wire pin with a domed end, fits the 2 mm row gap

    @property
    def corner_r(self) -> float:
        """Corner radius whose arc just touches the circle of radius corner_reach about the centre."""
        if self.corner_r_override > 0:
            return self.corner_r_override
        return (SQ2 * self.half - self.corner_reach) / (SQ2 - 1)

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
    if p.cut_light:
        sq = sq.difference(light_pocket(p, sq))
    sq = affinity.translate(sq, -p.hinge[0], -p.hinge[1])
    if with_bore:
        sq = sq.difference(Point(0, 0).buffer(p.bore_d / 2, resolution=res))
    return sq


def light_pocket(p: Params, outer: Polygon) -> Polygon:
    """Pocket for the cut-down brick, in block-centred coordinates (hinge offset 0 assumed)."""
    h, t = p.half, p.skin_t
    inner = outer.buffer(-t, join_style=2)
    # light side of the diagonal u = w, keeping a diagonal wall of thickness t
    d = t * SQ2
    light = Polygon([(-50, -50 + d), (50, 50 + d), (-50, 50 + d)])
    pocket = inner.intersection(light)
    rib = box(-t / 2, 0, t / 2, h)                                  # hinge to front skin
    hub = Point(0, 0).buffer(p.bore_d / 2 + t, resolution=32)       # wall round the bore
    pocket = pocket.difference(rib).difference(hub)
    # open the never-visible -u face between the bottom wall and the rounded front corner
    window = box(-h - 1, -h + t, -h + t + 0.01, h - p.corner_r)
    pocket = unary_union([pocket, window.intersection(outer.buffer(0.5)).intersection(
        box(-h - 1, -h + t, 0, h))])
    if pocket.geom_type == "MultiPolygon":
        pocket = unary_union([g for g in pocket.geoms if g.area > 0.05])
    return pocket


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


