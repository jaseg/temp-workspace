"""v2 base geometry, in Jan's frame. Shared by every v2 analysis.

Display frame (Jan's CAD frame, flipblock.sc):
    X  horizontal, carriage travel (to the right seen from the front)
    Y  display normal, pointing AWAY from the viewer: the viewer is at -Y, the carriage BEHIND at +Y
    Z  up
Row frame of one brick (s, u, w), right-handed, origin on the brick's hinge (centre of the wire):
    s  along the wire = brick long axis, pointing top-right:  e_s = ( 1, 0, 1)/sqrt2
    u  across the row, in the display plane, up-left:          e_u = (-1, 0, 1)/sqrt2
    w  towards the viewer:                                     e_w = ( 0,-1, 0)
States: A = theta 0 (the +w face shows), B = theta +90 deg (turned about +s, +u goes to +w: the +u face shows).
Only the +w and +u faces are ever visible. Gravity in the (u, w) plane is g/sqrt2 along -u; along the
wire g/sqrt2 along -s. Bistability needs the CoM in the (+u, -w) quadrant (in state A).

Layout: bricks 16 long (s) x 8 x 8, 2 mm gaps all round: row pitch 10 (u), pitch along a row 18 (s),
odd rows shifted 9 along s. A horizontal line crosses a new row every 10*sqrt2 = 14.14 mm of X, and its
crossing point moves 1 mm along s (relative to the brick lattice) from one row to the next.

Lever finger (Jan): pivot axis vertical (Z), solenoid lying flat; the lever swings in a horizontal plane so
the tip moves (mostly) along Y, into or out of the bricks' space from behind. Carriage target 0.5 m/s,
stepper + rollers on 2020 extrusion: expect slack, so tolerances matter.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

SQ2 = math.sqrt(2.0)
E_S = np.array([1.0, 0.0, 1.0]) / SQ2
E_U = np.array([-1.0, 0.0, 1.0]) / SQ2
E_W = np.array([0.0, -1.0, 0.0])
R_ROW = np.vstack([E_S, E_U, E_W])  # rows: display -> row:  suw = R_ROW @ (xyz - hinge)


@dataclass(frozen=True)
class Layout:
    length: float = 16.0
    width: float = 8.0        # section is width x width
    gap: float = 2.0
    corner_reach: float = 4.75  # rounded corners (+u,-w), (-u,+w) stay inside this radius; 5.0 = touching rows
    wire_d: float = 1.5
    bore_d: float = 1.6

    @property
    def half(self):
        return self.width / 2

    @property
    def pitch_u(self):
        return self.width + self.gap

    @property
    def pitch_s(self):
        return self.length + self.gap

    @property
    def corner_r(self):
        # rounding radius so the rounded corner reaches corner_reach from the hinge
        return (SQ2 * self.half - self.corner_reach) / (SQ2 - 1)

    @property
    def row_dx(self):
        """X distance between successive row crossings of a horizontal line."""
        return self.pitch_u * SQ2


L0 = Layout()


def hinge_xyz(j: int, i: int, lay: Layout = L0):
    """Hinge (brick centre) of brick i in row j, in the display frame. Row j has its wire on u = j*pitch_u."""
    s = i * lay.pitch_s + (lay.pitch_s / 2) * (j % 2)
    u = j * lay.pitch_u
    return s * E_S + u * E_U


def to_row(xyz, j: int, i: int, lay: Layout = L0):
    """Display -> row frame of brick (j, i). xyz: (..., 3)."""
    return (np.asarray(xyz) - hinge_xyz(j, i, lay)) @ R_ROW.T


def to_display(suw, j: int, i: int, lay: Layout = L0):
    return np.asarray(suw) @ R_ROW + hinge_xyz(j, i, lay)


def crossing_offset(z_path: float, j: int, lay: Layout = L0):
    """Where a horizontal path at height Z crosses row j's wire line, as s relative to the nearest brick
    centre of that row (in (-pitch_s/2, pitch_s/2])."""
    # on row j: u = j*pitch_u; a point s*E_S + u*E_U has Z = (s + u)/sqrt2
    s = SQ2 * z_path - j * lay.pitch_u
    s0 = (lay.pitch_s / 2) * (j % 2)
    e = (s - s0) % lay.pitch_s
    return e - lay.pitch_s if e > lay.pitch_s / 2 else e
