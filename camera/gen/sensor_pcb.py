"""IMX678 sensor head, board layout.  38 x 38 mm, four layers.

Layer use:  F.Cu   sensor only, CSI-2 pairs, control escape, ground fill
            In1.Cu solid ground
            In2.Cu supply trunks, one CSI-2 pair, ground fill
            B.Cu   every other part, one CSI-2 pair, ground fill

Board coordinates are in mm with the origin at the sensor centre, x to the
right and y down, as seen from the sensor side.  Sensor land (row, col) is at
x = row index - 6 (A..N), y = 5.5 - (col - 1).
"""
import json
import math
import os
import sys
import pcbnew
import sensor_board
from kipcb import Board, LAYER
from maze import Router

ROWS = "ABCDEFGHJKLMN"
HALF = 19.0                      # board half size
VIA, DRILL = 0.45, 0.2
W_ESC = 0.127                    # escape tracks between lands
W_SIG, W_PWR = 0.15, 0.3
W_DP, S_DP = 0.2, 0.4            # CSI-2 pair: track width, centre spacing


def ball(name):
    return (ROWS.index(name[0]) - 6.0, 5.5 - (int(name[1:]) - 1))


# ---- sensor fan-out: land -> via on the 1 mm grid between the lands -----------------
FAN = {  # net: [(ball, via x, via y)]
    "AVDD_A": [("E5", -1.5, 1), ("E8", -1.5, -2), ("E9", -1.5, -3), ("J9", 1.5, -3)],
    "AVDD_CP": [("E6", -1.5, 0)],
    "AVDD_PX": [("E7", -1.5, -1), ("J6", 2.5, 0), ("J8", 2.5, -1)],
    "VRHT": [("C5", -4.5, 1)], "VLOADLM": [("C7", -4.5, -1)], "VRLSTR": [("C4", -4.5, 3)], "VRLF": [("E4", -2.5, 2)],
    "OVDD": [("E3", -2.5, 3), ("J3", 2.5, 3), ("N5", 5.5, 1), ("E12", -2.3, -6.6)],
    "DVDD": [("G3", -0.5, 3), ("G3", 0.5, 3), ("N4", 6.5, 2), ("A4", -6.5, 2), ("C12", -4, -6.6), ("D12", -3, -6.6),
             ("K12", 3, -6.6), ("L12", 4, -6.6), ("G1", 0, 6.7)],
    "DVDD_PLL": [("J4", 1.5, 2), ("K4", 3.5, 2)],
    "SLAMODE0": [("G10", 0.5, -4)],
}
# ---- decoupling on the back: ref, centre, direction pad 1 -> pad 2, ground via -------
DEC = [
    ("C17", -0.5, 1, "E", (0.5, 1)), ("C18", -2.5, 1, "W", (-3.5, 1)),
    ("C15", -0.5, 0, "E", (0.5, 0)), ("C16", -2.5, 0, "W", (-3.5, 0)),
    ("C23", -0.5, -1, "E", (0.5, 0)),
    ("C19", -0.5, -2, "E", (0.5, -2)), ("C20", -2.5, -2, "W", (-3.5, -2)),
    ("C21", -0.5, -3, "E", (0.5, -3)), ("C22", 2.5, -3, "E", (3.5, -3)),
    ("C24", 3.9, -1, "E", (5.5, -1)),
    ("C25", -5.5, 1, "W", (-6.5, 1)), ("C28", -5.5, -1, "W", (-6.5, -1)),
    ("C26", -5.9, 3, "W", (-7.5, 3)), ("C27", -3.5, 2, "W", (-4.5, 2)),
    ("C43", -2.5, 4.4, "S", (-2.5, 6.2)), ("C42", 2.5, 2, "N", (2.5, 1)),
    ("C33", -0.5, 4, "S", (-0.5, 5)), ("C34", 0.5, 4, "S", (0.5, 5)),
    ("C36", 1.5, 3, "S", (1.5, 4)), ("C37", 1.5, 1, "N", (1.5, 0)),
    ("C38", 3.5, 3, "S", (3.5, 4)), ("C39", 3.5, 1, "N", (3.5, 0)),
    ("C40", 5.5, 1.85, "S", (4.5, 2)), ("C41", 6.85, 0.2, "N", (6.85, -1.6)),
    ("C31", -4, -7.6, "N", (-4, -8.7)), ("C32", -5.3, -7.7, "N", (-5.3, -9.4)),
    ("C29", 3, -7.6, "N", (3.0, -9.65)), ("C30", 4.3, -7.7, "N", (4.3, -9.4)),
    ("C35", -1.1, 7.6, "W", (-2.6, 7.6)),
]
STRAP_X = {"XHS": 6.2, "XVS": 8.3, "XMASTER": 10.0, "SLAMODE1": 11.4, "SLAMODE0": 12.8}
BUS_R = ["XHS", "XVS", "XMASTER", "SLAMODE1", "SLAMODE0", "XCLR"]     # sensor-side track first
BUS_R_Y = [-7.05, -7.33, -7.61, -7.89, -8.17, -8.95]


