"""Board layout of the carrier for the Radxa NX5 (carrier.kicad_pcb), built with the pcbnew API.

usage: python3 gen/carrier_pcb.py <output directory> [-pads] [-noroute]

Coordinates are millimetres with the centre of the module socket J2 as origin, x to the
right and y down, seen from the front (the side that carries the socket).

Floorplan, 90 x 78.5 mm, four layers (front, ground, ground + 5 V area, back):

    front  module socket J2 in the middle, the module lies over the upper part of the board;
           USB-C data J5 and USB-C power J6 on the lower edge; supplies on the right;
           buttons, UART and fan headers in the strips beside the module.
    back   the two camera FFC connectors under the module, HDMI J4 on the lower edge
           with its coupling, pull-down and ESD parts.

Why the connectors sit where they do: seen from the front, the socket's lane order for
HDMI is the mirror image of the connector's, so the HDMI connector is on the back.  The
pairs then only need their P and N swapped, which the layer change does (see twist()).
USB-C has pads in two rows; the row next to the board edge (B) is reached from the back.
"""
import json
import math
import os
import sys

import numpy as np
import pcbnew
import carrier_board
from kipcb import Board
from maze import Router
from sensor_pcb import two, length, offset

X1, X2, Y1, Y2 = -45.0, 45.0, -46.0, 32.5       # board outline
W_DP, S_DP = 0.2, 0.5                           # pair track width and centre spacing (pads are 0.5 mm pitch)
W_ESC = 0.15

J1_AT, J3_AT = (-31.0, -22.0), (-12.0, -22.0)   # camera A, camera B (back)
J4_AT = (-16.0, 28.3)                           # HDMI (back)
J5_AT = (1.0, 27.8)                             # USB-C data
J6_AT = (28.0, 28.8)                            # USB-C power


def col(x, y, steps, s=1):
    """Polyline that runs along y (s = +1 down, -1 up) and moves sideways with 45 degree jogs.
    steps: (new x, y where the jog starts)."""
    pts = [(x, y)]
    for nx, ya in steps:
        if abs(nx - x) > 1e-6:
            pts += [(x, ya), (nx, ya + s * abs(nx - x))]
            x = nx
        else:
            pts.append((x, ya))
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    return out


def ref_on(B, net, prefix, pin=None):
    """Reference of the part of this kind that has a pin on the net."""
    r = sorted(ref for (ref, p), n in B.padnet.items()
               if n == net and ref.rstrip("0123456789") == prefix and (pin is None or p == str(pin)))
    assert len(r) == 1, (net, prefix, r)
    return r[0]


def esd(B, ref, x, y, side):
    """Flow-through ESD array with its pins 1, 2, 4, 5 at x - 1.0, - 0.5, + 0.5, + 1.0."""
    for rot in (90, 270):
        f = B.place(ref, x, y, rot, side) if ref not in B.fp else B.fp[ref]
        f.SetOrientationDegrees(rot)
        if B.pad(ref, 1)[0] < B.pad(ref, 5)[0]:
            break
    assert abs(B.pad(ref, 1)[0] - (x - 1.0)) < 1e-3 and abs(B.pad(ref, 10)[0] - (x - 1.0)) < 1e-3
    for nc, line in ((10, 1), (9, 2), (7, 4), (6, 5)):      # unconnected pins that lie on the same track
        n = B.padnet.get((ref, str(line)))
        if n:
            [p for p in f.Pads() if p.GetNumber() == str(nc)][0].SetNet(B.net[n])
    return {p: B.pad(ref, p)[0] for p in (1, 2, 4, 5)}


class Lanes:
    """Keeps the track length of every pair half for the report."""
    def __init__(self, B):
        self.B, self.len = B, {}

    def t(self, net, layer, pts, w=W_DP, key=None):
        self.B.track(net, layer, pts, w)
        k = key or net
        self.len[k] = self.len.get(k, 0) + length(pts)
        return pts[-1]

    def report(self, out):
        keys = sorted(k[:-2] for k in self.len if k.endswith("_P"))
        for k in keys:
            p, n = self.len[k + "_P"], self.len[k + "_N"]
            out(f"{k}: P {p:.2f} mm, N {n:.2f} mm, P-N {p - n:+.2f}")


def twist(L, kp, kn, np_, nn, xn, y0, yt, d=1):
    """Front -> back layer change that also swaps the two halves of a pair.
    The pair arrives on the front running in +y with N at xn and P at xn + 0.5.  It leaves on the
    back with P at xn - 0.5 and N at xn.  Returns the two end points (P, N)."""
    B, xp = L.B, xn + S_DP
    L.t(np_, "F", [(xp, y0), (xp, yt)], key=kp)
    L.t(nn, "F", [(xn, y0), (xn, yt + 1.2)], key=kn)
    B.via(np_, xp, yt)
    B.via(nn, xn, yt + 1.2)
    L.t(np_, "B", [(xp, yt), (xn - S_DP, yt + 1.0), (xn - S_DP, yt + 1.2)], key=kp)
    return (xn - S_DP, yt + 1.2), (xn, yt + 1.2)


