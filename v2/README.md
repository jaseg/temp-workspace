# Flip-pixel display v2: half-brick, end cam, lever fingers at 0.5 m/s

## The short version

- **Layout: zero drift, as you chose.** 16×8×8 bricks with 4 mm end gaps (20 mm pitch along the row). Every horizontal finger line meets every row at the same spot, so each row needs one set finger and one reset finger.
- **End cam v3: printable, no sharp corner, one-piece wedge brick.**
  - The finger tip is a round Ø2 pin (steel or brass dowel in the printed lever). The groove is that pin swept along the motion law, cut into one carrier that runs the full length of a solid wedge-shaped brick.
  - The motion law caps the turn rate at 0.35 rad/mm, which keeps every groove wall at or below 45° when the brick is printed standing on an end. No supports.
  - The knife edge where the turn meets the bypass is gone. No wall next to a groove is thinner than two perimeters, and every mouth is rounded.
  - A straight bypass groove still holds bricks that are already in the target state, so they are never pushed.
- **Set and reset happen at different ends, on different passes.**
  - Set uses the top end while the carriage moves right to left.
  - Reset uses the bottom end while it moves left to right.
  - That is the only split where the pin never touches a visible face or edge in either state. The face-on view is unchanged, 0.00 mm.
- **Tolerances:** the pin clears everything at finger height ±0.4 mm and depth ±0.3 mm. X slack only shifts timing.
- **Timing at 0.5 m/s:** the longer, printable turn takes 16.1 ms. Extend and retract windows are 10.8 ms each, so the 24 V boosted lever (6.5 / 6.9 ms) still has about 4 ms to spare. The 12 V drive does not fit.
- **Gravity can't hold a triangular half-brick, so a detent does it.** The brick's own weight along the wire presses it onto a printed nub in the frame, and pockets in its lower end hold it at A and B. With the cam blocks the brick weighs 0.78 g and both states are now slightly held by gravity too.

## Frames (your CAD frame)

| | |
|---|---|
| X | carriage travel, horizontal |
| Y | display normal. The viewer is at −Y, the carriage behind at +Y |
| Z | up |
| Brick frame | s along the wire, (1, 0, 1)/√2. u across the row, up-left, (−1, 0, 1)/√2. w towards the viewer (−Y) |
| States | A shows +w. B (turned +90° about s) shows +u. Only these two faces are ever visible |
| Layout | 16×8×8 bricks with 2 mm gaps: row pitch 10, pitch along the row 18, odd rows shifted 9. A horizontal line crosses a row every 14.14 mm of X |

The code is `v2/geom2.py`. One relation drives everything below: relative to the brick, a horizontally moving finger crosses it at 45°, so it slides along the wire exactly as far as it moves across it. Turning a brick 90° takes about 5–6 mm of that travel. So a usable "end" cam is about half the brick long, not a 2–3 mm feature at the end face.

## 1. Half-brick and frame (`v2/brick/`)

![sections](brick/fig_sections.png)

| Section (16×8×8, 0.9 mm walls) | Mass | CoM (u, w) | Hold in A, ×friction at μ 0.35 | Hold in B |
|---|---|---|---|---|
| Full square with infill ballast | 0.93 g | (+0.33, −0.33) | 0.48 | 0.48 |
| Hollow triangle (visible faces only) | 0.49 g | (+1.06, +1.06) | **−1.6** (pushed out of A) | 1.6 |
| **S5: two visible walls, hub, solid (+u,−w) quadrant** | 0.61 g | (+1.33, +0.10) | ≈ 0 (neutral) | 1.95 |

- **No half-brick is bistable on gravity alone.** A triangle that keeps both visible faces has its centre of mass in (+u, +w), and gravity then pushes it out of state A. Even the best infill layout reaches only 0.96× friction.
- **S5's ballast quadrant** stays inside the 8×8 footprint in both states. It cancels the visible walls' pull out of A.
- **Hold: a gravity face-cam detent.** The weight along the wire (about 4 mN) presses each brick's lower end onto a cone nub on the frame rung below it. Two 0.6 mm pockets with 45° flanks hold it at A and B.
  - The pockets bottom out 3° past each stop, so the brick always presses into its stop bar.
  - Breakaway hold is 23–29 µN·m at μ 0.35. Within 13.8° of a stop the brick pulls itself in.
  - There are no springs, and the hold doesn't depend on mass.

![detent](brick/fig_detent.png)

**Printing**
- Print the brick standing on its upper end, wire vertical. The visible faces become perimeter walls with a sharp corner.
- Bore: model Ø1.7 and ream to Ø1.6.