def strap_via(name):
    return (STRAP_X[name], BUS_R_Y[BUS_R.index(name)] + 0.5)


PLACE = {
    # AVDD star ferrites above the sensor, PLL ferrite on the right
    "FB2": (-2.55, -11.3, "S"), "FB3": (-1.05, -12.3, "S"), "FB1": (0.45, -11.3, "S"), "FB4": (8.8, 2.5, "E"),
    # 5 V boost and AVDD LDO, top left
    "U5": (-13.6, -12.6, 0), "L2": (-10.0, -10.7, "W"), "C11": (-16.2, -12.4, "N"), "C12": (-10.5, -13.9, "E"),
    "U6": (-5.9, -13.6, 0), "C13": (-8.45, -13.1, "N"), "C14": (-3.3, -13.8, "N"),
    "R9": (-10.3, -8.5, "W"), "R10": (-12.0, -8.0, "N"), "C2": (-13.2, -8.0, "N"),
    # 1.1 V buck, top right
    "U3": (9.0, -13.2, 0), "L1": (4.9, -14.6, "W"), "C6": (12.6, -14.15, "E"), "C7": (3.2, -12.3, "W"),
    "C8": (3.2, -10.75, "W"), "R15": (7.0, -10.9, "E"), "R16": (9.0, -10.9, "E"),
    # 1.8 V LDO, left
    "U4": (-13.6, -1.0, 90), "C9": (-10.8, 0.2, "E"), "C10": (-10.8, -2.2, "E"),
    # sequencer and its pull-ups, bottom left
    "U2": (-13.6, 8.0, 90), "C5": (-11.1, 8.2, "N"), "R13": (-14.55, 11.0, "S"),
    "R18": (-14.75, 4.9, "S"), "R17": (-13.6, 4.9, "S"), "R14": (-12.45, 4.9, "S"),
    # level shifters and connector decoupling
    "Q1": (-10.3, 10.6, 0), "Q3": (-7.6, 10.6, 0), "Q2": (-4.9, 10.6, 0),
    "R12": (-8.25, 8.5, "S"), "R11": (-5.55, 8.5, "S"), "C3": (-1.6, 9.4, "W"), "C4": (-4.05, 8.4, "W"),
    # oscillator, right
    "X1": (12.6, 0.4, 180), "R2": (9.3, 0.5, "W"), "R1": (8.2, -1.0, "N"), "C1": (13.4, -2.0, "W"),
    # test points on their vias; strap resistors: pull-down below the via, optional pull-up above
    "TP2": (*strap_via("XHS"), 0), "TP1": (*strap_via("XVS"), 0),
}
for _net, (_dn, _up) in {"XMASTER": ("R3", "R4"), "SLAMODE0": ("R5", "R6"), "SLAMODE1": ("R7", "R8")}.items():
    _x, _y = strap_via(_net)
    PLACE[_dn] = (_x, _y + 1.2, "S")
    PLACE[_up] = (_x, _y - 1.2, "S")
