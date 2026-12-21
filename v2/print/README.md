# Print files for the v3 brick (PrusaSlicer)

| File | What |
|---|---|
| `brick_v3_bistable.3mf` | **Print this.** PrusaSlicer project: the brick plus two infill modifier boxes for bistability |
| `brick_v3_plain.3mf` | Same brick, uniform infill, for comparison |
| `brick_v3_print.stl` | Bare mesh (bore modelled Ø1.7, ream to Ø1.6 for the wire) |

**Orientation:** standing on its bottom end, wire vertical, no supports (every layer is within 45° of the one below, either end down). Bed X = u′ (the B face is the +X side), bed Y = w′ (the A face is the +Y side).

**Settings stored on the object** (so they hold on your own printer profile): 2 perimeters at 0.45 mm, 15 % infill, 3 top and 3 bottom layers, 3 mm brim, `solid_infill_below_area` 0. The last one matters: PrusaSlicer's default of 70 mm² would print every layer of this 54 mm² part solid, which kills the weighting. Layer height comes from your profile; 0.2 mm or finer.

**Modifiers** (full height boxes, infill only; perimeters and skins unchanged), chosen for equal hold in A and B by a grid search over box layouts on the mass model:
- 100 % rectilinear in the back part, u′ from −2 to 4.8 and w′ from −4.8 to +0.5 (everything behind the wire except the far cam corner).
- 0 % in the front part, w′ from +0.5 to 4.8, the full width (behind the A face).

**Bore:** Ø1.7 (ream to Ø1.6), with a 0.5 mm × 45° lead-in chamfer at both ends. In the model it is stepped in 0.2 mm layers, which is how it prints.

**Checked by slicing** with PrusaSlicer 2.7.2 (generic 0.4 mm nozzle, 0.2 mm layers, PLA 1.24 g/cm³) and reading mass and centre of mass back from the G-code (`check_gcode.py`, brim left out):

| | Mass | CoM (u′, w′) | Gravity hold in A | in B |
|---|---|---|---|---|
| plain | 0.77 g | (+0.07, +0.17) mm | −0.9 µN·m (leans out of A) | +0.4 µN·m |
| first modifier layout (quadrants) | 0.75 g | (+0.39, −0.11) mm | +0.6 µN·m | +2.0 µN·m |
| **with modifiers (this file)** | 0.81 g | (+0.28, −0.29) mm | **+1.6 µN·m** | **+1.6 µN·m** |
| same, 1 perimeter | 0.67 g | (+0.43, −0.66) mm | +3.0 µN·m | +2.0 µN·m |

Both states now lean into their stop bars equally. The hold is still small next to wire friction, so the frame detent stays the real latch. The dense box also puts solid infill behind most of the cam walls, which helps them as wear surfaces.

![toolpaths](fig_toolpaths.png)

Rebuild: `python ../endcam3/build_cad.py print && solidcraft run brick_v3_print.json --out brick_v3_print.stl --flat-faces compact && python make_3mf.py`