def change(L, kp, kn, np_, nn, pp, pn, y, s, a, b, first="P"):
    """Layer change a -> b of a pair running along y (direction s).  The two vias are staggered
    by 0.8 mm so that they fit at 0.5 mm pitch; both halves keep the same length.
    pp, pn: current end points.  Returns the new end points (P, N), both at y + 0.8 s."""
    B = L.B
    ya, yb = (y, y + 0.8 * s) if first == "P" else (y + 0.8 * s, y)
    L.t(np_, a, [pp, (pp[0], ya)], key=kp)
    L.t(nn, a, [pn, (pn[0], yb)], key=kn)
    B.via(np_, pp[0], ya)
    B.via(nn, pn[0], yb)
    ye = y + 0.8 * s
    if abs(ya - ye) > 1e-6:
        L.t(np_, b, [(pp[0], ya), (pp[0], ye)], key=kp)
    if abs(yb - ye) > 1e-6:
        L.t(nn, b, [(pn[0], yb), (pn[0], ye)], key=kn)
    return (pp[0], ye), (pn[0], ye)


# ------------------------------------------------------------------------------- HDMI
HDMI = [("D2", 63, 65, 1, 3, -21.9), ("D1", 69, 71, 4, 6, -19.3),      # lane, module N, P, connector P, N,
        ("D0", 75, 77, 7, 9, -16.7), ("CK", 81, 83, 10, 12, -14.1)]    # centre x in the coupling section
HDMI_ESD = {"D2": ("U2", 17.9), "D1": ("U2", 17.9), "D0": ("U3", 19.5), "CK": ("U3", 19.5)}


def hdmi(B, L):
    """Back side: layer change with swap, 220 nF, 499R to the pull-down FET, ESD array, connector."""
    pins = {}
    for ref, xc in (("U2", J4_AT[0] - 3.5), ("U3", J4_AT[0] - 0.5)):
        pins[ref] = esd(B, ref, xc, HDMI_ESD["D2" if ref == "U2" else "D0"][1], "B")
    for ref in ("U2", "U3"):                 # their ground pads are shut in between the lines
        x, y = B.pad(ref, 3)[0], min(B.pad(ref, 3)[1], B.pad(ref, 8)[1])
        B.track("GND", "B", [(x, y), (x, y - 0.57)], 0.25)
        B.via("GND", x, y - 0.57)
    for lane, mn, mp, cp, cn, cm in HDMI:
        m = {"P": f"HDMI_M_{lane}_P", "N": f"HDMI_M_{lane}_N"}
        c = {"P": f"HDMI_{lane}_P", "N": f"HDMI_{lane}_N"}
        xn, y0 = B.pad("J2", mn)
        assert abs(B.pad("J2", mp)[0] - xn - S_DP) < 1e-6
        ends = dict(zip("PN", twist(L, c["P"], c["N"], m["P"], m["N"], xn, y0, 5.8)))
        u, yu = HDMI_ESD[lane]
        for h, sgn, yr, d in (("P", -1, 13.5, "W"), ("N", 1, 14.3, "E")):
            xm = cm + sgn * 0.4
            cap = ref_on(B, c[h], "C")
            res = ref_on(B, c[h], "R")
            two(B, cap, xm, 12.4, "S")                       # pad 1 = module side, above
            two(B, res, xm + sgn * 0.32, yr, d)              # pad 1 on the line, pad 2 away from the pair
            assert B.padnet[(cap, "1")] == m[h] and B.padnet[(res, "1")] == c[h]
            L.t(m[h], "B", col(*ends[h], [(xm, 7.6), (xm, B.pad(cap, 1)[1])]), key=c[h])
            xe = pins[u][{("D2", "P"): 1, ("D2", "N"): 2, ("D1", "P"): 4, ("D1", "N"): 5,
                          ("D0", "P"): 1, ("D0", "N"): 2, ("CK", "P"): 4, ("CK", "N"): 5}[(lane, h)]]
            xc, yc = B.pad("J4", cp if h == "P" else cn)
            assert B.padnet[("J4", str(cp if h == "P" else cn))] == c[h]
            L.t(c[h], "B", col(xm, B.pad(cap, 2)[1], [(xe, 15.0), (xc, yu + 0.8), (xc, yc)]))


