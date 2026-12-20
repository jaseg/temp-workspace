# Lever fingers: geometry, stacking, timing (v2/lever)

Frames are those of `v2/geom2.py`: X is carriage travel, Y is the display normal (+Y = back, where the carriage is), Z is up.
Half-bricks are 16x8x8 with 2 mm gaps, the long axis at 45 deg, and a row every 14.14 mm of X (28.3 ms at 0.5 m/s).
The cam (a helix at the brick ends) belongs to the cam agent. Here it is a placeholder: the "cam envelope" reaches back to `Y_cam`, the tip stroke is `S`, and the engagement window is `W` mm of X.

Scripts (each runs on its own with `/root/venv/bin/python <file>`):
`lever.py` (geometry, stacking, stiffness and timing tables), `solenoid.py` + `timing_sweep.py` (solenoid/lever ODE model),
`coverage.py` (finger pitch vs capture length), `figs.py`, `figs_timing.py`, `fig_iso.py` (figures), `build_sc.py` (SolidCraft script).

Figures:
- `fig1_plan_lever.png`: plan view of a horizontal section at the finger height, with the lever retracted (blue) and engaged (orange dashed), plus a zoom on the tip.
- `fig2_iso_lever.png`: isometric (matplotlib) from behind and above.
- `fig3_rear_stack.png`: elevation of the lever stack, with two X-disjoint mirrored groups.
- `fig4_solenoid_sim.png`: tip stroke and coil current vs time for four drive options.
- `fig5_timing_window.png`: finger depth along X over consecutive rows, and v_max vs window W.
- `fig6_solidcraft_iso.png`: SolidCraft render of `lever_assembly.sc` / `.step`.

---

## 1. Lever kinematics

**Arrangement (fig1, fig2, fig6).**
- **Pivot.** The lever turns about a vertical (Z) pivot on the carriage, and its arm lies in a horizontal plane at the finger height. The arm runs along X: in fig1 the pivot is on the -X side and the tip on the +X side.
- **Finger.** At the arm's end a short finger points -Y, towards the display. Rotating by a few degrees moves the tip almost purely along Y, into or out of the bricks' space. That is the "lift in/out" motion. Nothing moves the tip in Z.
- **Solenoid.** It lies flat behind the arm (axis along Y, its 12 mm dimension vertical). Its push rod presses on the arm's back face at `r_s` from the pivot. When energised the rod pushes the arm toward -Y and the tip goes in.
- **Return.** A return spring pulls the arm back against a retract stop, so the finger fails retracted. A separate engage stop, rather than the solenoid's seating, sets the engaged depth. The rod only pushes, so no linkage is needed and the arc-vs-line mismatch becomes rolling contact.
- **Engaged = solenoid seated.** The engaged state is where the solenoid force is highest: about 5 N at the plunger, about 2.5 N at the tip with ratio 2. That holds against a cam push-out of 0.5 N with a large margin.

**Depths, with the cam envelope as a placeholder (`lever.py`).**

| quantity | rule | example |
|---|---|---|
| brick body back, swept (rounded corner reach) | `Y_body` | 4.75 |
| cam features, swept | `Y_cam` (cam agent) | 8.0 |
| retracted tip | `Y_r = Y_cam + 1.0 + 0.3 (Y wobble)` | 9.3 |
| engaged tip | `Y_e = Y_r - S` | 5.3 (S = 4) |
| condition to stay engaged across mid-brick crossings | `Y_e >= Y_body + 0.3`, i.e. `Y_cam >= Y_body + S - 1.0` | cams must stick out >= 3 mm behind the body for S = 4 |
| finger length below the arm front | `L_f >= S - 1.0`, so the arm itself never reaches the cam envelope | 4 |

**Tip arc.**
- Let the tip sit `d` (in Y) off the pivot line. Here `d = L_f + b/2 = 6.5` mm.
- The tip then shifts in X by `dX = S*d/r_t` and turns by `S/r_t` rad.
- With `r_t` = 40 and S = 4: dX = -0.85 mm (towards the pivot as it goes in) and the turn is 5.7 deg. The value for other `r_t` and `d` is 0.5 to 1.5 mm.
- The shift is deterministic, so firmware compensates it (it is part of the per-finger X offset table).
- `d` cannot be zero: the pivot boss would then sit inside the cam envelope.

