"""Helical drive ridge on the back of the brick, driven by a finger that never enters the row gaps.

Idea
----
The finger (a printed lever tip) stays BEHIND the bricks: its extended top sits just below the
back faces (w = -5 in both rest states), so it touches nothing but a ridge that protrudes behind
the brick. The carriage path runs at 45 deg across the brick: per mm across the row (u) the tip
also moves 1 mm along it (s). A ridge whose angular position twists with s (a shallow helix)
is therefore met at a different angle as the tip advances, and it can be pushed through the full
90 deg. Pushing towards -u (carriage moving right) turns the brick towards A, pushing towards
+u (moving left) turns it towards B, because every contact lies below the hinge.

Which crossing offset e a finger sees decides which stretch of the helix it works on. One finger
column resets (moving right), another sets (moving left), each in its own window of e.

Model: quasi-static, rigid finger (cylinder along w, flat top), the brick turns as far as it has
to in the push direction to clear the tip, and stays where it is left (friction-held).
Neighbours (rows above and below, offset 11 mm along s, and same-row neighbours) are checked in
both rest states.

Writes analysis/results_helix.json and figures/helix_*.png.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict, replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Point, box
from shapely import contains_xy

from geom import Params, section, SQ2

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "figures"
P = replace(Params(), back_r=4.0)  # never-visible back corner (-u,-w) rounded R4: reaches only 5.41 from the hinge, so the body clears the tip (top at -5.6) at every angle
H = P.half
L = P.length
TH = np.round(np.arange(0.0, 90.001, 0.25), 3)
MAX_DTH = 3.0  # deg per 0.05 mm step of the tip (60 deg/mm)


@dataclass
class Ridge:
    phi_mid: float = -135.0  # angular position of the ridge centre line at s = L/2 (brick frame, state A) [deg]
    k: float = 4.0           # twist [deg per mm of s]; > 0: angle grows along +s
    s0: float = 1.0          # ridge extent along the brick
    s1: float = 19.0
    rho_in: float = 4.0      # radial extent (merges into the body)
    rho_out: float = 6.4
    t: float = 1.2           # ridge thickness, tangential [mm]
    phi_lo: float = -178.0   # keep the ridge in the never-visible sector between the -u and -w faces
    phi_hi: float = -92.0
    taper: float = 0.0       # the ridge rises from the body to rho_out over this length at both ends [mm of s]


@dataclass
class Finger:
    r: float = 1.0           # tip radius in the (s, u) plane = half the lever thickness
    w_top: float = -5.6      # extended: top of the tip
    w_ret: float = -7.4      # retracted top: below every ridge
    give: float = 1.2        # how far the spring-loaded / flexing tip can be pushed down [mm]


def body_points(p: Params = P, step=0.2):
    sec = section(p, with_bore=False)
    uu, ww = np.meshgrid(np.arange(-H, H + 1e-9, step), np.arange(-H, H + 1e-9, step))
    m = contains_xy(sec.buffer(1e-6), uu, ww)
    pts = np.column_stack([uu[m], ww[m]])
    bd = np.array(sec.exterior.coords)
    return np.vstack([pts, bd])


def ridge_span(rg: Ridge):
    """s range where the ridge exists (inside the never-visible sector)."""
    a = L / 2 + (rg.phi_lo - rg.phi_mid) / rg.k if rg.k else rg.s0
    b = L / 2 + (rg.phi_hi - rg.phi_mid) / rg.k if rg.k else rg.s1
    a, b = min(a, b), max(a, b)
    return max(a, rg.s0), min(b, rg.s1)


def rho_top(rg: Ridge, s):
    if rg.taper <= 0:
        return rg.rho_out
    a, b = ridge_span(rg)
    f = min(1.0, max(0.0, min(s - a, b - s) / rg.taper))
    base = 5.0  # the faces; the ridge only matters outside them
    return base + (rg.rho_out - base) * f


def ridge_points(rg: Ridge, ds=0.2, dr=0.2):
    """(s, u, w) samples of the ridge in state A (theta = 0), brick frame, s from 0 to L."""
    out = []
    for s in np.arange(rg.s0, rg.s1 + 1e-9, ds):
        phi_d = rg.phi_mid + rg.k * (s - L / 2)
        if not (rg.phi_lo <= phi_d <= rg.phi_hi):
            continue
        phi = math.radians(phi_d)
        for rho in np.arange(rg.rho_in, rho_top(rg, s) + 1e-9, dr):
            dphi = (rg.t / 2) / rho
            for a in np.linspace(phi - dphi, phi + dphi, 3):
                out.append((s, rho * math.cos(a), rho * math.sin(a)))
    return np.array(out)


class Brick:
    """One brick: body section (prism over s in [0, L]) plus a ridge, at hinge (s_c - L/2 .. , u_c)."""

    def __init__(self, ridge: Ridge | None, body=None):
        self.body = body_points() if body is None else body
        self.rp = ridge_points(ridge) if ridge is not None else np.zeros((0, 3))
        # rotated copies for every theta on the grid
        c, s_ = np.cos(np.radians(TH)), np.sin(np.radians(TH))
        self.body_rot = [np.column_stack([ci * self.body[:, 0] - si * self.body[:, 1],
                                          si * self.body[:, 0] + ci * self.body[:, 1]]) for ci, si in zip(c, s_)]
        self.r_rot = [np.column_stack([self.rp[:, 0], ci * self.rp[:, 1] - si * self.rp[:, 2],
                                       si * self.rp[:, 1] + ci * self.rp[:, 2]]) for ci, si in zip(c, s_)]

    def hits(self, i_th, ts, tu, f: Finger, w_top, ds=0.0, du=0.0):
        """Does a tip at (ts, tu) (brick frame once shifted by ds, du) overlap the brick at TH[i_th]?"""
        ts, tu = ts - ds, tu - du
        if -f.r < ts < L + f.r:
            b = self.body_rot[i_th]
            # body is a prism: the tip's half-width in u at the nearest body section
            dd = max(0.0, -ts, ts - L)
            hw = math.sqrt(max(f.r ** 2 - dd ** 2, 0.0))
            if np.any((np.abs(b[:, 0] - tu) < hw) & (b[:, 1] < w_top)):
                return True
        r = self.r_rot[i_th]
        if len(r):
            m = ((r[:, 0] - ts) ** 2 + (r[:, 1] - tu) ** 2 < f.r ** 2) & (r[:, 2] < w_top)
            if m.any():
                return True
        return False


NEIGHBOURS = [(-11.0, P.pitch_u), (11.0, P.pitch_u), (-11.0, -P.pitch_u), (11.0, -P.pitch_u),
              (-22.0, 0.0), (22.0, 0.0)]  # (ds, du) of brick origins relative to the target brick


def s_of(u, e):
    return L / 2 + e - u


def stroke(br: Brick, f: Finger, direction: str, th0: float, e: float, u_from: float, u_to: float, du=0.05):
    """Carriage stroke with the finger up from u_from to u_to. Returns (final theta, jam, trace)."""
    i = int(np.argmin(np.abs(TH - th0)))
    sign = -1 if direction == "right" else +1   # right: u decreases; push turns theta down
    n = int(round(abs(u_to - u_from) / du))
    us = u_from + np.sign(u_to - u_from) * du * np.arange(n + 1)
    trace = []
    step = -1 if direction == "right" else 1
    max_dj = int(round(MAX_DTH / (TH[1] - TH[0])))
    for u in us:
        s = s_of(u, e)
        # the brick can only turn continuously: at most MAX_DTH per step of the tip, in the push
        # direction (a larger jump would mean a part of the brick passing through the tip)
        best = None
        for dj in range(0, max_dj + 1):
            j = i + step * dj
            if j < 0 or j >= len(TH):
                break
            if not br.hits(j, s, u, f, f.w_top):
                best = (j, 0.0)
                break
        if best is None:
            # the compliant tip gives way downwards; the brick (tiny friction) turns as far as it can
            # within the step first, so take the rotation that needs the least give
            for dj in range(0, max_dj + 1):
                j = i + step * dj
                if j < 0 or j >= len(TH):
                    break
                d = 0.05
                while d <= f.give + 1e-9 and br.hits(j, s, u, f, f.w_top - d):
                    d += 0.05
                if d <= f.give + 1e-9 and (best is None or d < best[1] - 1e-9):
                    best = (j, d)
        if best is None:
            trace.append((u, TH[i], True, f.give))
            return TH[i], True, trace
        i = best[0]
        trace.append((u, TH[i], False, best[1]))
    return TH[i], False, trace


def free(br: Brick, f: Finger, u, e, th_self, self_give=0.0):
    """Tip clear of this brick (at th_self, allowing the tip to give way by self_give) and of every
    neighbour in both rest states?"""
    s = s_of(u, e)
    i = int(np.argmin(np.abs(TH - th_self)))
    if br.hits(i, s, u, f, f.w_top - self_give):
        return False
    for ds, dU in NEIGHBOURS:
        for ii in (0, len(TH) - 1):
            if br.hits(ii, s, u, f, f.w_top, ds=ds, du=dU):
                return False
    return True


def analyse_e(br: Brick, f: Finger, e: float, direction: str, span=9.0, du=0.05):
    """For one crossing offset: does the stroke work, and how wide are the extend/retract windows?"""
    th_start, th_goal = (90.0, 0.0) if direction == "right" else (0.0, 90.0)
    sgn = -1 if direction == "right" else 1
    u_a, u_b = -sgn * span, sgn * span
    # full pass with the finger up throughout (neighbours ignored) to find engagement and release
    th, jam, tr = stroke(br, f, direction, th_start, e, u_a, u_b, du)
    moved = [k for k, (u, t, j, d) in enumerate(tr) if abs(t - th_start) > 1e-9]
    if jam or not moved or abs(th - th_goal) > 0.5:
        return dict(e=e, ok=False, final=float(th), jam=bool(jam))
    u_eng = tr[moved[0]][0]
    u_done = next(u for (u, t, j, d) in tr if abs(t - th_goal) < 0.5 + 1e-9)
    # last contact: after this the tip is clear of the brick in its goal state
        # extend window: walk back from engagement while clear (self at start state, neighbours any)
    u = u_eng - sgn * du
    ext = []
    while abs(u - u_a) > 1e-9 and free(br, f, u, e, th_start):
        ext.append(u)
        u -= sgn * du
    # retract window: from the goal point forward while clear (self at goal, neighbours any)
    u = u_done + sgn * du
    ret = []
    while abs(u - u_b) > 1e-9 and free(br, f, u, e, th_goal, self_give=f.give):
        ret.append(u)
        u += sgn * du
    # the stroke must also work with the tip raised at the far end of the extend window
    ok = len(ext) > 0
    if ok:
        th2, jam2, _ = stroke(br, f, direction, th_start, e, ext[-1], u_done + sgn * 0.5, du)
        ok = (not jam2) and abs(th2 - th_goal) < 0.5
    # idempotence: a brick already at the goal sees no contact over the same stretch
    if ok:
        th3, jam3, tr3 = stroke(br, f, direction, th_goal, e, ext[-1] if ext else u_eng,
                                (ret[0] if ret else u_done), du)
        ok = (not jam3) and abs(th3 - th_goal) < 1e-9
    give_used = max(d for (*_, d) in tr)
    ths = np.array([t for (_, t, _, _) in tr])
    max_rate = float(np.max(np.abs(np.diff(ths))) / du) if len(ths) > 1 else 0.0  # deg per mm of u
    return dict(e=e, ok=bool(ok), give_used=float(give_used), max_rate=max_rate, u_engage=float(u_eng), u_done=float(u_done),
                ext_window=[float(ext[-1]), float(ext[0])] if ext else None,
                ext_len=len(ext) * du, ret_len=len(ret) * du,
                ret_window=[float(ret[0]), float(ret[-1])] if ret else None)


def body_cloud(step=0.25):
    sec = section(P, with_bore=False)
    ring = sec.exterior
    n = int(ring.length / 0.2)
    bd = np.array([ring.interpolate(i * ring.length / n).coords[0] for i in range(n)])
    ss = np.arange(0.0, L + 1e-9, step)
    return np.column_stack([np.repeat(ss, len(bd)), np.tile(bd[:, 0], len(ss)), np.tile(bd[:, 1], len(ss))])


def rot3(pts, th):
    c, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
    return np.column_stack([pts[:, 0], c * pts[:, 1] - s_ * pts[:, 2], s_ * pts[:, 1] + c * pts[:, 2]])


def clearance3d(rg: Ridge):
    """Smallest distance between this brick's ridge, swept through the flip, and every neighbour
    (body and ridge) in either rest state. Neighbour rows sit at u = +-12 with a +-11 mm s offset."""
    from scipy.spatial import cKDTree
    rp = ridge_points(rg)
    if not len(rp):
        return float("inf")
    sweep = np.vstack([rot3(rp, t) for t in range(0, 91, 2)])
    body = body_cloud()
    best = float("inf")
    for ds, dU in NEIGHBOURS:
        for th in (0.0, 90.0):
            nb = np.vstack([rot3(body, th), rot3(rp, th)]) + np.array([ds, dU, 0.0])
            d, _ = cKDTree(nb).query(sweep, k=1, distance_upper_bound=3.0)
            best = min(best, float(d.min()))
    return best


def evaluate_design(rg: Ridge, f: Finger, es=np.arange(-8.0, 8.01, 1.0)):
    br = Brick(rg)
    R = {float(e): analyse_e(br, f, e, "right") for e in es}
    S = {float(e): analyse_e(br, f, e, "left") for e in es}
    both = [e for e in R if R[e]["ok"] and S[e]["ok"]]
    # longest run of consecutive e (1 mm steps) where one finger can both set and reset
    run, cur = [], []
    for e in sorted(both):
        cur = cur + [e] if cur and abs(e - cur[-1] - 1) < 1e-9 else [e]
        run = cur if len(cur) > len(run) else run
    w = dict(e_run=run, n=len(run))
    if run:
        sel = [R[e] for e in run] + [S[e] for e in run]
        w.update(ext_min=min(r["ext_len"] for r in sel), ret_min=min(r["ret_len"] for r in sel),
                 max_rate=max(r["max_rate"] for r in sel),
                 give_max=max(r["give_used"] for r in sel))
    w["clearance"] = clearance3d(rg)
    return w, R, S


def ridge_mass(rg: Ridge, p: Params = P, ds=0.1):
    """Mass [g] and centroid (u, w) in state A of the ridge material outside the brick body (printed solid)."""
    from shapely.geometry import Polygon as Poly
    sec = section(p, with_bore=False)
    A = Mu = Mw = 0.0
    for s in np.arange(rg.s0, rg.s1 + 1e-9, ds):
        phi_d = rg.phi_mid + rg.k * (s - L / 2)
        if not (rg.phi_lo <= phi_d <= rg.phi_hi):
            continue
        ph = math.radians(phi_d)
        pts = []
        ro = rho_top(rg, s)
        for rho in np.linspace(rg.rho_in, ro, 8):
            pts.append((rho * math.cos(ph) - rg.t / 2 * math.sin(ph), rho * math.sin(ph) + rg.t / 2 * math.cos(ph)))
        for rho in np.linspace(ro, rg.rho_in, 8):
            pts.append((rho * math.cos(ph) + rg.t / 2 * math.sin(ph), rho * math.sin(ph) - rg.t / 2 * math.cos(ph)))
        extra = Poly(pts).difference(sec)
        if extra.is_empty:
            continue
        A += extra.area * ds
        Mu += extra.area * ds * extra.centroid.x
        Mw += extra.area * ds * extra.centroid.y
    m = A * p.rho
    return m, ((Mu / A, Mw / A) if A else (0.0, 0.0))


def bistability_with_ridge(rg: Ridge, cut=False):
    from bistability import best_ballast, mass_props, friction_torque, gravity_torque, BAL_HI, BAL_LO
    pp = replace(P, cut_light=cut, skin_t=0.9) if cut else P
    c_best, r = best_ballast(pp, BAL_HI, BAL_LO)
    m0, com0 = r["mass_g"], np.array([r["com_u"], r["com_w"]])
    mr, cr = ridge_mass(rg, pp)
    m = m0 + mr
    com = (m0 * com0 + mr * np.array(cr)) / m
    tf = friction_torque(pp, m)
    hold = min(abs(gravity_torque(m, com, 0.0)[0]), abs(gravity_torque(m, com, 90.0)[0]))
    sign_ok = gravity_torque(m, com, 0.0)[0] < 0 < gravity_torque(m, com, 90.0)[0]
    return dict(cut=cut, mass_body_g=m0, ridge_g=mr, ridge_com=list(cr), mass_g=m, com=list(com),
                hold_over_friction=(hold / tf if sign_ok else 0.0), without_ridge=r["hold_over_friction"])


DESIGN = Ridge(phi_mid=-140.0, k=12.0, rho_out=6.6, s0=0.5, s1=19.5)
FINGER = Finger(r=1.5, w_top=-5.6, w_ret=-7.1, give=1.2)


def scan():
    """Coarse design scan (rho_out x twist); k = 0 is a straight rib, the control case."""
    out = []
    f = FINGER
    for rho_out in (6.6, 7.0):
        for k in (0.0, 8.0, 12.0, 16.0, 24.0):
            rg = Ridge(phi_mid=-140.0, k=k, rho_out=rho_out, s0=0.5, s1=19.5)
            w, _, _ = evaluate_design(rg, replace(f, w_ret=-rho_out - 0.5), es=np.arange(-6.0, 7.01, 1.0))
            out.append(dict(rho_out=rho_out, k=k, **w))
            print(f"scan rho_out={rho_out} k={k:4.1f}: e={w['e_run']} ext>={w.get('ext_min', 0):.2f}", flush=True)
    return out


def main():
    rg, f = DESIGN, FINGER
    br = Brick(rg)
    res = dict(ridge=asdict(rg), finger=asdict(f))
    res["scan"] = scan()
    # finger thickness and tip-height tolerance
    res["finger_thickness"] = []
    for r in (0.5, 1.0, 1.5, 2.0):
        w, _, _ = evaluate_design(rg, replace(f, r=r))
        res["finger_thickness"].append(dict(thickness=2 * r, **w))
        print(f"finger {2 * r:.1f} mm: e={w['e_run']} ext>={w.get('ext_min', 0):.2f} ret>={w.get('ret_min', 0):.2f}")
    res["tip_height"] = []
    for wt in (-5.45, -5.6, -5.75, -5.9):
        w, _, _ = evaluate_design(rg, replace(f, w_top=wt))
        res["tip_height"].append(dict(w_top=wt, **w))
        print(f"tip top {wt}: e={w['e_run']}")
    w, R, S = evaluate_design(rg, f)
    res["nominal"] = w
    res["per_e"] = dict(reset=R, set=S)
    sets = [set(t["e_run"]) for t in res["tip_height"] if -5.75 <= t["w_top"] <= -5.45]
    robust = sorted(set.intersection(*sets))
    res["robust_e"] = robust
    v = 100.0
    ext, ret = w["ext_min"], w["ret_min"]
    res["timing_100mm_s"] = dict(extend_window_ms=ext * SQ2 / v * 1e3, retract_window_ms=ret * SQ2 / v * 1e3,
                                 old_extend_window_ms=1.15 * SQ2 / v * 1e3)
    res["stroke"] = dict(extended_top=f.w_top, retracted_top=f.w_ret, stroke=f.w_top - f.w_ret, give=f.give)
    res["pitch"] = dict(nominal_mm=len(w["e_run"]) / SQ2, robust_mm=len(robust) / SQ2)
    res["bistability"] = [bistability_with_ridge(rg, c) for c in (False, True)]
    print("bistability:", res["bistability"])
    res["clearance_to_neighbours"] = w["clearance"]
    print(json.dumps({k: res[k] for k in ("nominal", "robust_e", "timing_100mm_s", "stroke", "pitch")}, indent=1,
                     default=float))
    (ROOT / "analysis" / "results_helix.json").write_text(json.dumps(res, indent=1, default=float))
    plot(br, rg, f, R, S, res)


def plot(br, rg, f, R, S, res):
    fig = plt.figure(figsize=(16, 9.5))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1])
    # (a) the ridge seen along the wire, state A and B, with the finger's height band
    sec = section(P, with_bore=False)
    for col, th, ttl in ((0, 0.0, "state A (0 deg)"), (1, 90.0, "state B (90 deg)")):
        ax = fig.add_subplot(gs[0, col])
        from shapely import affinity
        q = affinity.rotate(sec, th, origin=(0, 0))
        x, y = q.exterior.xy
        ax.fill(x, y, color="#e6e3da", ec="#555")
        rp = rot3(ridge_points(rg), th)
        sc = ax.scatter(rp[:, 1], rp[:, 2], c=rp[:, 0], s=2, cmap="viridis")
        ax.axhspan(f.w_top - 3, f.w_top, color="#2a9d8f", alpha=0.15)
        ax.axhline(f.w_top, color="#2a9d8f", lw=1)
        ax.text(-7.8, f.w_top - 0.6, "finger tip zone (extended)", color="#1f7a6f", fontsize=8)
        ax.axhline(f.w_ret, color="#2a9d8f", lw=0.8, ls=":")
        ax.text(-7.8, f.w_ret - 0.6, "retracted", color="#1f7a6f", fontsize=8)
        ax.add_patch(plt.Circle((0, 0), 0.75, color="#999"))
        ax.set_xlim(-8, 8); ax.set_ylim(-9, 6.5); ax.set_aspect("equal")
        ax.set_xlabel("u [mm]"); ax.set_ylabel("w [mm]")
        ax.set_title(f"Section along the wire, {ttl}\nridge coloured by position s along the brick", fontsize=10)
        if col == 1:
            fig.colorbar(sc, ax=ax, label="s [mm]", shrink=0.8)
    # (b) top view: ridge footprint in (s, u) for state B, with finger paths
    ax = fig.add_subplot(gs[0, 2])
    for th, cl, lab in ((90.0, "#d1495b", "ridge, state B"), (0.0, "#3b6fb6", "ridge, state A")):
        rp = rot3(ridge_points(rg), th)
        m = rp[:, 2] < f.w_top
        ax.scatter(rp[m, 0], rp[m, 1], s=2, color=cl, label=lab + " (below tip top)")
    ax.add_patch(plt.Rectangle((0, -H), L, 2 * H, fill=False, ec="#555"))
    for e in res["nominal"]["e_run"]:
        uu = np.array([-9, 9])
        ax.plot(s_of(uu, e), uu, color="#2a9d8f", lw=0.6, alpha=0.6)
    ax.set_xlim(-4, 24); ax.set_ylim(-9, 9); ax.set_aspect("equal")
    ax.set_xlabel("s along the wire [mm]"); ax.set_ylabel("u [mm]")
    ax.set_title("Seen from behind: what the tip can touch.\nTeal: finger paths for every working crossing offset e",
                 fontsize=10)
    ax.legend(fontsize=7, loc="upper right")
    # (c) brick angle along the stroke, reset and set, for every working e
    for col, (D, direction, th0, ttl) in enumerate(((R, "right", 90.0, "Reset, carriage moving right"),
                                                     (S, "left", 0.0, "Set, carriage moving left"))):
        ax = fig.add_subplot(gs[1, col])
        for e in res["nominal"]["e_run"]:
            _, _, tr = stroke(br, f, direction, th0, e, 9.0 if direction == "right" else -9.0,
                              -9.0 if direction == "right" else 9.0)
            uu = np.array([t[0] for t in tr]); tt = np.array([t[1] for t in tr])
            ax.plot(uu, tt, lw=1, label=f"e={e:+.0f}")
            r = D[e]
            if r.get("ext_window"):
                ax.plot(r["ext_window"], [th0 + (3 if th0 == 0 else -3)] * 2, lw=3, alpha=0.3, color="k")
        ax.set_xlabel("tip position u [mm]  (carriage travel = du * sqrt2)")
        ax.set_ylabel("brick angle [deg]")
        ax.set_xlim(9, -9) if direction == "right" else ax.set_xlim(-9, 9)
        ax.set_title(ttl + "\ngrey bars: where the finger may be raised", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, ncol=2)
    # (d) finger thickness
    ax = fig.add_subplot(gs[1, 2])
    ft = res["finger_thickness"]
    th = [x["thickness"] for x in ft]
    ax.bar(np.array(th) - 0.12, [x.get("ext_min", 0) * SQ2 for x in ft], width=0.24, label="extend window", color="#2a9d8f")
    ax.bar(np.array(th) + 0.12, [x["n"] for x in ft], width=0.24, label="working e range (mm)", color="#edae49")
    ax.axhline(1.15 * SQ2, color="#d1495b", ls="--", lw=1)
    ax.text(1.6, 1.15 * SQ2 + 0.2, "extend window of the gap-entry pin today", color="#d1495b", fontsize=8)
    ax.set_xlabel("finger (lever tip) thickness [mm]")
    ax.set_ylabel("mm of carriage travel / mm of e")
    ax.set_title("Thicker fingers are fine: the tip never enters a gap", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(FIG / "helix_drive.png", dpi=120)


if __name__ == "__main__":
    main()