ROT = {"E": 180, "W": 0, "N": 270, "S": 90}        # for a two-pin part on the back


def two(B, ref, x, y, d, side="B"):
    """Place a two-pin part so that pad 1 -> pad 2 points in direction d."""
    f = B.place(ref, x, y, ROT[d], side)
    p1, p2 = B.pad(ref, 1), B.pad(ref, 2)
    want = {"E": (1, 0), "W": (-1, 0), "N": (0, -1), "S": (0, 1)}[d]
    if (p2[0] - p1[0]) * want[0] + (p2[1] - p1[1]) * want[1] < 0:
        f.SetOrientationDegrees(ROT[d] + 180)
    return f


def offset(pts, d):
    """Polyline parallel to pts at distance d (positive = left of travel with y down), mitred."""
    out = []
    for i, p in enumerate(pts):
        segs = [s for s in ((pts[i - 1], p) if i else None, (p, pts[i + 1]) if i + 1 < len(pts) else None) if s]
        ns = []
        for a, c in segs:
            L = math.dist(a, c)
            ns.append(((c[1] - a[1]) / L, -(c[0] - a[0]) / L))
        nx, ny = sum(n[0] for n in ns) / len(ns), sum(n[1] for n in ns) / len(ns)
        k = d / (nx * nx + ny * ny)              # 1/cos(half angle) for the mitre
        out.append((round(p[0] + nx * k, 4), round(p[1] + ny * k, 4)))
    return out


def length(pts):
    return sum(math.dist(a, c) for a, c in zip(pts, pts[1:]))


def chamfer(pts, cs):
    """Replace each 90 degree corner by a 45 degree segment of leg cs[k]."""
    out = [pts[0]]
    cs = list(cs)
    for a, p, n in zip(pts, pts[1:], pts[2:]):
        c = cs.pop(0)
        la, ln = math.dist(a, p), math.dist(p, n)
        ua = ((a[0] - p[0]) / la, (a[1] - p[1]) / la)
        un = ((n[0] - p[0]) / ln, (n[1] - p[1]) / ln)
        if abs(ua[0] * un[0] + ua[1] * un[1]) < 0.01:
            out += [(p[0] + ua[0] * c, p[1] + ua[1] * c), (p[0] + un[0] * c, p[1] + un[1] * c)]
        else:
            out.append(p)
    return out + [pts[-1]]


# CSI-2 lanes: sensor row letter (P on column 1, N on column 2), connector pins (N, P), and the
# y of the horizontal run for the pairs that stay on the sensor side.
LANES = {"CSI_D3": ("H", 14, 15, 8.4, (0.3, 0.3)), "CSI_D1": ("J", 5, 6, None, None),
         "CSI_CLK": ("K", 8, 9, 7.6, (0.4, 0.4)), "CSI_D0": ("L", 2, 3, 6.8, (0.5, 2.7))}
Y_VIA = 10.45                    # layer change in front of the connector pads