**Lever ratio.**
- `R = r_t/r_s`, and the plunger stroke is `S/R`.
- R = 2 (r_s = 20, plunger 2 mm) is the sweet spot. It keeps the solenoid in its high-force short-gap region: about 1.7 N at 2 mm and 0.3 A, against 0.5 N at 5.5 mm.
- The lever inertia reflected to the plunger (I/r_s^2, about 1.5 g) stays small next to the plunger itself (3 to 6 g).
- R = 1 with a 4 mm plunger stroke is 1.6x slower, or does not pull in at all with a stiff return spring. R = 3 gains less than 10 %.

## 2. Fingers per column, stacking, thickness, stiffness, printing

**Pitch.**
- A horizontal finger line drifts 1 mm along s per row. The brick ends of the whole display sit at every Z multiple of 0.707 mm, so fingers have to tile Z at a pitch set by the capture length `c` (along s) of one end cam.
- From `coverage.py` (max pitch for full coverage):

| c [mm] | pitch, cam on one end | pitch, either end usable | fingers per 100 mm of height |
|---|---|---|---|
| 4 | 2.8 | 4.7 | 35 / 21 |
| 6 | 4.2 | 7.8 | 24 / 13 |
| 8 | 5.7 | 8.5 | 18 / 12 |
| 9 | 6.4 | 8.8 | 16 / 11 |

  The rule of thumb is `p ≈ c/√2` for one end. "Either end" (top end of one brick, bottom end of the next) gives up to about 1.4 to 1.8x that.
- One finger per two rows (a 28 mm pitch) is not reachable with end-only capture. **The cam agent must confirm `c`.**
- Each finger acts in bursts: c consecutive rows (one end) or about 2c of every 18 rows.

**Stacking (fig3, `lever.py`).**
- A flat solenoid is about 12 mm high, so `n_cols = ceil(13.5/p)` groups: 2 groups for p = 7 to 9, 3 for p = 5 to 6, 4 for p ≈ 4.25.
- The levers of one group sit at pitch `n_cols*p` in one slotted **comb segment** on one vertical pivot wire, like a typewriter typebar segment.
- Groups are X-disjoint. For n = 2 they are mirrored back to back (even fingers to +X, odd to -X), with tips about 92 mm apart.
- Hub height: about `n*p - 2.1` mm (11.9 for p = 7).
- Arm thickness: ≤ `p - 0.6` where arms of different groups overlap in plan; otherwise free up to the hub height.
- The finger blade at the tip can be thinner, as the cam requires.
- Tips are staggered in X per finger, and firmware adds that offset.

**Stiffness (cam load F = 0.5 N, r_t = 40, b = 5).**
- Out-of-plane (Z) bending dominates:

  | material, thickness | Z deflection |
  |---|---|
  | PLA, 2.5 mm | 0.66 mm |
  | PLA, 3.5 mm | 0.24 mm |
  | PLA, 5 mm | 0.08 mm |
  | FR4, 2.5 mm | 0.09 mm |
  | steel, 1.5 mm | 0.04 mm |

- In-plane (Y) deflection is below 0.07 mm everywhere.
- Pivot slop matters as much as bending: 0.05 mm diametral clearance gives ±0.25 mm of Z at the tip with a 4 mm hub, and ±0.07 mm with a 14 mm hub.
- **Recommendations:**
  - A tall hub.
  - A *tip guide comb*: teeth between the arms near the tip, kept behind the cam envelope, which removes most Z error.
  - For p < 4 mm, FR4 or steel levers instead of PLA.
  - Possibly a pressed steel dowel (1.5 to 2 mm) as the finger tip, for wear and low friction against PLA cams.

**Printing.**
- Levers print flat (lever plane on the bed). The bending loads stay in-layer, the pivot bore is vertical and round, and the tip outline in XY is accurate. Z edges are layer-stepped, so chamfer the tip if the cam needs it.
- The comb segment prints standing so the teeth are vertical walls with no bridging.
- Steel return springs: PLA flexures creep.

## 3. Timing at 0.5 m/s

**Solenoid model** (`solenoid.py`, calibrated to the Adafruit 412 / JF-0530B class: 12 V, 40 Ω, 0.5 N at 5.5 mm, about 5 N seated; plunger 4 g). Tip S = 4 mm, R = 2:

