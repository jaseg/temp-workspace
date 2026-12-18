"""Carrier for a Radxa NX5 (RK3588S) module: two 4-lane camera inputs,
HDMI output, USB 3 device port, 5 V power input.

The HDMI output stage (AC coupling, 499R pull-downs, DDC/HPD/CEC level
shifting, 5 V switch) follows Radxa's NX5 IO board schematic V1.1 sheet 4.
"""
from kisch import Schematic, box_symbol
from nx5_pinmap import PINS

FET = dict(value="DMG1012T", fp="Package_TO_SOT_SMD:SOT-523", lcsc="C20512", mpn="DMG1012T-7")
FFC_FP = "Connector_FFC-FPC:Hirose_FH12-22S-0.5SH_1x22-1MP_P0.50mm_Horizontal"

# Module pin -> carrier net. Everything not listed (and not power) is left open.
USED = {
    # camera A on MIPI_CSI0_RX (4 lanes, clock 0), I2C5, CAM1 control pins
    3: "CAMA_D0_N", 5: "CAMA_D0_P", 15: "CAMA_D1_N", 17: "CAMA_D1_P", 4: "CAMA_D2_N", 6: "CAMA_D2_P",
    16: "CAMA_D3_N", 18: "CAMA_D3_P", 9: "CAMA_CLK_N", 11: "CAMA_CLK_P",
    99: "CAMA_SCL", 101: "CAMA_SDA", 124: "CAMA_EN", 89: "CAMA_RST_N",
    # camera B on MIPI_DPHY1_RX (4 lanes), I2C8, CAM2 control pins
    46: "CAMB_D0_N", 48: "CAMB_D0_P", 58: "CAMB_D1_N", 60: "CAMB_D1_P", 40: "CAMB_D2_N", 42: "CAMB_D2_P",
    64: "CAMB_D3_N", 66: "CAMB_D3_P", 52: "CAMB_CLK_N", 54: "CAMB_CLK_P",
    103: "CAMB_SCL", 105: "CAMB_SDA", 93: "CAMB_EN", 91: "CAMB_RST_N",
    # USB 3 OTG (Type-C PHY, both lane pairs) + Type-C controller on I2C6
    39: "USB_TX1_M_N", 41: "USB_TX1_M_P", 45: "USB_RX1_N", 47: "USB_RX1_P",
    166: "USB_TX2_M_N", 168: "USB_TX2_M_P", 161: "USB_RX2_N", 163: "USB_RX2_P",
    115: "USB_D_N", 117: "USB_D_P", 116: "TCPC_SCL", 178: "TCPC_SDA", 191: "TCPC_INT_N",
    # HDMI
    63: "HDMI_M_D2_N", 65: "HDMI_M_D2_P", 69: "HDMI_M_D1_N", 71: "HDMI_M_D1_P",
    75: "HDMI_M_D0_N", 77: "HDMI_M_D0_P", 81: "HDMI_M_CK_N", 83: "HDMI_M_CK_P",
    96: "HDMI_HPD_M", 94: "HDMI_CEC_M", 98: "HDMI_SDA_M", 100: "HDMI_SCL_M", 118: "HDMI_TX_ON",
    # system
    236: "DBG_TX", 238: "DBG_RX", 214: "MASKROM_N", 239: "MOD_RESET_N", 237: "PWR_BTN_N",
}


g = 2.54
NX5 = "camera:Radxa_NX5"


def P(col, row):
    """Grid point: columns and rows are 2.54 mm."""
    return (round(col * g, 3), round(row * g, 3))


CAM_ROWS = ("D0_N", "D0_P", None, "D1_N", "D1_P", None, "CLK_N", "CLK_P", None, "D2_N", "D2_P", None,
            "D3_N", "D3_P", None, "EN", "RST_N", None, "SCL", "SDA")       # FFC pins 2..21
NET2PIN = {v: k for k, v in USED.items()}
GND_PINS = [n for n in range(1, 261) if PINS[n] == "GND"]
VIN_PINS = [n for n in range(1, 261) if PINS[n] == "VCC_SYSIN"]
SPARE = [n for n in range(1, 261) if n not in USED and n not in GND_PINS and n not in VIN_PINS and n not in (10, 12)]