# ------------------------------------------------------------------------------- USB
def usb(B, L):
    jx, jy = J5_AT
    pad = lambda p: B.pad("J5", p)
    e6 = esd(B, "U6", jx - 1.25, 18.8, "F")     # A2 A3 A5 A6
    e7 = esd(B, "U7", jx + 1.25, 20.9, "F")     # A7 A8 A10 A11
    e8 = esd(B, "U8", jx - 1.5, 21.2, "B")      # B11 B10 B8 B7
    e9 = esd(B, "U9", jx + 1.0, 19.0, "B")      # B6 B5 B3 B2
    assert abs(e6[1] - pad("A2")[0]) < 1e-3 and abs(e7[5] - pad("A11")[0]) < 1e-3
    assert abs(e8[1] - pad("B11")[0]) < 1e-3 and abs(e9[5] - pad("B2")[0]) < 1e-3
    for u, pins in (("U6", ("A2", "A3", "A5", "A6")), ("U7", ("A7", None, "A10", "A11")),
                    ("U8", ("B11", "B10", None, "B7")), ("U9", ("B6", "B5", "B3", "B2"))):
        for n, p in zip((1, 2, 4, 5), pins):
            assert p is None or B.padnet[(u, str(n))] == B.padnet[("J5", p)], (u, n, p)

    # --- supply, configuration and USB 2.0 pins: a via right at each pad, because the pads on both
    # sides carry the fast pairs.  Row A leaves upwards, row B under the connector body.
    mate = {1: 10, 2: 9, 4: 7, 5: 6}
    far = lambda u, pin: min(B.pad(u, pin)[1], B.pad(u, mate[pin])[1])      # through both pads of the array
    for a, b in (("A4", "B9"), ("A9", "B4")):            # VBUS: the two rows are joined between the rows
        B.track("VBUS_DATA", "F", [pad(a), pad(b)], 0.25)
    for name, u, pin in (("A5", "U6", 4), ("A6", "U6", 5), ("A7", "U7", 1)):
        x, y = pad(name)
        B.track(B.padnet[("J5", name)], "F", [(x, y), (x, far(u, pin))], W_DP)
    for name, dy, u, pin in (("B9", 1.95, None, 0), ("B7", 1.15, "U8", 5), ("B6", 1.95, "U9", 1),
                             ("B5", 1.15, "U9", 2), ("B4", 1.95, None, 0)):
        x, y = pad(name)
        net = B.padnet[("J5", name)]
        B.track(net, "F", [(x, y), (x, y + dy)], W_DP)
        B.via(net, x, y + dy)
        if u:
            B.track(net, "B", [(x, y + dy), (x, far(u, pin))], W_DP)

    # USB 2.0: each half has a front piece (row A) and a back piece (row B).  They are joined above
    # the arrays, where neither side has pads; the router takes them on to the module from there.
    B.track("USB_D_P", "F", [(jx - 0.25, far("U6", 5)), (jx - 0.25, 18.2), (jx, 17.95)], W_DP)
    B.via("USB_D_P", jx, 17.95)
    B.track("USB_D_P", "B", [(jx, far("U9", 1)), (jx, 17.95)], W_DP)
    B.track("USB_D_N", "F", [(jx + 0.25, far("U7", 1)), (jx + 0.25, 20.1), (jx + 0.75, 19.6), (jx + 0.75, 16.25)], W_DP)
    B.via("USB_D_N", jx + 0.75, 16.25)
    B.track("USB_D_N", "B", [(jx - 0.5, far("U8", 5)), (jx - 0.5, 17.5), (jx + 0.75, 16.25)], W_DP)
    # CC1 leaves its array upwards on the front; its via needs the one gap between RX1 and TX2 on the back
    B.track("USB_CC1", "F", [(jx - 0.75, far("U6", 4)), (jx - 0.75, 15.5), (jx - 0.1, 14.85), (jx + 0.35, 14.85),
                             (jx + 0.6, 14.6), (jx + 0.85, 14.6)], 0.15)
    B.via("USB_CC1", jx + 0.85, 14.6)

    # VBUS of the data port: back-side trunk below the row B vias, to the bulk capacitor, the diode
    # and (thin) the sense pin of the port controller
    yt = jy - 0.6
    for x, s in ((pad("B9")[0], 1), (pad("B4")[0], 1)):
        y = pad("B9")[1] + 1.95
        B.track("VBUS_DATA", "B", [(x, y), (x, yt - 0.4), (x + 0.4 * s, yt)], 0.4)
    xd, yd = B.pad("D2", 2)
    xv = xd - 1.7
    xs, xc = B.pad("U5", 2)[0] - 1.05, B.pad("C23", 1)[0]
    stops = [pad("B9")[0] + 0.4, pad("B4")[0] + 0.4, xs, xc]          # every joint is a track end
    for a, b in zip(stops, stops[1:]):
        B.track("VBUS_DATA", "B", [(a, yt), (b, yt)], 0.5)
    B.track("VBUS_DATA", "B", [(xc, yt), (xv - (yt - yd) + 0.4, yt), (xv, yd + 0.4), (xv, yd - 0.4)], 0.5)
    for dy in (-0.4, 0.4):
        B.via("VBUS_DATA", xv, yd + dy)
        B.track("VBUS_DATA", "F", [(xv, yd + dy), (xd - 0.6, yd + dy)], 0.5)
    xc, yc = B.pad("C23", 1)
    B.via("VBUS_DATA", xc, yt)
    B.track("VBUS_DATA", "F", [(xc, yt), (xc, yc)], 0.3)
    xs, ys = B.pad("U5", 2)
    B.track("VBUS_DATA", "F", [(xs, ys), (xs - 0.85, ys)], 0.15)
    B.via("VBUS_DATA", xs - 1.05, ys)
    B.track("VBUS_DATA", "B", [(xs - 1.05, ys), (xs - 1.05, yt)], 0.15)

    # port controller: its bus and interrupt pins sit in a row of 0.5 mm pitch, fanned out by hand
    x, y = B.pad("U5", 5)
    B.track("TCPC_INT_N", "F", [(x, y), (x, y + 1.1), (x + 0.55, y + 1.65), B.pad("R21", 1)], 0.15)
    x, y = B.pad("U5", 6)
    B.track("TCPC_SCL", "F", [(x, y), (x, y + 0.9)], 0.15)
    B.via("TCPC_SCL", x, y + 0.9)
    x, y = B.pad("U5", 7)
    B.track("TCPC_SDA", "F", [(x, y), (x, y + 0.3), (x + 0.45, y + 0.75), (x + 1.05, y + 0.75)], 0.15)
    B.via("TCPC_SDA", x + 1.05, y + 0.85)

    # ground of the two arrays left of centre: their ground pads are shut in between the lines
    gx, gy = B.pad("U6", 3)[0], max(B.pad("U6", 3)[1], B.pad("U6", 8)[1]) + 0.57
    B.track("GND", "F", [(gx, gy - 0.57), (gx, gy)], 0.25)
    B.via("GND", gx, gy)
    ux, uy = B.pad("U8", 3)[0], min(B.pad("U8", 3)[1], B.pad("U8", 8)[1])
    B.track("GND", "B", [(gx, gy), (ux, gy + abs(gx - ux)), (ux, max(B.pad("U8", 3)[1], B.pad("U8", 8)[1]))], 0.2)

    # --- lane 1 crosses the HDMI section on the front, in two runs below the HDMI vias
    # RX1 (connector row B): front -> swap -> back -> ESD -> vias under the connector body
    xn, y0 = B.pad("J2", 45)
    xt = jx + 0.2                                  # N on the front where the pair turns down
    c = [(xn + 0.25, y0), (xn + 0.25, 7.9), (xn + 0.75, 8.4), (xt - 0.25, 8.4), (xt + 0.25, 8.9), (xt + 0.25, 9.6)]
    pair(L, "USB_RX1", "F", c, 1)
    p, n = twist(L, "USB_RX1_P", "USB_RX1_N", "USB_RX1_P", "USB_RX1_N", xt, 9.6, 10.0)
    xp, xnn = pad("B11")[0], pad("B10")[0]
    pp = L.t("USB_RX1_P", "B", col(*p, [(xp, 15.4), (xp, pad("B11")[1] + 0.5)]))
    pn = L.t("USB_RX1_N", "B", col(*n, [(xnn, 15.4), (xnn, pad("B11")[1] + 0.5)]))
    under(L, "USB_RX1", pp, pn, pad("B11"), pad("B10"))

    # TX1 (connector row A): front -> swap -> back with the 220 nF -> front -> ESD -> pads
    xn, y0 = B.pad("J2", 39)
    xt = pad("A3")[0]
    c = [(xn + 0.25, y0), (xn + 0.25, 9.3), (xn + 0.75, 9.8), (xt - 0.25, 9.8), (xt + 0.25, 10.3), (xt + 0.25, 10.6)]
    pair(L, "USB_TX1_M", "F", c, 1, key="USB_TX1")
    p, n = twist(L, "USB_TX1_P", "USB_TX1_N", "USB_TX1_M_P", "USB_TX1_M_N", xt, 10.6, 11.0)
    xc = xt - 0.25
    ends = {}
    for h, q, sgn in (("P", p, -1), ("N", n, 1)):
        cap = ref_on(B, f"USB_TX1_{h}", "C")
        xm = xc + sgn * 0.4
        two(B, cap, xm, 13.6, "S")
        assert B.padnet[(cap, "1")] == f"USB_TX1_M_{h}"
        L.t(f"USB_TX1_M_{h}", "B", col(*q, [(xm, 12.6), (xm, B.pad(cap, 1)[1])]), key=f"USB_TX1_{h}")
        x = pad("A2" if h == "P" else "A3")[0]
        ends[h] = L.t(f"USB_TX1_{h}", "B", col(xm, B.pad(cap, 2)[1], [(x, 14.5), (x, 14.8)]))
    pp, pn = change(L, "USB_TX1_P", "USB_TX1_N", "USB_TX1_P", "USB_TX1_N", ends["P"], ends["N"], 15.0, 1, "B", "F",
                    first="N")
    L.t("USB_TX1_P", "F", [pp, pad("A2")])
    L.t("USB_TX1_N", "F", [pn, pad("A3")])

    # RX2 (row A): front all the way
    for h, m, a in (("N", 161, "A10"), ("P", 163, "A11")):
        x0, y0 = B.pad("J2", m)
        x = pad(a)[0]
        L.t(f"USB_RX2_{h}", "F", col(x0, y0, [(x, 11.6), pad(a)]))

    # TX2 (row B): inner socket row -> between the rows -> back with the 220 nF -> ESD -> under the body
    pn0, pp0 = B.pad("J2", 166), B.pad("J2", 168)
    pp, pn = change(L, "USB_TX2_P", "USB_TX2_N", "USB_TX2_M_P", "USB_TX2_M_N", pp0, pn0, -2.4, 1, "F", "B")
    xc = (pp[0] + pn[0]) / 2
    ends = {}
    for h, q, sgn in (("P", pp, 1), ("N", pn, -1)):
        cap = ref_on(B, f"USB_TX2_{h}", "C")
        xm = xc + sgn * 0.4
        two(B, cap, xm, 9.0, "S")
        assert B.padnet[(cap, "1")] == f"USB_TX2_M_{h}"
        L.t(f"USB_TX2_M_{h}", "B", col(*q, [(xm, 7.4), (xm, B.pad(cap, 1)[1])]), key=f"USB_TX2_{h}")
        x = pad("B2" if h == "P" else "B3")[0]
        ends[h] = L.t(f"USB_TX2_{h}", "B", col(xm, B.pad(cap, 2)[1], [(x, 9.9), (x, pad("B2")[1] + 0.5)]))
    under(L, "USB_TX2", ends["P"], ends["N"], pad("B2"), pad("B3"))


