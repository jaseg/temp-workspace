# Dual IMX678 camera with HDMI and USB 3 output

Status: **schematics drafted; both layouts are a first pass. Nothing is reviewed or built.**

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

### Layout

`sensor/sensor.kicad_pcb`, 38 x 38 mm, four layers, M2 holes on a 34 mm square. It is built by
`gen/sensor_pcb.py` (`make sensor-pcb`), so placement and the critical routes are written down as
coordinates with the sensor centre as origin. Layer plots are in `sensor/plots/`.

- **Front:** the sensor only, so a lens mount can sit flat on the board. Three CSI pairs, the control
  buses and ground.
- **Inner 1:** unbroken ground.
- **Inner 2:** supply areas (1.1 V under the sensor, 3.3 V along the left and top), the analog supply
  trunks and one CSI pair; ground elsewhere.
- **Back:** every other part. The decoupling capacitors sit directly under the sensor, each between
  a supply via and a ground via on the 1 mm land grid. The FFC connector is at the bottom edge, 5 mm
  right of centre, so that the CSI lands face it.
- **CSI:** 0.2 mm tracks at 0.4 mm centres (about 100 ohm differential over a 0.21 mm prepreg by the
  IPC formula), 0.127 mm between lands. The sensor's lane order differs from the connector's, so D1
  runs on inner 2 and D2 on the back; D0, D3 and the clock stay on the front.
- **Rules:** 0.127 mm track and clearance, 0.45 / 0.2 mm vias, no via-in-pad. KiCad's rule check
  reports no errors and no unconnected items.
- **Routing:** CSI, buses, supply trunks and fan-out are placed by hand in the script. The remaining
  short nets are drawn by a small grid router (`gen/maze.py`); they are correct by rule check but not
  tidy.

Known limits of this first pass:

1. **Pair lengths are not matched.** Within a pair, N is about 1.2 mm longer than P in four lanes
   (0.4 mm in D2) because the two lands sit on different rows; that is roughly 8 ps. Lanes are
   8.6 to 12.4 mm long, against 9.5 / 10.7 mm for the clock. Both are probably inside D-PHY limits at
   this rate but have not been checked against the budget or compensated.
2. **Impedance** comes from a formula, not from the board maker's stackup calculator.
3. **Optical centre** is taken to be the package centre; the datasheet drawing has to confirm it.
4. **Not checked:** connector and lens-mount mechanics, courtyard against a specific lens holder,
   thermal behaviour, and nothing has been built.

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

### Layout

`carrier/carrier.kicad_pcb`, 90 x 78.5 mm, four layers, M3 holes in the corners. It is built by
`gen/carrier_pcb.py` (`make carrier-pcb`, about five minutes); the origin is the centre of the
module socket. Layer plots are in `carrier/plots/`.

- **Front:** module socket (the module lies toward the top edge), both USB-C ports, regulators,
  port controller, buttons, headers.
- **Inner 1:** unbroken ground.
- **Inner 2:** 5 V area under the lower right quarter, ground elsewhere, and a few signal tracks.
- **Back:** both camera connectors (cables leave toward the top edge), the HDMI connector with its
  coupling capacitors, pull-downs, ESD arrays and side-band circuit, and two of the four USB ESD
  arrays.
- **Pairs:** 0.2 mm tracks at 0.5 mm centres, because every connector and the socket have 0.5 mm
  pads. Layer changes use two staggered vias; where the socket's P/N order is the mirror of the
  connector's, the layer change also swaps the halves.
- **Camera lanes:** the socket's lane order differs from the connector's, so each camera uses front,
  back and inner 2. P and N of every lane are equal in length.
- **HDMI** is on the back because the socket's lane order is the mirror of the connector's as seen
  from the front.
- **USB-C data port:** row A is reached on the front, row B from the back through vias under the
  connector body. Four ESD arrays (two per side) replace the earlier two; their pass-through pins
  are tied to the lines in the board only. The connector is now an Amphenol 12401610E4-2A, because
  the earlier part forbids copper under its body.
- **Rules:** as on the sensor head. KiCad's rule check reports no errors and no unconnected items.
- **Routing:** pairs, the USB-C fan-out and the ground vias of shut-in pads are placed by hand in
  the script; everything else is drawn by the grid router and is correct by rule check but not tidy.

Known limits of this first pass:

