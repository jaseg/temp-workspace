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


def imx678_symbol():
    out_t = lambda d: [(b, n, "output") for b, n in d.items()]
    io = {"F10": "input", "F11": "input", "F12": "bidirectional", "N6": "input", "G11": "input",
          "G10": "input", "G12": "input", "J11": "bidirectional", "J12": "bidirectional"}
    ctrl = [(b, n, io.get(b, "passive")) for b, n in CTRL.items()]
    pwr = [(b, n, "passive" if n.startswith("VR") or n == "VLOADLM" else "power_in") for b, n in PWR.items()]
    gnd = [(b, n, "power_in") for b, n in GND.items()]
    ncg = [(b, "NC/GND", "passive") for b in NC_GND]
    return box_symbol("camera:IMX678-AAQR1-C", [
        (ctrl, out_t(SIG)),            # unit 1: control + CSI-2
        (pwr, []),                     # unit 2: supplies and reference caps
        (gnd, ncg),                    # unit 3: grounds
    ])


def build():
    s = Schematic("sensor", "IMX678 sensor head", paper="A2")
    imx = imx678_symbol()
    FP_IMX = "camera:Sony_LGA-132_15.0x12.5mm_P1.0mm_IMX678"

    # ---------------------------------------------------------- sensor
    s.text("IMX678 (4-lane CSI-2 on DMO1-4 / DCK1, master mode, I2C addr 0x1A)", 25, 25)
    pins1 = {
        "XCLR": "XCLR", "SCL": "SEN_SCL", "SDA": "SEN_SDA", "INCK": "INCK", "XMASTER": "XMASTER",
        "SLAMODE0": "SLAMODE0", "SLAMODE1": "SLAMODE1", "XVS": "XVS", "XHS": "XHS",
        "TOUT0": None, "TOUT1": None, "TENABLE": None, "TVMON1": None, "TVMON2": None,
        "DCK1P": "CSI_CLK_P", "DCK1N": "CSI_CLK_N", "DMO1P": "CSI_D0_P", "DMO1N": "CSI_D0_N",
        "DMO2P": "CSI_D1_P", "DMO2N": "CSI_D1_N", "DMO3P": "CSI_D2_P", "DMO3N": "CSI_D2_N",
        "DMO4P": "CSI_D3_P", "DMO4N": "CSI_D3_N",
    }
    for n in ("DCK2P DCK2N DMO5P DMO5N DMO6P DMO6N DMO7P DMO7N DMO8P DMO8N").split():
        pins1[n] = None
    u1 = s.part("camera:IMX678-AAQR1-C", (70, 70), pins1, fp=FP_IMX, custom=imx,
                lcsc="C22470893", mpn="IMX678-AAQR1-C")
    rail = {"VDDHCP": "AVDD_CP", "VDDSUB": "AVDD_A", "VDDHDA": "AVDD_A", "VDDHCM": "AVDD_A", "VDDHPX": "AVDD_PX",
            "VDDLCN": "DVDD", "VDDLSC": "DVDD", "VDDLIF": "DVDD", "VDDLPL1": "DVDD_PLL", "VDDLPL2": "DVDD_PLL",
            "VDDMIO1": "OVDD", "VDDMIO2": "OVDD", "VDDMIF": "OVDD",
            "VRHT": "VRHT", "VRLSTR": "VRLSTR", "VRLF": "VRLF", "VLOADLM": "VLOADLM"}
    s.part("camera:IMX678-AAQR1-C", (150, 70), rail, ref=u1, unit=2, fp=FP_IMX, custom=imx)
    gnd = {n: "GND" for n in set(GND.values())}
    gnd["NC/GND"] = "GND"
    s.part("camera:IMX678-AAQR1-C", (215, 85), gnd, ref=u1, unit=3, fp=FP_IMX, custom=imx)

    # Decoupling per datasheet p.46, one group per supply pin group.
    s.text("Sensor decoupling (values from datasheet peripheral circuit)", 25, 150)
    groups = (("AVDD_CP", ["100n", "1u"]), ("AVDD_A", ["100n", "1u", "100n", "1u", "100n", "1u"]),
              ("AVDD_PX", ["100n", "4.7u"]),
              ("VRHT", ["1u"]), ("VRLSTR", ["4.7u"]), ("VRLF", ["1u"]), ("VLOADLM", ["1u"]), None,
              ("DVDD", ["10u", "100n", "10u", "100n", "10n", "1u", "10u"]),
              ("DVDD_PLL", ["1u", "100n", "1u", "100n"]),
              ("OVDD", ["10n", "4.7u", "10n", "4.7u"]))
    y = 175
    s.row(30, y)
    for g in groups:
        if g is None:
            y += 40
            s.row(30, y)
            continue
        for v in g[1]:
            s.C(v, g[0], size="0603" if v in ("10u", "4.7u") else "0402")
    # Rail filters: one LDO feeds three analog groups, one buck feeds logic + PLL.
    s.row(30, 255)
    s.FB("120R@100MHz", "AVDD", "AVDD_CP", lcsc="C14709", mpn="BLM18PG121SN1D")
    s.FB("120R@100MHz", "AVDD", "AVDD_A", lcsc="C14709", mpn="BLM18PG121SN1D")
    s.FB("120R@100MHz", "AVDD", "AVDD_PX", lcsc="C14709", mpn="BLM18PG121SN1D")
    s.FB("120R@100MHz", "DVDD", "DVDD_PLL", lcsc="C14709", mpn="BLM18PG121SN1D")
    # Straps: master mode, address 0x1A (both SLAMODE low). DNP pull-ups allow change.
    s.cur[0] += 10
    for net in ("XMASTER", "SLAMODE0", "SLAMODE1"):
        s.R("10k", net, "GND")
        s.R("10k", "OVDD", net, dnp=True)
    s.TP("XVS")
    s.TP("XHS")

    # ---------------------------------------------------------- clock
    s.text("37.125 MHz master clock, gated by XCLR (INCK must start after XCLR rises)", 280, 25)
    s.part("Oscillator:ASE-xxxMHz", (300, 50), {"EN": "XCLR", "GND": "GND", "OUT": "OSC_OUT", "Vdd": "OVDD"},
           value="37.125MHz 1.8V", fp="Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm",
           lcsc="C7434926", mpn="OT2EL89CJI-111YLC-37.125M")
    s.row(335, 50)
    s.R("33R", "OSC_OUT", "INCK")
    s.R("100k", "INCK", "GND")
    s.C("100n", "OVDD")

    # ---------------------------------------------------------- host connector
    s.text("Host FFC, 22-pin 0.5 mm, Raspberry Pi 4-lane camera pinout", 280, 85)
    ffc = {"1": "GND", "2": "CSI_D0_N", "3": "CSI_D0_P", "4": "GND", "5": "CSI_D1_N", "6": "CSI_D1_P",
           "7": "GND", "8": "CSI_CLK_N", "9": "CSI_CLK_P", "10": "GND", "11": "CSI_D2_N", "12": "CSI_D2_P",
           "13": "GND", "14": "CSI_D3_N", "15": "CSI_D3_P", "16": "GND", "17": "CAM_EN", "18": "CAM_RST_N",
           "19": "GND", "20": "CAM_SCL", "21": "CAM_SDA", "22": "+3V3", "MP": "GND"}
    s.part("Connector_Generic_MountingPin:Conn_01x22_MountingPin", (300, 125), ffc,
           value="FFC 22P 0.5mm", fp="Connector_FFC-FPC:Hirose_FH12-22S-0.5SH_1x22-1MP_P0.50mm_Horizontal",
           mpn="FH12-22S-0.5SH(55)")

    # Level shifting: host side may be 1.8 V (NX5) or 3.3 V (Raspberry Pi).
    s.text("I2C / reset level shift to 1.8 V (FET needs Vgs(th) <= 1.0 V)", 345, 100, 2)
    for i, (host, sen) in enumerate((("CAM_SCL", "SEN_SCL"), ("CAM_SDA", "SEN_SDA"), ("CAM_RST_N", "XCLR"))):
        s.part("Transistor_FET:BSS138", (355 + i * 30, 125), {"G": "OVDD", "S": sen, "D": host},
               value="DMG1012T", fp="Package_TO_SOT_SMD:SOT-523", mpn="DMG1012T-7")
    s.row(350, 165)
    s.R("4.7k", "OVDD", "SEN_SCL")
    s.R("4.7k", "OVDD", "SEN_SDA")
    # XCLR pull-up is derived from AVDD so reset cannot release before the last rail is up.
    s.R("15k", "AVDD", "XCLR")
    s.R("18k", "XCLR", "GND")
    s.C("100n", "XCLR")
    s.R("100k", "CAM_EN", "GND")

    # ---------------------------------------------------------- power
    s.text("Rails: DVDD 1.1 V -> OVDD 1.8 V -> AVDD 3.3 V (reverse order on power-down)", 280, 190)
    s.part("Power_Supervisor:LM3880", (300, 225),
           {"VCC": "+3V3", "GND": "GND", "EN": "CAM_EN", "FLAG1": "EN_DVDD", "FLAG2": "EN_OVDD", "FLAG3": "EN_AVDD"},
           value="LM3880MF-1AA", fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C486059", mpn="LM3880MF-1AA/NOPB")
    s.row(330, 222)
    for n in ("EN_DVDD", "EN_OVDD", "EN_AVDD"):
        s.R("100k", "+3V3", n)
    s.C("100n", "+3V3")
    s.C("10u", "+3V3", size="0603")
    s.flag("+3V3")
    s.flag("GND")

    s.text("DVDD 1.1 V buck (175 mA max)", 280, 255, 2)
    s.part("Regulator_Switching:TLV62569DBV", (300, 275),
           {"VIN": "+3V3", "EN": "EN_DVDD", "GND": "GND", "SW": "DVDD_SW", "FB": "DVDD_FB"},
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C141836", mpn="TLV62569DBVR")
    s.row(330, 275)
    s.L("2.2uH", "DVDD_SW", "DVDD", "Inductor_SMD:L_1008_2520Metric", lcsc="C380015", mpn="MLP2520S2R2LT000")
    s.R("100k 1%", "DVDD", "DVDD_FB")
    s.R("120k 1%", "DVDD_FB", "GND")
    s.C("10u", "+3V3", size="0603")
    s.C("10u", "DVDD", size="0603")
    s.C("10u", "DVDD", size="0603")

    s.text("OVDD 1.8 V LDO (5 mA)", 280, 310, 2)
    s.part("Regulator_Linear:TLV75518PDBV", (300, 330),
           {"IN": "+3V3", "EN": "EN_OVDD", "GND": "GND", "OUT": "OVDD"},
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C2877863", mpn="TLV75518PDBVR")
    s.row(330, 330)
    s.C("1u", "+3V3")
    s.C("1u", "OVDD")

    s.text("AVDD 3.3 V: boost to 5 V, then low-noise LDO (86 mA max)", 400, 255, 2)
    s.part("Regulator_Switching:TPS61222DCK", (425, 275),
           {"VIN": "+3V3", "L": "BOOST_SW", "EN": "EN_DVDD", "GND": "GND", "VOUT": "+5V_A", "FB": "+5V_A"},
           fp="Package_TO_SOT_SMD:SOT-363_SC-70-6", lcsc="C116461", mpn="TPS61222DCKR")
    s.row(455, 275)
    s.L("4.7uH", "+3V3", "BOOST_SW", "Inductor_SMD:L_1008_2520Metric", lcsc="C383386", mpn="MLP2520S4R7ST0S1")
    s.C("10u", "+3V3", size="0603")
    s.C("10u", "+5V_A", size="0603")
    s.part("Regulator_Linear:LP5907MFX-3.3", (425, 330),
           {"IN": "+5V_A", "EN": "EN_AVDD", "GND": "GND", "OUT": "AVDD"},
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C80670", mpn="LP5907MFX-3.3/NOPB")
    s.row(455, 330)
    s.C("1u", "+5V_A")
    s.C("1u", "AVDD")
    return s


if __name__ == "__main__":
    import sys
    out = sys.argv[1]
    s = build()
    s.write(f"{out}/sensor.kicad_sch")
    s.write_project(f"{out}/sensor.kicad_pro")
    s.write_bom(f"{out}/sensor_bom.csv")
    print("single-pin nets:", s.check())