def pair(L, name, layer, centre, p_side, key=None):
    """Both halves of a pair along a centre line (list of points), mitred.
    p_side: +1 puts P at +x while the line runs in +y (and at -x while it runs in -y)."""
    k = key or name
    for h, side in (("P", p_side), ("N", -p_side)):
        L.t(f"{name}_{h}", layer, offset(centre, side * S_DP / 2), key=f"{k}_{h}")


def under(L, name, pp, pn, padp, padn):
    """Back -> front under the USB-C body for a pair that ends on the connector's row B.
    The two vias are spread to 0.8 mm and pushed away from the connector centre, which leaves
    room for the vias of the pins between the pairs."""
    for h, q, pad, o in (("P", pp, padp, pp[0] - pn[0]), ("N", pn, padn, pn[0] - pp[0])):
        out = math.copysign(1, q[0] - J5_AT[0])
        v = (round(q[0] + math.copysign(0.15, o) + 0.25 * out, 3), pad[1] + 1.15)
        L.t(f"{name}_{h}", "B", [q, (q[0], pad[1] + 0.7), v])
        L.B.via(f"{name}_{h}", *v)
        L.t(f"{name}_{h}", "F", [v, (q[0], pad[1] + 0.7), pad])


# ------------------------------------------------------------------------------- CSI
#       lane: module N, P, connector N, P, route
CAM_A = {"D0": (3, 5, 2, 3, "B"), "D1": (15, 17, 5, 6, "B"), "CLK": (9, 11, 8, 9, "P"),
         "D2": (4, 6, 11, 12, "F"), "D3": (16, 18, 14, 15, "F")}
