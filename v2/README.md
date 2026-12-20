# Flip-pixel display v2: half-brick, end cam, lever fingers at 0.5 m/s

## The short version

- **The end cam works in simulation, but only with a layout change.** A two-flanked helical channel in the top half of each brick sets and resets it at 0.5 m/s. The motion is guided both ways, and the brick arrives near its stop almost at rest instead of bouncing.
- **Your layout needs about 24 fingers per 100 mm of height.** A horizontal line drifts 1 mm along the bricks from one row to the next, so each finger only reaches the cams of about 6 rows in 18. A zero-drift layout (pitch along the row = 2 × row pitch) cuts that to **one finger per pixel row, about 7 per 100 mm**. Ways to get it:
  - 4 mm end gaps with 16×8×8 bricks
  - 18×8×8 bricks
  - 16×7×7 bricks

  It also makes the pixel grid truly horizontal (it is skewed 3° now).
- **One finger for two rows (top end of one brick, bottom end of the next) doesn't work at 0.5 m/s.** The two turns sit back to back, about 2 mm (4 ms) apart, so a finger can't act on one and skip the other.
- **Gravity can't hold a triangular half-brick, so a detent does it.** The brick's own weight along the wire presses it onto a printed nub in the frame, and pockets in its lower end hold it at A and B. Within 13.8° of either stop it pulls itself home, which also finishes the last few degrees the cam leaves.
- **Timing is tight but possible with a boosted solenoid drive.** At 0.5 m/s a horizontal line crosses a row every 28 ms. The finger may enter during a 10–11 ms stretch and must leave within about 6.5 ms. A 24 V boosted drive with fast release (about 6.5 ms in, 6.9 ms out) fits the entry but has no margin on the exit. A plain 12 V drive with a diode (10 ms in, 18 ms out) doesn't fit.
- **Tolerance budget:** the finger's height must be within −0.6 to +0.45 mm for clean strokes. With the tip allowed to ride up, the stroke still works within about ±2 mm. Depth: −0.5 to +1.25 mm.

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

## 2. End cam (`v2/endcam/`)

![display view](endcam/fig1_display_view.png)

**The cam**
- A two-flanked helical channel in the top 9 mm of the brick (s = −1 to 8), cut into the never-visible (−u, −w) quadrant. The visible walls and the hub are never cut.
- The channel is generated by sweeping the finger blade along a smooth (cycloidal) motion law in the brick frame. It funnels open at both mouths.
- **Finger:** a horizontal blade, 2.0 mm (X) × 1.6 mm (Z), the end of the lever plate. Engaged, its front is at Y = 3, inside the bricks' space as you described. Retracted, it is at Y ≈ 5.2, a 2.2 mm stroke.
- **Why the finger has to reach in:** anything fixed to a brick must stay inside a 4.75 mm square around its wire, or it hits the neighbouring row as it turns. So the cam can't stick out behind the brick for the finger to catch.
- **Directions:** carriage +X resets (B→A) and −X sets (A→B), both along the same channel.
- **Brick already in the target state:** the tip rides over the back of the brick. The tip is pushed back up to 1.8 mm, the brick wobbles by 10° at most, and the detent re-seats it.

![cam](endcam/render_endcam_back.png)

*The SolidCraft model cuts the channel as 57 discrete blade positions, which is why the walls look stepped. A loft or sweep would smooth them.*

![strokes](endcam/fig4_strokes.png)

**Simulation:** 3-D, voxels 0.1 mm. The brick turns continuously, at most 4° per 0.04 mm step. The tip gives only backwards, the lever may bend 0.6 mm, and neighbour bricks are included in both states.
- Set and reset both work, with no tip lift and no contact with neighbours.
- **Dynamics at 0.5 m/s:** the turn takes 15.6 ms, with peak speed about 220 rad/s and peak torque 0.44 mN·m (about 0.15 N at the tip). The brick ends about 4.5° short of its stop, nearly at rest, and the detent seats it. A brick released at peak speed would coast about 58 rad, which is why both flanks matter.

![tolerance](endcam/fig5_tolerance.png)

![dynamics](endcam/fig6_dynamics.png)

**Printing:** the brick prints standing, with the cam end on top. 7.9 % of the cam surface overhangs more than 45° (the channel roof). Slivers thinner than 0.8 mm along the channel edges should be trimmed.

![print](endcam/fig7_print.png)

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

1. **Layout (your decision):** keep 16×8×8 with 2 mm gaps (about 24 fingers per 100 mm), or go zero-drift (about 7 per 100 mm)?
2. **The cam block and the balance quadrant compete.** The cam block (about 590 mm³) sits in the (−u, −w) quadrant, but S5 wants solid mass in (+u, −w). With the detent doing the holding this matters less, but the combined brick needs one more mass check. The cam's end at s = 8 also has to clear the frame rung at s = 8.75–9.85.
3. **The exit timing has no margin with the best drive.** Options:
   - flare the channel's exit mouth wider (more exit window);
   - an escapement or latch, where the solenoid only releases and the cam pushes the finger back out;
   - a Jacquard-style bar geared to the carriage travel, with the solenoids only setting latches.
4. **Measure before refining further:** print the brick with its cam, a frame coupon and one lever. Then measure the channel play and friction (they set the ±0.5 mm height window), PLA friction at the nub, and the solenoid's real engage and release times.

All three studies, their scripts and their CAD (`.sc` / `.step`) are under `v2/`. Each has a detailed `findings.md`.
