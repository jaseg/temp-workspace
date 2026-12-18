"""IMX678 sensor head: sensor, three sequenced rails, clock, FFC to the host.

Pin numbers, decoupling values and sequencing follow the Sony
IMX678-AAQR1-C datasheet (pin description p.11-13, peripheral circuit p.46,
power sequence p.41-43).
"""
import kisch
from kisch import Schematic, box_symbol

# --- IMX678 pin table: ball -> (name, electrical type) ---------------------
SIG = {
    "K1": "DCK1P", "K2": "DCK1N", "L1": "DMO1P", "L2": "DMO1N", "J1": "DMO2P", "J2": "DMO2N",
    "N3": "DMO3P", "M3": "DMO3N", "H1": "DMO4P", "H2": "DMO4N",
    "D1": "DCK2P", "D2": "DCK2N", "E1": "DMO5P", "E2": "DMO5N", "C1": "DMO6P", "C2": "DMO6N",
    "F1": "DMO7P", "F2": "DMO7N", "A3": "DMO8P", "B3": "DMO8N",
}
CTRL = {"F10": "XCLR", "F11": "SCL", "F12": "SDA", "N6": "INCK", "G11": "XMASTER", "G10": "SLAMODE0",
        "G12": "SLAMODE1", "J11": "XVS", "J12": "XHS", "H10": "TOUT0", "H11": "TOUT1", "H12": "TENABLE",
        "C8": "TVMON2", "C9": "TVMON1"}
PWR = {"E6": "VDDHCP", "E8": "VDDSUB", "E5": "VDDHDA", "E7": "VDDHPX", "J6": "VDDHPX", "J8": "VDDHPX",
       "E9": "VDDHCM", "J9": "VDDHCM",
       "D12": "VDDLCN", "K12": "VDDLCN", "A4": "VDDLSC", "C12": "VDDLSC", "G1": "VDDLSC", "L12": "VDDLSC",
       "N4": "VDDLSC", "J4": "VDDLPL1", "K4": "VDDLPL2", "G3": "VDDLIF",
       "N5": "VDDMIO1", "E12": "VDDMIO2", "E3": "VDDMIF", "J3": "VDDMIF",
       "C5": "VRHT", "C4": "VRLSTR", "E4": "VRLF", "C7": "VLOADLM"}
GND = {  # named ground balls
    "C6": "VSSHPX", "D4": "VSSHPX", "D7": "VSSHPX", "D8": "VSSHPX", "D9": "VSSHPX", "K6": "VSSHPX",
    "K8": "VSSHPX", "K9": "VSSHPX", "D5": "VSSHDA1", "D6": "VSSHCP1", "D11": "VSSLCN", "K11": "VSSLCN",
    "B4": "VSSLSC", "C3": "VSSLSC", "C11": "VSSLSC", "D3": "VSSLSC", "E11": "VSSLSC", "F3": "VSSLSC",
    "G2": "VSSLSC", "H3": "VSSLSC", "K3": "VSSLSC", "L3": "VSSLSC", "L11": "VSSLSC", "M4": "VSSLSC",
    "J5": "VSSLPL1", "M5": "VSSLPL1", "M6": "VSSLPL1", "K5": "VSSLPL2"}
NC_GND = ("A1 A5 A6 A7 A8 A9 A10 A12 B5 B6 B7 B8 B9 B10 C10 D10 E10 F4 F9 G4 G9 H4 H9 J7 J10 K7 K10 "
          "L4 L5 L6 L7 L8 L9 L10 M7 M8 M9 M10 N1 N7 N8 N9 N10 N12").split()
assert len(SIG) + len(CTRL) + len(PWR) + len(GND) + len(NC_GND) == 132


g = 2.54
IMX = "camera:IMX678-AAQR1-C"
FP_IMX = "camera:Sony_LGA-132_15.0x12.5mm_P1.0mm_IMX678"
BALL = {n: b for b, n in {**SIG, **CTRL}.items()}

# Symbol rows (2.54 mm each). The CSI rows match the FFC pin order, so the
# lanes run straight across; the control rows leave room for their networks.
ROW_R = {"DMO1N": 1, "DMO1P": 2, "DMO2N": 4, "DMO2P": 5, "DCK1N": 7, "DCK1P": 8, "DMO3N": 10, "DMO3P": 11,
         "DMO4N": 13, "DMO4P": 14, "XCLR": 21, "SCL": 33, "SDA": 40, "XVS": 43, "XHS": 44,
         "DCK2P": 47, "DCK2N": 48, "DMO5P": 49, "DMO5N": 50, "DMO6P": 51, "DMO6N": 52, "DMO7P": 53,
         "DMO7N": 54, "DMO8P": 55, "DMO8N": 56}
