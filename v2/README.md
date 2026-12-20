# Flip-pixel display v2: half-brick, end cam, lever fingers at 0.5 m/s

## The short version

- **Layout: zero drift, as you chose.** 16×8×8 bricks with 4 mm end gaps (20 mm pitch along the row). Every horizontal finger line meets every row at the same spot, so each row needs one set finger and one reset finger.
- **The end cam is redone as a clean, parametric groove.**
  - The finger tip is a Ø2 pin.
  - The groove is that pin, swept along a smooth motion law and cut into a cam block in the never-visible back corner of each brick end.
  - A straight bypass groove holds bricks that are already in the target state, so they are never pushed.
- **Set and reset happen at different ends, on different passes.**
  - Set uses the top end while the carriage moves right to left.
  - Reset uses the bottom end while it moves left to right.
  - That is the only split where the pin never touches a visible face or edge in either state. The face-on view is unchanged, 0.00 mm.
- **Tolerances:** the pin clears everything at finger height ±0.4 mm and depth ±0.3 mm. X slack only shifts timing.
- **Timing at 0.5 m/s now has slack.** The turn takes 11.3 ms. Extend and retract windows are 15.6 ms each, so the 24 V boosted lever (6.5 / 6.9 ms) has about 9 ms to spare. The 12 V drive still doesn't fit.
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

## 2. End cam (`v2/endcam2/`)

![layout](endcam2/fig1_layout.png)

**Where the finger meets the brick**
- The set finger line crosses every row 4.5 mm above the brick centre, along the wire. The reset finger line crosses 4.5 mm below.
- On the right-to-left pass the set pin enters each top end through the end face and leaves through the hidden back corner.
- On the left-to-right pass the reset pin does the same at the bottom ends.
- Any other combination pushes the pin through the bevel at the edge of a visible face in one of the two states.

![stroke](endcam2/fig2_stroke_strip.png)

**How the groove works** (each panel looks along the wire, through the pin):
- The pin slides in along a straight groove with the brick at its start state.
- It then turns the brick 90° along a two-flanked helical section. The law is cycloidal over 4 mm of finger travel across the row, which is 5.7 mm of X.
- It then slides out along a straight groove at the end state.
- If the brick is already in the target state (middle row), the pin only slides along that straight bypass groove, and the brick is held, not pushed.

![render](endcam2/render_back.png)

![pins](endcam2/render_top_pins.png)

*SolidCraft model `endcam2/brick_cam.sc`, seen from the back. The groove is built from the pin itself: one pin prism per ≤ 3° of turn, plus a single prism for each straight part. Red, in the close-up: the pin at five points of a set stroke, drawn in the brick's frame.*

![sections](endcam2/fig3_sections.png)

**Details**
- **Cam block:** the hidden (−u′, −w′) quadrant from |s| = 1 to each end, out to 4.7 mm, so it stays clear of neighbour rows. It reaches 4.7 mm behind the hinge at rest and 5.4 mm mid-turn, so the lever must sit 2 mm or more behind the pin tip.
- **Ballast quadrant:** trimmed to w′ ≥ −3.36. B now shows the same outline as A (before, it was 0.64 mm wider), and the pin can pass behind it.
- **Brick:** 0.78 g, J 8.4 g·mm², CoM (+0.38, −0.33) in state A.
- **Turn at 0.5 m/s:** 11.3 ms, peak 278 rad/s. The peak pin force is 0.38 N, mostly along the wire (pressure angle 19°). The groove leaves ±3–9° of play mid-turn and none into the stops.

![law and timing](endcam2/fig4_law_timing.png)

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
4. **Measure before refining further:** print one brick (`endcam2/brick_cam.stl`), a frame coupon and one lever. Check the groove roofs (printed standing, they overhang), the real play, friction at the nub, and the solenoid's engage and release times.

All three studies, their scripts and their CAD (`.sc` / `.step`) are under `v2/`. Each has a detailed `findings.md`.