**Frame: one print, face down, no bridges**
- Front stop bars run in the row gaps.
- 1.1 mm rungs sit in every gap between bricks along a row. Each one holds the wire in a snap-in notch open to the back and carries the detent nub.
- Assembly: thread a row's bricks onto the wire, press the wire into the face-down frame, then clamp the ends.
- The coupon (3×3) shows zero interferences with bricks at 0°, 45°, 90° and in mixed states.

![coupon](brick/render_coupon_mixed_iso.png)

## 2. End cam v3: printable groove in a one-piece wedge (`v2/endcam3/`)

This replaces the v2 end cam (`endcam2/`, kept for reference). What changed, and why:

| | v2 (`endcam2`) | v3 (`endcam3`) |
|---|---|---|
| Brick body | L of visible walls + hub + two separate cam blocks | **one solid wedge prism**, full length, no cut-ins |
| Motion law | cycloid over 4 mm of u | **dθ/du capped at 0.35 rad/mm** (sine ramps), 5.69 mm of u |
| Worst groove wall overhang, printed standing | ~73° | **≤ 45°**, no unsupported layer in either print direction |
| Turn-to-bypass merge | knife edge (the sharp corner you saw) | **rounded, no wall thinner than 0.9 mm** (two perimeters) |
| Mass (2 perimeters, 15 % infill) | 0.78 g | 0.73 g (0.81 g with the CoM modifiers below) |
| Turn time / peak pin force | 11.3 ms / 0.38 N | 16.1 ms / 0.13 N |
| Finger extend / retract windows at 0.5 m/s | 15.6 ms each | 10.8 ms each (24 V lever needs 6.5 / 6.9 ms) |

![layout](endcam3/fig1_layout.png)

**Where the finger meets the brick** (unchanged scheme): the set finger meets every top end on the right-to-left pass, the reset finger every bottom end on the left-to-right pass. The finger lines now sit 3.72 mm from the brick centre along the wire (was 4.5), because the longer turn needs the pin to start deeper in.

![stroke](endcam3/fig2_stroke_strip.png)

### Why the old groove had overhangs, and the rule that fixes it

Printed standing on an end, layers are square to the wire. The pin's centre moves along the wire 1 mm per mm of finger travel u, while a point of the groove wall at depth w behind the hinge moves across it by 1 + dθ/du · w (w is negative). The wall's overhang is atan|1 + dθ/du · w|. Straight parts of the groove (dθ/du = 0) are exactly 45°. Every wall stays at or below 45° if dθ/du ≤ 2/|w_max| = 2/5.4 = 0.37 rad/mm. The cycloid peaked at 0.79 rad/mm, which gave ~73° at the outer wall. v3 caps it at 0.35 rad/mm, so the worst wall is 41.7° and the whole turn is a constant-rate helix with short sine ramps at both ends.

![print](endcam3/fig5_print.png)

The cost is a longer turn: 5.69 mm of u (8.0 mm of X, 16.1 ms at 0.5 m/s) instead of 4 mm. The peak force drops to a third (0.13 N, pressure angle 25°), which helps wear too.

### The sharp corner, and the pin

- **The corner** was the web between the turning groove and the bypass groove. Both end at 90°, so the web tapers to nothing where they merge. v3 runs a morphological opening (r 0.45 mm) over every slice in the hidden zone: any wall thinner than two 0.45 mm perimeters goes, and every groove mouth and merge is rounded to at least 0.45 mm. Then a layer-to-layer pass removes anything the opening left hanging in air, so each layer stays within 45° of the layer below, whichever end is on the bed. Checked numerically: 0 mm² unsupported in both print directions, and no change to the face-on view anywhere within 3.5 mm of the faces.
- **Consequence:** the web was also what decelerated the brick in the last part of the turn. Without it, the pin drives the brick hard from 0° to about 45° (±3–6° play) and the brick then coasts to the stop bar (up to 124 rad/s). The bypass wall catches it within 8–9° if it rebounds. A pin-guided stop needs that thin web back, which is the wear point you flagged, so I chose the coast. If the stop impact turns out to be a problem, the frame's stop bar can get a printed flexure.
- **Pin:** a round pin, Ø2.0, best a steel or brass dowel pressed into the printed lever, with a chamfered tip. Round gives the same clearance (0.15 mm radial) in every direction the groove runs, line contact, and a hard surface against PLA. A printed pin works for the first tests but wears first.

### The wedge, and why it is solid

