import sys, re, math, collections
def parse(fn, cx=125.0, cy=105.0):
    x=y=e=0.0; rel=False; typ=None; m=collections.Counter(); mx=collections.Counter(); my=collections.Counter()
    for ln in open(fn):
        if ln.startswith(';TYPE:'): typ=ln[6:].strip(); continue
        c=ln.split(';')[0].split()
        if not c: continue
        if c[0]=='M83': rel=True
        elif c[0]=='M82': rel=False
        elif c[0]=='G92':
            for t in c[1:]:
                if t[0]=='E': e=float(t[1:])
        elif c[0] in ('G1','G0'):
            d={t[0]:float(t[1:]) for t in c[1:] if t[0] in 'XYZEF'}
            nx,ny=d.get('X',x),d.get('Y',y)
            if 'E' in d:
                de=d['E'] if rel else d['E']-e
                if not rel: e=d['E']
                if de>0 and (nx!=x or ny!=y) and typ:
                    m[typ]+=de; mx[typ]+=de*(x+nx)/2; my[typ]+=de*(y+ny)/2
            x,y=nx,ny
    g=math.pi*0.875**2*1.24e-3
    part={k:v for k,v in m.items() if 'Skirt' not in k and 'Brim' not in k}
    M=sum(part.values()); X=sum(mx[k] for k in part)/M-cx; Y=sum(my[k] for k in part)/M-cy
    return M*g, (X,Y), {k:round(v*g,3) for k,v in m.items()}
for f in sys.argv[1:]:
    M,c,t=parse(f); print(f, round(M,3),'g  CoM',[round(v,3) for v in c]); print('  ',t)
def ext_bbox(fn):
    x=y=0;typ=None;xs=[];ys=[]
    for ln in open(fn):
        if ln.startswith(';TYPE:'): typ=ln[6:].strip(); continue
        c=ln.split(';')[0].split()
        if c and c[0]=='G1':
            d={t[0]:float(t[1:]) for t in c[1:] if t[0] in 'XYE'}
            x,y=d.get('X',x),d.get('Y',y)
            if typ=='External perimeter' and 'E' in d: xs.append(x); ys.append(y)
    return min(xs),max(xs),min(ys),max(ys)
for f in sys.argv[1:]:
    b=ext_bbox(f); cx=b[0]+4.7-0.225; cy=b[2]+4.7-0.225
    M,c,t=parse(f,cx,cy); print('corrected',f,[round(v,2) for v in b],round(M,3),'g CoM',[round(v,3) for v in c])
