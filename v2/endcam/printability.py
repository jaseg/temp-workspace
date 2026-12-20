"""Printability of the end cam from the voxel model: overhang area per build direction and thin features.
Writes results.json["print"] and fig7_print.png.
"""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage

from endcam import Cam, HERE

cam = Cam()


def main():
    d = np.load(HERE / "brick_nom.npz")
    S, ss, uu = d["solid"], d["ss"], d["uu"]
    h = float(ss[1] - ss[0])
    f = ndimage.gaussian_filter(S.astype(float), 1.2)
    gs, gu, gw = np.gradient(f)
    surf = S & ~ndimage.binary_erosion(S)
    cam_reg = (ss >= cam.s_lo - 0.5)[:, None, None] & np.ones_like(S)
    m = surf & cam_reg
    n = -np.stack([gs[m], gu[m], gw[m]], 1)          # outward normal
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    dirs = {"+s up (lower end on the bed, cam on top)": (1, 0, 0), "-s up (cam end on the bed)": (-1, 0, 0),
            "lying on the -w' side (back down)": (0, 0, 1), "lying on the -u' side": (0, 1, 0),
            "lying on the (-u',-w') diagonal": (0, 1 / np.sqrt(2), 1 / np.sqrt(2))}
    out = {}
    for k, up in dirs.items():
        up = np.array(up, float)
        down_comp = -(n @ up)                     # > 0: face looks down
        over45 = (down_comp > np.cos(np.radians(45))).mean()
        over50 = (down_comp > np.cos(np.radians(40))).mean()   # steeper than 50 deg from vertical
        out[k] = dict(frac_surface_overhang_gt45=float(over45), frac_gt50=float(over50))
    # thin features: material that an opening with a 0.4 mm ball removes (= thinner than 0.8 mm)
    r = int(round(0.4 / h))
    ball = np.zeros((2 * r + 1,) * 3, bool)
    zz, yy, xx = np.ogrid[-r:r + 1, -r:r + 1, -r:r + 1]
    ball[(zz ** 2 + yy ** 2 + xx ** 2) <= r * r] = True
    region = S[(ss >= cam.s_lo - 1.0)]
    opened = ndimage.binary_opening(region, structure=ball)
    thin = region & ~opened
    out["thin_lt_0p8_mm3"] = float(thin.sum() * h ** 3)
    out["cam_region_volume_mm3"] = float(region.sum() * h ** 3)
    # added mass vs the plain half brick body over the same s range: mass of the solid in the cam region
    out["note"] = "fractions are of the cam-region surface; thin = removed by a 0.8 mm opening"
    print(json.dumps(out, indent=1))
    R = json.load(open(HERE / "results.json"))
    R["print"] = out
    json.dump(R, open(HERE / "results.json", "w"), indent=1)
    # figure: thin-feature map seen from behind and a section stack
    sub = ss[ss >= cam.s_lo - 1.0]
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    proj = thin.any(axis=2)
    axs[0].imshow(region.any(axis=2).T, origin="lower", cmap="Greys", alpha=0.4,
                  extent=[sub[0], sub[-1], uu[0], uu[-1]], aspect="auto")
    axs[0].imshow(np.ma.masked_where(~proj.T, proj.T), origin="lower", cmap="autumn",
                  extent=[sub[0], sub[-1], uu[0], uu[-1]], aspect="auto")
    axs[0].set_xlabel("s [mm]"); axs[0].set_ylabel("u' [mm]")
    axs[0].set_title("Seen along w': cam region (grey) and features thinner than 0.8 mm (red)", fontsize=9)
    labels = list(dirs.keys())
    axs[1].barh(range(len(labels)), [out[k]["frac_surface_overhang_gt45"] * 100 for k in labels], color="#c9a24a")
    axs[1].set_yticks(range(len(labels))); axs[1].set_yticklabels(labels, fontsize=8)
    axs[1].set_xlabel("% of cam surface overhanging > 45 deg")
    axs[1].set_title("Build orientation", fontsize=9)
    fig.tight_layout(); fig.savefig(HERE / "fig7_print.png", dpi=120)


if __name__ == "__main__":
    main()
