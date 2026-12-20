# The finger / brick interface, and how to model it in SolidCraft

## The short version

The 45° is what makes this look hard, and you can model it away entirely. Do all the interface work in the **row frame**, where the wire is an axis and the brick is axis-aligned. In that frame two things are true:

1. **The finger is perpendicular to the wire in every frame.** It moves in and out along the display normal, and the wire lies in the display plane. So the finger doesn't tilt at all. It is just a vertical pin.
2. **The brick is a prism along the wire, so the contact is 2-D.** Every point along the wire sees the same section. Where the tip touches the brick, and which way the brick turns, depends only on the tip's position in the section: `u` across the row and `w` towards the viewer. The tip's position along the wire, `s`, doesn't matter as long as it stays clear of the brick's ends.

The 45° only shows up in the carriage path. Moving the carriage horizontally on the display means moving along (+1, −1, 0)/√2 in the row frame. So for every millimetre the tip moves across the row, it also slides one millimetre along it (Δs = −Δu). That is the only 3-D effect, and it is a bookkeeping matter: it sets which pixels a finger column can reach, not how the contact works.

![display frame](../figures/display_frame.png)

*Left: the display face. The teal line is one finger's horizontal path. The red bars are where the finger is up during a reset (carriage moving right) and the orange bars during a set (moving left). Right: the same path in the row frame. It runs at 45° across the brick, entering from the gap.*

## Why a rotating, sliding contact is still a 2-D problem

Seen from the brick, the tip does two things at once: it turns around the wire (because the brick turns), and it slides along the wire (because the carriage path runs at 45° to the row). So its path relative to the brick is a real 3-D space curve (panel 2 below). That is correct, and it is still a planar problem, for two reasons:

1. **The brick only ever turns about one fixed axis, the wire (s).** A rotation about s moves every point within its own s = const plane. It never moves anything along s.
2. **The brick is a prism along s, so every s = const slice is the same section.** Sliding along s therefore brings the tip to a slice that looks exactly like the one it left.

Put together, whether the tip overlaps the brick depends only on where the tip is in the section plane, in the brick's own rotating frame: the u and w coordinates of the relative path. Projecting the 3-D relative path onto the section (panel 3) loses nothing. The contact is then an ordinary planar cam-and-follower problem: the follower (the tip) runs along a known curve in the plane, and the cam (the section) turns about a fixed point. Every simulation in this note works that way: it turns the section, moves the tip in (u, w), and resolves overlaps there.

![relative path](../figures/relative_path.png)

*Simulated reset stroke. 1: in the fixed row frame the brick turns and the tip runs straight. 2: in the brick's own frame the tip's path is a 3-D curve (it turns with respect to the brick and slides 7 mm along it). 3: its projection onto the section. The tip slides about 3.5 mm across the brick's −w face, and that is the whole contact.*

Where s does still matter:

* **The ends of the brick.** The projection only holds while the tip is between the brick's end faces. That is why the crossing offset e is limited (see the finger pitch).
* **Friction.** The sliding velocity at the contact has a component along s. Friction opposes the full 3-D sliding direction, so part of it points along the wire (pushing the brick axially against its thrust ring) and only the rest acts in the section plane. The stroke simulations here are geometric and don't model tip friction, so this doesn't change their results, but it matters for the force on the finger and on the thrust ring.
* **Anything that varies along s breaks the 2-D reduction.** A helical ridge, a chamfered end or a cut-out is a different section at different s. Then the contact has to be resolved in 3-D, with the tip's actual s at each step. The helix analysis (`analysis/helix.py`) does that: it samples the ridge in (s, u, w), checks overlap against the tip's cylinder at its current s, u and w, and turns the brick about s until they clear.

## Frames

| | row frame (this repo) | Jan's `flipblock.sc` before `Move1` |
|---|---|---|
| along the wire (`s`) | X | Z |
| across the row, in the display plane, up-left (`u`) | Y | X or Y (in the XY sketch) |
| towards the viewer (`w`) | Z | the other of X / Y |
| section sketch | on the YZ plane, extruded along X | on the XY plane, extruded along Z |

In Jan's file, `Move1` turns the brick 45° about Y. That puts the display plane on XZ and the display normal on Y. It also means everything added after `Move1` lives in the tilted frame. The easiest fix is to build the finger and carriage path **before** `Move1` (or in a design that has no 45° at all), and rotate everything at the very end. That is how `cad/build_cad.py` builds the display assembly: one `solid.move` about Z by 45° over all bodies, after everything else.

Jan's file also has a `square_to_line` plane through the bore (`Plane1`). That is exactly the section plane you want: sketch the finger's section on it.

## What the stroke looks like in the section

![stroke sequence](../figures/interface_sequence.png)

*SolidCraft "right" view, which looks along the wire: u to the right, w up. Rendered from the SolidCraft models at points taken from the stroke simulation.*

* **Reset (B → A), carriage moving right.** The tip comes up in the gap above the brick (u = +6), and the carriage carries it towards u = −1. It meets the side face that is under the hinge and pushes it down-and-across, which turns the brick back to A against the stop bar. The spring-loaded tip gives way where the corner sweeps through (it dips from w = −3.5 to −5.5).
* **Set (A → B), carriage moving left.** This is the mirror image, entering from the gap below.
* A pixel only flips if the finger pushes **away from the hinge**. Pushing towards the hinge parks it mid-way.
* **Raise the tip only inside a gap, never under a brick.**

| | |
|---|---|
| Tip | Ø1.0 mm with a domed end, on a spring |
| Tip height | extended: centre at w = −3.5 (2 mm behind the hinge plane). Retracted: w = −8.07 (0.5 mm under the deepest sweep, −7.07) |
| Stroke | 4.57 mm |
| Guide nose | top at w = −8.87, so the carriage clears every pixel |

