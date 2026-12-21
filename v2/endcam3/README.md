# End cam v3 (printable, one-piece wedge)

See section 2 of `v2/README.md` for the write-up.

- `cam3.py`: parameters, motion law (dθ/du capped at 0.35 rad/mm), groove slices, wedge outline, cleanup (opening r 0.45 mm + layer-to-layer 45° support pass), printed-mass model.
- `analysis.py`: guidance play, clearance at all tolerances, face-on visibility, envelope, overhang per layer in both print directions, mass/CoM with slicer modifiers, drive and timing. Writes `results.json`.
- `build_cad.py`: SolidCraft script of the printable slice stack (0.2 mm layers, 0.5 mm bore chamfers; `print` argument for the Ø1.7 print bore) -> `brick_v3.json/.sc/.step/.stl`.
- `figs.py`: fig1–fig5. Renders: `render_back/top/bottom.png`.

Run: `python cam3.py; python analysis.py; python figs.py; python build_cad.py; solidcraft run brick_v3.json --out brick_v3.step --out brick_v3.stl --save brick_v3.sc`
