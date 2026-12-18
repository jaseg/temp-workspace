# Dual IMX678 camera with HDMI and USB 3 output

Status: **schematics drafted, not reviewed, no layout yet.** Nothing here has been built.

Two boards:

- `sensor/` – sensor head: one Sony IMX678-AAQR1-C, its three sequenced rails, clock, 22-pin FFC.
  Two of these are used.
- `carrier/` – carrier for a Radxa NX5 (RK3588S) module: two 4-lane camera inputs, HDMI out,
  USB 3 device port, 5 V power input.

The schematics are generated from Python (`gen/`). `make` regenerates them and checks that the
netlist KiCad extracts from each `.kicad_sch` is identical to the generator's model. KiCad 7 has no
command-line ERC, so ERC still needs to be run once in the GUI.

The sheets are drawn with wires: each functional block is framed and titled, signals run left to
right, every decoupling capacitor hangs on the wire of the pin group it belongs to, and notes, rail
tables and a power-sequence sketch sit next to the circuits they explain. Net labels are used only
where a wire would have to cross a bundle: the ESD arrays, `CAM_EN`, `XCLR` to the oscillator and
`MOD_RESET_N`. The carrier shows the module socket as one symbol unit per interface, placed in the
block that uses it, plus a system overview. Because connectivity now depends on where the wires end,
the netlist check above is what guards against a missed connection.

## Architecture

```
IMX678 head A --4-lane CSI-2, I2C5--\                       /-- HDMI 2.0 (TMDS, 4K60)
                                     Radxa NX5 (RK3588S) --+
IMX678 head B --4-lane CSI-2, I2C8--/   ISP x2, encoder     \-- USB 3.1 Gen 1 device (USB-C)
```

- The RK3588S does the image processing (two ISPs) and H.264/H.265 encoding.
- USB carries compressed video (UVC gadget); 5 Gbit/s is too little for uncompressed 4K60.
- HDMI is one output; two cameras means switching or compositing there.

## Sources checked

| Item | Source |
|---|---|
| IMX678 pinout, rails, decoupling, sequencing, land pattern | Sony datasheet from LCSC (C22470893), pages 3, 11-15, 41-43, 46, 54 |
| NX5 connector pin map | `radxa_nx5_260_pinout_v1100.xlsx`, `radxa_nx5_pinout_v1.1.xlsx`, NX5 schematic V1.1 sheet 3 (all three agree) |
| NX5 I/O voltages | NX5 schematic V1.1 sheet 19: camera I2C and GPIO are 1.8 V with 2.2k pull-ups on the module; HDMI DDC and debug UART are shifted to 3.3 V on the module |
| HDMI output stage | Radxa NX5 IO board schematic V1.1 sheet 4 |
| Sensor driver | Rockchip kernel `develop-6.1`, `drivers/media/i2c/imx678.c`: 4 lanes, 37.125 MHz clock, 4K30 linear and 4K30 2-frame HDR only |

## Sensor head

- **Lanes:** 4-lane mode on DMO1-4 / DCK1; DMO5-8 / DCK2 are left open.
- **Rails:** 1.1 V (buck, 175 mA max), 1.8 V (LDO, 5 mA), 3.3 V analog (86 mA max). The host only
  supplies 3.3 V, so the analog rail is made by boosting to 5 V and regulating down with a low-noise LDO.
- **Sequencing:** an LM3880 turns the rails on in the order the datasheet requires (1.1 -> 1.8 -> 3.3 V)
  and off in reverse. The 5 V boost runs whenever 3.3 V is present; the analog rail itself is switched
  by its LDO.
- **Reset:** XCLR is pulled up from the 3.3 V analog rail through a divider, so it cannot be released
  before the last rail is up. The host can hold it low.
- **Clock:** 37.125 MHz oscillator, enabled by XCLR, because the datasheet wants the clock to start
  after reset is released.
- **Host interface:** Raspberry Pi 22-pin 4-lane pinout. I2C and reset pass through FET level
  shifters, so the host side may be 1.8 V (NX5) or 3.3 V (Raspberry Pi).
- **Straps:** master mode, I2C address 0x1A; DNP resistors allow other settings.

## Carrier

- **Module socket:** TE 2309413-1 (260-pin DDR4 SO-DIMM).
- **Camera A:** MIPI_CSI0_RX, I2C5, CAM1 enable/reset. **Camera B:** MIPI_DPHY1_RX, I2C8, CAM2 enable/reset.
  The enable pull-down is on the sensor head, not on the carrier.
- **USB-C data port:** both SuperSpeed lane pairs go straight to the module's Type-C PHY; an FUSB302B
  on I2C6 reports plug orientation.
- **HDMI:** 220 nF coupling, 499R pull-downs through a FET, ESD arrays, DDC/HPD/CEC level shifters,
  current-limited 5 V.
- **Power:** a separate power-only USB-C port (5 V / 3 A). A DNP diode position allows running from
  the data port instead.
- **Rails:** 3.3 V buck (cameras, Type-C controller) enabled by the module's reset line, and a small
  1.8 V LDO for pull-ups.
- **Other:** debug UART header, maskrom / reset / power buttons, power LED, fan header.

## Open items before layout

1. **SO-DIMM socket footprint** (`camera:SODIMM-260_TE_2309413-1`) does not exist yet; it has to be
   drawn from the TE drawing.
2. **FET choice:** the level shifters need Vgs(th) <= 1.0 V. DMG1012T is named from memory; its
   datasheet and LCSC stock are not checked.
3. **LCSC numbers missing** for the FFC connectors, HDMI connector, power USB-C connector, the FETs
   and all generic passives.
4. **Oscillator pinout** is assumed to be the common 1=OE, 2=GND, 3=OUT, 4=VDD; check the YXC datasheet.
5. **Type-C lane order:** which module lane pair goes to connector TX1/RX1 should be checked against
   a Radxa board with a USB-C OTG port (ROCK 5B) so orientation matches the existing device tree.
6. **USB 3 TX coupling caps** are on the carrier; check whether the module already has them.
7. **FFC orientation:** pin n goes to pin n in the schematic. Connector placement and cable type
   (same-side or opposite-side contacts) must be chosen at layout to keep that true.
8. **4K60:** the Rockchip driver has no 4K60 mode. The sensor does 60 frame/s at 12 bit; the
   register settings come from Sony's software reference manual, which is not in the datasheet.
9. **USB 3 device mode** on the NX5 is not confirmed by any Radxa document; test on a Radxa IO board first.
10. **Power budget** is not measured; 5 V / 3 A is an estimate for the module plus two sensor heads.
11. **Not included:** Ethernet (the module has a PHY; only a jack with magnetics is needed), microSD,
    RTC battery, lens mount mechanics, mounting holes.

## Files

- `gen/kisch.py` – schematic writer, `gen/sensor_board.py`, `gen/carrier_board.py` – the designs,
  `gen/nx5_pinmap.py` – module pin map, `gen/verify.py` – netlist check.
- `lib/camera.pretty/` – IMX678 land pattern (132 lands, from the Sony package outline).
- `*/…_bom.csv`, `*/….pdf` – generated BOM and schematic print.