def csi(B, report):
    def pads(net):
        pn, pp = LANES[net][1:3] if net in LANES else (11, 12)
        return B.pad("J1", pn), B.pad("J1", pp)

    def land(net, pp, pn, tp, tn):
        """Back-side tracks from the two vias to the connector pads."""
        (xn, yn), (xp, yp) = pads(net)
        for sfx, via, x, y in (("_P", pp, xp, yp), ("_N", pn, xn, yn)):
            B.track(net + sfx, "B", [via, (x, via[1] + abs(via[0] - x) + 0.1), (x, y)], W_DP)
        return tp + abs(pp[0] - xp) * 0.414 + yp - pp[1], tn + abs(pn[0] - xn) * 0.414 + yn - pn[1]

    for net, (row, _, _, yrun, cs) in LANES.items():
        x = ball(row + "1")[0]
        (xn, _), (xp, _) = pads(net)
        xc = (xn + xp) / 2
        assert xn > xp
        esc_p = [(x, 5.5), (x, 5.95)]
        esc_n = [(x, 4.5), (x + 0.5, 5.0), (x + 0.5, 5.95)]
        if net == "CSI_D1":                      # straight down to In2.Cu, then under the other lanes
            vn, vp = (x + 0.5, 6.5), (x, 7.1)
            B.track(net + "_P", "F", [(x, 5.5), vp], W_ESC); B.track(net + "_N", "F", esc_n + [vn], W_ESC)
            cl = [(x + 0.25, 7.75), (x + 0.25 + 1.0, 8.75), (xc - 1.2, 8.75), (xc, 9.95)]
            p, n = offset(cl, -S_DP / 2), offset(cl, S_DP / 2)
            wp, wn = (xc - 0.375, Y_VIA), (xc + 0.375, Y_VIA)
            p, n = [vp, (x, 7.5)] + p + [wp], [vn, (x + 0.5, 7.3)] + n + [wn]
            B.track(net + "_P", "P", p, W_DP); B.track(net + "_N", "P", n, W_DP)
            for v in (vn, vp, wp, wn):
                B.via(net + ("_N" if v in (vn, wn) else "_P"), *v)
            lp, ln = land(net, wp, wn, length([(x, 5.5), vp]) + length(p), length(esc_n + [vn]) + length(n))
        else:
            cl = chamfer([(x + 0.25, 6.2), (x + 0.25, yrun), (xc, yrun), (xc, 10.0)], cs)
            p, n = offset(cl, -S_DP / 2), offset(cl, S_DP / 2)
            wp, wn = (xc - 0.375, Y_VIA), (xc + 0.375, Y_VIA)
            p, n = esc_p + p + [wp], esc_n + n + [wn]
            B.track(net + "_P", "F", p[:3], W_ESC); B.track(net + "_P", "F", p[2:], W_DP)
            B.track(net + "_N", "F", n[:4], W_ESC); B.track(net + "_N", "F", n[3:], W_DP)
            B.via(net + "_P", *wp); B.via(net + "_N", *wn)
            lp, ln = land(net, wp, wn, length(p), length(n))
        report[net] = (lp, ln)
    # D2: lands M3 (N) and N3 (P) at the package corner, straight down on the back
    net = "CSI_D2"
    vp, vn = (5.5, 3.0), (6.6, 3.8)
    tp, tn = [ball("N3"), vp], [ball("M3"), (5.5, 4.0), (6.3, 4.0), vn]
    B.track(net + "_P", "F", tp, W_ESC); B.track(net + "_N", "F", tn, W_ESC)
    B.via(net + "_P", *vp); B.via(net + "_N", *vn)
    (xn, yn), (xp, yp) = pads(net)
    xc = (xn + xp) / 2
    cl = [(6.05, 4.9), (6.05, 9.2 - (6.05 - xc)), (xc, 9.2), (xc, 11.2)]
    p, n = offset(cl, -S_DP / 2), offset(cl, S_DP / 2)
    p, n = [vp, (5.5, 4.25)] + p + [(xp, 11.4), (xp, yp)], [vn, (6.6, 4.25)] + n + [(xn, 11.4), (xn, yn)]
    B.track(net + "_P", "B", p, W_DP); B.track(net + "_N", "B", n, W_DP)
    report[net] = (length(tp) + length(p), length(tn) + length(n))