The 3-D interface model (`cad/out/finger_interface.sc`) shows the ghost poses of the brick, the stop bars, the wires and the finger at three points along its diagonal path:

![interface 3D](../figures/interface_iso.png)

## How to build it in SolidCraft

The scripts are `cad/interface.py` (renders plus 3-D model) and `cad/finger_param.py` (parametric version). Both write SolidCraft JSON command scripts, so the commands below are copied from them.

### 1. Brick in the row frame

Sketch the section on YZ and extrude it along X. That is Jan's sketch, just on a different plane.

```json
{"command": "sketch.create", "params": {"plane": "YZ", "name": "BrickSec"}},
{"command": "sketch.rectangle.two_point", "params": {"p0": [-5, -5], "p1": [5, 5]}},
{"command": "sketch.finish"},
{"command": "solid.extrude", "params": {"distance": 20, "name": "BrickBlock", "body_name": "Brick"}},
{"command": "solid.fillet", "params": {"edges": [[10, 5, -5], [10, -5, 5]], "radius": 2.5858}},
{"command": "solid.cylinder", "params": {"diameter": 1.55, "height": 22, "base": [-1, 0, 0], "axis": "X",
                                          "operation": "cut", "targets": ["Brick"]}}
```

The fillets go on the (+u, −w) and (−u, +w) edges. R 2.586 is Jan's arc, tangent to the R 6 construction circle.

### 2. The flip is one Move with a parameter

```json
{"command": "parameters.add", "params": {"name": "theta", "expression": "0 deg"}},
{"command": "solid.move", "params": {"bodies": ["Brick"], "axis": [1, 0, 0], "origin": [0, 0, 0],
                                      "angle": "theta", "name": "Flip"}}
```

`solid.move` follows the right-hand rule, so +θ about +X turns +u towards +w: 0° is state A and 90° is state B. Note that `axis` takes a vector (`[1, 0, 0]`), not `"X"`.

For ghost poses, add `"copy": true, "body_name": "Brick_60deg"` and give each copy `opacity` in `appearance.assign`.

### 3. The finger rides on the carriage path

The finger is a vertical cylinder with a sphere on top. Its base point is an expression in the carriage travel `t`:

```json
{"command": "parameters.add", "params": {"name": "t", "expression": "0 mm"}},
{"command": "parameters.add", "params": {"name": "w_tip", "expression": "-3.5 mm"}},
{"command": "solid.cylinder", "params": {"diameter": "2*tip_r", "height": "w_tip - (-15.87 mm)",
    "base": ["x0 + t*0.70710678", "u0 - t*0.70710678", "-15.87 mm"], "axis": "Z",
    "operation": "new", "body_name": "Finger"}},
{"command": "solid.sphere", "params": {"radius": "tip_r",
    "center": ["x0 + t*0.70710678", "u0 - t*0.70710678", "w_tip"],
    "operation": "join", "targets": ["Finger"]}}
```

`x0 + t/√2, u0 − t/√2` is the 45° path. If you'd rather see the path as geometry, draw it as a sketch line on the XY plane at `offset = w_tip`, from (x0, u0) to (x0 + d, u0 − d). `cad/out/finger_interface.sc` has that line (`FingerPath`).

### 4. Scrub through the stroke and check contact

Open `cad/out/finger_param.sc` and change `t`, `theta` and `w_tip` in the parameters panel. From the CLI:

```sh
echo '[{"command":"inspect.interference","params":{"bodies":["Brick","Finger"]}}]' \
  | solidcraft run - --in cad/out/finger_param.sc --param t=3 --param theta=40 --param w_tip=-4.3 --results
```

`count: 0` means they clear. To find where the brick ends up for a given tip position, look for the angle at which they just stop overlapping. `cad/finger_param.py` uses this to cross-check the 2-D stroke simulation against the CAD kernel. At six points along a reset stroke, the brick at the simulated angle clears the finger. In every case it is also in contact: turning it 3° back, or raising the tip by 0.15 mm, makes them overlap (`cad/out/finger_param_check.txt`).

### 5. Stops and sweep envelope

The swept volume of a flip is the union of `solid.move` copies at, say, every 5° from 0 to 90 (combined with `solid.combine`). The stop bar is a box in the row gap minus that envelope (and minus the next row's envelope), offset by the running clearance. `analysis/geom.py: stop_bar()` does this in 2-D with shapely, and the CAD extrudes that section along X. The 2-D route is faster and exact enough, because the envelope is a prism too.

### 6. Go to the display frame last

When the interface works, build the coupon in the row frame (rows at Y = j·12, odd rows shifted by 11 along X), then turn everything with one move:

```json
{"command": "solid.move", "params": {"bodies": ["...all..."], "axis": [0, 0, 1], "origin": [0, 0, 0], "angle": "45 deg"}}
```

In the display frame, the carriage then moves along X and the fingers stay along Z.

## Using the cut-down faces

Only the +w face (state A) and the +u face (state B) are ever visible. The −u and −w faces never show, so they can be cut away. `cad/out/pixel_cutdown.step` keeps 0.9 mm walls on the light side of the diagonal, opens the −u face between the bottom wall and the rounded corner, and leaves 1.2 mm end caps. The reset stroke still pushes on a solid face. **The set stroke enters the opened −u side, though:** the tip (at w = −3.5) passes into the window and pushes on the inside of the pocket. The simulation says that still sets reliably (`analysis/results_actuation_cutdown.json`), but it depends on the tip catching an inside edge. In a real print I would keep the −u wall closed below w ≈ −1, where the finger works, at a small cost in mass. The bistability gain is small (see the README), because state A's hold is limited by the front face, which has to stay.
