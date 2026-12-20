"""Stops, finger actuation and the shared-actuator question.

1. Stop bars: the part of the row gap that no pixel sweeps through, kept
   at the front of the display, stops both neighbouring rows: row j in state A
   (its sharp front corner turning CW) and row j+1 in state B (the same
   corner, now at its other side, turning CCW).
2. A finger with a round tip rides behind the pixels on the horizontally moving
   carriage. Moving right, the tip travels towards -u through each pixel
   section. It extends at u_e and retracts at u_r. The pixel is treated
   quasi-statically: the tip pushes it by the smallest turn that clears it,
   gravity (minus static friction) turns it otherwise, and stops bound it
   to [0, 90] deg. The outcome map over (u_e, u_r) gives the set and reset
   windows.
3. Shared actuator: the same finger crosses row j+1 and then row j; we check
   that each row's set and reset windows can be hit separately, and how much
   solenoid switching time the gap between them leaves.

Run: python analysis/actuation.py
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict, replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Point, box
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from geom import BAL_HI, BAL_LO, SQ2, Params, free_play, pose, section, stop_bar, sweep  # noqa: E402
from bistability import best_ballast, draw, gravity_torque  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "figures"

import os
CUT = os.environ.get("CUT", "0") == "1"      # CUT=1: the cut-down brick variant
P = replace(Params(), cut_light=CUT, skin_t=0.9)  # centred hinge, infill ballast only
SUFFIX = "_cutdown" if CUT else ""
TIP_TOP = -P.half + 2.0            # extended finger tip top, w [mm]: 2 mm above the back faces
DTH = 0.5                     # deg, angle resolution
THETAS = np.arange(0, 90 + 1e-9, DTH)


# ---------------------------------------------------------------- finger model

class Pixel:
    """Quasi-static pixel pushed by a compliant, spring-loaded finger tip.

    The tip pushes the pixel in the direction of the contact torque until it
    clears; if the pixel is at a stop (or the push goes through the hinge) the
    tip gives way downwards instead (the finger is spring-loaded, so it never
    jams). Gravity turns the pixel when it beats static friction.
    """

    def __init__(self, p: Params, tf_scale: float = 1.0):
        self.p = p
        self.sec = section(p, with_bore=False)
        self.poses = [pose(self.sec, t) for t in THETAS]
        c, r = best_ballast(p, BAL_HI, BAL_LO)
        self.m, self.com = r["mass_g"], np.array([r["com_u"], r["com_w"]])
        self.tf = r["friction_Nmm"] * tf_scale
        self.tg = gravity_torque(self.m, self.com, THETAS)
        self.rt = p.finger_r

    def hit(self, i, u, w):
        return self.poses[i].distance(Point(u, w)) < self.rt - 1e-6

    def torque_sign(self, i, u, w):
        from shapely.ops import nearest_points
        poly = self.poses[i]
        c = Point(u, w)
        q = nearest_points(poly.exterior, c)[0]
        qx, qy = q.x, q.y
        if poly.contains(c):
            nx, ny = qx - u, qy - w  # centre inside: push out towards nearest boundary (rare)
            nx, ny = -nx, -ny
        else:
            nx, ny = qx - u, qy - w
        tq = qx * ny - qy * nx
        return 0 if abs(tq) < 1e-9 else (1 if tq > 0 else -1)

    def resolve(self, i, u, w, dw=0.05):
        """Clear the tip at (u, w): turn the pixel, or let the tip give way. Returns (i, w)."""
        if not self.hit(i, u, w):
            return i, w
        sg = self.torque_sign(i, u, w)
        i0 = i
        if sg != 0:
            # turn in the torque direction while the push keeps that direction
            while self.hit(i, u, w):
                j = i + sg
                if not (0 <= j < len(THETAS)) or self.torque_sign(i, u, w) != sg:
                    break
                i = j
            if not self.hit(i, u, w):
                return i, w
            i = i0 if self.hit(i, u, w) and i in (0, len(THETAS) - 1) else i
        # the pixel cannot turn out of the way: the spring-loaded tip gives way
        while self.hit(i, u, w):
            w -= dw
        return i, w

    def relax(self, i, u=None, w=None):
        """Let gravity turn the pixel until a stop, the tip, or the friction dead band."""
        tip = u is not None
        if self.tg[i] > self.tf:
            while i + 1 < len(THETAS) and not (tip and self.hit(i + 1, u, w)):
                i += 1
        elif self.tg[i] < -self.tf:
            while i - 1 >= 0 and not (tip and self.hit(i - 1, u, w)):
                i -= 1
        return i


def _rise(px: Pixel, i, u, w, w_ext, dw):
    """The spring pushes the tip up towards w_ext in small steps until it is blocked."""
    while w < w_ext - 1e-9:
        wn = min(w + dw, w_ext)
        if px.hit(i, u, wn):
            i2, wn2 = px.resolve(i, u, wn)
            if wn2 < wn - 1e-9:  # blocked: the tip stays where it was
                return i, w
            i, w = i2, wn2
        else:
            w = wn
    return i, w


def run_stroke(px: Pixel, start_deg, u_e, u_r, w_ext, w_ret, du=0.1, dw=0.05, trace=None):
    """Finger moves from u_e to u_r (either way); extends at u_e, retracts at u_r.

    Returns the final angle (deg), or nan when the pixel ends inside the friction
    dead band (not at a stop).
    """
    i = int(round(start_deg / DTH))
    w = w_ret
    # extend at u_e
    i, w = _rise(px, i, u_e, w, w_ext, dw)
    i = px.relax(i, u_e, w)
    if trace is not None:
        trace.append((u_e, w, THETAS[i]))
    # travel; the spring keeps pushing the tip back up to w_ext
    sgn = -1.0 if u_r <= u_e else 1.0
    n = int(round(abs(u_r - u_e) / du))
    for k in range(1, n + 1):
        u = u_e + sgn * k * du
        i, w = px.resolve(i, u, w)
        i, w = _rise(px, i, u, w, w_ext, dw)
        i = px.relax(i, u, w)
        if trace is not None:
            trace.append((u, w, THETAS[i]))
    # retract
    for wc in np.arange(w, w_ret - 1e-9, -dw):
        i, _ = px.resolve(i, u_r, wc)
        i = px.relax(i, u_r, wc)
    i = px.relax(i)
    th = THETAS[i]
    if 0 < th < 90:
        return float("nan")  # stuck mid-way
    return float(th)


def outcome_map(px, start_deg, w_ext, w_ret, us, direction=-1):
    """direction -1: carriage moving right (tip runs towards -u); +1: moving left."""
    res = np.full((len(us), len(us)), np.inf)  # [ie, ir]; inf = combination not possible
    for ie, ue in enumerate(us):
        for ir, ur in enumerate(us):
            if (ur - ue) * direction < 0:
                continue
            f = run_stroke(px, start_deg, ue, ur, w_ext, w_ret)
            res[ie, ir] = f
    return res


def nominal(m, us, target, margin=1):
    """The (u_e, u_r) cell whose (2*margin+1)^2 neighbourhood all reach `target`,
    preferring the shortest stroke, then the one furthest from the pixel edge."""
    ok = (m == target)
    best = None
    n = len(us)
    for ie in range(margin, n - margin):
        for ir in range(margin, n - margin):
            if ok[ie - margin:ie + margin + 1, ir - margin:ir + margin + 1].all():
                key = (abs(us[ie] - us[ir]), abs(us[ie]))
                if best is None or key < best[0]:
                    best = (key, float(us[ie]), float(us[ir]))
    return None if best is None else dict(u_e=best[1], u_r=best[2], span=abs(best[1] - best[2]))


def window(m, us, target, nom):
    """Extent of the success region around the nominal action, along u_e and u_r."""
    ie = int(np.argmin(np.abs(us - nom["u_e"])))
    ir = int(np.argmin(np.abs(us - nom["u_r"])))
    ok = (m == target)
    def run(line, k):
        a = b = k
        while a - 1 >= 0 and line[a - 1]:
            a -= 1
        while b + 1 < len(line) and line[b + 1]:
            b += 1
        return float(us[b]), float(us[a])  # us is descending
    return dict(u_e_range=run(ok[:, ir], ie), u_r_range=run(ok[ie, :], ir))


def summarise(m, start):
    vals = m[np.isfinite(m) | np.isnan(m)]
    return dict(to_A=int(np.sum(vals == 0)), to_B=int(np.sum(vals == 90)), stuck=int(np.isnan(vals).sum()),
                start=start)


def main():
    p = P
    out = dict(params=asdict(p))

    # --- stops
    bar = stop_bar(p)
    fp = free_play(p, bar)
    out["stop_bar"] = dict(bounds_u_w=bar.bounds, area=bar.area, free_play_deg=fp,
                           coords=[list(map(float, c)) for c in bar.exterior.coords])
    print("stop bar bounds (u0,w0,u1,w1):", [round(b, 2) for b in bar.bounds], "free play:", fp)

    # --- finger
    sec = section(p, with_bore=False)
    w_min = min(pose(sec, t).bounds[1] for t in THETAS)
    w_ret = w_min - p.finger_r - 0.5          # retracted tip centre, 0.5 mm under the deepest sweep
    back_A = -p.hinge_a - p.half
    back_B = p.hinge_a - p.half
    out["depths"] = dict(deepest_sweep=w_min, back_face_A=back_A, back_face_B=back_B, tip_centre_retracted=w_ret)
    px = Pixel(p)
    out["pixel"] = dict(mass_g=px.m, com=list(px.com), friction_Nmm=px.tf,
                        hold_Nmm=float(min(abs(px.tg[0]), abs(px.tg[-1]))),  # weaker of the two end states
                        hold_over_friction=float(min(abs(px.tg[0]), abs(px.tg[-1])) / px.tf))
    us = np.round(np.arange(7.5, -7.51, -0.5), 2)
    out["u_grid"] = list(map(float, us))

    # sweep the extended tip height; R = carriage moving right (tip runs to -u), L = moving left
    sweep_tbl = []
    maps = {}
    for top in [-p.half + k for k in (1.0, 2.0, 3.0, 4.0)]:  # tip top height (w) when fully extended
        w_ext = top - p.finger_r
        row = dict(tip_top=top, stroke=w_ext - w_ret)
        for d, dn in ((-1, "R"), (1, "L")):
            for start, sn in ((0.0, "A"), (90.0, "B")):
                m = outcome_map(px, start, w_ext, w_ret, us, d)
                maps[(top, dn, sn)] = m
                row[f"{dn}{sn}"] = summarise(m, sn)
        sweep_tbl.append(row)
        print(f"tip top {top}: stroke {row['stroke']:.2f}  " + "  ".join(
            f"{k}: A{v['to_A']}/B{v['to_B']}/stuck{v['stuck']}" for k, v in row.items() if isinstance(v, dict)))
    out["tip_height_sweep"] = sweep_tbl

    # chosen height: the side-push mechanism works from tip top -3 mm up; -2 mm leaves 1 mm margin
    top = TIP_TOP
    w_ext = top - p.finger_r
    nS = nominal(maps[(top, "L", "A")], us, 90.0)
    nR = nominal(maps[(top, "R", "B")], us, 0.0)
    out["chosen"] = dict(tip_top=top, w_ext=w_ext, w_ret=w_ret, stroke=w_ext - w_ret, set_L=nS, reset_R=nR,
                         set_window=window(maps[(top, "L", "A")], us, 90.0, nS),
                         reset_window=window(maps[(top, "R", "B")], us, 0.0, nR))
    print("chosen tip top", top, "stroke", round(w_ext - w_ret, 2), "set (moving left):", nS, "reset (moving right):", nR)
    print("windows:", out["chosen"]["set_window"], out["chosen"]["reset_window"])

    # idempotence: the set stroke on a pixel already in B, the reset stroke on a pixel already in A
    fS_B = run_stroke(px, 90.0, nS["u_e"], nS["u_r"], w_ext, w_ret)
    fR_A = run_stroke(px, 0.0, nR["u_e"], nR["u_r"], w_ext, w_ret)
    out["idempotent"] = dict(set_on_B=fS_B, reset_on_A=fR_A)
    print("set stroke on a B pixel ->", fS_B, "; reset stroke on an A pixel ->", fR_A)

    # robustness at 1.5x friction
    px15 = Pixel(p, tf_scale=1.5)
    out["at_1.5x_friction"] = dict(
        set=run_stroke(px15, 0.0, nS["u_e"], nS["u_r"], w_ext, w_ret),
        reset=run_stroke(px15, 90.0, nR["u_e"], nR["u_r"], w_ext, w_ret))

    # --- shared actuator: one finger working the gap between row j+1 (hinge u=+pitch) and row j (u=0)
    pitch = p.pitch_u
    gap_mid = p.hinge_a + p.half + p.gap / 2           # centre of the gap above row j, row-j coordinates
    out["gap_centre_u"] = gap_mid
    # Moving right the tip runs from the gap into row j's upper (+u) side: "from the top".
    # Moving left the same tip runs from the gap into row j+1's lower (-u) side: "from below".
    res = {}
    for s0 in (0.0, 90.0):
        for s1 in (0.0, 90.0):
            # moving right: row j sees the tip from u=gap_mid down to gap_mid-span; row j+1 is behind it
            fR0 = run_stroke(px, s0, gap_mid, gap_mid - 5.0, w_ext, w_ret)
            fR1 = run_stroke(px, s1, gap_mid - pitch, gap_mid - pitch - 5.0, w_ext, w_ret)
            # moving left: row j+1 sees the tip from u=gap_mid-pitch up to +5 mm; row j is behind it
            fL1 = run_stroke(px, s1, gap_mid - pitch, gap_mid - pitch + 5.0, w_ext, w_ret)
            fL0 = run_stroke(px, s0, gap_mid, gap_mid + 5.0, w_ext, w_ret)
            res[f"j:{'AB'[s0 == 90]} j+1:{'AB'[s1 == 90]}"] = dict(
                right=dict(row_j=fR0, row_j1=fR1), left=dict(row_j=fL0, row_j1=fL1))
    out["one_finger_one_gap"] = res
    for k, v in res.items():
        print("gap stroke", k, v)

    # retract window when the finger is extended in the gap and the carriage moves on
    def retract_window(start, sgn, target):
        ok = []
        for d in np.arange(0.5, pitch - 1.49, 0.25):
            f = run_stroke(px, start, gap_mid, gap_mid + sgn * d, w_ext, w_ret)
            ok.append((float(d), f))
        good = [d for d, f in ok if f == target]
        return dict(samples=ok, retract_after_du=(min(good), max(good)) if good else None)
    rw_reset = retract_window(90.0, -1, 0.0)            # row j, moving right
    rw_set = retract_window(0.0 + 0, +1, 90.0)          # mirror case is row j+1; evaluate in its own frame below
    rw_set = dict(samples=[], retract_after_du=None)
    ok = []
    for d in np.arange(0.5, pitch - 1.49, 0.25):
        f = run_stroke(px, 0.0, gap_mid - pitch, gap_mid - pitch + d, w_ext, w_ret)
        ok.append((float(d), f))
    good = [d for d, f in ok if f == 90.0]
    rw_set = dict(samples=ok, retract_after_du=(min(good), max(good)) if good else None)
    out["gap_retract_window"] = dict(reset_row_j_moving_right=rw_reset, set_row_j1_moving_left=rw_set)
    print("retract windows (du after the gap centre): reset", rw_reset["retract_after_du"],
          " set", rw_set["retract_after_du"])

    # extension point tolerance: where may the tip come up so that the target row flips
    # and the row the tip is leaving is left alone?
    ext_tol = []
    for d in np.arange(-1.0, 1.01, 0.05):
        ue = gap_mid + d                       # moving right; d > 0 is still under row j+1
        r_j = {sn: run_stroke(px, st, ue, gap_mid - 6.0, w_ext, w_ret) for st, sn in ((0.0, "A"), (90.0, "B"))}
        r_j1 = {sn: run_stroke(px, st, ue - pitch, gap_mid - pitch - 6.0, w_ext, w_ret)
                for st, sn in ((0.0, "A"), (90.0, "B"))}
        ok = r_j["A"] == 0 and r_j["B"] == 0 and r_j1["A"] == 0 and r_j1["B"] == 90
        ext_tol.append(dict(extend_at_du=float(d), row_j=r_j, row_j1=r_j1, ok=bool(ok)))
    good = [e["extend_at_du"] for e in ext_tol if e["ok"]]
    out["reset_extension_tolerance"] = dict(samples=ext_tol, ok_range_du=(min(good), max(good)) if good else None)
    print("reset: tip may come up between", out["reset_extension_tolerance"]["ok_range_du"], "mm (u) from the gap centre")

    v_car = 100.0  # mm/s
    def ms(du):
        return du * SQ2 / v_car * 1e3
    out["timing"] = dict(
        carriage_mm_s=v_car,
        gap_transit_ms=ms(p.gap - 2 * p.finger_r),
        reset_retract_ms=[ms(x) for x in rw_reset["retract_after_du"]] if rw_reset["retract_after_du"] else None,
        set_retract_ms=[ms(x) for x in rw_set["retract_after_du"]] if rw_set["retract_after_du"] else None,
        reset_extend_window_ms=(ms(good[-1] - good[0]) if good else None),
        row_period_ms=ms(pitch))
    print("timing:", out["timing"])

    # --- lattice: which pixels can one finger serve?
    # Along the carriage path s + u = const, so the tip moves along the row as fast as across it.
    # e = where the path crosses the row centre line, measured along s from the pixel centre.
    # The extended stretch (gap centre -> shortest retract + 1 mm) must stay on the pixel, clear of its ends.
    edge = p.length / 2 - p.finger_r - 0.3
    lo_ext = good[0] if good else -0.5
    span_R = (gap_mid + good[-1]) - (gap_mid - rw_reset["retract_after_du"][0] - 1.0)
    span_L = rw_set["retract_after_du"][0] + 1.0 + abs(lo_ext)
    # reset (moving right, u falls from gap_mid+ext to gap_mid-ret): s = e - u
    eR = (-edge + gap_mid + good[-1], edge + (gap_mid - rw_reset["retract_after_du"][0] - 1.0))
    # set (moving left, u rises from -(gap_mid)+... in row frame): tip starts at u = -(pitch - gap_mid)
    u0 = gap_mid - pitch
    eL = (-edge + u0 + rw_set["retract_after_du"][0] + 1.0, edge + u0 - abs(lo_ext))
    both = (max(eR[0], eL[0]), min(eR[1], eL[1]))
    width = both[1] - both[0]
    n_pitch = int(math.floor(width)) + 1  # crossings step by 1 mm per row (see report)
    out["lattice"] = dict(reset_e_range=eR, set_e_range=eL, both_e_range=both,
                          finger_pitch_sqrt2y=n_pitch, finger_pitch_y_mm=n_pitch / SQ2,
                          span_reset_u=span_R, span_set_u=span_L)
    print("lattice:", out["lattice"])

    (ROOT / "analysis" / f"results_actuation{SUFFIX}.json").write_text(json.dumps(out, indent=1, default=float))
    plot(p, bar, maps, top, us, w_ext, w_ret, nS, nR)
    plot_traces(p, px, w_ext, w_ret, gap_mid, rw_set, rw_reset)


def plot(p, bar, maps, top, us, w_ext, w_ret, nS, nR):
    from matplotlib.colors import BoundaryNorm, ListedColormap
    cmap = ListedColormap(["#2f6fb4", "#f2a541", "#d1495b"])
    cmap.set_bad("#f2a541")
    cmap.set_over("#ffffff")
    norm = BoundaryNorm([-0.5, 0.5, 89.5, 90.5], cmap.N)
    fig, axs = plt.subplots(1, 4, figsize=(17, 4.6))
    panels = [(("L", "A"), "Moving LEFT, pixel in A\n(blue A, red B, orange stuck)", nS),
              (("R", "B"), "Moving RIGHT, pixel in B", nR),
              (("R", "A"), "Moving RIGHT, pixel in A", None),
              (("L", "B"), "Moving LEFT, pixel in B", None)]
    ext = [us[-1] - 0.25, us[0] + 0.25, us[-1] - 0.25, us[0] + 0.25]
    for ax, (key, title, nom) in zip(axs, panels):
        m = np.array(maps[(top,) + key], float)
        m = np.where(np.isinf(m), 1e9, m)
        ax.imshow(np.ma.masked_invalid(m)[::-1, ::-1], cmap=cmap, norm=norm, extent=ext, origin="lower",
                  interpolation="nearest")
        ax.set_xlabel("retract at u_r [mm]")
        ax.set_ylabel("extend at u_e [mm]")
        ax.set_title(title, fontsize=9)
        if nom:
            ax.plot(nom["u_r"], nom["u_e"], "kx", ms=10, mew=2)
        ax.axhline(0, color="k", lw=0.4); ax.axvline(0, color="k", lw=0.4)
    fig.suptitle(f"Finger outcome vs extend/retract point (hinge at u=0, tip top {top} mm, "
                 "x = nominal action)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / f"finger_windows{SUFFIX}.png", dpi=130)

    # geometry overview
    fig, ax = plt.subplots(figsize=(11, 5.2))
    secb = section(p)
    from shapely import affinity
    swp = sweep(section(p, with_bore=False))
    for du in (-p.pitch_u, 0, p.pitch_u):
        draw(ax, affinity.translate(swp, du, 0), "#bbbbbb", 0.25)
        draw(ax, pose(secb, 0, du=du), "#2f6fb4", 0.35)
        draw(ax, pose(secb, 90, du=du), "#d1495b", 0.20)
        ax.add_patch(plt.Circle((du, 0), p.wire_d / 2, color="#666", zorder=5))
        if p.pin_d > 0:
            ax.add_patch(plt.Circle(tuple(np.array(p.pin_pos) + [du, 0]), p.pin_d / 2, color="#333", zorder=5))
    for du in (-p.pitch_u, 0):
        draw(ax, affinity.translate(bar, du, 0), "#2f353d", 0.95)
    u = p.hinge_a + p.half + p.gap / 2
    col = "#2a9d8f"
    ax.add_patch(plt.Circle((u, w_ext), p.finger_r, color=col, zorder=6))
    ax.plot([u, u], [w_ext, w_ret - 4], color=col, lw=7, alpha=0.45, solid_capstyle="butt")
    ax.add_patch(plt.Circle((u, w_ret), p.finger_r, fill=False, ec=col, ls="--", zorder=6))
    ax.text(u, w_ret - 4.6, "finger extended in the gap: carriage moving right resets the row below (u=0),\n"
            "moving left sets the row above (u=10). Dashed: retracted.", ha="center", fontsize=8, color="#1d6f66")
    ax.set_aspect("equal")
    ax.set_xlim(-p.pitch_u - p.half - 1, p.pitch_u + p.half + 1); ax.set_ylim(w_ret - 6, p.half + 3.5)
    ax.set_xlabel("u [mm] (across rows; +u = up-left on the display)")
    ax.set_ylabel("w [mm] (+ = towards viewer)")
    ax.set_title("Three rows in section: A (blue), B (red), sweep (grey), front stop bars (dark), fingers")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / f"section_rows_stops_finger{SUFFIX}.png", dpi=130)


def plot_traces(p, px, w_ext, w_ret, gap_mid, rw_set, rw_reset):
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    sec = section(p)
    d_set = float(np.mean(rw_set["retract_after_du"]))
    d_res = float(np.mean(rw_reset["retract_after_du"]))
    cases = ((0.0, gap_mid - p.pitch_u, gap_mid - p.pitch_u + d_set,
              "SET from below: carriage moving left, tip starts in the gap under the row"),
             (90.0, gap_mid, gap_mid - d_res,
              "RESET from the top: carriage moving right, tip starts in the gap above the row"))
    for ax, (start, ue, ur, title) in zip(axs, cases):
        tr = []
        run_stroke(px, start, ue, ur, w_ext, w_ret, trace=tr)
        idx = np.linspace(0, len(tr) - 1, 6).astype(int)
        cm = plt.get_cmap("viridis")
        for k, ii in enumerate(idx):
            u, w, th = tr[ii]
            col = cm(k / (len(idx) - 1))
            draw(ax, pose(sec, th), col, 0.10)
            ax.add_patch(plt.Circle((u, w), p.finger_r, color=col, zorder=6, alpha=0.95))
        ax.plot([t[0] for t in tr], [t[1] for t in tr], "k-", lw=0.8)
        ax.plot(0, 0, "k+")
        ax.set_aspect("equal")
        ax.set_xlim(-p.half - 3, p.half + 3); ax.set_ylim(-p.half - 4.5, p.half + 3)
        ax.set_xlabel("u [mm], row frame (hinge at 0)"); ax.set_ylabel("w [mm]")
        ax.set_title(title, fontsize=9)
        ax.grid(alpha=0.3)
        ax2 = ax.inset_axes([0.70, 0.72, 0.28, 0.25])
        ax2.plot([t[0] for t in tr], [t[2] for t in tr], "-", color="#d1495b")
        ax2.set_xlabel("tip u", fontsize=7); ax2.set_ylabel("θ°", fontsize=7)
        ax2.tick_params(labelsize=6)
    fig.tight_layout()
    fig.savefig(FIG / f"finger_traces{SUFFIX}.png", dpi=130)


if __name__ == "__main__":
    main()
