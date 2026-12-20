# End cam ("H2") for the 16x8x8 half-brick: findings

> **Superseded by `v2/endcam2/`** (clean parametric groove, zero-drift layout). Kept for reference.

Frames and layout are from `v2/geom2.py`. In the brick frame (s, u', w'), the hinge is at 0 and the brick is shown in state A. The top end is s = +8.
Scripts:
- `endcam.py`: geometry, generation and quasi-static model.
- `run_analysis.py`, `windows.py`, `post.py`, `dynamics.py`, `printability.py`, `figs.py`: the analyses.
- `build_sc.py`: SolidCraft model.

All numbers are in `results.json`.

## 1. Concept

**What it is.** A two-flanked helical channel occupies the top 9 mm of the brick (s = -1 to 8). The channel is *generated*: the finger blade is swept along a chosen motion law in the brick frame and subtracted from a solid end block.
- The block fills the allowed section. That is the 8x8 square with the two sweeping corners cut to the 4.75 reach circle, plus the never-visible (-u', -w') quadrant up to 4.75.
- The visible walls and the hub are never cut (0 voxels).
- The renders are `render_endcam_back.png` and `render_endcam_top.png`. The sections are in `fig2_brick_sections.png` and the 3-D view in `fig3_cam_3d.png`.

**Finger.** A horizontal blade, 2.0 mm along X by 1.6 mm along Z (the lever plate). Its front face is at Y = 3.0 (inside the bricks' space, as Jan described), and the lever continues behind it.
- The tip can be pushed back up to 2.2 mm, which is the retracted depth Y ≈ 5.2.
- That puts it behind every cam, since anything attached to a brick has to stay inside its 4.75 square.

**Motion law.**
- The crossing offset is e0 = 4.5.
- The brick rests at 90 deg for finger u ≥ 3.0 and at 0 deg for u ≤ -2.5. Between those it follows a cycloidal law, cut with 3 deg of overdrive clipped at the stops.
- The channel has Z play of 0.15 mm in the turn and funnels to 0.9 mm at both mouths over 2 mm. X clearance is 0.15 mm and the floor is cut 0.5 mm deep.

**Directions.**
- Carriage +X resets (B to A). Carriage -X sets (A to B).
- The two strokes follow the same channel, one the time-reverse of the other, so both are positively guided.
- With the brick already in the target state, the tip rides over the back of the brick (it is pushed back up to 1.8 mm). The brick is disturbed by ≤ 10 deg and ends within 4 deg of its stop, so the detent re-seats it.

**Why it is not a short cam right at the end face.** The finger moves 45 deg across the brick, so relative to the brick ds = du exactly. Turning a brick 90 deg needs about 5-6 mm of du at a usable radius, and therefore the same length along s.
- A true end-face cam of 2-3 mm cannot do this.
- The shortest workable "end" cam is about half the brick.
- Anything rigid on the brick must stay in its own 4.75 square, the region it sweeps without touching neighbour rows. So a cam that sticks out 3 mm behind the body, as the lever study assumed, would hit the neighbour row's body when it turns.
- The finger therefore has to reach into the bricks' space (Y = 3), and it may only be extended within the target row's band.

**One finger per two rows: not workable.**
- In Jan's layout (pitch 18, odd rows +9), a horizontal line drifts 1 mm along s per row. One finger reaches a given cam only over a burst of consecutive rows, about 6 of every 18 (`fig1_display_view.png`, right).
- Fingers must therefore tile Z at about W/√2. With the functional window W ≈ 6 mm that is a **4.2 mm pitch (about 24 fingers per 100 mm)**. With the clean window it is about 1 mm, which is impossible.
- With a **zero-drift layout**, every brick of a pixel row is crossed at the same e. Three ways to get it: pitch along s = 2 x row pitch, e.g. 16x8x8 with **4 mm end gaps**, or 18x8x8, or 16x7x7. Then **one finger per pixel row (14.1 mm pitch, about 7 per 100 mm)** suffices. The pixel grid also becomes truly horizontal; today it is skewed by 3 deg.
- One finger for two rows (top end of one brick, bottom end of the next at the gap) is geometrically possible only in the zero-drift layout. But the two turns then sit back to back with about 2 mm of X between them (about 4 ms), so the finger cannot choose one of the two bricks at 0.5 m/s. I do not recommend it.

## 2. Simulation

**Model.** Quasi-static and 3-D, with voxels at 0.1 mm.
- At each 0.04 mm step the brick may turn at most 4 deg, and only to the nearest angle at which the tip is clear.
- The tip may give only backwards (+Y). The lever may bend up to 0.6 mm in Z.
- Neighbours (±18 along s, rows ±1 and ±2) are included in both rest states.

**Nominal result.**
- The turn takes 6.5 mm of X for reset and 5.8 mm for set.
- The brick lags the law by the channel play: the angular band is 7.5 deg wide.
- The stroke ends at 6.8 deg from the stop, and about 4.5 deg in the dynamic run. The frame detent (capture 13.8 deg, `v2/brick`) seats it the rest of the way.
- No neighbour is touched during the turn.

**Dynamics at 0.5 m/s** (`fig6_dynamics.png`; J = 10 g mm², friction 4 µN·m, restitution 0.3, no detent):
- The turn lasts 15.6 ms. Peak ω is 215-230 rad/s.
- Peak torque is 0.44 mN·m, about 0.15 N at 3 mm radius.
- The brick never hits a stop. It ends 4.5 deg short for reset and 4.6 deg short for set, essentially at rest.
- Released at peak speed instead, it would coast about 58 rad, so positive guidance is essential.

## 3. Tolerances and timing

| quantity | value |
|---|---|
| Z (path height), clean, no tip lift | -0.6 to +0.45 mm (e window 1.5 mm) |
| Z, functional (turn and ride-over both correct, tip lifts allowed) | e = 1 to 7, i.e. about ±2.1 mm around e = 4 |
| Y (tip depth), clean | -0.5 to +1.25 mm |
| extend window, nominal | reset 5.0 mm / 10.1 ms; set 5.6 mm / 11.2 ms |
| retract window, nominal | reset 3.2 mm / 6.5 ms; set 3.4 mm / 6.7 ms |
| windows at dz = ±0.45 | the worst window shrinks to about 2.5 mm / 5 ms; in 2 of the 4 edge cases the retract window becomes 0 because the exit pushes the tip out geometrically |

- X slack is pure timing: it eats into these windows.
- The windows are bounded by the row band (14.1 mm of X) minus the turn.
- Fit with drives: the 24 V boost drive (6.5 ms in / 6.9 ms out) fits the extend window with about 3.5 ms to spare. The retract window has no margin.
- Outside e = 1 to 7, an extended finger partly turns bricks (to 17-74 deg). Fingers must therefore be retracted outside their window. "Stay engaged" only works inside a burst.

## 4. Printability

- **Print standing, lower end on the bed, cam on top.** 7.9 % of the cam surface overhangs more than 45 deg (the channel roof).
- Lying on the back diagonal gives 6.3 %, but the bore is then horizontal.
- Cam-end on the bed: 17 %.
- 10 mm³ of material is thinner than 0.8 mm: slivers along the channel edges (`fig7_print.png`). Trim them in CAD.
- The end block is about 590 mm³ and moves mass into the (-u, -w) quadrant. Re-check the CoM hold with `v2/brick` (bistability).

## 5. CAD

- `endcam_brick.sc` / `.step` is built from `endcam_brick.json` (`build_sc.py`).
- It is a plain 8x8 host with an end block, minus 57 finger-box cuts along the law, and builds in 5 s.
- The volume is 947 mm³. There is also one 3e-6 mm³ sliver body, a kernel artefact, to be deleted.

## Open questions

1. Will Jan change the layout to zero drift (4 mm end gaps, or 18 long, or 16x7x7)? Without it, end cams need about 24 fingers per 100 mm.
2. Measure the real channel play and friction on a printed coupon. The model's 7.5 deg band and its lift criterion decide the clean Z window (±0.45 mm), which is tight against the lever study's Z budget.
3. Does the end block clash with the frame rung at s = 8.75-9.85? The cam stops at s = 8. Can the block be hollowed for bistability?
4. Idempotent passes need the tip spring to accept 1.8 mm of push-back, and leave the brick ≤ 10 deg off its stop. Is relying on the detent for that acceptable?
5. The quasi-static model has no friction direction. Contact forces and the lever arc (0.85 mm X shift) still need checking.