CAM_B = {"D0": (46, 48, 2, 3, "F"), "D1": (58, 60, 5, 6, "B"), "CLK": (52, 54, 8, 9, "F"),
         "D2": (40, 42, 11, 12, "P"), "D3": (64, 66, 14, 15, "F")}
# y where each lane starts its sideways move, or a list of centre-line points for the long ones
JOG_A = {"D0": -1.2, "D1": 0.3, "CLK": -6.0, "D2": -5.7, "D3": -5.7}
JOG_B = {"D0": -7.6, "D1": -8.2, "CLK": -7.6, "D3": -7.6,
         "D2": [(-23.375, -8.0), (-21.375, -10.0), (-14.0, -10.0), (-12.0, -12.0)]}


def csi(B, L, cam, conn, lanes, jog):
    """Module socket -> FFC connector on the back.  The lane order of the socket differs from the
    connector's, so the lanes are spread over front, back and the second inner layer."""
    yv = B.pad(conn, 1)[1] + 0.65 + 1.3            # layer change in front of the connector pads
    for pin in (1, 4, 7, 10, 13, 16, 19):          # ground pins: a via behind each pad, under the body
        x, y = B.pad(conn, pin)
        assert B.padnet[(conn, str(pin))] == "GND"
        B.track("GND", "B", [(x, y), (x, y - 1.0)], 0.25)
        B.via("GND", x, y - 1.0)
    for lane, (mn, mp, cn, cp, route) in lanes.items():
        net = {"P": f"CAM{cam}_{lane}_P", "N": f"CAM{cam}_{lane}_N"}
        pm = {"P": B.pad("J2", mp), "N": B.pad("J2", mn)}
        pc = {"P": B.pad(conn, cp), "N": B.pad(conn, cn)}
        assert B.padnet[(conn, str(cp))] == net["P"] and B.padnet[("J2", str(mp))] == net["P"]
        assert pm["P"][0] - pm["N"][0] == S_DP and abs(pc["P"][0] - pc["N"][0] - S_DP) < 1e-6
        outer = pm["P"][1] > 0
        p, n = pm["P"], pm["N"]
        layer = "F"
        if route != "F" or outer:                  # leave the front right at the socket
            y = 2.5 if outer else -5.8
            layer = route if route != "F" else "B"
            p, n = change(L, net["P"], net["N"], net["P"], net["N"], p, n, y, -1, "F", layer, first="N")
        if isinstance(jog[lane], list):
            dx = [pc[h][0] - pm[h][0] for h in "PN"]
            assert abs(dx[0] - dx[1]) < 1e-6
            centre = [((p[0] + n[0]) / 2, p[1])] + [(x, y) for x, y in jog[lane]] + \
                     [((pc["P"][0] + pc["N"][0]) / 2, yv + 0.3)]
            pair(L, f"CAM{cam}_{lane}", layer, centre, -1)
            p, n = (pc["P"][0], yv + 0.3), (pc["N"][0], yv + 0.3)
        else:
            p = L.t(net["P"], layer, col(*p, [(pc["P"][0], jog[lane]), (pc["P"][0], yv + 0.3)], s=-1))
            n = L.t(net["N"], layer, col(*n, [(pc["N"][0], jog[lane]), (pc["N"][0], yv + 0.3)], s=-1))
        if layer != "B":
            p, n = change(L, net["P"], net["N"], net["P"], net["N"], p, n, yv, -1, layer, "B")
        L.t(net["P"], "B", [p, pc["P"]])
        L.t(net["N"], "B", [n, pc["N"]])


