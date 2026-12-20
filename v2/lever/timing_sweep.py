import numpy as np
from dataclasses import replace
from solenoid import *

cases = {
 'A 12V plain, diode':            Drive(),
 'B 12V plain, 24V TVS':          Drive(Vclamp=24),
 'C 24V boost 0.6A->0.3A, TVS':   Drive(Vs=24, Ilim=0.6, Vclamp=24),
 'D 36V boost 0.9A->0.3A, TVS':   Drive(Vs=36, Ilim=0.9, Vclamp=36),
}
springs = {'soft (0.35N+0.1N/mm)': (0.35, 100.0), 'stiff (0.8N+0.2N/mm)': (0.8, 200.0)}
print("tip stroke 4 mm; times: t90_on / t_seat / t90_off(to 10%) / t_off_full  [ms]")
for sname, (F0, k) in springs.items():
    for R in [1.0, 1.5, 2.0, 3.0]:
        m = Mech(ratio=R, F0=F0, k=k)
        for cname, d in cases.items():
            res, meff, sp = simulate(m=m, d=d)
            a, st, r, r0 = times(res, 0.040)
            print(f"{sname:22s} R={R:3.1f} sp={sp*1e3:3.1f}mm meff={meff*1e3:4.1f}g  {cname:30s} "
                  f"{a*1e3:5.1f} / {st*1e3:5.1f} / {r*1e3:5.1f} / {r0*1e3:5.1f}")