| drive | in (ms) | out (ms) |
|---|---|---|
| 12 V, diode flyback | 10.4 | 18.3 |
| 12 V, 24 V TVS fast decay | 10.4 | 9.3 |
| 24 V boost (2x current for ≤ 12 ms, then hold) + TVS + stiffer spring (0.8 N + 0.2 N/mm) | 6.5 | 6.9 |
| 36 V boost + TVS | 4.7 | 6.4 |

- A slow-decay diode is the worst choice.
- The release time is set by the spring and the plunger mass (about 6 ms for 2 mm).
- Hold current can drop to about 0.18 A (about 1.3 W per coil). That matters with tens of fingers.
- The model's inductance (0.18 to 0.33 H) is inferred from force data only. **Measure t_on/t_off on the real part.** The coil-current dip (fig4, right) marks plunger arrival and can be read with a scope or the MCU ADC.

**Position budget.** Per edge, worst case, excluding solenoid jitter:

| source | calibrated [mm] | raw [mm] |
|---|---|---|
| carriage X slack (constant drag per sweep direction, calibrated per direction) | ±0.2 | ±0.5 |
| stepper/belt | ±0.1 | ±0.1 |
| Z wobble ±0.3 (end faces at 45 deg give X = √2 s - Z) | ±0.3 | ±0.3 |
| brick/frame tolerance | ±0.3 | ±0.3 |
| arc residual | ±0.05 | ±0.3 |
| **total** | **0.95** | **1.5** |

Solenoid jitter is ±8 to 20 % of t (voltage, coil temperature +0.4 %/K); current-regulated drive brings it to the low end.

**Requirement.**
- Between two consecutive rows needing different actions, the free gap `14.14 - W` must hold `v*t*(1+2j) + 2*d0`.
- So `v_max = (14.14 - W - 2*d0) / (t*(1+2j))` (fig5, `lever.py`):

| v_max [m/s], d0 = 0.95 | W=3 | 4 | 6 | 8 | 10 | 12 |
|---|---|---|---|---|---|---|
| 12 V + diode (18 ms) | 0.37 | 0.33 | 0.25 | 0.17 | 0.09 | 0.01 |
| 12 V + TVS (11 ms) | 0.65 | 0.58 | 0.44 | 0.30 | 0.16 | 0.02 |
| 24 V boost + TVS (7 ms) | 1.10 | 0.98 | 0.74 | 0.51 | 0.27 | 0.03 |
| 36 V boost + TVS (6 ms) | 1.33 | 1.18 | 0.90 | 0.61 | 0.32 | 0.03 |
| latch/escapement, in-stroke only (4 ms) | 1.93 | 1.72 | 1.30 | 0.88 | 0.47 | 0.05 |

**Reading the table.**
- At 0.5 m/s with a boosted drive, W must be ≤ about 8 mm (calibrated) or about 7 mm (raw).
- With a plain 12 V drive, 0.5 m/s is impossible for any W ≥ 3, even before slack.
- A 12 mm window is impossible at any useful speed if every row can change.

**Firing from step count.**
- Schedule each coil event in the step ISR at `X_entry - v*t_on - d0`, with a per-finger X offset table that covers group stagger, arc shift and calibration.
- At 80 steps/mm the resolution is 0.0125 mm, which is negligible.
- Sweep the display at constant speed and accelerate outside it. Otherwise lead distances and carriage lag change.

**Staying engaged across rows: yes, under four conditions.**
1. `Y_e ≥ Y_body + 0.3`, so the cams stick out far enough behind the bodies.
2. A brick already in the target state lets the finger pass without effect.
3. In-band capture is crisp: at the edges of a finger's band, where it partly overlaps a neighbouring finger's band, it must either catch reliably or miss cleanly. Otherwise the finger has to retract there.
4. The firmware knows each brick's state and only engages for changes, so most rows are "skip".

Runs of identical actions then cost no transitions, and the worst case is an alternating pattern.

## 4. Ways to widen the margin