# ------------------------------------------------------------------------------- placement
# name: (x, y, rotation or direction for two-pin parts, side)
PLACE = {
    # power input, front, lower right
    "R23": (26.75, 21.9, "N", "F"), "R24": (29.75, 21.9, "N", "F"), "R22": (23.0, 22.0, "W", "F"),
    "D1": (20.6, 18.6, 0, "F"), "C24": (25.5, 18.6, "N", "F"), "C25": (28.0, 18.6, "N", "F"),
    "C26": (30.2, 18.6, "N", "F"), "D2": (14.6, 25.6, 90, "F"),
    # module supply decoupling
    "C32": (28.3, 7.2, "E", "F"), "C33": (32.0, 7.2, "E", "F"), "C34": (35.2, 7.2, "E", "F"),
    # 1.8 V regulator
    "U11": (37.0, 10.8, 0, "F"), "C30": (34.4, 10.8, "N", "F"), "C31": (39.6, 10.8, "N", "F"),
    # 3.3 V buck
    "U10": (36.5, 17.0, 0, "F"), "C27": (33.3, 17.0, "N", "F"), "L1": (40.2, 16.6, "N", "F"),
    "C28": (42.9, 14.6, "S", "F"), "C29": (42.9, 18.4, "S", "F"),
    "R25": (38.6, 13.6, "E", "F"), "R26": (36.2, 13.6, "E", "F"),
    # Type-C port controller
    "U5": (9.8, 19.6, 0, "F"), "C19": (12.4, 18.6, "N", "F"), "C20": (12.4, 20.6, "N", "F"),
    "C21": (7.2, 23.4, "S", "F"), "C22": (8.4, 23.4, "S", "F"), "R21": (10.4, 23.4, "S", "F"),
    "C23": (9.6, 25.9, "E", "F"),
    # strips beside the module
    "J8": (-42.3, -20.0, 0, "F"), "D3": (-42.3, -10.0, "S", "F"), "R27": (-42.3, -7.4, "S", "F"),
    "SW1": (41.6, -34.6, 90, "F"), "SW2": (41.6, -26.9, 90, "F"), "SW3": (41.6, -19.2, 90, "F"),
    "J7": (42.3, -10.3, 0, "F"),
    # camera connector decoupling, back
    "C2": (-24.5, -17.4, "N", "B"), "C1": (-22.8, -17.4, "N", "B"),
    "C4": (-5.5, -17.4, "N", "B"), "C3": (-3.8, -17.4, "N", "B"),
    # HDMI side-band, back: level shifters, hot-plug inverter, 5 V switch, pull-down switch
    "Q3": (-10.3, 9.0, 0, "B"), "R13": (-10.3, 11.0, "E", "B"), "R14": (-10.3, 12.3, "E", "B"),
    "Q4": (-7.4, 9.0, 0, "B"), "R15": (-7.4, 11.0, "E", "B"), "R16": (-7.4, 12.3, "E", "B"),
    "Q2": (-4.5, 9.0, 0, "B"), "R11": (-4.5, 11.0, "E", "B"), "R12": (-4.5, 12.3, "E", "B"),
    "Q5": (-9.0, 15.0, 0, "B"), "R17": (-9.0, 17.0, "E", "B"), "R18": (-6.4, 17.0, "E", "B"),
    "R19": (-6.4, 15.0, "E", "B"),
    "U1": (-6.3, 20.8, 0, "B"), "C13": (-3.8, 17.6, "N", "B"), "C14": (-9.2, 21.0, "N", "B"),
    "R20": (-3.4, 20.2, "N", "B"),
    "Q1": (-25.8, 13.0, 0, "B"), "R9": (-25.8, 15.0, "E", "B"), "R10": (-25.8, 16.3, "E", "B"),
}


