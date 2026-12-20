"""Gravity face-cam detent at the brick's lower end (the 'wire-incline detent').

The weight component along the wire (W = m g/sqrt2 along -s, the same size as the in-plane component) presses
each brick's lower end face onto ONE nub on the frame rung below it (nub at display angle 90 deg, i.e. straight in
front of the wire, at radius R). The brick end face has two shallow pockets: the A pocket under the nub in state A,
the B pocket under it in state B. To leave a pocket the brick must be lifted h along the wire; entering one it is
pulled in. All torques scale with W, so the result is independent of mass, like the CoM hold.

Torques are in units of W*mm (multiply by W in N for N*mm), CCW (towards B) positive.
Run: /root/venv/bin/python v2/brick/detent.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sections import G, R_BORE_FRIC, SQ2, designs, mass_props  # noqa: E402

R = 2.5          # nub radius from the wire
HDEPTH = 0.6     # pocket depth (lift along the wire)
ALPHA = 45.0     # ramp angle of the capture flank (deg)
OVER = 3.0       # pocket bottom lies OVER deg beyond the stop -> residual push into the stop bar
MUS = (0.2, 0.35, 0.5)


def capture_deg(R=R, h=HDEPTH, alpha=ALPHA):
    return math.degrees(h / (R * math.tan(math.radians(alpha))))


def curves(com, mu, R=R, h=HDEPTH, alpha=ALPHA):
    th = np.linspace(0, 90, 361)
    phi = math.atan(mu)
    a = math.radians(alpha)
    dcap = capture_deg(R, h, alpha)
    Tg = np.sin(np.radians(th)) * com[0] + np.cos(np.radians(th)) * com[1]
    inA = th < (-OVER + dcap)
    inB = th > (90 + OVER - dcap)
    ramp_down = R * math.tan(a - phi)      # ramp torque while sliding down into a pocket (friction at the nub incl.)
    plateau = mu * R                       # nub friction on the flat face
    bore = mu * R_BORE_FRIC
    # moving towards A (theta decreasing): driving torque (CW, positive = completes by itself)
    toA = np.where(inA, ramp_down, -plateau) - Tg - bore
    toA = np.where(inB, -R * math.tan(a + phi) - Tg - bore, toA)   # climbing out of B
    toB = np.where(inB, ramp_down, -plateau) + Tg - bore
    toB = np.where(inA, -R * math.tan(a + phi) + Tg - bore, toB)
    holdA = R * math.tan(a + phi) + bore - Tg[0]      # external torque needed to unseat from A
    holdB = R * math.tan(a + phi) + bore + Tg[-1]
    return th, toA, toB, dict(capture_deg=dcap, hold_A=holdA, hold_B=holdB,
                              snapA_net=float(ramp_down - Tg[0] - bore), snapB_net=float(ramp_down + Tg[-1] - bore),
                              climb_peak=float(R * math.tan(a + phi) + bore + abs(Tg).max()))


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ds = designs()
    pick = ["S3 open V (walls+hub+web)", "S5 L walls + quadrant ballast (no web)"]
    out = {}
    fig, axs = plt.subplots(1, 3, figsize=(16, 4.8))
    cols = {0.2: "#2a9d8f", 0.35: "#2f6fb4", 0.5: "#d1495b"}
    for k, name in enumerate(pick):
        m, com, J = mass_props(ds[name])
        W = m * 1e-3 * G / SQ2
        ax = axs[k]
        out[name] = {}
        for mu in MUS:
            th, toA, toB, s = curves(com, mu)
            # snap time from the capture edge to the stop with the (constant) net ramp torque
            for key in ("snapA_net", "snapB_net"):
                net = s[key] * W * 1e-3  # N m
                ang = math.radians(s["capture_deg"] - OVER)
                s[key.replace("net", "ms")] = (1e3 * math.sqrt(2 * ang * J * 1e-9 / net)) if net > 0 else None
            s.update(W_N=W, hold_A_Nmm=s["hold_A"] * W, hold_B_Nmm=s["hold_B"] * W,
                     climb_peak_Nmm=s["climb_peak"] * W, finger_force_mN_at_r4=1e3 * s["climb_peak"] * W / 4.0)
            out[name][f"mu{mu}"] = s
            ax.plot(th, toA, color=cols[mu], lw=1.6, label=f"μ={mu}: towards A")
            ax.plot(th, toB, color=cols[mu], lw=1.0, ls="--", label=f"μ={mu}: towards B")
        ax.axhline(0, color="k", lw=0.8)
        ax.set_ylim(-6, 3)
        ax.set_xlabel("brick angle θ [deg] (A = 0, B = 90)")
        ax.set_ylabel("net torque completing the move [W·mm]\n(>0: brick finishes by itself)")
        ax.set_title(f"{name}\nm={m:.2f} g, CoM ({com[0]:+.2f},{com[1]:+.2f}) mm; W=mg/√2={W*1e3:.1f} mN", fontsize=9)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, ncol=2, loc="lower center")
    # capture range vs ramp angle for the recommended brick
    ax = axs[2]
    m, com, J = mass_props(ds[pick[1]])
    al = np.linspace(25, 70, 91)
    for mu in MUS:
        phi = math.degrees(math.atan(mu))
        ok = R * np.tan(np.radians(al - phi)) - mu * R_BORE_FRIC - max(com[1], 0)
        ax.plot(al, np.where(ok > 0, [capture_deg(alpha=a) for a in al], np.nan), color=cols[mu], label=f"μ={mu}")
    ax.set_xlabel("capture flank angle α [deg]")
    ax.set_ylabel("capture range before the stop [deg]")
    ax.set_title(f"Self-completing range (R={R}, h={HDEPTH} mm)\nline ends where the flank can no longer pull the brick in", fontsize=9)
    ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / "fig_detent.png", dpi=120)
    out["params"] = dict(R=R, h=HDEPTH, alpha=ALPHA, over=OVER, capture_deg=capture_deg())
    (HERE / "results_detent.json").write_text(json.dumps(out, indent=1, default=float))
    for name in pick:
        for mu in MUS:
            s = out[name][f"mu{mu}"]
            print(f"{name[:12]} mu={mu}: capture {s['capture_deg']:.1f} deg  snapA_net={s['snapA_net']:+.2f}  "
                  f"snapB_net={s['snapB_net']:+.2f} W·mm  holdA={s['hold_A']:.2f} holdB={s['hold_B']:.2f} W·mm "
                  f"({s['hold_A_Nmm']*1e3:.1f}/{s['hold_B_Nmm']*1e3:.1f} µN·m)  snap ms A={s['snapA_ms']} B={s['snapB_ms']}  "
                  f"finger@r4={s['finger_force_mN_at_r4']:.1f} mN")


if __name__ == "__main__":
    main()