# Module symbol units: {row: pin} for the left and the right side.
UNITS = [
    ({i + 1: NET2PIN["CAMA_" + s] for i, s in enumerate(CAM_ROWS) if s}, {1: 10, 2: 12}),           # 1 camera A
    ({i + 1: NET2PIN["CAMB_" + s] for i, s in enumerate(CAM_ROWS) if s}, {}),                       # 2 camera B
    ({}, {0: 65, 1: 63, 2: 71, 3: 69, 4: 77, 5: 75, 6: 83, 7: 81, 15: 118, 26: 94, 35: 100, 44: 98, 53: 96}),  # 3 HDMI
    ({}, {0: 178, 1: 116, 2: 191, 14: 115, 16: 117, 19: 45, 20: 47, 22: 39, 23: 41, 25: 161, 26: 163,
          28: 166, 29: 168}),                                                                         # 4 USB
    ({i: n for i, n in enumerate(VIN_PINS)}, {1: 237, 5: 239, 9: 214, 13: 236, 14: 238}),            # 5 system
    ({i: n for i, n in enumerate(GND_PINS[:34])}, {i: n for i, n in enumerate(GND_PINS[34:])}),      # 6 ground
    ({i: n for i, n in enumerate(SPARE[:(len(SPARE) + 1) // 2])},
     {i: n for i, n in enumerate(SPARE[(len(SPARE) + 1) // 2:])}),                                   # 7 not used
]
assert sorted(n for l, r in UNITS for n in list(l.values()) + list(r.values())) == list(range(1, 261))


def nx5_symbol():
    def col(rows):
        out = [None] * (max(rows) + 1 if rows else 0)
        for r, n in rows.items():
            out[r] = (n, PINS[n], "power_in" if PINS[n] in ("GND", "VCC_SYSIN") else "passive")
        return out
    return box_symbol(NX5, [(col(l), col(r)) for l, r in UNITS], ref="J")


def sy6280_symbol():
    return box_symbol("camera:SY6280AAC", [([(5, "IN", "power_in"), None, None, (4, "EN", "input"), None,
                                             (2, "GND", "power_in")],
                                            [(1, "OUT", "power_out"), None, None, (3, "ISET", "passive")])])


def usbc_power_symbol():
    right = [(n, "VBUS", "passive") for n in ("A4", "A9", "B4", "B9")] + [None] + \
            [("A5", "CC1", "passive"), ("B5", "CC2", "passive"), None] + \
            [("A6", "D+", "passive"), ("B6", "D+", "passive"), ("A7", "D-", "passive"), ("B7", "D-", "passive"),
             ("A8", "SBU1", "passive"), ("B8", "SBU2", "passive"), None] + \
            [(n, "GND", "passive") for n in ("A1", "A12", "B1", "B12")] + [("S1", "SHIELD", "passive")]
    return box_symbol("camera:USB_C_Receptacle_16P", [([], right)], ref="J")


def build():
    s = Schematic("carrier", "Dual IMX678 camera carrier for Radxa NX5", paper="A1", rev="0.2")
    s.rails = {"VBUS_DATA"}
    nx5 = nx5_symbol()
    FETL = dict(value="DMG1012T", fp="Package_TO_SOT_SMD:SOT-523", lcsc="C20512", mpn="DMG1012T-7")
    ESD = dict(fp="Package_SON:USON-10_2.5x1.0mm_P0.5mm", lcsc="C138714", mpn="TPD4E05U06DQAR")
    C0201 = dict(size="0201", hide_value=True)
    state = {"ref": None}

    def module(unit, at, anchor):
        left, right = UNITS[unit - 1]
        pins = {}
        for n in list(left.values()) + list(right.values()):
            pins[str(n)] = "GND" if n in GND_PINS else "+5V" if n in VIN_PINS else USED.get(n)
        p = s.part(NX5, at, pins, ref=state["ref"], unit=unit, anchor=str(anchor), custom=nx5, value="Radxa NX5",
                   fp="camera:SODIMM-260_TE_2309413-1", lcsc="C2766246", mpn="2309413-1")
        state["ref"] = p.ref
        return p

    def esd(at, nets):
        e = s.part("Power_Protection:TPD4E05U06DQA", at,
                   {"D1+": nets[0], "D1-": nets[1], "D2+": nets[2], "D2-": nets[3], "GND": "GND",
                    "6": None, "7": None, "9": None, "10": None}, **ESD)
        for pin, net, d in zip(("D1+", "D1-", "D2+", "D2-"), nets, ((-1, 0), (-1, 0), (1, 0), (1, 0))):
            if net:
                s.label(e[pin], net, d=d, stub=g)
        s.pwr("GND", e["GND"])

    # =================================================================== cameras
    def camera(cam, c0, r0, unit, y1, y2, csi, i2c):
        s.block(15, y1, 245, y2, f"{'1' if cam == 'A' else '2'}  CAMERA {cam} INPUT",
                f"Sensor head {cam} on a 22-pin FFC.  4-lane CSI-2 into {csi}, control on {i2c}.  I2C and GPIO are 1.8 V.")
        p = f"CAM{cam}_"
        ffc = {"1": "GND", "4": "GND", "7": "GND", "10": "GND", "13": "GND", "16": "GND", "19": "GND",
               "22": "+3V3", "MP": "GND"}
        ffc.update({str(i + 2): p + n for i, n in enumerate(CAM_ROWS) if n})
        j = s.part("Connector_Generic_MountingPin:Conn_01x22_MountingPin", P(c0, r0), ffc, anchor="1", mirror="y",
                   value="FFC 22P 0.5mm", fp=FFC_FP, mpn="FH12-22S-0.5SH(55)", txt=(-4, -31.5))
        m = module(unit, P(c0 + 30, r0 + 1), NET2PIN[p + "D0_N"])
        for pin, net in ffc.items():
            if net.startswith("CAM"):
                s.wire(j[pin], m[NET2PIN[net]])
                s.netname(P(c0 + 3, r0 + int(pin) - 1), net)
            elif net == "GND" and pin != "MP":
                s.pwr("GND", s.wire(j[pin], P(c0 + 1, r0 + int(pin) - 1)), rot=90)
        s.pwr("GND", j["MP"])
        yr = r0 + 27
        s.wire(j["22"], P(c0 + 2, r0 + 21), P(c0 + 2, yr), P(c0 + 20, yr))
        s.shunt("C", "10u", P(c0 + 8, yr), "+3V3", size="0603")
        s.shunt("C", "100n", P(c0 + 12, yr), "+3V3")
        s.pwr("+3V3", P(c0 + 20, yr))
        s.note("+3V3 to the sensor head, about 0.4 A", P(c0 + 22, yr)[0], P(c0, yr - 1)[1], 1.5)
        nx = P(c0 + 59, 0)[0]
        s.note("CSI-2: 100 ohm differential pairs,\nlength matched, no stubs.\n\n"
               f"{p}EN high switches the sensor\nrails on; the pull-down is on the\nsensor head.\n\n"
               f"{p}RST_N low holds the sensor\nin reset.\n\n"
               "I2C pull-ups (2.2k to 1.8 V) are on\nthe module.  Sensor address 0x1A;\none bus per camera, so both heads\nare identical.",
               nx, P(0, r0 + 1)[1], 1.5)

    camera("A", 12, 15, 1, 15, 122, "MIPI_CSI0_RX", "I2C5")
    camera("B", 12, 59, 2, 127, 234, "MIPI_DPHY1_RX", "I2C8")

    # =================================================================== HDMI
    s.block(250, 15, 690, 252, "4  HDMI OUTPUT",
            "TMDS up to 4K60 from the RK3588S HDMI 2.1 TX.  Output stage after the Radxa NX5 IO board reference "
            "(AC coupling, 499R to ground through a FET, DDC / HPD / CEC level shifting, switched 5 V).")
    cm, r0 = 122, 21
    m = module(3, P(cm, r0), 65)
    hd = {"D2+": "HDMI_D2_P", "D2-": "HDMI_D2_N", "D1+": "HDMI_D1_P", "D1-": "HDMI_D1_N",
          "D0+": "HDMI_D0_P", "D0-": "HDMI_D0_N", "CK+": "HDMI_CK_P", "CK-": "HDMI_CK_N",
          "CEC": "HDMI_CEC", "UTILITY": None, "SCL": "HDMI_SCL", "SDA": "HDMI_SDA", "HPD": "HDMI_HPD",
          "+5V": "+5V_HDMI", "GND": "GND", "D2S": "GND", "D1S": "GND", "D0S": "GND", "CKS": "GND", "SH": "GND"}
    xc = cm + 73
    j = s.part("Connector:HDMI_A", P(xc, r0), hd, anchor="D2+", value="HDMI-A",
               fp="Connector_HDMI:HDMI_A_Amphenol_10029449-x01xLF_Horizontal", mpn="10029449-111RLF")
    for k, (ln, pol) in enumerate((l, q) for l in ("D2", "D1", "D0", "CK") for q in "PN"):
        net, mnet = f"HDMI_{ln}_{pol}", f"HDMI_M_{ln}_{pol}"
        far = s.series("C", "220n", P(cm, r0 + k), mnet, net, lead=(2 if pol == "P" else 7) * g,
                       txt=(-5.6, -1.25), **C0201)
        s.wire(far, P(xc, r0 + k))
        s.shunt("R", "499R 1%", P(cm + 19 + 5 * (7 - k), r0 + k), net, to="HDMI_PD", drop=(10 - k) * g, size="0201")
        s.netname(P(cm + 57, r0 + k), net)
    s.wire(P(cm + 15, r0 + 13), P(cm + 54, r0 + 13))
    s.netname(P(cm + 15.3, r0 + 13), "HDMI_PD")
    q = s.part("Transistor_FET:BSS138", P(cm + 14, r0 + 15), {"G": "HDMI_PD_G", "S": "GND", "D": "HDMI_PD"},
               txt=(5.5, 0.5), **FETL)
    s.pwr("GND", q["S"])
    far = s.series("R", "0R", P(cm, r0 + 15), "HDMI_TX_ON", "HDMI_PD_G", lead=2 * g, dnp=True)
    s.wire(far, q["G"])
    s.shunt("R", "10k", P(cm + 8, r0 + 15), "HDMI_PD_G", to="+3V3", up=True)
    s.note("C: 8 x 220 nF 0201, AC coupling at the module side", P(cm + 12, 0)[0], P(0, r0 - 2.6)[1], 1.5)
    s.note("They are on whenever +3V3 is up; fit the 0R (and drop the 10k) to let the module switch them.",
           P(cm + 22, 0)[0], P(0, r0 + 17.2)[1], 1.5)
    s.note("8 x 499R 1 %: DC path to ground for the\nAC-coupled TMDS outputs (HDMI 2.0 mode).", P(cm + 22, 0)[0], P(0, r0 + 14.5)[1], 1.5)

    def shifter(row, pin, conn_pin, xcol, rail, r_m, pu_m, r_c, pu_c, net_m, net_c):
        y = r0 + row
        s.shunt("R", r_m, P(cm + 6, y), net_m, to=pu_m, up=True)
        f = s.part("Transistor_FET:BSS138", P(cm + 12, y), {"G": rail, "S": net_m, "D": net_c}, anchor="S",
                   rot=270, txt=(2.2, -6.4), **FETL)
        s.wire(P(cm, y), f["S"])
        s.pwr(rail, s.wire(f["G"], (f["G"][0], f["G"][1] - g)))
        s.shunt("R", r_c, P(cm + 22, y), net_c, to=pu_c, up=True)
        s.wire(f["D"], P(xcol, y), (P(xcol, 0)[0], j[conn_pin][1]), j[conn_pin])
        s.netname((P(xcol + 0.5, 0)[0], j[conn_pin][1]), net_c)

    shifter(26, 94, "CEC", cm + 59, "+1V8", "27k", "+1V8", "27k", "+3V3", "HDMI_CEC_M", "HDMI_CEC")
    shifter(35, 100, "SCL", cm + 61, "+3V3", "10k", "+3V3", "1.8k", "+5V_HDMI", "HDMI_SCL_M", "HDMI_SCL")
    shifter(44, 98, "SDA", cm + 63, "+3V3", "10k", "+3V3", "1.8k", "+5V_HDMI", "HDMI_SDA_M", "HDMI_SDA")
    s.note("CEC: 1.8 V GPIO to 3.3 V bus", P(cm + 27, 0)[0], P(0, r0 + 24.3)[1], 1.5)
    s.note("DDC: 3.3 V at the module (shifted there) to 5 V at the connector", P(cm + 27, 0)[0], P(0, r0 + 33.3)[1], 1.5)
    # hot-plug detect: 5 V at the connector, inverted to a 1.8 V GPIO
    f = s.part("Transistor_FET:BSS138", P(cm + 14, r0 + 55), {"G": "HDMI_HPD_G", "S": "GND", "D": "HDMI_HPD_M"},
               mirror="y", txt=(3.5, 2.4), **FETL)
    s.wire(P(cm, r0 + 53), f["D"])
    s.shunt("R", "47k", P(cm + 6, r0 + 53), "HDMI_HPD_M", to="+1V8", up=True)
    s.pwr("GND", f["S"])
    s.shunt("R", "47k", P(cm + 20, r0 + 55), "HDMI_HPD_G")
    far = s.series("R", "1.2k", P(cm + 20, r0 + 55), "HDMI_HPD_G", "HDMI_HPD", lead=g)
    s.wire(f["G"], P(cm + 20, r0 + 55))
    s.wire(far, P(cm + 65, r0 + 55), (P(cm + 65, 0)[0], j["HPD"][1]), j["HPD"])
    s.netname((P(cm + 65.5, 0)[0], j["HPD"][1]), "HDMI_HPD")
    s.note("HPD: sink drives 5 V when present.  Q inverts it,\nso the module GPIO reads LOW = display connected.",
           P(cm + 27, 0)[0], P(0, r0 + 50.5)[1], 1.5)
    s.pwr("+5V_HDMI", s.wire(j["+5V"], (j["+5V"][0], j["+5V"][1] - 2 * g)))
    gp = sorted(j.all("GND") + [j[n] for n in ("D2S", "D1S", "D0S", "CKS", "SH")])
    s.wire(gp[0], gp[-1])
    s.pwr("GND", s.wire(gp[2], (gp[2][0], gp[2][1] + g)))
    # 5 V to the sink
    sw = s.part("camera:SY6280AAC", P(cm + 96, r0 + 2),
                {"IN": "+5V", "EN": "+3V3", "GND": "GND", "OUT": "+5V_HDMI", "ISET": "HDMI_ISET"}, anchor="IN",
                custom=sy6280_symbol(), value="SY6280AAC", fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C55136",
                mpn="SY6280AAC")
    s.heading("+5 V to the display, current limited", P(cm + 85, 0)[0], P(0, r0 - 7)[1])
    s.pwr("+5V", s.wire(sw["IN"], P(cm + 85, r0 + 2)))
    s.shunt("C", "1u", P(cm + 88, r0 + 2), "+5V")
    s.pwr("+3V3", s.wire(sw["EN"], (sw["EN"][0] - 2 * g, sw["EN"][1])))
    s.pwr("GND", s.wire(sw["GND"], (sw["GND"][0] - g, sw["GND"][1])))
    o = sw["OUT"]
    s.pwr("+5V_HDMI", s.wire(o, (o[0] + 10 * g, o[1])))
    s.shunt("C", "10u", (o[0] + 6 * g, o[1]), "+5V_HDMI", size="0603")
    s.shunt("R", "10k 1%", s.wire(sw["ISET"], (o[0] + 2 * g, sw["ISET"][1])), "HDMI_ISET")
    s.note("ISET 10k: limit as on the Radxa IO board.\nHDMI needs 55 mA min. on pin 18.", P(cm + 85, 0)[0], P(0, r0 + 12)[1], 1.5)
    # ESD
    s.heading("ESD protection: place at the connector, route the pairs through the pads", P(cm - 14, 0)[0], P(0, r0 + 62)[1])
    esd(P(cm - 4, r0 + 70), ("HDMI_D2_P", "HDMI_D2_N", "HDMI_D1_P", "HDMI_D1_N"))
    esd(P(cm + 24, r0 + 70), ("HDMI_D0_P", "HDMI_D0_N", "HDMI_CK_P", "HDMI_CK_N"))
    esd(P(cm + 52, r0 + 70), ("HDMI_SCL", "HDMI_SDA", "HDMI_CEC", "HDMI_HPD"))

    # =================================================================== USB
    s.block(250, 257, 690, 437, "5  USB 3 DEVICE PORT (USB-C)",
            "5 Gbit/s UVC / data port on the RK3588S TYPEC0 combo PHY.  Both SuperSpeed lane pairs are wired; the PHY "
            "picks the pair for the cable orientation reported by the FUSB302 (I2C6).")
    u0 = 140
    m = module(4, P(cm, u0), 45)
    usb = {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
           "A4": "VBUS_DATA", "A9": "VBUS_DATA", "B4": "VBUS_DATA", "B9": "VBUS_DATA",
           "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_D_P", "B6": "USB_D_P", "A7": "USB_D_N", "B7": "USB_D_N",
           "A2": "USB_TX1_P", "A3": "USB_TX1_N", "B11": "USB_RX1_P", "B10": "USB_RX1_N",
           "B2": "USB_TX2_P", "B3": "USB_TX2_N", "A11": "USB_RX2_P", "A10": "USB_RX2_N", "A8": None, "B8": None}
    xu = cm + 52
    j = s.part("Connector:USB_C_Receptacle", P(xu, u0), usb, anchor="B10", mirror="y", value="USB-C 24P",
               fp="Connector_USB:USB_C_Receptacle_Amphenol_12401610E4-2A", mpn="12401610E4-2A",
               txt=(-8, -44))
    for pin, net in (("B10", "USB_RX1_N"), ("B11", "USB_RX1_P"), ("A3", "USB_TX1_N"), ("A2", "USB_TX1_P"),
                     ("A10", "USB_RX2_N"), ("A11", "USB_RX2_P"), ("B3", "USB_TX2_N"), ("B2", "USB_TX2_P")):
        mnet = net.replace("_N", "_M_N").replace("_P", "_M_P") if "TX" in net else net
        a = m[NET2PIN[mnet]]
        assert a[1] == j[pin][1]
        if "TX" in net:
            a = s.series("C", "220n", a, mnet, net, lead=(2 if net.endswith("N") else 7) * g,
                         txt=(-5.6, -1.25 if net.endswith("N") else 3.6), **C0201)
        s.wire(a, j[pin])
        s.netname((P(cm + 40, 0)[0], a[1]), net)
    for net, pa, pb in (("USB_D_N", "A7", "B7"), ("USB_D_P", "A6", "B6")):
        s.wire(m[NET2PIN[net]], j[pa])
        s.wire(j[pa], j[pb])
        s.netname((P(cm + 40, 0)[0], j[pa][1]), net)
    s.note("C: 4 x 220 nF 0201 on the transmit pairs", P(cm + 15, 0)[0], P(0, u0 + 11)[1], 1.5)
    s.note("USB 2.0 pair: both connector\nrows joined at the pins", P(cm + 15, 0)[0], P(0, u0 - 4.5)[1], 1.5)
    fu = s.part("Interface_USB:FUSB302BMPX", P(cm + 20, u0 - 18),
                {"VDD": "+3V3", "VCONN": "+5V", "GND": "GND", "VBUS": "VBUS_DATA", "CC1": "USB_CC1", "CC2": "USB_CC2",
                 "SCL": "TCPC_SCL", "SDA": "TCPC_SDA", "INT_N": "TCPC_INT_N"},
                fp="Package_DFN_QFN:WQFN-14-1EP_2.5x2.5mm_P0.5mm_EP1.45x1.45mm", lcsc="C132291", mpn="FUSB302BMPX",
                txt=(3.2, 9.8))
    for pin, n in (("SDA", 178), ("SCL", 116), ("INT_N", 191)):
        s.wire(m[n], fu[pin])
    s.netname(P(cm + 9, u0 - 19), "TCPC_SDA")
    s.netname(P(cm + 9, u0 - 18), "TCPC_SCL")
    s.wire(P(cm + 3, u0 - 17), P(cm + 3, u0 - 14))
    far = s.series("R", "10k", P(cm + 3, u0 - 14), "TCPC_INT_N", "+1V8", lead=g)
    s.pwr("+1V8", s.wire(far, P(cm + 9, u0 - 14)))
    s.note("I2C6 pull-ups are\non the module", P(cm + 1, 0)[0], P(0, u0 - 22.6)[1], 1.5)
    s.pwr("GND", fu["GND"])
    vd = fu["VDD"]
    s.pwr("+3V3", s.wire(vd, (vd[0], P(0, u0 - 28)[1])))
    s.wire((vd[0], P(0, u0 - 27)[1]), P(cm + 15, u0 - 27))
    s.shunt("C", "100n", P(cm + 15, u0 - 27), "+3V3")
    vc = sorted(fu.all("VCONN"))
    s.wire(vc[0], vc[1], (vc[1][0], P(0, u0 - 24)[1]), P(cm + 26, u0 - 24), P(cm + 26, u0 - 28))
    s.pwr("+5V", P(cm + 26, u0 - 28))
    s.wire(P(cm + 26, u0 - 27), P(cm + 30, u0 - 27))
    s.shunt("C", "1u", P(cm + 30, u0 - 27), "+5V")
    s.wire(fu["CC2"], P(cm + 34, u0 - 17), (P(cm + 34, 0)[0], j["B5"][1]), j["B5"])
    s.wire(fu["CC1"], P(cm + 40, u0 - 18), (P(cm + 40, 0)[0], j["A5"][1]), j["A5"])
    s.wire(P(cm + 34, u0 - 14), P(cm + 31, u0 - 14))
    s.shunt("C", "220p", P(cm + 31, u0 - 14), "USB_CC2")
    s.wire(P(cm + 40, u0 - 14), P(cm + 43, u0 - 14))
    s.shunt("C", "220p", P(cm + 43, u0 - 14), "USB_CC1")
    s.netname(P(cm + 26, u0 - 18), "USB_CC1")
    s.netname(P(cm + 26, u0 - 17), "USB_CC2")
    vb = j["A4"]
    s.wire(fu["VBUS"], P(cm + 47, u0 - 19), (P(cm + 47, 0)[0], vb[1]), vb)
    s.pwr("VBUS_DATA", s.wire(P(cm + 47, u0 - 19), P(cm + 47, u0 - 23)))
    s.wire(P(cm + 47, u0 - 21), P(cm + 51, u0 - 21))
    s.shunt("C", "10u", P(cm + 51, u0 - 21), "VBUS_DATA", size="0603")
    s.pwr("GND", j["A1"])
    s.pwr("GND", j["S1"])
    s.note("FUSB302: Type-C port controller.\nDetects attach and cable orientation on CC1 / CC2\n"
           "and VBUS presence; the kernel Type-C driver then\nsets the PHY lane mux and the USB device role.\n"
           "The camera is a bus-powered-capable sink only:\nit never sources VBUS.", P(cm + 66, 0)[0], P(0, u0 - 27)[1], 1.5)
    s.heading("ESD protection: place at the connector", P(cm - 14, 0)[0], P(0, u0 + 19)[1])
    # One array in line with each group of four neighbouring connector pads (see gen/carrier_pcb.py).
    esd(P(cm - 4, u0 + 26), ("USB_TX1_P", "USB_TX1_N", "USB_CC1", "USB_D_P"))       # top row A2 A3 A5 A6
    esd(P(cm + 20, u0 + 26), ("USB_D_N", None, "USB_RX2_N", "USB_RX2_P"))           # top row A7 (A8) A10 A11
    esd(P(cm + 44, u0 + 26), ("USB_RX1_P", "USB_RX1_N", None, "USB_D_N"))           # bottom row B11 B10 (B8) B7
    esd(P(cm + 68, u0 + 26), ("USB_D_P", "USB_CC2", "USB_TX2_N", "USB_TX2_P"))      # bottom row B6 B5 B3 B2

    # =================================================================== power
    s.block(15, 239, 245, 420, "3  POWER INPUT AND RAILS",
            "5 V / 3 A on its own USB-C port (5.1k on CC asks a Type-C source for 5 V).  "
            "+5V feeds the module; +3V3 feeds the sensor heads.")
    pw = {"VBUS": "VBUS_PWR", "GND": "GND", "SHIELD": "GND", "CC1": "PWR_CC1", "CC2": "PWR_CC2",
          "D+": None, "D-": None, "SBU1": None, "SBU2": None}
    c0, r0 = 22, 110
    jp = s.part("camera:USB_C_Receptacle_16P", P(c0, r0), pw, anchor="A4", custom=usbc_power_symbol(),
                value="USB-C 16P power", fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948", mpn="TYPE-C-31-M-12")
    s.wire(P(c0, r0), P(c0, r0 + 3))
    far = s.series("R", "0R", P(c0 + 2, r0), "VBUS_PWR", "+5V", lead=g, size="0603")
    s.wire(P(c0, r0), P(c0 + 2, r0))
    s.wire(far, P(c0 + 33, r0))
    s.pwr("+5V", P(c0 + 33, r0))
    s.shunt("Device:D_TVS", "SMAJ5.0CA", P(c0 + 10, r0), "+5V", rot=270, fp="Diode_SMD:D_SMA", txt=(2.6, -1))
    for k, v in enumerate(("22u", "22u", "100n")):
        s.shunt("C", v, P(c0 + 17 + 4 * k, r0), "+5V", size="0805" if v == "22u" else "0402")
    s.pwr("VBUS_DATA", s.wire(P(c0 + 20, r0 - 6), P(c0 + 16, r0 - 6)))
    d = s.part("Device:D_Schottky", P(c0 + 23.5, r0 - 6), {"A": "VBUS_DATA", "K": "+5V"}, rot=180, value="SS34",
               fp="Diode_SMD:D_SMA", lcsc="C8678", mpn="SS34", dnp=True, txt=(-3.5, 2.6))
    s.wire(P(c0 + 20, r0 - 6), d["A"])
    s.wire(d["K"], P(c0 + 29, r0 - 6), P(c0 + 29, r0))
    s.note("0R: place for a fuse\nor ferrite", P(c0 - 2, 0)[0], P(0, r0 - 5)[1], 1.5)
    s.note("Optional: run from the data port\n(only with a 3 A capable host)", P(c0 + 31, 0)[0], P(0, r0 - 8)[1], 1.5)
    s.wire(jp["A5"], P(c0 + 7, r0 + 5))
    s.shunt("R", "5.1k", P(c0 + 7, r0 + 5), "PWR_CC1")
    s.wire(jp["B5"], P(c0 + 3, r0 + 6))
    s.shunt("R", "5.1k", P(c0 + 3, r0 + 6), "PWR_CC2")
    s.wire(jp["A1"], jp["S1"])
    s.pwr("GND", s.wire(jp["S1"], P(c0 + 2, r0 + 19), P(c0 + 2, r0 + 20)))
    s.flag(s.wire(P(c0 + 2, r0 + 19), P(c0 + 5, r0 + 19)), "GND")
    s.flag(P(c0 + 14, r0), "+5V")

    rx, ry = 44, 141
    s.heading("+3V3  3.3 V / 2 A  -  buck, enabled by the module's PMIC_RESET_L", P(rx - 14, 0)[0], P(0, ry - 7)[1])
    bk = s.part("Regulator_Switching:TLV62569DBV", P(rx, ry),
                {"VIN": "+5V", "EN": "MOD_RESET_N", "GND": "GND", "SW": "SW_3V3", "FB": "FB_3V3"},
                fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C141836", mpn="TLV62569DBVR")
    s.pwr("+5V", s.wire(bk["VIN"], P(rx - 12, ry - 1)))
    s.shunt("C", "10u", P(rx - 9, ry - 1), "+5V", size="0603")
    s.label(s.wire(bk["EN"], P(rx - 5, ry), P(rx - 5, ry + 6), P(rx - 12, ry + 6)), "MOD_RESET_N", d=(-1, 0))
    s.pwr("GND", bk["GND"])
    far = s.series("L", "2.2uH", bk["SW"], "SW_3V3", "+3V3", lead=3 * g, fp="Inductor_SMD:L_1008_2520Metric",
                   lcsc="C380015", mpn="MLP2520S2R2LT000")
    s.pwr("+3V3", s.wire(far, P(rx + 28, ry - 1)))
    _, fb = s.shunt("R", "453k 1%", P(rx + 12, ry - 1), "+3V3", to="FB_3V3")
    s.shunt("R", "100k 1%", fb, "FB_3V3", drop=0)
    s.wire(bk["FB"], P(rx + 4, ry), (P(rx + 4, 0)[0], fb[1]), fb)
    s.flag(P(rx + 22, ry - 1), "+3V3")
    s.shunt("C", "22u", P(rx + 20, ry - 1), "+3V3", size="0805")
    s.shunt("C", "22u", P(rx + 24, ry - 1), "+3V3", size="0805")
    s.note("Vout = 0.6 V x (1 + 453k/100k) = 3.32 V", P(rx + 14, 0)[0], P(0, ry + 6.5)[1], 1.4)
    ry = 158
    s.heading("+1V8  1.8 V  -  LDO for pull-ups and gate bias", P(rx - 14, 0)[0], P(0, ry - 7)[1])
    ld = s.part("Regulator_Linear:TLV75518PDBV", P(rx, ry),
                {"IN": "+3V3", "EN": "+3V3", "GND": "GND", "OUT": "+1V8", "NC": None},
                fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C2877863", mpn="TLV75518PDBVR")
    s.pwr("+3V3", s.wire(ld["IN"], P(rx - 12, ry - 1)))
    s.shunt("C", "1u", P(rx - 9, ry - 1), "+3V3")
    s.wire(ld["EN"], P(rx - 5, ry), P(rx - 5, ry - 1))
    s.pwr("GND", ld["GND"])
    s.pwr("+1V8", s.wire(ld["OUT"], P(rx + 12, ry - 1)))
    s.shunt("C", "1u", P(rx + 7, ry - 1), "+1V8")
    s.table(152, P(0, ry - 5)[1], [17, 21, 53], [
        ["Rail", "Source", "Loads"],
        ["+5V", "USB-C, 3 A", "module, HDMI 5 V, VCONN, fan"],
        ["+3V3", "buck, 2 A", "2 sensor heads (0.4 A each), FUSB302"],
        ["+1V8", "LDO", "pull-ups, level-shifter gates"],
        ["+5V_HDMI", "SY6280", "HDMI pin 18, DDC pull-ups"]], 1.3)

    # =================================================================== module power, debug
    s.block(15, 425, 245, 580, "6  MODULE SUPPLY, GROUND, DEBUG AND BUTTONS",
            "The module's PMIC starts as soon as +5V is present.  UART2 is the 3.3 V boot console (1.5 Mbaud).")
    c0, r0 = 30, 177
    m = module(5, P(c0, r0), VIN_PINS[0])
    s.wire(P(c0, r0), P(c0, r0 + 9))
    s.pwr("+5V", s.wire(P(c0, r0), P(c0 - 18, r0)))
    for k, v in enumerate(("22u", "22u", "100n")):
        s.shunt("C", v, P(c0 - 14 + 4 * k, r0), "+5V", size="0805" if v == "22u" else "0402")
    s.note("bulk capacitors\nat the socket", P(c0 - 19, 0)[0], P(0, r0 + 6.5)[1], 1.5)
    xr = round(m[237][0] / g)
    for n, row, name in ((237, 1, "POWER"), (239, 5, "RESET"), (214, 9, "MASKROM")):
        sw = s.part("Switch:SW_Push", P(xr + 12, r0 + row), {"1": USED[n], "2": "GND"}, value=name,
                    fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", lcsc="C318884", mpn="TS-1187A-B-A-B")
        s.wire(m[n], sw["1"])
        s.pwr("GND", s.wire(sw["2"], P(xr + 15, r0 + row)), rot=90)
    s.netname(P(xr + 0.5, r0 + 5), "MOD_RESET_N")
    ua = s.part("Connector_Generic:Conn_01x03", P(xr + 12, r0 + 13), {"1": "GND", "2": "DBG_TX", "3": "DBG_RX"},
                anchor="2", value="UART 3V3", fp="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
                txt=(-2, 6.5))
    s.wire(m[236], ua["2"])
    s.wire(m[238], ua["3"])
    s.pwr("GND", s.wire(ua["1"], (ua["1"][0] - g, ua["1"][1])), rot=270)
    s.note("MOD_RESET_N also enables the +3V3 buck (block 3), so the sensor\nheads power up with the module.\n"
           "MASKROM: hold during power-up for USB download mode.\nPOWER: PMIC power key.", 19, P(0, r0 + 31)[1], 1.5)
    lx = 12
    s.heading("Power LED", P(lx - 3, 0)[0], P(0, r0 + 17.3)[1], 1.6)
    s.pwr("+3V3", P(lx, r0 + 21))
    s.two("R", "1k", P(lx, r0 + 22.5), "+3V3", "LED_A")
    led = s.part("Device:LED", P(lx, r0 + 25.5), {"A": "LED_A", "K": "GND"}, rot=90, value="green",
                 fp="LED_SMD:LED_0603_1608Metric", lcsc="C12624", mpn="KT-0603G", txt=(2.6, -1))
    s.pwr("GND", led["K"])
    s.heading("Fan", P(lx + 11, 0)[0], P(0, r0 + 17.3)[1], 1.6)
    fan = s.part("Connector_Generic:Conn_01x02", P(lx + 20, r0 + 23), {"1": "+5V", "2": "GND"}, anchor="1",
                 value="FAN 5V", fp="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                 lcsc="C225477", mpn="A2541WV-2P", txt=(-2, 6))
    s.pwr("+5V", s.wire(fan["1"], P(lx + 15, r0 + 23)))
    s.pwr("GND", s.wire(fan["2"], P(lx + 17, r0 + 24), P(lx + 17, r0 + 25)))
    mg = module(6, P(78, r0), GND_PINS[0])
    left, right = [mg[n] for n in GND_PINS[:34]], [mg[n] for n in GND_PINS[34:]]
    yb = max(left[-1][1], right[-1][1]) + 2 * g
    s.wire(left[0], (left[0][0], yb), (right[0][0], yb), right[0])
    s.pwr("GND", ((left[0][0] + right[0][0]) / 2, yb))
    s.note(f"All {len(GND_PINS)} ground pins\nof the socket go to\nthe ground plane.", P(59, 0)[0], P(0, r0 + 22)[1], 1.5)

    # =================================================================== unused pins
    s.block(695, 15, 826, 212, "7  MODULE PINS NOT USED",
            "Left open on this carrier (PCIe, Ethernet, SD, audio, ...).")
    mu = module(7, P(277, 13), SPARE[0])
    s.note("Pins 10 / 12 (second CSI0 clock lane, unit A) are also open.", 698, 205.5, 1.4)

    overview(s)
    return s


def overview(s):
    """System block diagram and design notes."""
    s.block(250, 442, 690, 580, "8  SYSTEM OVERVIEW")
    def box(x, y, w, h, title, sub="", fill=(236, 242, 250)):
        s.rect(x, y, x + w, y + h, width=0.3, fill=fill, color=(40, 60, 100))
        s.text(title, x + 2, y + 2, 2.2, bold=True, color=(30, 40, 70))
        if sub:
            s.text(sub, x + 2, y + 6.5, 1.5, color=(50, 50, 50))

    def arrow(x1, y, x2, label, dy=-3.3):
        s.line([(x1, y), (x2, y)], 0.4, color=(40, 60, 100))
        d = 1 if x2 > x1 else -1
        s.line([(x2 - 2.2 * d, y - 1.1), (x2, y), (x2 - 2.2 * d, y + 1.1)], 0.4, color=(40, 60, 100))
        s.text(label, min(x1, x2) + 2.5, y + dy, 1.5, color=(50, 50, 50))
    box(262, 462, 62, 22, "Sensor head A", "IMX678, 3 rails, 37.125 MHz\n(separate board, sheet 'sensor')", (244, 240, 226))
    box(262, 496, 62, 22, "Sensor head B", "identical to A", (244, 240, 226))
    box(392, 458, 96, 96, "Radxa NX5", "RK3588S compute module\nin a 260-pin SO-DIMM socket\n\n"
        "2 x ISP: debayer, 3A, HDR\nH.264 / H.265 encoder\nUVC gadget + HDMI output\n\nLinux on eMMC")
    box(566, 462, 60, 18, "HDMI-A", "live view, up to 4K60", (244, 240, 226))
    box(566, 496, 60, 18, "USB-C (data)", "USB 3 device, 5 Gbit/s", (244, 240, 226))
    box(566, 534, 60, 18, "USB-C (power)", "5 V / 3 A in", (244, 240, 226))
    arrow(324, 468, 392, "CSI-2, 4 lanes  (block 1)")
    arrow(392, 478, 324, "I2C5, EN, RST")
    arrow(324, 502, 392, "CSI-2, 4 lanes  (block 2)")
    arrow(392, 512, 324, "I2C8, EN, RST")
    arrow(488, 471, 566, "TMDS, DDC, HPD  (block 4)")
    arrow(488, 505, 566, "SuperSpeed + USB 2  (block 5)")
    arrow(566, 543, 488, "+5V  (block 3)")
    arrow(392, 543, 324, "+3V3 to the heads")
    s.note("Flow on this sheet: sources on the left, sinks on the right.  Each block shows the part of the module socket it uses,\n"
           "so every interface can be read on its own.  Nets that leave a block carry the same name in the other block.",
           262, 566, 1.6)


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    s = build()
    s.write(f"{out}/carrier.kicad_sch")
    s.write_project(f"{out}/carrier.kicad_pro")
    s.write_bom(f"{out}/carrier_bom.csv")
    print("single-pin nets:", s.check())
