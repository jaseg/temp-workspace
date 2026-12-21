# Print files for the v3 brick (PrusaSlicer)

| File | What |
|---|---|
| `brick_v3_bistable.3mf` | **Print this.** PrusaSlicer project: the brick plus two infill modifier boxes for bistability |
| `brick_v3_plain.3mf` | Same brick, uniform infill, for comparison |
| `brick_v3_print.stl` | Bare mesh (bore modelled Ø1.7, ream to Ø1.6 for the wire) |

**Orientation:** standing on its bottom end, wire vertical, no supports (every layer is within 45° of the one below, either end down). Bed X = u′ (the B face is the +X side), bed Y = w′ (the A face is the +Y side).

**Settings stored on the object** (so they hold on your own printer profile): 2 perimeters at 0.45 mm, 15 % infill, 3 top and 3 bottom layers, 3 mm brim, `solid_infill_below_area` 0. The last one matters: PrusaSlicer's default of 70 mm² would print every layer of this 54 mm² part solid, which kills the weighting. Layer height comes from your profile; 0.2 mm or finer.

**Modifiers** (full height boxes, infill only; perimeters and skins unchanged):
- 100 % rectilinear in the (+u′, −w′) quadrant, behind the B face.
- 0 % in the (−u′, +w′) quadrant, behind the A face.

**Checked by slicing** with PrusaSlicer 2.7.2 (generic 0.4 mm nozzle, 0.2 mm layers, PLA 1.24 g/cm³) and reading mass and centre of mass back from the G-code (`check_gcode.py`, brim left out):

| | Mass | CoM (u′, w′) | Gravity hold in A | in B |
|---|---|---|---|---|
| plain | 0.77 g | (+0.07, +0.17) mm | −0.9 µN·m (leans out of A) | +0.4 µN·m |
| **with modifiers** | 0.75 g | (+0.39, −0.11) mm | **+0.6 µN·m** | **+2.0 µN·m** |
| model prediction (`endcam3/analysis.py`) | 0.80 g | (+0.33, −0.09) mm | +0.5 µN·m | +1.8 µN·m |

The modifiers flip state A from leaning out to leaning in, so both states now lean into their stop bars. The hold is still small next to wire friction, so the frame detent stays the real latch.

![toolpaths](fig_toolpaths.png)

Rebuild: `python ../endcam3/build_cad.py print && solidcraft run brick_v3_print.json --out brick_v3_print.stl --flat-faces compact && python make_3mf.py`
