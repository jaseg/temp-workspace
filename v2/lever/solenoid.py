"""Lumped model of a small open-frame push-pull solenoid (JF-0530B / Adafruit 412 class) driving the lever.
Electrical:  dlam/dt = V - R i,  lam = L(g) i,  L(g) = Lmin + dL*g0/(g+g0)    (g = air gap, seated at g=gmin)
Force:       F = 1/2 i^2 |dL/dg| = 1/2 i^2 dL g0/(g+g0)^2, capped at Fsat (iron saturation)
Calibration: Adafruit 412 (12 V, 40 ohm, 0.3 A): 0.5 N at 5.5 mm, ~5 N when seated  -> g0 = 2 mm, dL = 0.31 H.
Mechanics:   m_eff = m_plunger + I_lever/r_s^2;  return spring k, preload F0 (at the plunger); friction Ff;
             hard stops at both ends (inelastic).  Plunger travel sp = S_tip / R  (R = r_t/r_s lever ratio).
All of it is an estimate: measure t_on/t_off on the real part (a photo-gate or a scope on the coil current: the
cusp in i(t) marks plunger arrival) before freezing the timing table."""
import numpy as np
from dataclasses import dataclass, replace

@dataclass
class Sol:
    R: float = 40.0          # ohm (12 V coil)
    Lmin: float = 0.030      # H
    dL: float = 0.31         # H
    g0: float = 2.0e-3       # m
    gmin: float = 0.1e-3     # residual gap when seated
    Fsat: float = 6.0        # N
    mp: float = 4.0e-3       # kg plunger (6 mm steel plunger ~ 3-6 g)

@dataclass
class Mech:
    S_tip: float = 4.0e-3    # m tip stroke
    ratio: float = 2.0       # r_t / r_s
    I_lev: float = 6e-7      # kg m^2 lever + finger about pivot (PLA, ~1 g, r_t 40 mm)
    r_t: float = 40e-3
    k: float = 100.0         # N/m spring at plunger
    F0: float = 0.35         # N spring preload at plunger (retracted end)
    Ff: float = 0.05         # N friction at plunger

@dataclass
class Drive:
    Vs: float = 12.0         # supply
    Ilim: float = 10.0       # chopper current limit during pull-in (A); 10 = none
    Ihold: float = 0.3
    t_boost: float = 0.012   # s at Ilim before dropping to Ihold
    Vclamp: float = 0.7      # flyback: 0.7 = plain diode, e.g. 24 = zener/TVS fast decay

def L(g, s): return s.Lmin + s.dL*s.g0/(g + s.g0)
def dLdg(g, s): return -s.dL*s.g0/(g + s.g0)**2

def simulate(s=Sol(), m=Mech(), d=Drive(), t_off_cmd=0.040, T=0.080, dt=2e-6):
    sp = m.S_tip/m.ratio
    r_s = m.r_t/m.ratio
    meff = s.mp + m.I_lev/r_s**2
    x, v, lam = 0.0, 0.0, 0.0      # x: plunger travel from retracted (0) to seated (sp)
    out = []
    t = 0.0
    while t < T:
        g = sp - x + s.gmin
        i = lam/L(g, s)
        on = t < t_off_cmd
        if on:
            Ilim = d.Ilim if t < d.t_boost else d.Ihold
            V = d.Vs if i < Ilim else s.R*i  # chopper holds the current
            if i >= Ilim: V = min(d.Vs, s.R*Ilim)
        else:
            V = -d.Vclamp if i > 1e-6 else 0.0
            if i <= 1e-6: lam = 0.0
        lam += (V - s.R*i)*dt
        lam = max(lam, 0.0)
        Fm = min(0.5*i*i*abs(dLdg(g, s)), s.Fsat)
        Fs = m.F0 + m.k*x
        Fnet = Fm - Fs
        if abs(v) > 1e-9: Fnet -= np.sign(v)*m.Ff
        elif abs(Fnet) < m.Ff: Fnet = 0.0
        else: Fnet -= np.sign(Fnet)*m.Ff
        v += Fnet/meff*dt
        x += v*dt
        if x >= sp: x, v = sp, min(v, 0.0) if Fnet < 0 else 0.0
        if x <= 0: x, v = 0.0, max(v, 0.0) if Fnet > 0 else 0.0
        out.append((t, i, x/sp, Fm))
        t += dt
    return np.array(out), meff, sp

def times(res, t_off_cmd, frac_on=0.9, frac_off=0.1):
    t, i, xn, F = res.T
    a = t[np.argmax(xn >= frac_on)] if (xn >= frac_on).any() else np.nan
    st = t[np.argmax(xn >= 0.999)] if (xn >= 0.999).any() else np.nan
    after = t >= t_off_cmd
    idx = np.where(after & (xn <= frac_off))[0]
    r = t[idx[0]] - t_off_cmd if len(idx) else np.nan
    idx0 = np.where(after & (xn <= 0.001))[0]
    r0 = t[idx0[0]] - t_off_cmd if len(idx0) else np.nan
    return a, st, r, r0