def control(B):
    """Control signals leave the top edge of the sensor on F.Cu and run round it as two small buses."""
    F = "F"
    # to the right: sync outputs to test points, straps to their resistors, XCLR on to the oscillator
    start = {"XHS": [ball("J12")], "XVS": [ball("J11"), (1.5, -5.0)], "XMASTER": [ball("G11"), (0.5, -5.0)],
             "SLAMODE1": [ball("G12")], "SLAMODE0": [(0.5, -8.4), (0.75, -8.17)]}
    for name, y in zip(BUS_R, BUS_R_Y):
        if name == "XCLR":
            continue
        x, yv = strap_via(name)
        p = start[name]
        esc = p + [(p[-1][0], min(y, -5.95))]
        if name == "SLAMODE0":
            B.track(name, F, p + [(x - 0.5, y), (x, yv)], W_SIG)
        else:
            B.track(name, F, esc, W_ESC)
            B.track(name, F, [esc[-1], (esc[-1][0], y), (x - 0.5, y), (x, yv)], W_SIG)
        B.via(name, x, yv)
    B.track("SLAMODE0", "P", [(0.5, -4), (0.5, -8.4)], W_SIG)
    B.via("SLAMODE0", 0.5, -8.4)
    yx = BUS_R_Y[-1]
    B.track("XCLR", F, [ball("F10"), (-0.5, -4.0), (-0.5, -5.95)], W_ESC)
    B.track("XCLR", F, [(-0.5, -5.95), (-0.5, yx), (14.9, yx), (15.4, yx + 0.5), (15.4, 0.7), (15.2, 0.9), (15.2, 1.225)], W_SIG)
    B.via("XCLR", 15.2, 1.225)
    # to the left: I2C and reset run down the left side to the level shifters next to the connector
    B.track("SEN_SCL", F, [ball("F11"), (-1.5, -5.0), (-1.5, -5.95)], W_ESC)
    B.track("SEN_SCL", F, [(-1.5, -5.95), (-1.5, -7.05), (-7.8, -7.05), (-8.2, -6.65), (-8.2, 6.9), (-6.3, 8.8), (-6.3, 9.6)], W_SIG)
    B.via("SEN_SCL", -6.3, 9.6)
    B.track("SEN_SDA", F, [ball("F12"), (-1, -5.95)], W_ESC)
    B.track("SEN_SDA", F, [(-1, -5.95), (-1, -7.33), (-8.08, -7.33), (-8.48, -6.93), (-8.48, 8.6), (-9.0, 9.12), (-9.0, 9.6)], W_SIG)
    B.via("SEN_SDA", -9.0, 9.6)
    B.track("XCLR", F, [(-0.5, -7.61), (-10.8, -7.61)], W_SIG)
    B.via("XCLR", -10.8, -7.61)
    B.track("XCLR", F, [(-8.36, -7.61), (-8.76, -7.21), (-8.76, 7.2), (-10.2, 8.64), (-10.2, 9.2)], W_SIG)
    B.via("XCLR", -10.2, 9.2)
    # master clock: straight out to the series resistor
    B.track("INCK", F, [ball("N6"), (7.9, 0.5), (8.2, 0.5)], W_SIG)
    B.via("INCK", 8.2, 0.5)