A_5V = [(13.0, -8.0), (X2, -8.0), (X2, Y2), (13.0, Y2)]     # 5 V area on the second inner layer
HOLES = [(x, y) for x in (-41.5, 41.5) for y in (Y1 + 3.5, Y2 - 3.5)]
WIDTH = {"VBUS_PWR": 0.5, "SW_3V3": 0.5, "+3V3": 0.25, "+1V8": 0.2,
         "USB_D_P": 0.2, "USB_D_N": 0.2}


def router(B):
    fast = {n: 0.2 for n in B.net if n.startswith(("CAM", "HDMI_", "USB_TX", "USB_RX")) and n[-2:] in ("_P", "_N") and "RST" not in n}
    R = Router(B, 46.0, extra=fast, keep=[(None, -46, -46, 46, Y1 + 0.4), (None, -46, Y2 - 0.4, 46, 46)])
    for x, y in HOLES:
        R.fixed.append((list(R.layers), "", "circ", (x, y, 2.4)))
    return R


def autoroute(B, log=print):
    R = router(B)
    span = {}
    for (ref, pin), net in B.padnet.items():
        if ref in B.fp:
            x, y = B.pad(ref, pin)
            a = span.setdefault(net, [x, y, x, y])
            a[:] = [min(a[0], x), min(a[1], y), max(a[2], x), max(a[3], y)]
    nets = sorted((n for n in span if n not in ("GND", "+5V")), key=lambda n: span[n][2] - span[n][0] + span[n][3] - span[n][1])
    first = ["CAMA_EN", "CAMB_RST_N", "HDMI_SDA", "HDMI_SCL", "TCPC_INT_N", "+5V_HDMI", "USB_CC1", "USB_CC2", "USB_D_P", "USB_D_N", "VBUS_DATA", "TCPC_SCL", "TCPC_SDA",
             "CAMA_SDA", "CAMA_SCL", "CAMB_SDA", "CAMB_SCL"]          # pins that are easily boxed in
    nets = first + [n for n in nets if n in WIDTH and n not in first] + \
        [n for n in nets if n not in WIDTH and n not in first]
    ok = True
    only = [a[6:].split(",") for a in sys.argv if a.startswith("-only=")]
    if only:
        nets = [n for n in nets if n in only[0] or "all" in only[0] and n in first]
    for net in nets:
        if len(R.clusters(net, R.shapes())) > 1:
            r = R.route(net, WIDTH.get(net, 0.15), log=log)
            log(f"  {net}: {'ok' if r else 'FAILED'}")
            ok &= r
    if only:
        return ok
    n = R.n
    X = np.arange(n) * 0.1 - 46.0
    in5 = (X[None, :] > A_5V[0][0] + 0.4) & (X[None, :] < X2 - 0.7) & \
          (X[:, None] > A_5V[0][1] + 0.4) & (X[:, None] < Y2 - 0.7)
    ok &= R.route("+5V", 0.3, plane=in5, log=log)
    ok &= R.route("GND", 0.25, plane=np.ones((n, n), bool), log=log)
    return ok


