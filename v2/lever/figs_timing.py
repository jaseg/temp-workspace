import sys, numpy as np
sys.path.insert(0, '..')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from solenoid import *
from geom2 import L0

def fig_solenoid(fn='fig4_solenoid_sim.png'):
    fig, axs = plt.subplots(1, 2, figsize=(13, 4.8))
    cases = [('A 12 V, diode flyback', Drive(), Mech(), '#718096'),
             ('B 12 V, 24 V TVS fast decay', Drive(Vclamp=24), Mech(), '#3182ce'),
             ('C 24 V boost 0.6 A->0.3 A hold, TVS, stiffer spring', Drive(Vs=24, Ilim=0.6, Vclamp=24), Mech(F0=0.8, k=200), '#dd6b20'),
             ('D 36 V boost 0.9 A->0.3 A, TVS, stiffer spring', Drive(Vs=36, Ilim=0.9, Vclamp=36), Mech(F0=0.8, k=200), '#c53030')]
    for name, d, m, col in cases:
        res, meff, sp = simulate(m=m, d=d, t_off_cmd=0.030, T=0.060)
        t, i, xn, F = res.T
        a, st, r, r0 = times(res, 0.030)
        axs[0].plot(t*1e3, xn*m.S_tip*1e3, color=col, label=f'{name}: in {st*1e3:.1f} ms, out {r0*1e3:.1f} ms')
        axs[1].plot(t*1e3, i, color=col)
    axs[0].axvline(30, color='k', ls=':'); axs[0].text(30.5, 0.2, 'coil off', fontsize=8)
    axs[0].set_xlabel('t [ms] (coil on at 0)'); axs[0].set_ylabel('tip depth into the cam zone [mm]')
    axs[0].set_title('Tip stroke 4 mm, lever ratio 2 (plunger 2 mm), 12 V/40 ohm coil (Adafruit 412 / JF-0530B class)', fontsize=9)
    axs[0].legend(fontsize=7.5, loc='center right')
    axs[1].set_xlabel('t [ms]'); axs[1].set_ylabel('coil current [A]')
    axs[1].set_title('Coil current (the dip marks plunger arrival: use it to calibrate)', fontsize=9)
    for a_ in axs: a_.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(fn, dpi=130); plt.close(fig)

def fig_window(fn='fig5_timing_window.png'):
    P = L0.row_dx; v = 0.5
    fig, axs = plt.subplots(2, 1, figsize=(13, 8), gridspec_kw=dict(height_ratios=[1.1, 1]))
    ax = axs[0]
    W = 6.0; d0 = 0.95; t_tr = 7.0; j = 0.1
    seq = [1, 0, 1, 1, 0]
    x0 = 0
    for k, e in enumerate(seq):
        xs = x0 + k*P
        ax.add_patch(Rectangle((xs, -0.2), W, 1.4, fc='#fbd38d' if e else '#edf2f7', ec='#7b341e'))
        ax.text(xs + W/2, 1.3, 'act' if e else 'skip', ha='center', fontsize=8)
        ax.add_patch(Rectangle((xs - d0, -0.2), d0, 1.4, fc='#fed7d7', ec='none', alpha=0.8))
        ax.add_patch(Rectangle((xs + W, -0.2), d0, 1.4, fc='#fed7d7', ec='none', alpha=0.8))
    # finger depth trajectory
    xs_ = np.linspace(-6, len(seq)*P, 2000)
    depth = np.zeros_like(xs_)
    state = 0; trans = []
    for k, e in enumerate(seq):
        if e != state:
            # transition must finish d0 before window start, and start d0 after previous window end
            xend = k*P - d0
            trans.append((xend - v*t_tr*(1+j), xend, e)); state = e
    if state: trans.append((len(seq)*P - P + W + d0, len(seq)*P - P + W + d0 + v*t_tr, 0))
    cur = 0.0
    for i_, x in enumerate(xs_):
        val = 0.0 if not trans or x < trans[0][0] else None
        lvl = 0
        for (a, b, e) in trans:
            if x >= b: lvl = e
            elif a <= x < b: lvl = (x - a)/(b - a) if e else 1 - (x - a)/(b - a); break
        depth[i_] = lvl
    ax.plot(xs_, depth, color='#2b6cb0', lw=2, label='finger depth (0 retracted, 1 engaged)')
    for (a, b, e) in trans:
        ax.annotate('', xy=(b, 0.5), xytext=(a, 0.5), arrowprops=dict(arrowstyle='<->', color='#c53030'))
        ax.text((a + b)/2, 0.58, f'{b-a:.1f} mm\n= v*t*(1+2j)', ha='center', fontsize=7, color='#c53030')
    ax.set_xlim(-8, len(seq)*P); ax.set_ylim(-0.4, 1.7)
    ax.set_xlabel('X of the finger tip relative to the first row crossing [mm]')
    ax.set_yticks([])
    ax.set_title(f'One finger crossing consecutive rows (every {P:.2f} mm = {P/v:.1f} ms at {v} m/s). Yellow: engagement window W = {W:.0f} mm (must be fully in);\n'
                 f'pink: position uncertainty d0 = {d0} mm each side (slack after calibration, Z-wobble, brick tolerance); transitions use t = {t_tr:.0f} ms, jitter j = {int(j*100)}%.\n'
                 'Consecutive "act" rows (2 -> 3) need no transition if the engaged tip clears the brick bodies.', fontsize=9)
    ax.legend(fontsize=8, loc='upper right')
    ax = axs[1]
    Ws = np.linspace(2, 13, 200)
    for name, t, jj, col in [('12 V + diode (~18 ms)', 18, 0.2, '#718096'), ('12 V + TVS (~11 ms)', 11, 0.15, '#3182ce'),
                             ('24 V boost + TVS (~7 ms)', 7, 0.1, '#dd6b20'), ('36 V boost + TVS (~6 ms)', 6, 0.08, '#c53030'),
                             ('latch/escapement, in only (~4 ms)', 4, 0.1, '#38a169')]:
        for d0_, ls in [(0.95, '-'), (1.5, ':')]:
            vmax = np.clip(P - Ws - 2*d0_, 0, None)/(t*(1+2*jj))
            ax.plot(Ws, vmax, color=col, ls=ls, label=name if ls == '-' else None)
    ax.axhline(0.5, color='k', lw=1); ax.text(12.0, 0.52, 'target 0.5 m/s', fontsize=8)
    ax.set_xlabel('engagement window W [mm of X]'); ax.set_ylabel('max carriage speed [m/s]')
    ax.set_title('Max speed if every consecutive row may need a state change (solid: calibrated slack, d0=0.95 mm; dotted: raw, d0=1.5 mm)', fontsize=9)
    ax.set_ylim(0, 2); ax.grid(alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(fn, dpi=130); plt.close(fig)

if __name__ == '__main__':
    fig_solenoid(); fig_window()
