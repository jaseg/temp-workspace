# Clean end cam for the zero-drift layout (v2/endcam2)

> Superseded by `v2/endcam3/` (printable law, no knife edge, one-piece wedge).

This replaces `v2/endcam/`. That version's voxel-carved channel was hard to read and its model was stepped.

Layout: 16×8×8 bricks, 4 mm end gaps (20 mm pitch along the row), odd rows shifted 10. A horizontal finger line then crosses every row at the same offset e from the brick centre.

## Concept

- **Finger tip:** a Ø2.0 pin on the end of the lever, pointing toward the viewer (−Y).
  - Extended, its tip sits 0.1 mm inside the back plane of the bricks (row w = −3.9).
  - Retracted, it sits at least 1.3 mm further back. A 2 mm stroke is assumed.
- **Set and reset at different ends, on different passes:**
  - **Set (A→B)** happens at the **top end** while the carriage moves **right to left** (−X). The set finger line is at e = +4.5.
  - **Reset (B→A)** happens at the **bottom end** while the carriage moves **left to right** (+X). The reset finger line is at e = −4.5.
  - Each row has one set finger and one reset finger, 5.7 mm apart in height, with a pitch of 14.1 mm.
- **Why this split:** these are the only combinations where the pin enters through the end face and leaves through the never-visible back corner. Every other combination drives the pin through the bevel on the edge of a visible face, in one of the two states.
- **The cam block:** each end gets one, filling the hidden (−u′, −w′) quadrant from |s| = 1 to the end face. It is clipped to 4.7 mm in u′ and w′, so it sweeps |u_row| ≤ 4.7 and never reaches a neighbour row. It is also clipped to a 5.4 mm radius, which is how far it reaches back mid-turn.
- **The groove:** it is the swept pin itself. The pin is grown by 0.15 mm clearance, widened ±0.4 mm along the finger's Z, and given a floor 0.1 mm below the deepest tip. The groove has three parts:
  1. **Entry line:** a straight groove at the start state.
  2. **Turn:** 90° on a cycloidal law over 4 mm of finger travel across the row (5.66 mm of X). It is two-flanked, so it drives the brick in both directions.
  3. **Bypass line:** a straight groove at the end state, along the whole pass. A brick that is already in the target state is held by this groove and never pushed.
- **Bottom cam:** it is the top cam turned 180° about the body diagonal u′ = w′.
- **Ballast quadrant:** trimmed to w′ ≥ −3.36. The B face now has the same outline as the A face. Before, it was 0.64 mm wider. The trim also lets the extended pin pass behind it.

## Results (`results.json`)

| | |
|---|---|
| Brick | 0.78 g (S5 was 0.61 g), J 8.4 g·mm², CoM (+0.38, −0.33): both states now held slightly by gravity, detent still dominant |
| Pin clearance | Clear along the whole stroke at all 9 combinations of height ±0.4 mm × depth ±0.3 mm, set from A and set from B |
| Face-on view | Unchanged in both states: 0.00 mm change of the front-most surface over the visible face |
| Envelope | \|u_row\| ≤ 4.75, as before. Back reach 4.7 at rest and 5.4 mid-turn, so the lever must sit ≥ 2 mm behind the pin tip |
| Guidance play | About ±3–9° around the law during the turn (largest mid-turn, where the groove runs almost along u). 0° into the stop at the ends |
| Turn at 0.5 m/s | 11.3 ms, peak 278 rad/s, peak torque 0.64 mN·m. Peak pin force 0.38 N (0.17 N across the row, 0.34 N along the wire), pressure angle 19° |
| Timing per row (28.3 ms) | Extend window 15.6 ms, retract window 15.6 ms. With the 24 V lever (6.5 / 6.9 ms) that leaves about 9 ms of slack, about 4.5 mm of X. The 12 V lever release (18.3 ms) still doesn't fit |

## Open points

- **Gap view:** looking straight in, part of the cam block is visible in the gap between rows, about 4 mm or more behind the face. Print it in the background colour, or accept it.
- **Frame rung:** the rung in the end gap must stay in front of w = −3 wherever the finger lines pass, because the pin runs through the end gaps at w = −3.9. The rung only needs to hold the wire at w = 0, so this is a relief in the frame print, not a problem.
- **Detent pockets:** the pockets on the bottom end face (r = 2.5, at the +w′ and +u′ sides) are untouched by the cam.
- **Printing:** the brick prints standing on an end. The groove roofs face along s, so they overhang. Print a coupon and check them.

## Files

- `cam2.py`: geometry. Parameters, motion law, per-slice sections.
- `analysis.py`: the checks above.
- `figs.py`: figures.
- `build_cad.py`: SolidCraft script. It builds `brick_cam.json`, which produces `brick_cam.sc`, `.step` and `.stl`. In the model, the turn is cut by one pin prism per ≤ 3° of rotation, at least 0.12 mm of travel apart, and the straight parts are single prisms.