def ground(B):
    R = router(B)
    free = R.via_free("")
    count = 0
    for i in range(int(X1) + 2, int(X2) - 1, 3):        # stitching raster where nothing is in the way
        for j in range(int(Y1) + 2, int(Y2) - 1, 3):
            a, b = R.ij(i, j)
            if free[b - 3:b + 4, a - 3:a + 4].all():
                B.via("GND", i, j)
                count += 1
    box = [(X1, Y1), (X2, Y1), (X2, Y2), (X1, Y2)]
    B.zone("GND", "F", box, clearance=0.2, solid=True, name="GND front")
    B.zone("GND", "G", box, clearance=0.2, solid=True, name="GND plane")
    rest = [(X1, Y1), (X2, Y1), A_5V[1], A_5V[0], A_5V[3], (X1, Y2)]
    B.zone("GND", "P", rest, clearance=0.2, solid=True, name="GND")
    B.zone("+5V", "P", A_5V, clearance=0.25, solid=True, name="+5V")
    B.zone("GND", "B", box, clearance=0.2, solid=True, name="GND back")
    return count


def build(out):
    s = carrier_board.build()
    B = Board(s, sys.path[0] + "/../lib/camera.pretty")
    B.rules(edge=0.2)
    B.edge([(X1, Y1), (X2, Y1), (X2, Y2), (X1, Y2)])
    B.place("J2", 0, 0, 180, "F")
    assert B.pad("J2", 1)[0] < -33 and B.pad("J2", 1)[1] > 4 and B.pad("J2", 2)[1] < -4
    B.place("J1", *J1_AT, 0, "B")
    B.place("J3", *J3_AT, 0, "B")
    for j in ("J1", "J3"):
        assert B.pad(j, 1)[0] < B.pad(j, 22)[0] and B.pad(j, 1)[1] > B.fp[j].GetPosition().y / 1e6
    B.place("J4", *J4_AT, 180, "B")
    assert B.pad("J4", 1)[0] < B.pad("J4", 19)[0] and B.pad("J4", 1)[1] < J4_AT[1]
    B.place("J5", *J5_AT, 0, "F")
    B.place("J6", *J6_AT, 0, "F")
    for x in (-41.5, 41.5):
        for y in (Y1 + 3.5, Y2 - 3.5):
            B.extra("MountingHole", "MountingHole_3.2mm_M3", "H", x, y)
    for ref, (x, y, d, side) in PLACE.items():
        if isinstance(d, str):
            two(B, ref, x, y, d, side)
        else:
            B.place(ref, x, y, d, side)
    L = Lanes(B)
    hdmi(B, L)
    usb(B, L)
    csi(B, L, "A", "J1", CAM_A, JOG_A)
    csi(B, L, "B", "J3", CAM_B, JOG_B)
    L.report(print)
    esd(B, "U4", -12.5, 16.5, "B")                # DDC, CEC and hot-plug; above connector pins 13-19
    x, y = B.pad("Q5", 2)                         # ground pad that the fill does not reach
    B.track("GND", "B", [(x, y), (x - 0.75, y)], 0.25)
    B.via("GND", x - 0.75, y)
    missing = sorted(p["ref"] for p in s.parts if p["fp"] and p["ref"] not in B.fp)
    print("not placed:", " ".join(missing))
    if "-noroute" not in sys.argv:
        print("routed:", autoroute(B))
        if not any(a.startswith("-only=") for a in sys.argv):
            print("ground vias:", ground(B))
    if "-pads" in sys.argv:
        for ref in sorted(B.fp):
            if ref not in ("J2",):
                print(ref, " ".join(f"{p.GetNumber()}:{B.padnet.get((ref, p.GetNumber()), '-')}@{B.pad(ref, p.GetNumber())}"
                                    for p in B.fp[ref].Pads() if p.GetNumber()))
    pro = out + "/carrier.kicad_pro"
    sheets = json.load(open(pro)).get("sheets") if os.path.exists(pro) else None
    B.save(out + "/carrier.kicad_pcb")
    if "-noroute" not in sys.argv:      # fill from the saved file: the filler needs a board loaded from disk
        b = pcbnew.LoadBoard(out + "/carrier.kicad_pcb")
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(out + "/carrier.kicad_pcb", b)
    if sheets:
        p = json.load(open(pro)); p["sheets"] = sheets
        json.dump(p, open(pro, "w"), indent=2, sort_keys=True)
    return B


if __name__ == "__main__":
    build(sys.argv[1])