1. **Lane lengths are not matched between lanes.** Camera A: 16.1 to 26.1 mm (clock 24.8);
   camera B: 17.7 to 25.1 mm (clock 18.9). About 10 mm is roughly 65 ps, likely too much for
   D-PHY at 4-lane 4K rates without compensation. HDMI and USB pairs differ by up to 0.7 mm
   between P and N.
2. **Impedance** is not calculated for the 0.5 mm pair pitch; it needs the board maker's stackup.
3. **Reference plane:** router-drawn tracks on inner 2 cross under some back-side pairs, and the
   USB 2.0 pair is routed as two single tracks.
4. **Module standoff holes are missing.** Their positions for the NX5 were not found.
5. **Power paths are thin:** the 5 V input runs through an 0603 link and 0.5 mm tracks, and VBUS
   from the data port (DNP diode) passes two 0.2 mm vias. Both need widening before 3 A.
6. **Ground:** 66 ground pads have no via of their own and are joined by the fills only.
7. **Not checked:** connector overhang and mechanics, the module's footprint over the parts under
   it, thermal behaviour, and nothing has been built.

## Open items

Still open:

1. **LCSC numbers missing** for four parts that the parts search did not find: the FFC connectors
   (Hirose FH12-22S-0.5SH(55)), the HDMI connector (Amphenol 10029449-111RLF), the USB-C data
   connector (Amphenol 12401610E4-2A) and the input TVS (SMAJ5.0CA). The 3-pin UART header has no number either; any 2.54 mm header fits.
2. **SO-DIMM socket footprint:** the retention-peg pads sit at different heights on the two ends
   (8.0 mm and 12.0 mm from the pad rows), as read from the TE drawing by measurement, because the
   drawing does not dimension both ends in text. Check them against a real socket or TE's 3D model.
   The area the module covers when latched is not drawn as a keep-out.
3. **FFC orientation:** pin n goes to pin n in the schematic. Connector placement and cable type
   (same-side or opposite-side contacts) must be chosen at layout to keep that true.
4. **4K60:** the Rockchip driver has no 4K60 mode. The sensor does 60 frame/s at 12 bit; the
   register settings come from Sony's software reference manual, which is not in the datasheet.
5. **USB 3 device mode** on the NX5 is not confirmed by any Radxa document; test on a Radxa IO board first.
6. **Power budget** is not measured; 5 V / 3 A is an estimate for the module plus two sensor heads.
7. **Not included:** Ethernet (the module has a PHY; only a jack with magnetics is needed), microSD,
   RTC battery, lens mount mechanics.

Closed:

- **SO-DIMM socket footprint** is generated by `gen/footprint_sodimm.py` from TE drawing C-2309413
  (260 contacts at 0.5 mm pitch, two locating holes, two retention pegs). It loads in pcbnew; pad
  rows, key gap and key position match the drawing.
- **FET choice:** DMG1012T-7 has Vgs(th) 0.5–1.0 V at 250 µA (Diodes Inc. datasheet), which meets
  the <= 1.0 V need of the 1.8 V level shifters. LCSC C20512.
- **LCSC numbers** are set for all generic passives (table `PASSIVES` in `gen/kisch.py`), the FETs,
  LED, Schottky diode, power USB-C connector and fan header. Each was in stock on LCSC when chosen.
- **Oscillator pinout:** the YXC YSO110TR datasheet confirms 1 = enable (high or open = on),
  2 = GND, 3 = output, 4 = VDD.
- **Type-C lane order** matches the lane table in the Linux driver for the RK3588 USB/DP PHY
  (`phy-rockchip-usbdp.c`): SSRX1 to B11/B10, SSTX1 to A2/A3, SSRX2 to A11/A10, SSTX2 to B2/B3.
- **USB 3 TX coupling caps:** the NX5 schematic shows no series parts on the Type-C SuperSpeed
  lines, so the caps on the carrier are needed and stay.

## Files

- `gen/kisch.py` – schematic writer, `gen/sensor_board.py`, `gen/carrier_board.py` – the designs,
  `gen/nx5_pinmap.py` – module pin map, `gen/verify.py` – netlist check,
  `gen/footprint_sodimm.py` – module socket footprint.
- `gen/sensor_pcb.py`, `gen/carrier_pcb.py` – the layouts, `gen/kipcb.py` – board writer, `gen/maze.py` – grid
  router for the non-critical nets, `gen/drc.py` – rule check.
- `lib/camera.pretty/` – IMX678 land pattern (132 lands, from the Sony package outline) and the
  SO-DIMM socket footprint.
- `*/…_bom.csv`, `*/….pdf` – generated BOM and schematic print.