ROW_L = {"INCK": 0, "XMASTER": 13, "SLAMODE0": 25, "SLAMODE1": 37,
         "TENABLE": 46, "TOUT0": 47, "TOUT1": 48, "TVMON1": 49, "TVMON2": 50}
# Supply unit: one slot of 9 rows per decoupling group, analog left, digital right.
SLOT = 8
SUP_L = [("VDDHCP", ["E6"]), ("VDDHDA", ["E5"]), ("VDDSUB", ["E8"]), ("VDDHCM", ["E9", "J9"]),
         ("VDDHPX", ["E7", "J6", "J8"]), ("VRHT", ["C5"]), ("VRLSTR", ["C4"]), ("VRLF", ["E4"]), ("VLOADLM", ["C7"])]
SUP_R = [("VDDLCN", ["D12", "K12"]), ("VDDLSC", ["A4", "C12", "G1", "L12", "N4"]), ("VDDLIF", ["G3"]),
         ("VDDLPL1", ["J4"]), ("VDDLPL2", ["K4"]), ("VDDMIO", ["N5", "E12"]), ("VDDMIF", ["E3", "J3"])]


def imx678_symbol():
    io = {"XCLR": "input", "SCL": "input", "SDA": "bidirectional", "INCK": "input", "XMASTER": "input",
          "SLAMODE0": "input", "SLAMODE1": "input", "XVS": "bidirectional", "XHS": "bidirectional"}

    def col(rows):
        out = [None] * (max(rows.values()) + 1)
        for n, r in rows.items():
            out[r] = (BALL[n], n, io.get(n, "output" if n[0] == "D" else "passive"))
        return out

    def sup(groups):
        out = []
        for k, (name, balls) in enumerate(groups):
            out += [None] * (k * SLOT - len(out))
            out += [(b, PWR[b], "passive" if name[1] in "RL" and not name.startswith("VDD") else "power_in")
                    for b in balls]
        return out
    gnd = [(b, n, "power_in") for b, n in GND.items()]
    ncg = [(b, "NC/GND", "passive") for b in NC_GND]
    return box_symbol(IMX, [
        (col(ROW_L), col(ROW_R)),              # unit 1: control + CSI-2
        (sup(SUP_L), sup(SUP_R)),              # unit 2: supplies and reference caps
        (gnd + ncg[:8], ncg[8:]),              # unit 3: grounds
    ])


def csize(v):
    return "0603" if v in ("10u", "4.7u") else "0402"