def supplies(B):
    """Supply trunks on In2.Cu from the ferrites above the sensor to the fan-out vias."""
    P_ = "P"
    B.track("AVDD_A", P_, [(-1.5, -2), (-1.5, -9.0), (-2.0, -9.5), (-2.0, -10.0)], W_PWR)
    B.track("AVDD_A", P_, [(-1.5, 1), (-2.5, 1), (-2.5, -2), (-1.5, -2)], W_PWR)
    B.track("AVDD_A", P_, [(1.5, -3), (1.5, -10.0)], W_PWR)
    B.track("AVDD_PX", P_, [(-1.5, -1), (-0.85, -1), (-0.85, -9.6), (-1.05, -9.8), (-1.05, -11.4)], W_PWR)
    B.track("AVDD_PX", P_, [(2.5, -1), (2.5, -4.6), (2.25, -4.85), (2.25, -11.0), (1.85, -11.4), (-1.05, -11.4)], W_PWR)
    B.track("AVDD_CP", P_, [(-1.5, 0), (-0.3, 0), (-0.3, -9.4), (0.0, -9.7), (0.0, -10.0)], W_PWR)
    B.track("DVDD_PLL", P_, [(1.5, 2), (3.5, 2), (4.0, 2.5), (7.7, 2.5)], 0.25)
    for net, x, y in (("AVDD_A", -2.0, -10.0), ("AVDD_A", 1.5, -10.0), ("AVDD_PX", -1.05, -11.4),
                      ("AVDD_CP", 0.0, -10.0), ("DVDD_PLL", 7.7, 2.5)):
        B.via(net, x, y)
    B.track("AVDD_A", "B", [(-2.0, -10.0), (-2.0, -9.45), (1.5, -9.45), (1.5, -10.0)], W_PWR)
    for ref, net, v in (("FB2", "AVDD_A", (-2.0, -10.0)), ("FB1", "AVDD_CP", (0.0, -10.0)),
                        ("FB3", "AVDD_PX", (-1.05, -11.4)), ("FB4", "DVDD_PLL", (7.7, 2.5))):
        pin = "2" if B.padnet[(ref, "2")] == net else "1"
        B.track(net, "B", [v, B.pad(ref, pin)], W_PWR)
    # buck output node, and plane vias for the parts fed from the In2.Cu supply areas
    B.track("DVDD", "B", [B.pad("L1", 2), B.pad("C7", 1), B.pad("C8", 1)], 0.6)
    B.track("+3V3", "B", [B.pad("R18", 1), B.pad("R14", 1)], 0.25)
    B.track("+3V3", "B", [B.pad("C5", 1), (B.pad("U2", 1)[0] + 0.8, B.pad("U2", 1)[1] - 0.25)], 0.25)
    for pin in (22, 1, 4, 7, 10, 13, 16, 19):          # supply and ground pins: via under the connector body
        net = B.padnet[("J1", str(pin))]
        x, y = B.pad("J1", pin)
        B.track(net, "B", [(x, y), (x, y + 1.45)], 0.25)
        B.via(net, x, y + 1.45)
    for ref, pin, dx, dy in (("C7", 1, 0.9, 0), ("C8", 1, 0.9, 0), ("R15", 1, -0.3, 0.75), ("FB4", 2, 0.95, 0),
                             ("C3", 1, 0.75, 0), ("C4", 1, 0, 0.8), ("U2", 1, 0.8, -0.25),
                             ("R14", 1, 0.85, 0), ("U4", 1, 0.75, 0.75), ("C9", 1, -0.1, 0.75),
                             ("U5", 1, -0.85, 0.75), ("C11", 1, -0.85, 0), ("U5", 6, 0, 0.8), ("L2", 1, -0.83, 0),
                             ("U3", 4, 0.85, -1.05), ("C6", 1, 0, -0.95)):
        net = B.padnet[(ref, str(pin))]
        x, y = B.pad(ref, pin)
        v = (round(x + dx, 3), round(y + dy, 3))
        v = B.via(net, *v)                 # an existing via close by is shared
        B.track(net, "B", [(x, y), v], W_PWR)


HOLES = [(-17, -17), (17, -17), (-17, 17), (17, 17)]
# In2.Cu supply areas (the rest of that layer is ground)
A_DVDD = [(-8, -14), (8, -14), (8, -5), (11, -5), (11, 4.5), (8, 4.5), (8, 2.6), (4.7, 2.6), (4.7, 5.2), (1.3, 5.2),
          (1.3, 7.0), (-8, 7.0)]
A_3V3 = [(-18.7, -18.7), (18.7, -18.7), (18.7, -14.6), (-9.0, -14.6), (-9.0, 8.0), (0.3, 8.0), (0.3, 18.7), (-18.7, 18.7)]


