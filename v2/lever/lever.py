"""Lever finger: geometry, stacking, stiffness, timing budget.  Frames: geom2 (X travel, Y to the back/carriage, Z up).
Run: /root/venv/bin/python lever.py   -> prints tables, writes nothing (figures in figs.py)."""
import sys, math, numpy as np
sys.path.insert(0, '..')
from geom2 import L0, SQ2
from dataclasses import dataclass

@dataclass
class LeverP:
    # depths (Y, mm).  Y_body: swept back of the half-brick bodies (rounded corner reach 4.75); Y_cam: swept back of the
    # cam features (from the cam agent, placeholder); c_r: retracted clearance (1.0 + 0.3 Y-wobble)
    Y_body: float = 4.75
    Y_cam: float = 8.0
    c_r: float = 1.3
    S: float = 4.0            # tip stroke in Y
    L_f: float = 4.0          # finger: tip to arm front face
    b: float = 5.0            # arm width (Y)
    r_t: float = 40.0         # pivot -> tip (X)
    R: float = 2.0            # lever ratio r_t / r_s
    @property
    def Y_r(self): return self.Y_cam + self.c_r                      # retracted tip
    @property
    def Y_e(self): return self.Y_r - self.S                          # engaged tip
    @property
    def d(self): return self.L_f + self.b/2                          # tip offset (Y) from pivot line
    @property
    def r_s(self): return self.r_t/self.R
    def tip(self, frac):
        """tip XY relative to pivot for stroke fraction frac (0 retracted, 1 engaged); lever turns about +Z."""
        phi0 = 0.0
        phi = -frac*self.S/self.r_t          # small-angle stroke at the tip, clockwise seen from above
        x, y = self.r_t, -self.d
        return np.array([x*math.cos(phi) - y*math.sin(phi), x*math.sin(phi) + y*math.cos(phi)])

def geometry_report(p=LeverP()):
    print("== Lever geometry ==")
    print(f"retracted tip Y_r = {p.Y_r:.2f}, engaged tip Y_e = {p.Y_e:.2f} (stroke {p.S}); body swept back {p.Y_body}, cams {p.Y_cam}")
    print(f"  engaged tip above body envelope by {p.Y_e - p.Y_body:+.2f} mm  (>= +0.3 needed to stay extended across mid-brick crossings)")
    print(f"  arm front face when engaged: {p.Y_e + p.L_f:.2f} (cams {p.Y_cam}): margin {p.Y_e + p.L_f - p.Y_cam:+.2f}")
    t0, t1 = p.tip(0), p.tip(1)
    print(f"  tip moves dX = {t1[0]-t0[0]:+.3f} mm, dY = {t1[1]-t0[1]:+.3f} mm; lever turns {math.degrees(p.S/p.r_t):.2f} deg")
    print(f"  solenoid point at r_s = {p.r_s:.1f} mm, plunger stroke {p.S/p.R:.2f} mm")
    for rt in [30, 40, 50]:
        for d in [4, 6.5, 9]:
            q = LeverP(r_t=rt, L_f=d - 2.5)
            print(f"    r_t={rt} d={d}:  tip dX over stroke = {q.tip(1)[0]-q.tip(0)[0]:+.2f} mm, turn {math.degrees(q.S/rt):.1f} deg")

def stacking_report(h_sol=12.0, gap=1.5, tooth=1.6, clr=0.25):
    print("\n== Stacking vs finger pitch p ==")
    print(" p    cols  lever pitch in group  lever t (overlapping groups)  lever t (X-disjoint groups)")
    for p in [3, 4.25, 5, 6, 7, 8, 9]:
        n = math.ceil((h_sol + gap)/p)
        t_ov = p - tooth - 2*clr
        t_dj = n*p - tooth - 2*clr
        print(f"{p:4.2f}  {n:3d}     {n*p:5.1f}               {t_ov:5.2f}                         {t_dj:5.2f}")

def stiffness_report(F=0.5):
    print(f"\n== Tip deflection under F = {F} N (cantilever from pivot, r_t = 40) ==")
    mats = {'PLA flat (E=2.5GPa)': 2500, 'PETG (2.0GPa)': 2000, 'FR4/G10 (18GPa)': 18000, 'steel (200GPa)': 200000}
    L = 40.0; b = 5.0
    for name, E in mats.items():
        for t in [1.5, 2.5, 3.5, 5.0]:
            Iz = b*t**3/12; kz = 3*E*Iz/L**3
            # Y load: supported at pivot and at solenoid push point r_s=20, overhang a=20
            Iy = t*b**3/12; a = 20; l = 20
            dy = F*a**2*(l + a)/(3*E*Iy)
            print(f"  {name:20s} t={t:3.1f}: Z defl {F/kz:6.3f} mm (k={kz:6.2f} N/mm), Y defl {dy:6.3f} mm")
    # pivot slop
    for hub in [4, 6, 10, 14]:
        print(f"  pivot clearance 0.05 mm over hub {hub} mm -> tip Z play +-{40*0.05/hub/2:.2f} mm (unless tip comb)")

def timing_report():
    P = L0.row_dx
    print(f"\n== Timing: row period {P:.2f} mm ({P/0.5:.1f} ms at 0.5 m/s) ==")
    # per-edge position uncertainty (mm), excluding solenoid jitter (which scales with v*t)
    budgets = {
      'calibrated': dict(slack=0.2, stepper=0.1, zwob=0.3, brick=0.3, arc=0.05),
      'raw':        dict(slack=0.5, stepper=0.1, zwob=0.3, brick=0.3, arc=0.3),
    }
    for k, bud in budgets.items():
        print(f"  {k}: worst-case {sum(bud.values()):.2f} mm, RSS {math.sqrt(sum(v*v for v in bud.values())):.2f} mm  {bud}")
    drives = {'12V+diode (t~18ms, j20%)': (18, 0.2), '12V+TVS (t~11ms, j15%)': (11, 0.15),
              '24V boost+TVS (t~7ms, j10%)': (7, 0.10), '36V boost+TVS (t~6ms, j8%)': (6, 0.08),
              'latch/escapement (t~4ms, j10%)': (4, 0.10)}
    for k in ['calibrated', 'raw']:
        d0 = sum(budgets[k].values())
        print(f"\n  v_max [m/s] (worst-case stack, {k}): gap needed = v*t*(1+2j) + 2*d0, gap = P - W")
        print("  drive                               " + "  ".join(f"W={W:>2}" for W in [3, 4, 6, 8, 10, 12]))
        for name, (t, j) in drives.items():
            row = []
            for W in [3, 4, 6, 8, 10, 12]:
                g = P - W - 2*d0
                row.append(max(g, 0)/(t*(1+2*j)))   # mm/ms = m/s
            print(f"  {name:34s}" + "  ".join(f"{v:5.2f}" for v in row))
    print("\n  free gap at 0.5 m/s vs needed (24V boost, calibrated):")
    d0 = sum(budgets['calibrated'].values())
    for W in [3, 6, 9, 12]:
        need = 0.5*7*1.2 + 2*d0
        print(f"    W={W:2d}: free {P-W:5.2f} mm, need {need:4.2f} mm -> margin {P-W-need:+5.2f} mm")

if __name__ == '__main__':
    geometry_report(); stacking_report(); stiffness_report(); timing_report()
