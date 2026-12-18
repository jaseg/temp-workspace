"""Carrier for a Radxa NX5 (RK3588S) module: two 4-lane camera inputs,
HDMI output, USB 3 device port, 5 V power input.

The HDMI output stage (AC coupling, 499R pull-downs, DDC/HPD/CEC level
shifting, 5 V switch) follows Radxa's NX5 IO board schematic V1.1 sheet 4.
"""
import kisch
from kisch import Schematic, box_symbol
from nx5_pinmap import PINS

FET = dict(value="DMG1012T", fp="Package_TO_SOT_SMD:SOT-523", mpn="DMG1012T-7")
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


def nx5_symbol():
    units = []
    for lo, hi in ((1, 86), (87, 174), (175, 260)):
        typ = lambda n: "power_in" if PINS[n] in ("GND", "VCC_SYSIN") else "passive"
        left = [(n, PINS[n], typ(n)) for n in range(lo, hi + 1, 2)]
        right = [(n, PINS[n], typ(n)) for n in range(lo + 1, hi + 1, 2)]
        units.append((left, right))
    return box_symbol("camera:Radxa_NX5", units, ref="J")


def sy6280_symbol():
    return box_symbol("camera:SY6280AAC", [([(5, "IN", "power_in"), (4, "EN", "input"), (2, "GND", "power_in")],
                                            [(1, "OUT", "power_out"), (3, "ISET", "passive")])])


def usbc_power_symbol():
    left = [(n, "VBUS", "passive") for n in ("A4", "A9", "B4", "B9")] + \
           [(n, "GND", "passive") for n in ("A1", "A12", "B1", "B12")] + [("S1", "SHIELD", "passive")]
    right = [("A5", "CC1", "passive"), ("B5", "CC2", "passive"), ("A6", "D+", "passive"), ("B6", "D+", "passive"),
             ("A7", "D-", "passive"), ("B7", "D-", "passive"), ("A8", "SBU1", "passive"), ("B8", "SBU2", "passive")]
    return box_symbol("camera:USB_C_Receptacle_16P", [(left, right)], ref="J")


