import sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.collections import LineCollection
O=100.355
def segs(fn,Z):
    x=y=z=e=0;typ=None;out={}
    for ln in open(fn):
        if ln.startswith(';TYPE:'): typ=ln[6:].strip(); continue
        c=ln.split(';')[0].split()
        if not c: continue
        if c[0]=='G92': e=0
        if c[0]=='G1':
            d={t[0]:float(t[1:]) for t in c[1:] if t[0] in 'XYZE'}
            nx,ny,z=d.get('X',x),d.get('Y',y),d.get('Z',z)
            if 'E' in d:
                de=d['E']-e; e=d['E']
                if abs(z-Z)<0.01 and de>0 and (nx,ny)!=(x,y) and 'Brim' not in typ:
                    out.setdefault(typ,[]).append([(x-O,y-O),(nx-O,ny-O)])
            x,y=nx,ny
    return out
col={'External perimeter':'#d4502a','Perimeter':'#f2b134','Internal infill':'#1240e0','Solid infill':'#8a3fd1','Top solid infill':'#c33','Bridge infill':'#2a9d6f'}
Zs=[3.15,8.15,13.15]
fig,axs=plt.subplots(2,3,figsize=(12,8.4))
for r,(fn,lab) in enumerate((('/tmp/plain.gcode','plain 15 %'),('/tmp/bistable.gcode','with modifiers'))):
    for ax,Z in zip(axs[r],Zs):
        for t,S in segs(fn,Z).items():
            ax.add_collection(LineCollection(S,colors=col.get(t,'k'),lw=2.2 if 'erimeter' in t else 1.4,label=t))
        if r==1:
            ax.add_patch(Rectangle((-2,-4.8),6.8,5.3,fc='#1240e0',alpha=.07,ec='#1240e0',ls='--'))
            ax.add_patch(Rectangle((-4.8,0.5),9.6,4.3,fc='#999',alpha=.07,ec='#666',ls='--'))
        ax.set_xlim(-5,4.5);ax.set_ylim(-5,4.5);ax.set_aspect('equal');ax.set_xticks([]);ax.set_yticks([])
        ax.set_title(f"{lab}, layer at Z {Z:.2f} mm (s = {Z-8:+.1f})",fontsize=9)
axs[0][0].legend(fontsize=7,loc='lower right')
fig.suptitle("PrusaSlicer 2.7.2 tool paths, bed X = u' (B face at right), bed Y = w' (A face at top). "
 "Dashed: 100 % box (blue) and 0 % box (grey)",fontsize=10)
fig.tight_layout(); fig.savefig(sys.argv[1],dpi=110)
