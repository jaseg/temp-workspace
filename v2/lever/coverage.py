"""Finger vertical pitch vs per-finger capture length c (along s, at a brick end).
A finger at height Zf runs along a horizontal line; it can act on a brick end if its crossing of that row lies
within +-c/2 (along s) of the end's capture centre. Ends: top end s=+8, bottom end s=-8 relative to brick centre
(capture centre assumed at the end face; the cam agent may shift it, which only shifts phases).
Case 'one': only one end per brick carries a cam.  Case 'both': both ends do, either can be used."""
import sys, numpy as np
sys.path.insert(0, '..')
from geom2 import L0, SQ2

def end_Z(j, i, side):
    s = i*L0.pitch_s + (L0.pitch_s/2)*(j % 2) + side*L0.length/2
    return (s + j*L0.pitch_u)/SQ2

# bricks over a big patch
ends = []
for j in range(-40, 40):
    for i in range(-40, 40):
        zt, zb = end_Z(j, i, +1), end_Z(j, i, -1)
        if 0 < zt < 300: ends.append((zt, zb))
ends = np.array(ends)

def covered(p, c, case, phase):
    w = c/(2*SQ2)                      # half band in Z
    def near(z):
        k = np.round((z - phase)/p)
        return np.abs(z - (phase + k*p)) <= w + 1e-9
    ok = near(ends[:, 0])
    if case == 'both': ok |= near(ends[:, 1])
    return ok.all()

def pmax(c, case):
    best = (0, None)
    for p in np.arange(0.5, 30, 0.01):
        # need some phase that works (fingers can be placed freely)
        phs = np.linspace(0, p, 40, endpoint=False)
        if any(covered(p, c, case, ph) for ph in phs):
            best = (p, next(ph for ph in phs if covered(p, c, case, ph)))
    return best

if __name__ == '__main__':
    print(" c[mm]  pitch(one end)  pitch(both ends)   fingers/100mm height (one/both)")
    for c in [2, 3, 4, 5, 6, 7, 8, 9]:
        p1, _ = pmax(c, 'one'); p2, ph = pmax(c, 'both')
        print(f"{c:5.1f}   {p1:6.2f}          {p2:6.2f}            {100/p1:5.1f} / {100/p2:5.1f}")