The outline is one prism from end to end, symmetric about the body diagonal: the two visible faces with their R4.75 bevels, straight flanks back to the cam carrier (out to 4.7 mm, clipped at 5.4 mm from the wire), and the wire bore. Both grooves are cut into that one carrier. There are no cut-ins, so the slicer lays down a single outer outline per layer plus sparse infill. Every cut-in (like v2's hollow between the L walls) adds two more solid perimeters, which weigh more than the 15 % infill they replace.

![sections](endcam3/fig3_sections.png)

![back](endcam3/render_back.png)

*SolidCraft model `endcam3/brick_v3.sc` / `.step` / `.stl`, from the back. It is the printable slice stack itself, 0.2 mm layers (one closed body, 866 mm³ solid), so the groove walls show as layer terraces exactly as printed.*

| | |
|---|---|
| ![top](endcam3/render_top.png) | ![bottom](endcam3/render_bottom.png) |

**Mass and balance** (2 perimeters ≈ 0.9 mm, 15 % infill, 0.6 mm skins at the ends):

| Print setting | Mass | CoM (u′, w′) | J |
|---|---|---|---|
| uniform 15 % | 0.73 g | (+0.11, +0.11) | 8.1 g·mm² |
| + 100 % in the back (u′ > −2, w′ < 0.5) and 0 % in the front (w′ > 0.5) | 0.81 g (sliced) | (+0.28, −0.29) | 8.6 g·mm² |

The symmetric wedge puts the CoM on the diagonal, so on its own it leans out of A. Two slicer modifier boxes move it onto the anti-diagonal, so both states lean into their stops equally: 1.6 µN·m each, checked by slicing in PrusaSlicer (`v2/print/`, which has the 3MF). That is still small, so the detent from section 1 still does the holding. Its pockets on the lower end face must sit clear of the bottom groove mouth, which is in the hidden corner. The wire bore has a 0.5 mm × 45° lead-in chamfer at both ends.

![law and timing](endcam3/fig4_law_timing.png)

**Other checks** (`endcam3/analysis.py`, `results.json`): the pin clears the brick at all 9 combinations of finger height ±0.4 mm and depth ±0.3 mm along the whole stroke, for bricks starting in A and in B. The brick reaches 4.7 mm behind the hinge at rest and 5.4 mm mid-turn, as before.

## 3. Lever fingers (`v2/lever/`)

![plan](lever/fig1_plan_lever.png)

![iso](lever/fig2_iso_lever.png)

**The lever**
- It turns about a vertical pivot on the carriage. A 40 mm arm lies horizontal along X, with a short finger pointing towards the display (−Y).
- A few degrees of rotation moves the tip almost purely in Y, into or out of the bricks' space. The tip also shifts about 0.4–0.85 mm in X over its stroke. That shift is predictable, so the firmware compensates for it.
- The solenoid lies flat behind the arm and pushes it at half the tip radius (2:1). A return spring retracts it, so a dead finger stays out.
- **Stacking:** a flat solenoid is about 12 mm tall. With fingers at 4.2 mm pitch the levers come in 4 groups, each in its own slotted comb on its own pivot wire.
- **Lever thickness:** at most pitch − 0.6 mm. At 0.5 N, a 2.5 mm PLA arm bends 0.66 mm, a 3.5 mm arm 0.24 mm. At pitches under 4 mm, use FR4 or steel levers.

![timing](lever/fig5_timing_window.png)

| Drive (JF-0530B class, model, not measured) | Engage | Release |
|---|---|---|
| 12 V, diode | 10.4 ms | 18.3 ms |
| 12 V, 24 V TVS clamp | 10.4 ms | 9.3 ms |
| 24 V boost, TVS, stiffer spring | 6.5 ms | 6.9 ms |

- **Firing:** fire each coil from the stepper's step count with a per-finger X-offset table, and sweep at constant speed.
- **Slack:** calibrated per sweep direction, it costs about ±1 mm of X per edge. Height wobble maps 1:1 into X at the 45° cams.

## What still conflicts, and what's next

1. **Two passes per update.** Reset on the way right and set on the way left, so a full refresh is one round trip of the carriage. If you need single-pass writing, the price is a small bite in a visible edge bevel; I can quantify it.
2. **Gap view.** Looking straight in, part of the cam block shows in the gap between rows, at least 4 mm behind the face. Print it in the background colour, or accept it.
3. **Frame rung relief.** The pin passes through the end gaps at w = −3.9, so the rung there must stay in front of w = −3 along the finger lines. It only needs to hold the wire at w = 0.
4. **Measure before refining further:** print one brick (`endcam3/brick_v3.stl`, standing on either end, no supports), a frame coupon and one lever with a Ø2 dowel pin. Check the real play, how hard the brick lands on its stop bar after coasting the last ~45°, friction at the nub, and the solenoid's engage and release times.

All three studies, their scripts and their CAD (`.sc` / `.step`) are under `v2/`. Each has a detailed `findings.md`.