def build():
    s = Schematic("carrier", "Dual IMX678 camera carrier for Radxa NX5", paper="A1")

    # ---------------------------------------------------------- module
    s.text("Radxa NX5 module socket (260-pin DDR4 SO-DIMM, TE 2309413-1)", 25, 25)
    nx5 = nx5_symbol()
    j_mod = None
    for unit, (lo, hi, x) in enumerate(((1, 86, 75), (87, 174, 215), (175, 260, 365)), 1):
        pins = {}
        for n in range(lo, hi + 1):
            name = PINS[n]
            pins[str(n)] = "GND" if name == "GND" else "+5V" if name == "VCC_SYSIN" else USED.get(n)
        j_mod = s.part("camera:Radxa_NX5", (x, 100), pins, ref=j_mod, unit=unit, custom=nx5,
                       value="Radxa NX5", fp="camera:SODIMM-260_TE_2309413-1", lcsc="C2766246", mpn="2309413-1")
    missing = set(USED) - set(range(1, 261))
    assert not missing

    # ---------------------------------------------------------- cameras
    for i, cam in enumerate("AB"):
        x = 470 + i * 110
        s.text(f"Camera {cam} FFC (22-pin, 1.8 V I2C/GPIO, 3.3 V supply)", x - 20, 25, 2)
        p = f"CAM{cam}_"
        ffc = {"1": "GND", "2": p + "D0_N", "3": p + "D0_P", "4": "GND", "5": p + "D1_N", "6": p + "D1_P",
               "7": "GND", "8": p + "CLK_N", "9": p + "CLK_P", "10": "GND", "11": p + "D2_N", "12": p + "D2_P",
               "13": "GND", "14": p + "D3_N", "15": p + "D3_P", "16": "GND", "17": p + "EN", "18": p + "RST_N",
               "19": "GND", "20": p + "SCL", "21": p + "SDA", "22": "+3V3", "MP": "GND"}
        s.part("Connector_Generic_MountingPin:Conn_01x22_MountingPin", (x, 65), ffc,
               value="FFC 22P 0.5mm", fp=FFC_FP, mpn="FH12-22S-0.5SH(55)")
        s.row(x + 25, 50)
        s.C("100n", "+3V3")
        s.C("10u", "+3V3", size="0603")
        s.R("100k", p + "EN", "GND")

    # ---------------------------------------------------------- USB-C data
    s.text("USB 3 device port (Type-C, orientation via FUSB302 on I2C6)", 450, 130)
    usb = {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
           "A4": "VBUS_DATA", "A9": "VBUS_DATA", "B4": "VBUS_DATA", "B9": "VBUS_DATA",
           "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_D_P", "B6": "USB_D_P", "A7": "USB_D_N", "B7": "USB_D_N",
           "A2": "USB_TX1_P", "A3": "USB_TX1_N", "B11": "USB_RX1_P", "B10": "USB_RX1_N",
           "B2": "USB_TX2_P", "B3": "USB_TX2_N", "A11": "USB_RX2_P", "A10": "USB_RX2_N",
           "A8": None, "B8": None}
    s.part("Connector:USB_C_Receptacle", (470, 185), usb, value="USB-C 24P",
           fp="Connector_USB:USB_C_Receptacle_Molex_105450-0101", lcsc="C134092", mpn="105450-0101")
    s.row(520, 150)
    for ln in ("TX1", "TX2"):  # AC coupling on the transmit pairs
        for pol in "PN":
            s.C("220n", f"USB_{ln}_M_{pol}", f"USB_{ln}_{pol}", size="0201")
    s.C("10u", "VBUS_DATA", size="0603")
    s.flag("VBUS_DATA")
    s.part("Interface_USB:FUSB302BMPX", (540, 195),
           {"VDD": "+3V3", "VCONN": "+5V", "GND": "GND", "VBUS": "VBUS_DATA", "CC1": "USB_CC1", "CC2": "USB_CC2",
            "SCL": "TCPC_SCL", "SDA": "TCPC_SDA", "INT_N": "TCPC_INT_N"},
           fp="Package_DFN_QFN:WQFN-14-1EP_2.5x2.5mm_P0.5mm_EP1.45x1.45mm", lcsc="C132291", mpn="FUSB302BMPX")
    s.row(580, 195)
    s.R("10k", "+1V8", "TCPC_INT_N")
    s.C("100n", "+3V3")
    s.C("1u", "+5V")
    s.C("220p", "USB_CC1")
    s.C("220p", "USB_CC2")
    esd = dict(fp="Package_SON:USON-10_2.5x1.0mm_P0.5mm", lcsc="C138714", mpn="TPD4E05U06DQAR")
    for i, (a, b) in enumerate((("USB_TX1", "USB_RX1"), ("USB_TX2", "USB_RX2"))):
        s.part("Power_Protection:TPD4E05U06DQA", (540 + i * 65, 250),
               {"D1+": a + "_P", "D1-": a + "_N", "D2+": b + "_P", "D2-": b + "_N", "GND": "GND",
                "6": None, "7": None, "9": None, "10": None}, **esd)
    s.part("Power_Protection:TPD4E05U06DQA", (670, 250),
           {"D1+": "USB_D_P", "D1-": "USB_D_N", "D2+": "USB_CC1", "D2-": "USB_CC2", "GND": "GND",
            "6": None, "7": None, "9": None, "10": None}, **esd)

    # ---------------------------------------------------------- HDMI
    s.text("HDMI output (TMDS, up to 4K60)", 450, 300)
    hdmi = {"D2+": "HDMI_D2_P", "D2-": "HDMI_D2_N", "D1+": "HDMI_D1_P", "D1-": "HDMI_D1_N",
            "D0+": "HDMI_D0_P", "D0-": "HDMI_D0_N", "CK+": "HDMI_CK_P", "CK-": "HDMI_CK_N",
            "CEC": "HDMI_CEC", "UTILITY": None, "SCL": "HDMI_SCL", "SDA": "HDMI_SDA", "HPD": "HDMI_HPD",
            "+5V": "+5V_HDMI", "GND": "GND", "D2S": "GND", "D1S": "GND", "D0S": "GND", "CKS": "GND", "SH": "GND"}
    s.part("Connector:HDMI_A", (470, 350), hdmi, value="HDMI-A",
           fp="Connector_HDMI:HDMI_A_Amphenol_10029449-x01xLF_Horizontal", mpn="10029449-111RLF")
    lanes = ("D2", "D1", "D0", "CK")
    s.row(510, 325)
    for ln in lanes:  # AC coupling, module side -> connector side
        for pol in "PN":
            s.C("220n", f"HDMI_M_{ln}_{pol}", f"HDMI_{ln}_{pol}", size="0201")
    s.row(510, 365)
    for ln in lanes:  # DC path to ground for TMDS mode
        for pol in "PN":
            s.R("499R 1%", f"HDMI_{ln}_{pol}", "HDMI_PD", size="0201")
    s.part("Transistor_FET:BSS138", (700, 365), {"G": "HDMI_PD_G", "S": "GND", "D": "HDMI_PD"}, **FET)
    s.row(725, 365)
    s.R("10k", "+3V3", "HDMI_PD_G")
    s.R("0R", "HDMI_TX_ON", "HDMI_PD_G", dnp=True)
    for i, (a, b) in enumerate((("HDMI_D2", "HDMI_D1"), ("HDMI_D0", "HDMI_CK"))):
        s.part("Power_Protection:TPD4E05U06DQA", (540 + i * 65, 410),
               {"D1+": a + "_P", "D1-": a + "_N", "D2+": b + "_P", "D2-": b + "_N", "GND": "GND",
                "6": None, "7": None, "9": None, "10": None}, **esd)
    s.part("Power_Protection:TPD4E05U06DQA", (670, 410),
           {"D1+": "HDMI_SCL", "D1-": "HDMI_SDA", "D2+": "HDMI_CEC", "D2-": "HDMI_HPD", "GND": "GND",
            "6": None, "7": None, "9": None, "10": None}, **esd)
    # DDC: module side is 3.3 V (shifted on the module), connector side 5 V.
    s.text("DDC 3.3 V <-> 5 V", 450, 440, 2)
    for i, sig in enumerate(("SCL", "SDA")):
        s.part("Transistor_FET:BSS138", (465 + i * 30, 465),
               {"G": "+3V3", "S": f"HDMI_{sig}_M", "D": f"HDMI_{sig}"}, **FET)
    s.row(530, 465)
    s.R("10k", "+3V3", "HDMI_SCL_M")
    s.R("10k", "+3V3", "HDMI_SDA_M")
    s.R("1.8k", "+5V_HDMI", "HDMI_SCL")
    s.R("1.8k", "+5V_HDMI", "HDMI_SDA")
    # HPD: inverting 5 V -> 1.8 V stage, as on the Radxa IO board.
    s.text("HPD (inverted to 1.8 V) and CEC", 590, 440, 2)
    s.part("Transistor_FET:BSS138", (605, 465), {"G": "HDMI_HPD_G", "S": "GND", "D": "HDMI_HPD_M"}, **FET)
    s.part("Transistor_FET:BSS138", (635, 465), {"G": "+1V8", "S": "HDMI_CEC_M", "D": "HDMI_CEC"}, **FET)
    s.row(665, 465)
    s.R("1.2k", "HDMI_HPD", "HDMI_HPD_G")
    s.R("47k", "HDMI_HPD_G", "GND")
    s.R("47k", "+1V8", "HDMI_HPD_M")
    s.R("27k", "+1V8", "HDMI_CEC_M")
    s.R("27k", "+3V3", "HDMI_CEC")
    # 5 V to the sink through a current-limited switch.
    s.part("camera:SY6280AAC", (470, 520), {"IN": "+5V", "EN": "+3V3", "GND": "GND", "OUT": "+5V_HDMI", "ISET": "HDMI_ISET"},
           custom=sy6280_symbol(), value="SY6280AAC", fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C55136", mpn="SY6280AAC")
    s.row(510, 520)
    s.R("10k 1%", "HDMI_ISET", "GND")
    s.C("1u", "+5V")
    s.C("10u", "+5V_HDMI", size="0603")

    # ---------------------------------------------------------- power
    s.text("Power: 5 V / 3 A in on a dedicated USB-C port", 25, 300)
    pwr = {"VBUS": "VBUS_PWR", "GND": "GND", "SHIELD": "GND", "CC1": "PWR_CC1", "CC2": "PWR_CC2",
           "D+": None, "D-": None, "SBU1": None, "SBU2": None}
    s.part("camera:USB_C_Receptacle_16P", (55, 340), pwr, custom=usbc_power_symbol(), value="USB-C 16P power",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", mpn="TYPE-C-31-M-12")
    s.row(100, 340)
    s.R("5.1k", "PWR_CC1", "GND")
    s.R("5.1k", "PWR_CC2", "GND")
    s.FB("0R", "VBUS_PWR", "+5V")  # placeholder position for a fuse / bead, 0603 link
    s.C("22u", "+5V", size="0805")
    s.C("22u", "+5V", size="0805")
    s.C("100n", "+5V")
    s.C("22u", "+5V", size="0805")
    s.C("22u", "+5V", size="0805")
    s.flag("+5V")
    s.flag("GND")
    s.flag("VBUS_PWR")
    s.part("Device:D_TVS", (215, 340), {"A1": "+5V", "A2": "GND"}, value="SMAJ5.0CA", fp="Diode_SMD:D_SMA")
    # Optional: run from the data port when the host can supply enough current.
    s.part("Device:D_Schottky", (215, 360), {"A": "VBUS_DATA", "K": "+5V"}, value="SS34", fp="Diode_SMD:D_SMA",
           dnp=True)

    s.text("3.3 V buck (cameras, Type-C controller), enabled once the module is out of reset", 25, 380, 2)
    s.part("Regulator_Switching:TLV62569DBV", (55, 405),
           {"VIN": "+5V", "EN": "MOD_RESET_N", "GND": "GND", "SW": "SW_3V3", "FB": "FB_3V3"},
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C141836", mpn="TLV62569DBVR")
    s.row(90, 405)
    s.L("2.2uH", "SW_3V3", "+3V3", "Inductor_SMD:L_1008_2520Metric", lcsc="C380015", mpn="MLP2520S2R2LT000")
    s.R("453k 1%", "+3V3", "FB_3V3")
    s.R("100k 1%", "FB_3V3", "GND")
    s.C("10u", "+5V", size="0603")
    s.C("22u", "+3V3", size="0805")
    s.C("22u", "+3V3", size="0805")
    s.text("1.8 V pull-up rail", 25, 440, 2)
    s.part("Regulator_Linear:TLV75518PDBV", (55, 460), {"IN": "+3V3", "EN": "+3V3", "GND": "GND", "OUT": "+1V8"},
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C2877863", mpn="TLV75518PDBVR")
    s.row(90, 460)
    s.C("1u", "+3V3")
    s.C("1u", "+1V8")

    # ---------------------------------------------------------- debug / UI
    s.text("Debug UART (3.3 V, 1.5 Mbaud), buttons, LED, fan", 250, 300)
    s.part("Connector_Generic:Conn_01x03", (270, 330), {"1": "GND", "2": "DBG_TX", "3": "DBG_RX"},
           value="UART", fp="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical")
    s.part("Connector_Generic:Conn_01x02", (270, 360), {"1": "+5V", "2": "GND"},
           value="FAN 5V", fp="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical")
    for i, (net, name) in enumerate((("MASKROM_N", "MASKROM"), ("MOD_RESET_N", "RESET"), ("PWR_BTN_N", "POWER"))):
        s.part("Switch:SW_Push", (320 + i * 35, 330), {"1": net, "2": "GND"}, value=name,
               fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", lcsc="C318884", mpn="TS-1187A-B-A-B")
    s.part("Device:LED", (320, 365), {"A": "LED_A", "K": "GND"}, value="PWR green", fp="LED_SMD:LED_0603_1608Metric")
    s.row(345, 365)
    s.R("1k", "+3V3", "LED_A")
    return s


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    s = build()
    s.write(f"{out}/carrier.kicad_sch")
    s.write_project(f"{out}/carrier.kicad_pro")
    s.write_bom(f"{out}/carrier_bom.csv")
    print("single-pin nets:", s.check())
