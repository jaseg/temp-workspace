"""Checks for the printable end cam in the one-piece wedge (cam3.py): guidance play along the stroke with finger tolerances, face-on visibility,
envelope/clearances, mass, drive force and timing at 0.5 m/s. Writes results.json.

Run: /root/venv/bin/python v2/endcam3/analysis.py
"""
from __future__ import annotations

import json
import math

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

from shapely.geometry import box

from cam3 import HERE, HOLE, LEN, PP, SQ2, Sample, _table, dtheta_set, mass_props, outline, rot, section, strip, theta_set

DS = 0.1
V = 500.0          # carriage speed, mm/s
_cache = {}


def sec(s):
    k = round(s, 3)
    if k not in _cache:
        _cache[k] = section(k)
    return _cache[k]


def pin_hits(u, th, dz=0.0, w_tip=PP.w_t, area_tol=2e-3):
    """Does the nominal pin (radius r_pin) at finger position u, height offset dz and tip depth w_tip intersect the
    brick when the brick is at angle th?"""
    sm = Sample(u, th)
    s0 = PP.e_t - u + dz / SQ2
    for s in np.arange(math.floor((s0 - PP.r_pin) / DS) * DS, s0 + PP.r_pin + DS, DS):
        if abs(s) > LEN / 2:
            continue
        ds = s - s0
        if abs(ds) >= PP.r_pin:
            continue
        h = math.sqrt(PP.r_pin ** 2 - ds ** 2)
        uc = u + dz / SQ2
        g = strip(sm, (uc - h, uc + h), w_tip)
        if g.intersection(sec(s)).area > area_tol * DS:
            return True
    return False


def play(u, th0, dz=0.0, w_tip=PP.w_t, lim=25.0, step=0.25):
    """Free rotation of the brick about the law angle th0 (deg): (minus, plus), each capped at lim and at the stops."""
    out = []
    for sgn in (-1, 1):
        d = 0.0
        while d < lim:
            t = th0 + math.radians(sgn * (d + step))
            if t < -1e-9 or t > math.pi / 2 + 1e-9:   # stop bars
                break
            if pin_hits(u, t, dz, w_tip):
                break
            d += step
        out.append(d)
    return tuple(out)


def guidance():
    us = np.round(np.arange(-5.0, 4.01, 0.25), 3)
    res = {}
    for case, thf in (("set_from_A", lambda u: float(theta_set(u))), ("set_from_B", lambda u: math.pi / 2)):
        rows = []
        for u in us:
            th = thf(u)
            # nominal pin must be clear at the law angle
            clear = {}
            for dz in (-PP.tz, 0.0, PP.tz):
                for wt in (PP.w_t - PP.dy, PP.w_t, PP.w_t + PP.dy):
                    clear[(dz, wt)] = not pin_hits(u, th, dz, wt)
            pm = play(u, th)
            rows.append(dict(u=float(u), theta_deg=math.degrees(th), clear_all_tol=all(clear.values()),
                             n_blocked=int(sum(not v for v in clear.values())), play_minus=pm[0], play_plus=pm[1]))
        res[case] = rows
    return res


def visibility():
    """Front-most surface (row w) across the face for states A and B, with and without the cam: max change."""
    worst = 0.0
    for s in np.arange(-7.95, 8.0, 0.1):
        a = sec(s)
        b = outline(PP).difference(HOLE)
        for th in (0.0, math.pi / 2):
            from shapely import affinity
            ga = affinity.rotate(a, math.degrees(th), origin=(0, 0))
            gb = affinity.rotate(b, math.degrees(th), origin=(0, 0))
            for uu in np.arange(-4.4, 4.41, 0.05):
                from shapely.geometry import LineString
                ln = LineString([(uu, -10), (uu, 10)])
                fa, fb = ga.intersection(ln), gb.intersection(ln)
                ya = fa.bounds[3] if not fa.is_empty else None
                yb = fb.bounds[3] if not fb.is_empty else None
                if yb is not None and yb > 0.5:        # within 3.5 mm of the face plane (deeper is in the gap shadow)
                    d = abs((ya if ya is not None else -10) - yb)
                    worst = max(worst, d)
    return worst


def envelope():
    """Largest |u_row| any brick point reaches over the flip, and how far back (row -w) the brick reaches mid-flip."""
    umax = 0.0; back_mid = 0.0; back_rest = 0.0
    for s in np.arange(-7.95, 8.0, 0.25):
        g = sec(s)
        if g.is_empty:
            continue
        pts = np.vstack([np.array(gg.exterior.coords) for gg in getattr(g, "geoms", [g])])
        for th in np.radians(np.arange(0, 90.1, 2.5)):
            q = rot(pts, th)
            umax = max(umax, np.abs(q[:, 0]).max())
            back_mid = max(back_mid, -q[:, 1].min())
        for th in (0.0, math.pi / 2):
            back_rest = max(back_rest, -rot(pts, th)[:, 1].min())
    return dict(max_abs_u_row=umax, max_back_reach_any_angle=back_mid, max_back_reach_at_rest=back_rest)


