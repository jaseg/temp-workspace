# v2 brick body + one-piece frame (16 x 8 x 8, 2 mm gaps)

Frames and layout from `v2/geom2.py`: section in (u, w), hinge (wire centre) at the origin, state A = +w face shows,
B = +90 deg about +s. Gravity g/√2 along -u in the section and g/√2 along -s (down the wire).
Scripts: `sections.py` (sections, mass, gravity hold, LP bound), `detent.py` (the hold mechanism),
`clearance2d.py` (rows, stops, rung), `gen_cad.py` (SolidCraft scripts). Everything here is reproducible.

## 1. Half-brick sections

All sections keep the sharp visible corner (+u,+w). The two non-visible corners are cut by the hinge-centred
circle R 4.75, so neighbouring rows sweep with 10 - 2(4.75) = **0.5 mm** clearance. That is the worst case: both
rows at 45 deg at once; the clearance is 1.25-3 mm in every other combination. With the circular cut instead of
a tangent fillet, each visible face stays flat for 6.56 of its 8 mm (5.8 mm with Jan's R2.19 fillet).
In mid-flip the sharp corner reaches 5.66 mm from the hinge, so it stands 1.66 mm in front of the display plane.
A cover glass would need 2 mm clearance.

Walls 0.9 (2 × 0.45 perimeters). Hub OD 3.4 around the bore. End caps 1.4 (lower end, which carries the detent
pockets) and 0.8 (upper). PLA 1.24 g/cm³. "Hold/friction" is the gravity hold torque divided by the static
friction torque μW(0.8 bore + 1.15 thrust boss); it does not depend on mass. A negative value means gravity
pushes the brick out of that state.

| section | m [g] | CoM (u,w) [mm] | J [g·mm²] | A / B at μ 0.2 | A / B at μ 0.35 | A / B at μ 0.5 |
|---|---|---|---|---|---|---|
| S0 full square 15 % (reference) | 0.74 | (0, 0) | 9.1 | 0 / 0 | 0 / 0 | 0 / 0 |
| S0b full square, ballast half (v1 style) | 0.93 | (+0.33, −0.33) | 10.5 | +0.84 / +0.84 | +0.48 / +0.48 | +0.34 / +0.34 |
| S1 solid triangle | 0.67 | (+1.19, +1.19) | 6.4 | −3.06 / +3.06 | −1.75 / +1.75 | −1.22 / +1.22 |
| S2 hollow triangle | 0.49 | (+1.06, +1.06) | 5.1 | −2.72 / +2.72 | −1.56 / +1.56 | −1.09 / +1.09 |
| S3 open V (two walls + hub + web) | 0.46 | (+1.25, +1.25) | 4.9 | −3.21 / +3.21 | −1.84 / +1.84 | −1.28 / +1.28 |
| S4 open V + quadrant ballast | 0.65 | (+1.38, +0.21) | 6.8 | −0.55 / +3.53 | −0.31 / +2.02 | −0.22 / +1.41 |
| **S5 L walls + quadrant ballast (rec.)** | **0.61** | **(+1.33, +0.10)** | **6.4** | −0.25 / +3.42 | −0.14 / +1.95 | −0.10 / +1.37 |

Figure: `fig_sections.png`.

* A triangle that keeps the two visible faces is symmetric about the u = w diagonal, so its CoM sits on that
  diagonal in (+u,+w). It is held hard in B and pushed out of A with 1.2-3× friction. Gravity alone cannot make it
  bistable.
* **Upper limit from the LP:** keep the visible walls and hub fixed and allow any infill (0-100 %) anywhere a brick
  can carry material without hitting its neighbours, the stops or the front plane. The best result is
  min(CoM_u, −CoM_w) = 0.65 mm, which gives **hold/friction 0.96 at μ 0.35**. No half brick can be held by gravity,
  and the full square (S0b) reaches only 0.48. Some other hold is needed.
* Ballast in the (+u,−w) quadrant (S4, S5) cancels the walls' pull out of A (CoM_w ≈ 0) and makes B strongly held.
  That quadrant stays inside the 8×8 footprint in both states; in B it sits behind the visible face. With the
  detent below, A does not depend on gravity, but CoM_w ≈ 0 is what lets the detent pull the brick into A by
  itself at μ 0.5.

**Recommendation: S5.** It has the two visible walls, the hub, and a solid quadrant ballast (100 % infill modifier).
The back is open, the hypotenuse is removed, and there is no web. 0.61 g, J 6.4 g·mm².
The plain V (S3, 0.46 g) only works if the A capture flank is made steeper (α ≥ 60°, capture range ≤ 8°).

## 2. Stops and hold

**Stops.** Front stop bars sit in the u-gaps: u 4.05-5.95, w 3.0-4.0, flush with the front faces and running the
length of the row. Each bar stops row j at A (its +u face and sharp corner) and row j+1 at B (its sharp corner).
* Free play to the stop: 0.74°.
* Clearance to the flipping bricks: ≥ 0.98 mm at 45°, 0.10 mm at 1° from the stop.
* Swept rounded corners clear the bars, which only fill w ≥ 2.68.

**Hold: a gravity face-cam detent at the lower end of the brick.**
* How it works:
  * The weight component down the wire, W = mg/√2 (4.1 mN), already presses each brick onto the rung below it.
  * That rung carries **one fixed nub**: a cone Ø1.5 → Ø0.5 tip, 0.75 high, at w = +2.5, straight in front of the
    wire.
  * The brick's lower end face has two 0.6 mm-deep pockets at R 2.5. The pocket bottoms are at brick angle 93° (A)
    and −3° (B), so the brick always presses 3° into its stop bar.
  * Each pocket has a 45° capture flank and a 70° back flank. Between the pockets the nub rides on the flat end face.
* Physics: leaving a pocket means lifting the brick 0.6 mm up the wire. The torque scales with W just as the
  friction does, so the result is mass-independent. It needs no spring, no creep-prone flexure and no extra part.
  (`fig_detent.png`, `results_detent.json`)

Numbers for S5 at μ 0.2 / 0.35 / 0.5:
* **Breakaway hold.** A: 16 / 23 / 33 µN·m; B: 22 / 29 / 39 µN·m. That is 3.8-9 W·mm, against at most 0.1 W·mm
  of gravity drift.
* **Self-completion.** Within 13.8° of either stop the brick pulls itself in, with a net torque of +1.4/+0.8/+0.3
  W·mm into A and +2.8/+2.3/+1.8 W·mm into B. The snap takes 14-41 ms.
  * So the finger only has to carry the brick past ~76° of the 90° flip; overshoot is taken by the bar.
  * Outside that window the brick stays where it was left (μW·R friction on the flat face).
* **Finger effort.** The peak torque to climb out of a pocket is ≤ 0.04 N·mm, i.e. **≤ 10 mN at a 4 mm cam
  radius**. The capture-range/flank trade-off is in the third panel of `fig_detent.png`.
* **Axial budget per 2 mm s-gap:**
  * 0.15 clearance at the upper end of the brick below, when it is lifted (0.75 when it rests);
  * rung 1.1;
  * nub 0.75, minus the 0.6 pocket depth.
  * Bricks stay on the 18 mm pitch at rest; a flipping brick rises 0.6 mm mid-flip.

Alternatives considered and rejected:
* a printed leaf-spring detent in the rung: too stiff or too fragile in 1-1.4 mm of material, and PLA creeps;
* an axial spring tongue on the rung or the brick: the same problems;
* a snap lip on the stop bars: several N per brick;
* a ballast lobe sticking out the back: any lobe in (+u,−w) ends up in front of or beside the brick in B.

## 3. Printing the brick

* **Orientation:** standing on its upper end, wire axis vertical, lower end (with the pockets) on top. The visible
  faces are then perimeter walls with a smooth surface and a true sharp corner. The bore is vertical and round.
  The pocket ramps are top surfaces; use 0.1 mm layers for the last 1.5 mm, or accept 3 stair steps.
* **Overhangs:** only the top cap, which bridges the open V pocket over ≤ 4 mm. Nothing else overhangs.
* **Bore:** model Ø1.7 (FDM holes print about 0.1 mm under size), then ream to Ø1.6 with a drill or by running a
  heated 1.5 mm wire through. Chamfer both ends 0.3 × 45° as a lead-in.
* **Ballast:** a 100 % infill modifier on the quadrant; everything else is walls.
* **Colours:** one wall is per face, so an AMS/MMU can colour each face separately per layer, with the purge going
  into the ballast or a tower. Otherwise print in one colour and add foil.

## 4. One-piece frame

The frame is a lattice of front bars and rungs:
* **Front bars:** the u-gaps, 1.9 × 1.0.
* **Rungs:** plates 1.1 thick in every s-gap (2 mm), joined to both bars.
  * Their outline (`fig_clearance.png`, right) is |u| ≤ 5.85, w from −2.4 to 4. They clear the swept bricks of the
    neighbouring rows by 0.15 mm. Those bricks sit at the same s, because the rows are offset by 9.
  * Each rung carries the wire in a Ø1.6 seat with a **1.35 mm snap-in notch that opens to the back**. It also
    carries the detent nub on its +s face, and it is the thrust face for the brick above it.
* **Free space for the cam/finger:** everything behind w < −2.4 and the whole of each brick's end region behind
  the hypotenuse.

Printing and assembly:
* **Print orientation:** face down. The front of the bars and rungs is the first layer, and rungs rise as vertical
  walls 6.4 mm tall. The notches open upward, so nothing bridges. The nub is a small 45-56° overhang on a vertical
  wall.
* **Assembly, like beads on a string:**
  1. Lay the frame face down on a flat plate.
  2. Thread one row's bricks onto its wire.
  3. Drop the string in from the back: each brick falls into its cell, front face on the plate, and is pushed
     against its bar.
  4. Press the wire into the notches.
  5. Clamp the wire ends at the border.
  6. Stand the frame up: each brick settles onto its nub.

  The wire is never threaded through the frame.
* **What limits it:**
  * Bed size. Rows are diagonal, so long rows need a border with wire clamps.
  * Out-of-plane stiffness. Bars and rungs are thin and only 6.4 mm deep, so the steel wires do most of the work;
    a perimeter rib is needed. If the cam can leave the u-gaps free at w < −2.7, a second set of bars there would
    make the lattice a much stiffer box.
  * The nub/pocket precision, about 0.1 mm, sets ±2° of angle; the bar stop still defines the final angle.

## 5. CAD (SolidCraft, generated by `gen_cad.py`)

* `brick.sc / brick.step / brick.stl`: S5 with pockets.
  * Measured 486 mm³ (0.60 g in PLA with a Ø1.7 bore).
  * CoM (1.35, 0.10) mm, matching the analysis value (1.33, 0.10).
  * Renders: `render_brick_iso.png`, `render_brick_bottom.png` (pockets), `render_brick_section.png`.
* `coupon_{p0,p45,p90,mixed}.sc`: 3 rows × 3 bricks with the frame (bars, rungs, nubs) and three wires.
  `coupon_p0.step/.stl` is the version for export. Renders: `render_coupon_*`.
* **Interference** (`inspect.interference`, all pairs, nothing left unchecked):
  * **0 overlaps** with all rows at 0°, all at 45°, all at 90°, and with rows mixed 90/45/0.
  * The first run found 0.05 mm³ of nub-tip/pocket overlap at A/B. It came from the 0.5 mm flat tip of the nub
    riding 0.38 up the ramp, so the rest lift was corrected to 0.41 mm.
  * 2-D sweep checks are in `results_clearance.json`.

## Open questions
1. **Cam interface.**
   * The cam must leave free the nub track at the lower end (R 1.8-3.2, brick angles −10…100°), the rung zone
     (w > −2.4 in the s-gaps) and the bars.
   * Mass in the cam shifts the CoM; keep it in brick (+u,−w), or the A capture weakens.
2. Is 0.5 mm of row-to-row clearance at 45° enough with frame warp? A reach of 4.6 gives 0.8 mm but shortens the
   flat faces to 6.3 mm.
3. Real μ of PLA on PLA at the nub. At μ > 0.5 the A capture needs a steeper flank, or PETG/PTFE-lubricated
   contact.
4. Colouring method (MMU or foil), and whether a dark frame line showing in every gap is acceptable.