def inside(poly, x, y, margin=0.4):
    """Point in polygon, at least margin away from the vertices' bounding edges (coarse, for via sites)."""
    def hit(px, py):
        c = False
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                c = not c
        return c
    return all(hit(x + dx, y + dy) for dx in (-margin, margin) for dy in (-margin, margin))


ROUTE = [  # net, width; short local nets first
    ("DVDD_SW", 0.4), ("BOOST_SW", 0.4), ("DVDD_FB", 0.15), ("+5V_A", 0.3), ("AVDD", 0.3), ("OSC_OUT", 0.15),
    ("INCK", 0.15), ("CAM_SDA", 0.15), ("CAM_SCL", 0.15), ("CAM_EN", 0.15), ("XCLR", 0.15), ("SEN_SCL", 0.15),
    ("SEN_SDA", 0.15), ("CAM_RST_N", 0.15), ("EN_DVDD", 0.15), ("EN_OVDD", 0.15), ("EN_AVDD", 0.15),
    ("XMASTER", 0.15), ("SLAMODE0", 0.15), ("SLAMODE1", 0.15), ("XHS", 0.15), ("XVS", 0.15), ("OVDD", 0.2),
    ("AVDD_A", 0.3), ("AVDD_PX", 0.3), ("AVDD_CP", 0.3), ("DVDD_PLL", 0.25),
    ("VRHT", 0.25), ("VRLSTR", 0.25), ("VRLF", 0.25), ("VLOADLM", 0.25),
]


def autoroute(B):
    csi_nets = {n: 0.3 for n in B.net if n.startswith("CSI")}
    R = Router(B, HALF, extra=csi_nets, keep=[("F", -7.7, -6.45, 7.7, 6.45)])
    for x, y in HOLES:
        R.fixed.append((list(R.layers), "", "circ", (x, y, 2.3)))
    ok = True
    for net, w in ROUTE:
        ok &= R.route(net, w)
    ok &= R.route("+3V3", 0.3, plane=lambda x, y: inside(A_3V3, x, y))
    ok &= R.route("DVDD", 0.3, plane=lambda x, y: inside(A_DVDD, x, y))
    ok &= R.route("GND", 0.25, plane=lambda x, y: True, only=lambda g: any("B" in s[0] for s in g))
    return ok


def ground(B):
    """Ground and supply fills, vias for the sensor ground lands, stitching vias."""
    R = Router(B, HALF, extra={n: 0.3 for n in B.net if n.startswith("CSI")})
    for x, y in HOLES:
        R.fixed.append((list(R.layers), "", "circ", (x, y, 2.3)))
    free = R.via_free("GND")
    unet = {p: n for n, pins in B.s.netlist().items() for r, p in pins if r == "U1"}
    lands = {ball(b): n for b, n in unet.items()}
    count = 0
    for i in range(-13, 14):                        # between the sensor lands
        for j in range(-11, 12):
            x, y = i / 2, j / 2
            if (i + j) % 2 == 0 or i % 2 == 0:      # only the points with four lands around them
                continue
            around = [lands.get((x + dx, y + dy)) for dx in (-0.5, 0.5) for dy in (-0.5, 0.5)]
            a, b = R.ij(x, y)
            if around.count("GND") >= 3 and all(n in ("GND", None) for n in around) and free[b, a]:
                B.via("GND", x, y)
                for dx in (-0.5, 0.5):
                    for dy in (-0.5, 0.5):
                        if lands.get((x + dx, y + dy)) == "GND":
                            B.track("GND", "F", [(x, y), (x + dx, y + dy)], 0.2)
                count += 1
    free = R.via_free("GND")
    for i in range(-18, 19, 2):                     # stitching on a 2 mm raster where nothing is in the way
        for j in range(-18, 19, 2):
            if abs(i) < 8 and abs(j) < 7:
                continue
            a, b = R.ij(i, j)
            if free[b - 2:b + 3, a - 2:a + 3].all():
                B.via("GND", i, j)
                count += 1
    box = [(-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)]
    B.zone("GND", "F", box, clearance=0.15, solid=True, min_w=0.127, name="GND top")
    B.zone("GND", "G", box, clearance=0.2, solid=True, name="GND plane")
    B.zone("GND", "P", box, clearance=0.2, solid=True, name="GND under CSI")
    B.zone("DVDD", "P", A_DVDD, prio=1, clearance=0.2, solid=True, name="DVDD")
    B.zone("+3V3", "P", A_3V3, prio=1, clearance=0.2, solid=True, name="+3V3")
    B.zone("GND", "B", box, clearance=0.2, name="GND bottom")
    return count