def drive(J_gmm2):
    """Turn at carriage speed V on the capped-slope law: duration, peak angular speed and acceleration, torque and
    pin forces."""
    du = PP.u_b - PP.u_a                     # mm of row u
    dx = du * SQ2                            # mm of carriage travel
    vu = V / SQ2                             # mm of u per s
    T = dx / V
    x, th, d = _table(PP)
    dd = np.gradient(d, x)                   # rad / mm^2
    w_pk = d.max() * vu
    a_pk = np.abs(dd).max() * vu ** 2
    J = J_gmm2 * 1e-9
    tau = J * a_pk
    arm = -PP.w_t * 1e-3
    Fu = tau / arm
    k = -PP.w_t * d.max()
    Fs = abs(1 - k) * Fu
    return dict(turn_u_mm=du, turn_x_mm=dx, turn_ms=T * 1e3, omega_peak_rad_s=w_pk, alpha_peak_rad_s2=a_pk,
                torque_peak_mNm=tau * 1e3, F_u_peak_N=Fu, F_s_peak_N=Fs, F_total_peak_N=math.hypot(Fu, Fs),
                pressure_angle_at_peak_deg=math.degrees(math.acos(k / (SQ2 * math.hypot(1 - k, 1)))))


def overhang(ds=0.05):
    """Print standing on either end (layers square to s, ds thick): material in a layer that is not within ds
    (45 deg) of the layer below. Returns, per build direction, the unsupported area summed over layers and the worst
    single layer, plus the analytic worst groove wall angle from the law."""
    ss = np.round(np.arange(-LEN / 2 + ds / 2, LEN / 2, ds), 4)
    res = {}
    for name, order in (("top_end_on_bed", ss[::-1]), ("bottom_end_on_bed", ss)):
        tot = 0.0; worst = (0.0, None)
        prev = None
        for s in order:
            g = section(s)
            if prev is not None:
                un = g.difference(prev.buffer(ds * 1.0 + 1e-3, join_style=1))
                a = un.area
                tot += a * ds
                if a > worst[0]:
                    worst = (a, float(s), [round(v, 2) for v in un.centroid.coords[0]])
            prev = g
        res[name] = dict(unsupported_mm3=tot, worst_layer=worst)
    wmax = max(-PP.w_t + PP.dy, PP.r_env)      # deepest wall point (row w) the pin can cut
    x, th, d = _table(PP)
    vb = np.concatenate([1 + d * (-wmax), 1 + d * (PP.w_floor)])
    res["law_worst_wall_deg"] = math.degrees(math.atan(np.abs(vb).max()))
    res["law_thd_max"] = float(d.max())
    return res


def timing():
    """Windows (in carriage travel and ms at V) for one finger between two successive rows (row u pitch 10)."""
    # -X pass, SET finger, u increasing. Row j: entry line until u_a, turn [u_a, u_b], then the bypass line.
    # Extend for row j: may start once the previous row's turn is over (u_prev > u_b, i.e. u > u_b - 10) and must
    # be done (tip at nominal depth) at u_a - margin_engage.
    eng = 0.5                                  # mm of u before the turn starts at which the pin must be seated
    ext = (PP.u_a - eng) - (PP.u_b - 10.0)
    # Retract after row j: from u_b (turn done, brick at its stop + detent) until the next row's entry line could
    # catch an A brick: next row's u = u - 10 reaches u_a - (r_pin + c) ... (pin must be out of the groove before the
    # next row's turn starts)
    ret = (10.0 + PP.u_a - eng) - PP.u_b
    f = lambda du: dict(u_mm=du, x_mm=du * SQ2, ms=du * SQ2 / V * 1e3)
    return dict(row_period_ms=10 * SQ2 / V * 1e3, extend_window=f(ext), retract_window=f(ret),
                lever_engage_ms_24V=6.5, lever_release_ms_24V=6.9, lever_engage_ms_12V=10.4, lever_release_ms_12V=18.3)


# slicer modifiers (box regions with their own infill) that move the CoM off the diagonal into the (+u', -w') quadrant
MODS = {"corner_100": [(box(1.0, -4.8, 4.8, -1.0), 1.0)],
        "quadrants_100_0": [(box(0.0, -4.8, 4.8, 0.0), 1.0), (box(-4.8, 0.0, 0.0, 4.8), 0.0)]}


def main():
    mp = mass_props()
    res = dict(params={k: getattr(PP, k) for k in PP.__dataclass_fields__})
    res["derived"] = dict(R=PP.R, w_floor=PP.w_floor, turn_len=PP.turn_len, u_a=PP.u_a, u_b=PP.u_b, e_t=PP.e_t,
                          outline_area=outline(PP).area)
    res["mass"] = mp
    res["mass_solid"] = mass_props(solid=True)
    res["mass_modifiers"] = {k: mass_props(dense=v) for k, v in MODS.items()}
    W = mp["m_g"] * 1e-3 * 9.81 / SQ2
    hold = lambda m: dict(A=-m["com_uw"][1] * m["m_g"] * 1e-3 * 9.81 / SQ2, B=m["com_uw"][0] * m["m_g"] * 1e-3 * 9.81 / SQ2)
    res["gravity_hold_Nmm"] = dict(uniform=hold(mp), **{k: hold(m) for k, m in res["mass_modifiers"].items()})
    res["drive"] = drive(res["mass_modifiers"]["quadrants_100_0"]["J_gmm2"])
    res["timing"] = timing()
    res["envelope"] = envelope()
    res["overhang"] = overhang()
    res["face_change_mm"] = visibility()
    res["guidance"] = guidance()
    (HERE / "results.json").write_text(json.dumps(res, indent=1, default=float))
    g = res["guidance"]
    for k, rows in g.items():
        print(k)
        for r in rows:
            print(f"  u {r['u']:5.2f} th {r['theta_deg']:5.1f} clear {r['clear_all_tol']!s:5} blk {r['n_blocked']} "
                  f"play -{r['play_minus']:.2f} +{r['play_plus']:.2f}")
    for k in ("derived", "mass", "mass_solid", "mass_modifiers", "gravity_hold_Nmm", "drive", "timing", "envelope", "overhang", "face_change_mm"):
        print(k, res[k])


if __name__ == "__main__":
    main()