def build():
    s = Schematic("sensor", "IMX678 sensor head", paper="A2", rev="0.2")
    s.rails = {"AVDD", "DVDD", "OVDD"}
    imx = imx678_symbol()
    FB = dict(lcsc="C14709", mpn="BLM18PG121SN1D")
    FET = dict(value="DMG1012T", fp="Package_TO_SOT_SMD:SOT-523", lcsc="C20512", mpn="DMG1012T-7", rot=270, txt=(2.2, -6.4))

    # =================================================================== sensor, clock, host connector
    s.block(15, 15, 300, 207, "1  IMAGE SENSOR, CLOCK AND HOST CONNECTOR",
            "Sony IMX678-AAQR1-C, 8.3 MP 1/1.8\" STARVIS 2.  4-lane MIPI CSI-2 on DMO1-4 / DCK1 (second port unused).  "
            "I2C slave address 0x1A.  Sensor I/O is 1.8 V (OVDD).")
    xL, yI = 40 * g, 23 * g
    pins1 = {"XCLR": "XCLR", "SCL": "SEN_SCL", "SDA": "SEN_SDA", "INCK": "INCK", "XMASTER": "XMASTER",
             "SLAMODE0": "SLAMODE0", "SLAMODE1": "SLAMODE1", "XVS": "XVS", "XHS": "XHS",
             "DCK1P": "CSI_CLK_P", "DCK1N": "CSI_CLK_N", "DMO1P": "CSI_D0_P", "DMO1N": "CSI_D0_N",
             "DMO2P": "CSI_D1_P", "DMO2N": "CSI_D1_N", "DMO3P": "CSI_D2_P", "DMO3N": "CSI_D2_N",
             "DMO4P": "CSI_D3_P", "DMO4N": "CSI_D3_N"}
    for n in list(ROW_L) + list(ROW_R):
        pins1.setdefault(n, None)
    u1 = s.part(IMX, (xL, yI), pins1, anchor="INCK", fp=FP_IMX, custom=imx, lcsc="C22470893", mpn="IMX678-AAQR1-C")
    U = u1.ref
    xR = u1["XCLR"][0]

    # --- master clock
    n = (xL - 3 * g, yI)
    s.wire(u1["INCK"], n)
    s.shunt("R", "100k", n, "INCK")
    far = s.series("R", "33R", n, "INCK", "OSC_OUT", d=-1)
    osc = s.part("Oscillator:ASE-xxxMHz", (far[0] - g, yI),
                 {"EN": "XCLR", "GND": "GND", "OUT": "OSC_OUT", "Vdd": "OVDD"}, anchor="OUT",
                 value="37.125MHz", fp="Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm",
                 lcsc="C7434926", mpn="OT2EL89CJI-111YLC-37.125M")
    s.wire(far, osc["OUT"])
    s.label(osc["EN"], "XCLR", d=(-1, 0), stub=2 * g)
    s.pwr("GND", osc["GND"])
    vn = (osc["Vdd"][0], yI - 8 * g)
    s.wire(osc["Vdd"], vn, (vn[0], vn[1] - g))
    s.pwr("OVDD", (vn[0], vn[1] - g))
    s.wire(vn, (vn[0] + 4 * g, vn[1]))
    s.shunt("C", "100n", (vn[0] + 4 * g, vn[1]), "OVDD")
    s.note("INCK 37.125 MHz, 1.8 V CMOS.\nThe oscillator is enabled by XCLR,\nso the clock starts only after reset\nis released (datasheet: INCK\nafter XCLR high).", 19, yI + 5 * g)

    # --- straps
    info = {"XMASTER": "XMASTER = L\nsensor is sync master\n(XVS / XHS are outputs)",
            "SLAMODE0": "SLAMODE0 = L", "SLAMODE1": "SLAMODE1 = L\nSLAMODE[1:0] = 00\nselects I2C address 0x1A"}
    for name in ("XMASTER", "SLAMODE0", "SLAMODE1"):
        p = u1[name]
        n = (xL - 9 * g, p[1])
        s.wire(p, n)
        s.netname((xL - 8 * g, p[1]), name)
        s.shunt("R", "10k", n, name)
        s.shunt("R", "10k", n, name, to="OVDD", up=True, dnp=True)
        s.note(info[name], 19, p[1] - 3)
    s.note("TENABLE, TOUT0/1, TVMON1/2:\ntest pins, left open.", 19, u1["TOUT0"][1] - 3)

    # --- CSI-2 lanes, straight across to the FFC
    xf = xR + 36 * g
    ffc = {"1": "GND", "2": "CSI_D0_N", "3": "CSI_D0_P", "4": "GND", "5": "CSI_D1_N", "6": "CSI_D1_P",
           "7": "GND", "8": "CSI_CLK_N", "9": "CSI_CLK_P", "10": "GND", "11": "CSI_D2_N", "12": "CSI_D2_P",
           "13": "GND", "14": "CSI_D3_N", "15": "CSI_D3_P", "16": "GND", "17": "CAM_EN", "18": "CAM_RST_N",
           "19": "GND", "20": "CAM_SCL", "21": "CAM_SDA", "22": "+3V3", "MP": "GND"}
    j1 = s.part("Connector_Generic_MountingPin:Conn_01x22_MountingPin", (xf, u1["DMO1N"][1]), ffc, anchor="2",
                value="FFC 22P 0.5mm", fp="Connector_FFC-FPC:Hirose_FH12-22S-0.5SH_1x22-1MP_P0.50mm_Horizontal",
                mpn="FH12-22S-0.5SH(55)", txt=(-2, -32))
    for pin, net in ffc.items():
        if net.startswith("CSI"):
            src = [k for k, v in pins1.items() if v == net][0]
            s.wire(u1[src], j1[pin])
            s.netname((xR + g, j1[pin][1]), net)
        elif net == "GND" and pin != "MP":
            e = s.wire(j1[pin], (xf - g, j1[pin][1]))
            s.pwr("GND", e, rot=270)
    s.pwr("GND", j1["MP"])
    s.note("CSI-2 D-PHY, 1188 Mbit/s per lane (4K30 12-bit) to 1782 Mbit/s (HDR).\n"
           "Route as 100 ohm differential pairs, matched within and between pairs.\n"
           "A ground pin separates every pair in the cable.", xR + 4 * g, yI - 17)

    # --- reset: level shift + release only when all rails are up
    y = u1["XCLR"][1]
    n = (xR + 6 * g, y)
    s.netname((xR + g, y), "XCLR")
    s.shunt("R", "15k", n, "XCLR", to="AVDD", up=True)
    s.shunt("R", "18k", n, "XCLR")
    s.shunt("C", "100n", (xR + 10 * g, y), "XCLR")
    q = s.part("Transistor_FET:BSS138", (xR + 16 * g, y), {"G": "OVDD", "S": "XCLR", "D": "CAM_RST_N"}, anchor="S", **FET)
    s.wire(u1["XCLR"], q["S"])
    s.pwr("OVDD", s.wire(q["G"], (q["G"][0], q["G"][1] - g)))
    xa = xf - 11 * g
    s.wire(q["D"], (xa, y), (xa, j1["18"][1]), j1["18"])
    s.netname((xa + g, j1["18"][1]), "CAM_RST_N")

    # --- I2C level shifters
    for name, pin, xv, host in (("SCL", "20", xf - 9 * g, "CAM_SCL"), ("SDA", "21", xf - 7 * g, "CAM_SDA")):
        y = u1[name][1]
        s.netname((xR + g, y), "SEN_" + name)
        s.shunt("R", "4.7k", (xR + 8 * g, y), "SEN_" + name, to="OVDD", up=True)
        q = s.part("Transistor_FET:BSS138", (xR + 16 * g, y), {"G": "OVDD", "S": "SEN_" + name, "D": host},
                   anchor="S", **FET)
        s.wire(u1[name], q["S"])
        s.pwr("OVDD", s.wire(q["G"], (q["G"][0], q["G"][1] - g)))
        s.wire(q["D"], (xv, y), (xv, j1[pin][1]), j1[pin])
        s.netname((xf - 6 * g, j1[pin][1]), host)
    nx, ny = xf - 4 * g, u1["XCLR"][1] + 24
    s.heading("Notes", nx, ny)
    s.note("1  Reset: XCLR is pulled up from AVDD, the last\n"
           "   rail to rise (15k / 18k gives 1.8 V), so reset\n"
           "   cannot release before all rails are valid.\n"
           "   The host pulls it low through Q1.\n\n"
           "2  Q1-Q3 are level shifters with the gate at\n"
           "   OVDD: sensor side 1.8 V, host side 1.8 V\n"
           "   (Radxa NX5) or 3.3 V (Raspberry Pi).  The\n"
           "   host has the pull-ups on its side.\n"
           "   The FET needs Vgs(th) <= 1.0 V.\n\n"
           "3  XCLR also enables the oscillator X1.", nx, ny + 5)
    for name in ("XVS", "XHS"):
        e = s.wire(u1[name], (xR + 4 * g, u1[name][1]))
        s.part("Connector:TestPoint", e, {"1": name}, rot=270, value=name, fp="TestPoint:TestPoint_Pad_D1.0mm",
               txt=(3.2, 0), hide_value=True)
    s.note("frame / line sync outputs,\ntest points only", xR + 9 * g, u1["XVS"][1] - 1.5, 1.5)
    s.note("second CSI-2 port,\nnot used", xR + 3 * g, u1["DMO6P"][1])

    # --- host side of the connector
    s.label(j1["17"], "CAM_EN", d=(-1, 0), stub=2 * g)
    yr = j1["22"][1] + 6 * g
    s.wire(j1["22"], (xf - 2 * g, j1["22"][1]), (xf - 2 * g, yr), (xf + 18 * g, yr))
    s.pwr("+3V3", (xf + 18 * g, yr))
    s.flag((xf + 14 * g, yr), "+3V3")
    s.shunt("C", "10u", (xf + 6 * g, yr), "+3V3", size="0603")
    s.shunt("C", "100n", (xf + 10 * g, yr), "+3V3")
    s.note("J1: 22-pin 0.5 mm FFC, Raspberry Pi\n4-lane camera pinout.", xf + 5 * g, yI)
    s.table(xf + 5 * g, yI + 8, [13, 44], [
        ["Pin", "Function"], ["1 - 16", "CSI-2 lanes with ground between"], ["17", "CAM_EN: high = rails on"],
        ["18", "CAM_RST_N: low = sensor reset"], ["20, 21", "I2C SCL, SDA"], ["22", "+3V3 in, about 0.4 A"]], 1.5)
    s.note("Image data leaves to the right;\ncontrol and power enter from the right.", xf + 5 * g, yI + 28, 1.5)

    # =================================================================== power
    s.block(15, 212, 300, 405, "2  POWER: SEQUENCER AND THREE SENSOR RAILS",
            "Order required by the sensor: DVDD 1.1 V, then OVDD 1.8 V, then AVDD 3.3 V; reverse order when CAM_EN falls.")
    sx, sy = 27 * g, 121 * g
    rx = sx + 30 * g
    ry1, ry2, ry3 = sy - 25 * g, sy - 7 * g, sy + 11 * g
    seq = s.part("Power_Supervisor:LM3880", (sx, sy),
                 {"VCC": "+3V3", "GND": "GND", "EN": "CAM_EN", "FLAG1": "EN_DVDD", "FLAG2": "EN_OVDD", "FLAG3": "EN_AVDD"},
                 value="LM3880MF-1AA", fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C486059", mpn="LM3880MF-1AA/NOPB",
                 txt=(1.5, -9.2))
    s.label(s.wire(seq["EN"], (sx - 12 * g, sy)), "CAM_EN", d=(-1, 0))
    s.shunt("R", "100k", (sx - 8 * g, sy), "CAM_EN")
    vn = (sx, sy - 7 * g)
    s.pwr("+3V3", s.wire(seq["VCC"], (sx, sy - 8 * g)))
    s.wire(vn, (sx - 4 * g, vn[1]))
    s.shunt("C", "100n", (sx - 4 * g, vn[1]), "+3V3")
    s.pwr("GND", seq["GND"])
    xch, xpu = sx + 6 * g, sx + 10 * g

    def enable(flag, pin, xturn, row_y, net):
        e = row_y + 7 * g
        s.wire(seq[flag], (xch, seq[flag][1]), (xch, e), (xturn, e), (xturn, pin[1]), pin)
        s.shunt("R", "100k", (xpu, e), net, to="+3V3", up=True)
        s.netname((xpu + 3 * g, e), net)

    def supply_in(pin, x_sym, x_cap, val, size):
        s.wire(pin, (x_sym, pin[1]))
        s.pwr("+3V3", (x_sym, pin[1]))
        s.shunt("C", val, (x_cap, pin[1]), "+3V3", size=size)

    # --- DVDD 1.1 V buck
    s.heading("DVDD  1.1 V / 175 mA max  -  2.2 MHz buck", rx - 12 * g, ry1 - 16)
    buck = s.part("Regulator_Switching:TLV62569DBV", (rx, ry1),
                  {"VIN": "+3V3", "EN": "EN_DVDD", "GND": "GND", "SW": "DVDD_SW", "FB": "DVDD_FB"},
                  fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C141836", mpn="TLV62569DBVR")
    supply_in(buck["VIN"], rx - 12 * g, rx - 9 * g, "10u", "0603")
    enable("FLAG1", buck["EN"], rx - 5 * g, ry1, "EN_DVDD")
    s.pwr("GND", buck["GND"])
    yo = ry1 - g
    far = s.series("L", "2.2uH", buck["SW"], "DVDD_SW", "DVDD", lead=3 * g, fp="Inductor_SMD:L_1008_2520Metric",
                   lcsc="C380015", mpn="MLP2520S2R2LT000")
    s.wire(far, (rx + 28 * g, yo))
    s.pwr("DVDD", (rx + 28 * g, yo))
    xd = rx + 12 * g
    _, fbn = s.shunt("R", "100k 1%", (xd, yo), "DVDD", to="DVDD_FB")
    s.shunt("R", "120k 1%", fbn, "DVDD_FB", drop=0)
    s.wire(buck["FB"], (rx + 4 * g, ry1), (rx + 4 * g, fbn[1]), fbn)
    s.flag((rx + 22 * g, yo), "DVDD")
    s.shunt("C", "10u", (rx + 20 * g, yo), "DVDD", size="0603")
    s.shunt("C", "10u", (rx + 24 * g, yo), "DVDD", size="0603")
    s.note("Vout = 0.6 V x (1 + 100k/120k) = 1.1 V", rx + 14 * g, ry1 + 16.5, 1.4)

    # --- OVDD 1.8 V LDO
    s.heading("OVDD  1.8 V / 5 mA  -  LDO", rx - 12 * g, ry2 - 16)
    ldo = s.part("Regulator_Linear:TLV75518PDBV", (rx, ry2),
                 {"IN": "+3V3", "EN": "EN_OVDD", "GND": "GND", "OUT": "OVDD", "NC": None},
                 fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C2877863", mpn="TLV75518PDBVR")
    supply_in(ldo["IN"], rx - 12 * g, rx - 9 * g, "1u", "0402")
    enable("FLAG2", ldo["EN"], rx - 5 * g, ry2, "EN_OVDD")
    s.pwr("GND", ldo["GND"])
    s.wire(ldo["OUT"], (rx + 12 * g, ry2 - g))
    s.shunt("C", "1u", (rx + 7 * g, ry2 - g), "OVDD")
    s.pwr("OVDD", (rx + 12 * g, ry2 - g))

    # --- AVDD 3.3 V: boost to 5 V, then low-noise LDO
    s.heading("AVDD  3.3 V / 86 mA max  -  boost to 5 V, then low-noise LDO (the host only supplies 3.3 V)",
           rx - 15 * g, ry3 - 16)
    bst = s.part("Regulator_Switching:TPS61222DCK", (rx, ry3),
                 {"VIN": "+3V3", "L": "BOOST_SW", "EN": "+3V3", "GND": "GND", "VOUT": "+5V_A", "FB": "+5V_A"},
                 fp="Package_TO_SOT_SMD:SOT-363_SC-70-6", lcsc="C116461", mpn="TPS61222DCKR")
    yo = ry3 - g
    far = s.series("L", "4.7uH", bst["L"], "BOOST_SW", "+3V3", d=-1, txt=(-3, -4.9), fp="Inductor_SMD:L_1008_2520Metric",
                   lcsc="C383386", mpn="MLP2520S4R7ST0S1")
    s.wire(far, (rx - 15 * g, yo))
    s.pwr("+3V3", (rx - 15 * g, yo))
    s.shunt("C", "10u", (rx - 12 * g, yo), "+3V3", size="0603")
    s.wire(far, (far[0], bst["EN"][1]), bst["EN"])
    s.wire((far[0], ry3), bst["VIN"])
    s.pwr("GND", bst["GND"])
    lx = rx + 24 * g
    alo = s.part("Regulator_Linear:LP5907MFX-3.3", (lx, ry3),
                 {"IN": "+5V_A", "EN": "EN_AVDD", "GND": "GND", "OUT": "AVDD", "NC": None},
                 fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C80670", mpn="LP5907MFX-3.3/NOPB")
    s.wire(bst["VOUT"], alo["IN"])
    s.wire(bst["FB"], (rx + 6 * g, bst["FB"][1]), (rx + 6 * g, yo))
    s.shunt("C", "10u", (rx + 9 * g, yo), "+5V_A", size="0603")
    s.netname((rx + 11.5 * g, yo), "+5V_A")
    s.shunt("C", "1u", (lx - 8 * g, yo), "+5V_A")
    enable("FLAG3", alo["EN"], lx - 5 * g, ry3, "EN_AVDD")
    s.pwr("GND", alo["GND"])
    s.wire(alo["OUT"], (lx + 12 * g, yo))
    s.shunt("C", "1u", (lx + 7 * g, yo), "AVDD")
    s.pwr("AVDD", (lx + 12 * g, yo))
    s.note("U5 boost runs whenever +3V3 is present (EN = VIN; FB = VOUT selects the fixed 5.0 V output).  "
           "AVDD itself is switched by U6.", sx + 8 * g, ry3 + 7 * g + 2.5, 1.6)

    # --- rail table and power-up timing sketch
    s.table(20, 366, [22, 18, 24, 74, 62], [
        ["Rail", "Voltage", "Max. load", "Sensor pins", "Source"],
        ["DVDD", "1.1 V", "175 mA", "VDDLCN, VDDLSC, VDDLIF, VDDLPL1/2 (ferrite)", "buck from +3V3, enabled first"],
        ["OVDD", "1.8 V", "5 mA", "VDDMIO1/2, VDDMIF; also oscillator, pull-ups", "LDO from +3V3, enabled second"],
        ["AVDD", "3.3 V", "86 mA", "VDDHCP, VDDHDA, VDDSUB, VDDHCM, VDDHPX", "5 V boost + LDO, enabled last"],
        ["+3V3", "3.3 V", "about 0.4 A", "-", "host, through J1 pin 22"]])
    tx, ty, u = 233, 232, 0.7
    s.heading("Rail sequence", tx, ty - 5)
    sig = [("CAM_EN", 5, 44), ("DVDD", 12, 62), ("OVDD", 19, 56), ("AVDD", 26, 50), ("XCLR", 28, 50), ("INCK", 30, 50)]
    x0 = tx + 17
    for i, (name, t1, t2) in enumerate(sig):
        y0 = ty + 2 + i * 7
        s.text(name, tx, y0 + 1, 1.5)
        if name == "INCK":
            pts = [(x0, y0 + 4), (x0 + t1 * u, y0 + 4)]
            for k in range(t1, t2, 2):
                pts += [(x0 + k * u, y0), (x0 + (k + 1) * u, y0), (x0 + (k + 1) * u, y0 + 4), (x0 + (k + 2) * u, y0 + 4)]
            pts += [(x0 + 66 * u, y0 + 4)]
        else:
            pts = [(x0, y0 + 4), (x0 + t1 * u, y0 + 4), (x0 + (t1 + 1) * u, y0), (x0 + t2 * u, y0),
                   (x0 + (t2 + 1) * u, y0 + 4), (x0 + 66 * u, y0 + 4)]
        s.line(pts, 0.3, color=(0, 90, 160))
    for t in (5, 12, 19, 26, 44, 50, 56, 62):
        s.line([(x0 + t * u, ty + 1), (x0 + t * u, ty + 44)], 0.1, dash=True, color=(150, 150, 150))
    for t in (5, 12, 19, 44, 50, 56):
        s.text("tD", x0 + (t + 2) * u, ty + 44.5, 1.3, italic=True)
    s.note("tD: LM3880 delay between flags\n(fixed by the ordering option).\n"
           "The sensor wants all rails up within\n200 ms, XCLR low until then, and\nINCK only after XCLR is high.", tx, ty + 50, 1.5)

    # =================================================================== sensor supplies
    s.block(305, 15, 579, 222, "3  SENSOR SUPPLY PINS AND DECOUPLING",
            "One capacitor group per supply pin group, values from the datasheet peripheral circuit.  Place each group at its pins.")
    xl, yt = 162 * g, 16 * g
    rail = {"VDDHCP": "AVDD_CP", "VDDSUB": "AVDD_A", "VDDHDA": "AVDD_A", "VDDHCM": "AVDD_A", "VDDHPX": "AVDD_PX",
            "VDDLCN": "DVDD", "VDDLSC": "DVDD", "VDDLIF": "DVDD", "VDDLPL1": "DVDD_PLL", "VDDLPL2": "DVDD_PLL",
            "VDDMIO1": "OVDD", "VDDMIO2": "OVDD", "VDDMIF": "OVDD",
            "VRHT": "VRHT", "VRLSTR": "VRLSTR", "VRLF": "VRLF", "VLOADLM": "VLOADLM"}
    u2 = s.part(IMX, (xl, yt), rail, ref=U, unit=2, anchor="E6", fp=FP_IMX, custom=imx)
    xr = u2["D12"][0]
    caps = {"VDDHCP": ["100n", "1u"], "VDDHDA": ["100n", "1u"], "VDDSUB": ["100n", "1u"], "VDDHCM": ["100n", "1u"],
            "VDDHPX": ["100n", "4.7u"], "VRHT": ["1u"], "VRLSTR": ["4.7u"], "VRLF": ["1u"], "VLOADLM": ["1u"],
            "VDDLCN": ["100n", "10u"], "VDDLSC": ["100n", "10u"], "VDDLIF": ["10n", "1u", "10u"],
            "VDDLPL1": ["100n", "1u"], "VDDLPL2": ["100n", "1u"], "VDDMIO": ["10n", "4.7u"], "VDDMIF": ["10n", "4.7u"]}
    netof = {**{k: rail.get(k) for k, _ in SUP_L + SUP_R}, "VDDMIO": "OVDD"}

    def group(name, balls, d, x_end):
        """Bus the pins of one group, hang its caps, run the wire out to x_end."""
        pts = [u2[b] for b in balls]
        if len(pts) > 1:
            s.wire(pts[0], pts[-1])
        x0, y = pts[0]
        for k, v in enumerate(caps[name]):
            s.shunt("C", v, (x0 + d * (7 + 4 * k) * g, y), netof[name], size=csize(v))
        s.wire(pts[0], (x_end, y))
        if netof[name] not in s.rails:
            s.netname((x0 + g, y) if d > 0 else (x0 - 6.5 * g, y), netof[name])
        return y

    xbus, xtr = xl - 15 * g, xl - 21 * g        # analog: collecting bus, AVDD trunk
    ys = {n: group(n, b, -1, xbus if n.startswith("VDD") else xl - 7 * g) for n, b in SUP_L}
    s.wire((xbus, ys["VDDHDA"]), (xbus, ys["VDDHCM"]))
    for n in ("VDDHCP", "VDDSUB", "VDDHPX"):
        net = netof[n]
        far = s.series("FB", "120R@100MHz", (xbus, ys[n]), net, "AVDD", d=-1, lead=g, **FB)
        s.wire(far, (xtr, ys[n]))
    s.wire((xtr, ys["VDDHPX"]), (xtr, ys["VDDHCP"] - 2 * g))
    s.pwr("AVDD", (xtr, ys["VDDHCP"] - 2 * g))
    s.note("AVDD star: one ferrite each for\ncharge pump (CP), analog (A)\nand pixel (PX) supplies.", xtr - 8 * g, ys["VDDHPX"] + 8)
    s.note("Internal reference / regulator\noutputs: capacitor only,\nno external supply.", xtr - 8 * g, ys["VRLSTR"] - 2)

    xbus, xtr = xr + 19 * g, xr + 25 * g        # digital
    ys = {n: group(n, b, 1, xtr if n in ("VDDLCN", "VDDLSC", "VDDLIF", "VDDMIO") else xbus) for n, b in SUP_R}
    s.wire((xbus, ys["VDDLPL1"]), (xbus, ys["VDDLPL2"]))
    far = s.series("FB", "120R@100MHz", (xbus, ys["VDDLPL1"]), "DVDD_PLL", "DVDD", lead=g, **FB)
    s.wire(far, (xtr, ys["VDDLPL1"]))
    s.wire((xtr, ys["VDDLPL1"]), (xtr, ys["VDDLCN"] - 2 * g))
    s.pwr("DVDD", (xtr, ys["VDDLCN"] - 2 * g))
    s.wire((xbus, ys["VDDMIO"]), (xbus, ys["VDDMIF"]))
    s.pwr("OVDD", s.wire((xtr, ys["VDDMIO"]), (xtr, ys["VDDMIO"] - 2 * g)))
    s.note("Logic core supply,\nstraight from the buck.", xtr + 3 * g, ys["VDDLSC"] - 2)
    s.note("PLL supplies share\none ferrite from DVDD.", xtr + 3 * g, ys["VDDLPL1"] - 2)
    s.note("I/O and MIPI interface\nsupply, 1.8 V.", xtr + 3 * g, ys["VDDMIO"] - 2)

    # =================================================================== grounds
    s.block(305, 227, 579, 347, "4  SENSOR GROUND BALLS",
            "All VSS groups join one solid ground plane.  The NC balls have no internal function and are soldered to ground "
            "for heat spreading and mechanical strength.")
    gnd = {n: "GND" for n in set(GND.values())}
    gnd["NC/GND"] = "GND"
    u3 = s.part(IMX, (174 * g, 114 * g), gnd, ref=U, unit=3, fp=FP_IMX, custom=imx)
    left = [u3[b] for b in list(GND) + NC_GND[:8]]
    right = [u3[b] for b in NC_GND[8:]]
    yb = left[-1][1] + 2 * g
    s.wire(left[0], (left[0][0], yb), (right[0][0], yb), right[0])
    s.pwr("GND", (174 * g, yb))
    s.flag((left[0][0] + 4 * g, yb), "GND", rot=180)
    return s


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    s = build()
    s.write(f"{out}/sensor.kicad_sch")
    s.write_project(f"{out}/sensor.kicad_pro")
    s.write_bom(f"{out}/sensor_bom.csv")
    print("single-pin nets:", s.check())