def build(out):
    s = sensor_board.build()
    B = Board(s, sys.path[0] + "/../lib/camera.pretty")
    nets = s.netlist()
    unet = {p: n for n, pins in nets.items() for r, p in pins if r == "U1"}
    B.rules()
    B.edge([(-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)])
    B.place("U1", 0, 0, 0, "F")

    # ---- fan-out vias and decoupling
    vias, gnd_vias = {}, []
    for net, lst in FAN.items():
        for b, x, y in lst:
            assert unet[b] == net, (b, unet[b], net)
            B.via(net, x, y)
            B.track(net, "F", [ball(b), (x, y)], 0.2)
            vias.setdefault(net, []).append((x, y))
    for ref, x, y, d, g in DEC:
        two(B, ref, x, y, d)
        net = B.padnet[(ref, "1")]
        p1, p2 = B.pad(ref, 1), B.pad(ref, 2)
        near = min(vias[net], key=lambda v: math.dist(v, p1))
        assert math.dist(near, p1) < 1.7, (ref, near, p1)
        B.track(net, "B", [near, p1], 0.25)
        if g not in gnd_vias:
            gnd_vias.append(B.via("GND", *g))
        B.track("GND", "B", [p2, g], 0.25)
    B.track("AVDD_PX", "B", [(2.5, 0), (2.5, -1)], 0.3)
    for ref, (x, y, r) in PLACE.items():
        if isinstance(r, str):
            two(B, ref, x, y, r)
        else:
            B.place(ref, x, y, r, "B")
    B.place("J1", 5.0, 14.0, 180, "B")
    assert B.pad("J1", 1)[0] > B.pad("J1", 22)[0] and B.pad("J1", 1)[1] < 13, B.pad("J1", 1)
    control(B)
    supplies(B)
    lanes = {}
    csi(B, lanes)
    for k, (lp, ln) in sorted(lanes.items()):
        print(f"{k}: P {lp:.2f} mm, N {ln:.2f} mm, P-N {lp - ln:+.2f}")
    for k, (x, y) in enumerate(HOLES):
        B.extra("MountingHole", "MountingHole_2.2mm_M2", f"H{k + 1}", x, y)
    if "-noroute" not in sys.argv:
        print("routed:", autoroute(B))
        print("ground vias:", ground(B))
    if "-pads" in sys.argv:
        for ref in sorted(PLACE):
            print(ref, " ".join(f"{p.GetNumber()}:{B.padnet.get((ref, p.GetNumber()), '-')}@{B.pad(ref, p.GetNumber())}"
                                for p in B.fp[ref].Pads()))
    pro = out + "/sensor.kicad_pro"       # saving the board rewrites the project file: keep the sheet list
    sheets = json.load(open(pro)).get("sheets") if os.path.exists(pro) else None
    B.save(out + "/sensor.kicad_pcb")
    if "-noroute" not in sys.argv:      # fill from the saved file: the filler needs a board loaded from disk
        b = pcbnew.LoadBoard(out + "/sensor.kicad_pcb")
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(out + "/sensor.kicad_pcb", b)
    if sheets:
        p = json.load(open(pro)); p["sheets"] = sheets
        json.dump(p, open(pro, "w"), indent=2, sort_keys=True)
    return B


if __name__ == "__main__":
    build(sys.argv[1])