| option | gain | cost / risk |
|---|---|---|
| **Boost + fast-decay drive** (24 to 36 V chopper, TVS/zener clamp, current-regulated) | t from 18 ms to 5-7 ms; jitter halved | driver per coil (a cheap MOSFET plus TVS, or a stepper/H-bridge IC); heat if misused |
| **Short plunger stroke + R ≈ 2** | about 1.5x faster than R = 1 | more force at the solenoid; tighter stop adjustment |
| **Cam lead-in that captures a partly inserted finger** (a ramp that draws the tip in once it passes about 40 % depth) | t_on is effectively cut by 2 to 3; the start of W tolerates lateness | cam agent's geometry; extra drag on the brick |
| **Escapement/latch**: spring-loaded finger held retracted by a latch; a tiny solenoid trips it (≤ 1 mm, 2-3 ms); the cam's exit ramp pushes the finger back to re-latch | only the in-stroke is timed (about 4 ms); retraction is geometric, with zero timing error | exit-ramp force on the brick at the end of its flip; more parts; latch wear |
| **Jacquard / griffe**: a common bar or cam shaft, mechanically geared to the carriage travel (pinion on a fixed belt/rack), moves every finger in and out once per 14.14 mm; the solenoids only set selector latches during the dwell; tips placed on a 45 deg line so all fingers meet rows in phase | timing locked to X and independent of speed and solenoid; selection window about 15-20 ms | much more mechanism; every finger moves every row; all loads peak at once |
| **Two fingers per line, offset one row (14.14 mm) in X**, alternating rows | free gap `2*14.14 - W` | 2x solenoids; deeper carriage |
| **Scheduling**: use overlapping finger bands to pick the finger that avoids a transition; one pass per target state (set going right, reset going left) | fewer worst-case transitions | firmware complexity; two passes for full refresh |
| **Slow down only where needed** (rows with alternating changes) | removes the worst case | speed changes on roller-and-slack carriages shift the carriage lag and need re-calibration; mild accelerations only |

## 5. SolidCraft model

`build_sc.py` generates `lever_assembly.json`. It was built with `solidcraft run` into `lever_assembly.sc` and `lever_assembly.step`; the render is `fig6_solidcraft_iso.png`.

Contents: an engaged lever and a retracted mirrored neighbour (p = 7), pivot wires, flat solenoid envelopes, push rods, comb-segment envelopes, the carriage plate and 14 half-bricks. Cams are not modelled.

Checks:
- Each brick is 512 mm³, which equals ½·8·8·16.
- `inspect.interference` finds only the pivot-in-hub overlaps (no bore modelled) and the rod-on-arm contact, both intended.
- No lever, solenoid or segment touches a brick.

## Open questions

1. Cam agent: what are `Y_cam` and the capture length `c`, and does the cam pass a finger without effect when the brick is already in the target state? Those three fix the pitch, the stroke and whether "stay engaged" works.
2. Does the frame that holds the bricks have anything behind the bricks along finger lines (ribs, wire supports)? The levers need the band from Y ≈ Y_cam to Y_cam + 15 clear across the whole display.
3. Which solenoid will actually be used? The height (11 to 13 mm) sets n_cols. t_on and t_off must be measured.
4. Is a boosted 24 V supply and per-coil fast-decay driver acceptable? Without one, 0.5 m/s is out of reach for any window.
5. Should the escapement or griffe route be explored if W > 8 mm is needed?

Sources:
- [Adafruit 412 small push-pull solenoid, 12 V/40 Ω/5.5 mm/0.5 N start, 5 N holding](https://www.adafruit.com/products/412)
- [JF-0530B (Cirkit Designer: 6 V/1.1 A, 30x15x15 mm, 10 mm stroke)](https://docs.cirkitdesigner.com/component/7d2ff991-ad53-4ec7-b609-6c37a4b184f1/jf-0530b-solenoid)
- [JF-0530B 12 V 5 N 10 mm, body about 30x16x15 mm, 6 mm plunger (oomipood)](https://www.oomipood.ee/en/product/solenoid_klapp_12v_2a_5n_13x165x20mm_h10mm)
- [Ledex B12 open frame: plunger 1.4 g, 0 to 5 mm, 2.1 N holding](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/885/B12-yyy-B-3_2-27-15.pdf)
- [Ledex STA-mini tubular: plunger 1.2 to 2.5 g, speed chart 0 to 24 ms over 2.5 mm](https://www.farnell.com/datasheets/2893159.pdf)
- [Shindengen small push-pull plunger masses 1 to 9 g](https://dtsheet.com/doc/1350275/small-push-pull-solenoids)

No source gave a millisecond response figure for the JF-0530B, so the times above come from the model and need a bench check.
