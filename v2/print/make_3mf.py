"""PrusaSlicer project 3MFs of the v3 brick, with and without the bistability infill modifiers.

The brick stands on its bottom end (s = -8 on the bed; the analysis found no unsupported layer either way up), so the
bed's X, Y are the brick's u', w' (state A: +w' is the A face, +u' the B face) and Z is along the wire.

Modifiers, chosen for equal gravity hold in A and B (grid search over box layouts on the endcam3 mass model):
  dense: u' in [-2, 4.8], w' in [-4.8, 0.5], 100 % infill (the back half, minus the far cam corner)
  void:  w' in [0.5, 4.8], all u',           0 % infill (the front half, behind the A face)
They only change the sparse infill; perimeters and top/bottom skins are as set on the object.
Hold = CoM offset x weight component across the wire: A needs CoM w' < 0, B needs CoM u' > 0.

Object settings are stored on the object, so they hold on any printer profile: 2 perimeters 0.45 mm wide, 15 %
infill, 3 top / 3 bottom layers (0.6 mm at 0.2 mm layers), 3 mm brim, and solid_infill_below_area 0 (the default 70 mm² turns every layer of this small part solid).

Run: /root/venv/bin/python v2/print/make_3mf.py   (reads brick_v3_print.stl, writes brick_v3_*.3mf)
"""
from __future__ import annotations

import struct
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BED_CENTER = (125.0, 105.0)

OBJECT_SETTINGS = {
    "perimeters": "2",
    "perimeter_extrusion_width": "0.45",
    "external_perimeter_extrusion_width": "0.45",
    "fill_density": "15%",
    "top_solid_layers": "3",
    "bottom_solid_layers": "3",
    "brim_width": "3",
    "solid_infill_below_area": "0",   # default 70 mm² would make every layer (54 mm²) solid
}
MODIFIERS = [
    ("dense back, u from -2, w below 0.5, 100 %", (-2.0, -4.8), (4.8, 0.5), "100%"),
    ("void front, w above 0.5, 0 %", (-4.8, 0.5), (4.8, 4.8), "0%"),
]
Z0, Z1 = -8.2, 8.2


def read_stl(p):
    b = p.read_bytes()
    n = struct.unpack("<I", b[80:84])[0]
    a = np.frombuffer(b[84:84 + 50 * n], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", 9), ("a", "<u2")]))
    tri = a["v"].reshape(-1, 3, 3).astype(float)
    verts, inv = np.unique(np.round(tri.reshape(-1, 3), 5), axis=0, return_inverse=True)
    return verts, inv.reshape(-1, 3)


def box(p0, p1):
    (x0, y0), (x1, y1) = p0, p1
    v = np.array([[x, y, z] for z in (Z0, Z1) for y in (y0, y1) for x in (x0, x1)], float)
    f = [[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
         [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]]
    return v, np.array(f)


def model_xml(volumes):
    vs, ts, off = [], [], 0
    for v, f in volumes:
        vs.append(v); ts.append(f + off); off += len(v)
    V, T = np.vstack(vs), np.vstack(ts)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
           'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">',
           ' <metadata name="slic3rpe:Version3mf">1</metadata>',
           ' <metadata name="Title">Flip-pixel brick v3</metadata>',
           ' <resources>', '  <object id="1" type="model">', '   <mesh>', '    <vertices>']
    out += [f'     <vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in V]
    out += ['    </vertices>', '    <triangles>']
    out += [f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in T]
    out += ['    </triangles>', '   </mesh>', '  </object>', ' </resources>', ' <build>',
            f'  <item objectid="1" transform="1 0 0 0 1 0 0 0 1 {BED_CENTER[0]} {BED_CENTER[1]} 8" printable="1"/>',
            ' </build>', '</model>']
    return "\n".join(out)


def config_xml(volumes, names, mods):
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>', ' <object id="1" instances_count="1">',
           '  <metadata type="object" key="name" value="brick_v3"/>']
    out += [f'  <metadata type="object" key="{k}" value="{v}"/>' for k, v in OBJECT_SETTINGS.items()]
    first = 0
    for (v, f), nm, mod in zip(volumes, names, mods):
        last = first + len(f) - 1
        out.append(f'  <volume firstid="{first}" lastid="{last}">')
        out.append(f'   <metadata type="volume" key="name" value="{nm}"/>')
        if mod is None:
            out.append('   <metadata type="volume" key="volume_type" value="ModelPart"/>')
        else:
            out.append('   <metadata type="volume" key="modifier" value="1"/>')
            out.append('   <metadata type="volume" key="volume_type" value="ParameterModifier"/>')
            out.append(f'   <metadata type="volume" key="fill_density" value="{mod}"/>')
            if mod == "100%":   # the profile's sparse pattern (e.g. stars) leaves gaps at 100 %: lay it as solid lines
                out.append('   <metadata type="volume" key="fill_pattern" value="rectilinear"/>')
        out.append('   <metadata type="volume" key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>')
        out.append('   <mesh edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>')
        out.append('  </volume>')
        first = last + 1
    out += [' </object>', '</config>']
    return "\n".join(out)


CT = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
      '<Default Extension="config" ContentType="text/xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def write(path, with_mods):
    vols, names, mods = [read_stl(HERE / "brick_v3_print.stl")], ["brick"], [None]
    if with_mods:
        for nm, p0, p1, dens in MODIFIERS:
            vols.append(box(p0, p1)); names.append(nm); mods.append(dens)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", model_xml(vols))
        z.writestr("Metadata/Slic3r_PE_model.config", config_xml(vols, names, mods))
    print("wrote", path.name, sum(len(f) for _, f in vols), "triangles")


if __name__ == "__main__":
    write(HERE / "brick_v3_bistable.3mf", True)
    write(HERE / "brick_v3_plain.3mf", False)
