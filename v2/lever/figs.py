import sys, math, numpy as np
sys.path.insert(0, '..')
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle, FancyArrowPatch
from geom2 import L0, SQ2, E_S, E_U, E_W
from lever import LeverP

P = LeverP()
C_RET, C_ENG = '#2b6cb0', '#dd6b20'
ZF = 8/SQ2   # finger height used in the plan section: row 0 crossing straddles the end gap (s = 4..12)

def clip(poly, a, b, c):
    """keep part of polygon with a*x + b*y <= c (Sutherland-Hodgman, one half-plane)"""
    out = []
    n = len(poly)
    for k in range(n):
        P1, P2 = poly[k], poly[(k+1) % n]
        f1, f2 = a*P1[0]+b*P1[1]-c, a*P2[0]+b*P2[1]-c
        if f1 <= 0: out.append(P1)
        if f1*f2 < 0:
            t = f1/(f1-f2); out.append((P1[0]+t*(P2[0]-P1[0]), P1[1]+t*(P2[1]-P1[1])))
    return out

def brick_slices(Zf, jr=range(-3, 4)):
    """half-brick (state A) sections in the horizontal plane Z=Zf, as XY polygons. Section in (u,w) about the hinge:
    triangle (4,4), (-4,4), (4,-4) (visible faces +w, +u; back cut on the diagonal; wire at the centre)."""
    polys = []
    tri = [(4, 4), (-4, 4), (4, -4)]
    for j in jr:
        uj = j*L0.pitch_u
        for i in range(-3, 4):
            sc = i*L0.pitch_s + 9*(j % 2)
            # u range where the plane cuts this brick: s = sqrt2*Zf - (uj+du) within sc +- 8
            # du in [ sqrt2*Zf - uj - sc - 8 , ... + 16 ] -> clip triangle in (du, w): du >= lo, du <= hi
            lo = SQ2*Zf - uj - sc - 8; hi = lo + 16
            pg = clip(tri, -1, 0, -lo); pg = clip(pg, 1, 0, hi) if pg else pg
            if len(pg) >= 3:
                polys.append([(Zf - SQ2*(uj + du), -w) for du, w in pg])
    return polys

def end_faces_X(Zf, jr=range(-3, 4)):
    xs = []
    for j in jr:
        uj = j*L0.pitch_u
        for i in range(-3, 4):
            sc = i*L0.pitch_s + 9*(j % 2)
            for se in (sc - 8, sc + 8):
                du = SQ2*Zf - uj - se
                if -4 <= du <= 4: xs.append((SQ2*se - Zf, j))
    return xs

def lever_outline(p, frac, Xp, Yp):
    """lever (hub + arm + finger) outline in XY for stroke fraction frac. pivot at (Xp, Yp); arm along +X."""
    hb = 4.0; tipw = 2.4
    pts = []
    # arm + finger polygon (local coords, y=0 on arm centreline)
    arm = [(0, -p.b/2), (p.r_t - tipw/2, -p.b/2), (p.r_t - tipw/2, -p.d + tipw/2)]
    th = np.linspace(math.pi, 2*math.pi, 9)
    arm += [(p.r_t + tipw/2*math.cos(t), -p.d + tipw/2 + tipw/2*math.sin(t)) for t in th]
    arm += [(p.r_t + tipw/2, -p.b/2), (p.r_t + 3, -p.b/2), (p.r_t + 3, p.b/2), (0, p.b/2)]
    th = np.linspace(math.pi/2, 3*math.pi/2, 13)
    arm += [(hb*math.cos(t), hb*math.sin(t)) for t in th]
    phi = -frac*p.S/p.r_t
    c, s = math.cos(phi), math.sin(phi)
    return np.array([(Xp + x*c - y*s, Yp + x*s + y*c) for x, y in arm]), phi

def zigzag(a, b, n=7, w=1.2):
    a, b = np.array(a), np.array(b); d = b - a; L = np.linalg.norm(d); e = d/L; nrm = np.array([-e[1], e[0]])
    pts = [a]
    for k in range(1, 2*n):
        pts.append(a + e*L*k/(2*n) + nrm*w*(1 if k % 2 else -1))
    pts.append(b); return np.array(pts)

def plan_view(fn='fig1_plan_lever.png'):
    fig, ax = plt.subplots(figsize=(13, 8.2))
    # bricks section
    for pg in brick_slices(ZF):
        ax.add_patch(Polygon(pg, closed=True, fc='#d9d9d9', ec='#555', lw=0.8))
    # wires (hinges) crossing the plane
    for j in range(-3, 4):
        x = ZF - SQ2*j*L0.pitch_u
        ax.plot([x], [0], marker='o', ms=3, color='k')
    # envelopes
    xl = (-45, 75)
    for y, lab, ls in [(P.Y_body, 'brick back, swept (Y=%.2f)' % P.Y_body, ':'), (P.Y_cam, 'cam features, swept (Y=%.1f, from cam agent)' % P.Y_cam, '--'),
                       (P.Y_r, 'tip RETRACTED  Y_r = %.1f' % P.Y_r, '-'), (P.Y_e, 'tip ENGAGED  Y_e = %.1f' % P.Y_e, '-')]:
        col = C_RET if 'RETR' in lab else C_ENG if 'ENG' in lab else '#444'
        ax.axhline(y, color=col, ls=ls, lw=0.9, alpha=0.8)
        ax.text(xl[1] - 0.5, y + {'R':0.3,'c':0.3,'E':-1.4,'b':-2.9}[('RETR' in lab and 'R') or ('cam' in lab and 'c') or ('ENG' in lab and 'E') or 'b'], lab, fontsize=7.5, color=col, ha='right')
    # cam zone placeholders at end faces
    for xe, j in end_faces_X(ZF):
        ax.add_patch(Rectangle((xe - 3, P.Y_body - 0.75), 6, P.Y_cam - P.Y_body + 0.75, fc='none', ec='#7b341e', hatch='////', lw=0.6, alpha=0.6))
    ax.text(-10, -7.2, 'hatched: helical cams at the brick ENDS\n(placeholder; real shape from the cam agent)', fontsize=7.5, color='#7b341e')
    # lever: pivot placed so the tip sits over the end gap of row 0
    xe0 = [x for x, j in end_faces_X(ZF) if j == 0]
    Xtip = np.mean(xe0) + 0.4
    Xp = Xtip - P.r_t; Yp = P.Y_r + P.d
    # fixed segment (comb) around pivot, carriage behind
    ax.add_patch(Rectangle((Xp - 7, Yp - 4.5), 14, 60 - Yp + 4.5, fc='#e2e8f0', ec='#718096', lw=0.8))
    ax.text(Xp - 6.5, 50, 'lever segment\n(comb, fixed to\ncarriage)', fontsize=7.5, color='#4a5568')
    ax.add_patch(Rectangle((Xp - 45 + 10, 60), 120, 4, fc='#a0aec0', ec='#4a5568'))
    ax.text(Xp - 4, 61, 'carriage plate (rides on 2020 rollers, moves along +-X)', fontsize=8)
    def draw_lever(ax, lw=1.0):
        pts, _ = lever_outline(P, 0, Xp, Yp)
        ax.add_patch(Polygon(pts, closed=True, fc=C_RET, ec=C_RET, lw=lw, alpha=0.35, label='RETRACTED (solenoid off): tip behind everything'))
        pts, _ = lever_outline(P, 1, Xp, Yp)
        ax.add_patch(Polygon(pts, closed=True, fc='none', ec=C_ENG, lw=lw*1.8, ls='--', label='ENGAGED (solenoid on): tip dipped into the cam zone'))
    draw_lever(ax)
    ax.add_patch(Circle((Xp, Yp), 1.5, fc='white', ec='k', zorder=5))
    ax.annotate('vertical pivot axis (Z)', xy=(Xp, Yp), xytext=(Xp - 12, Yp + 10), fontsize=8, arrowprops=dict(arrowstyle='->'))
    # solenoid (lying flat, axis along Y), push rod on the arm at r_s
    xs = Xp + P.r_s
    yb = Yp + P.b/2
    ax.add_patch(Rectangle((xs - 7, yb + 4), 14, 27, fc='#cbd5e0', ec='k', lw=0.8))
    ax.add_patch(Rectangle((xs - 3, yb + 31), 6, 5, fc='#a0aec0', ec='k', lw=0.6))
    ax.text(xs - 6.5, yb + 15, 'push-pull\nsolenoid\n(lying flat,\naxis = Y)\n~27x14x12', fontsize=7.5)
    ax.add_patch(Rectangle((xs - 1, yb), 2, 4, fc='#718096', ec='k', lw=0.6))
    ax.annotate('', xy=(xs + 3, yb - 0.3), xytext=(xs + 3, yb + 3.5), arrowprops=dict(arrowstyle='->', color=C_ENG, lw=1.5))
    ax.text(xs + 3.5, yb + 1.0, 'rod pushes arm\nwhen energised', fontsize=7, color=C_ENG)
    # return spring
    xsp = Xp + P.r_t - 8
    z = zigzag((xsp, yb), (xsp, yb + 9))
    ax.plot(z[:, 0], z[:, 1], color='#2f855a', lw=1.2)
    ax.add_patch(Rectangle((xsp - 2, yb + 9), 4, 2, fc='#e2e8f0', ec='k', lw=0.6))
    ax.text(xsp + 1.8, yb + 5, 'return spring\n(pulls arm back:\nfails retracted)', fontsize=7, color='#2f855a')
    # stops
    ax.add_patch(Rectangle((Xp + P.r_t + 0.5, yb + 0.05), 2.5, 2, fc='#2d3748'))
    ax.text(Xp + P.r_t + 3.4, yb + 0.6, 'retract stop', fontsize=7)
    ys = Yp - P.b/2 - 10.5*P.S/P.r_t
    ax.add_patch(Rectangle((Xp + 9, ys - 1.8), 3, 1.8, fc='#2d3748'))
    ax.text(Xp + 12.5, ys - 1.6, 'engage stop (sets the depth)', fontsize=7)
    # tip motion arrow + annotations
    t0 = np.array([Xp, Yp]) + P.tip(0); t1 = np.array([Xp, Yp]) + P.tip(1)
    ax.annotate('', xy=t1 + [1.8, 0], xytext=t0 + [1.8, 0], arrowprops=dict(arrowstyle='<->', color='k', lw=1.3))
    ax.text(t0[0] + 5, 13.5, f'tip stroke {P.S:.0f} mm along -Y:\nINTO / OUT OF the bricks\' space\n(X-shift of tip {t1[0]-t0[0]:+.2f} mm)', fontsize=8)
    ins = ax.inset_axes([0.60, 0.30, 0.38, 0.33])
    for pg in brick_slices(ZF):
        ins.add_patch(Polygon(pg, closed=True, fc='#d9d9d9', ec='#555', lw=0.8))
    for xe, j in end_faces_X(ZF):
        ins.add_patch(Rectangle((xe - 3, P.Y_body - 0.75), 6, P.Y_cam - P.Y_body + 0.75, fc='none', ec='#7b341e', hatch='////', lw=0.6, alpha=0.6))
    draw_lever(ins, 1.2)
    for y, col, ls in [(P.Y_body, '#444', ':'), (P.Y_cam, '#444', '--'), (P.Y_r, C_RET, '-'), (P.Y_e, C_ENG, '-')]:
        ins.axhline(y, color=col, ls=ls, lw=0.8)
    ins.plot(*t0, 'o', color=C_RET); ins.plot(*t1, 'o', color=C_ENG)
    ins.annotate('', xy=t1, xytext=t0, arrowprops=dict(arrowstyle='->', lw=1.5))
    ins.set_xlim(t0[0] - 9, t0[0] + 9); ins.set_ylim(-5, 15); ins.set_aspect('equal')
    ins.set_title('zoom at the tip (same section)', fontsize=8); ins.tick_params(labelsize=7)
    ax.annotate('', xy=(Xp + 58, 30), xytext=(Xp + 44, 30), arrowprops=dict(arrowstyle='<->', lw=2, color='#4a5568'))
    ax.text(Xp + 44, 31.2, 'carriage travel X\n0.5 m/s', fontsize=8)
    ax.text(-44, -7.2, 'VIEWER (front, -Y)', fontsize=9, weight='bold')
    ax.text(-44, 66.5, 'BACK (+Y): carriage', fontsize=9, weight='bold')
    ax.set_xlim(*xl); ax.set_ylim(-8, 68); ax.set_aspect('equal')
    ax.set_xlabel('X [mm] (carriage travel)'); ax.set_ylabel('Y [mm] (display normal, +Y = back)')
    ax.set_title(f'Plan view (looking down -Z), horizontal section at the finger height Z = {ZF:.2f}.\n'
                 'Grey: half-brick sections (state A). The lever swings about a VERTICAL pivot; its tip moves along Y, into and out of the bricks\' space.',
                 fontsize=10)
    ax.legend(loc='upper right', fontsize=8, framealpha=0.95)
    fig.tight_layout(); fig.savefig(fn, dpi=130); plt.close(fig)

def rear_elevation(fn='fig3_rear_stack.png', p=7.0, h_sol=12.0):
    """Elevation seen along Y (from the back), Z up. n_cols = 2 groups facing away from each other, X-disjoint."""
    fig, ax = plt.subplots(figsize=(12.5, 7))
    nF = 8; tooth = 1.6; clr = 0.25
    hub_h = 2*p - tooth - 2*clr
    for g, (Xp, sgn, col) in enumerate([(6.0, 1, '#2b6cb0'), (-6.0, -1, '#805ad5')]):
        # segment (comb) of the group: teeth between its levers
        xa, xb = (Xp - 5, Xp + 5)
        for k in range(-1, nF//2 + 1):
            Zt = (2*k + g)*p + p      # tooth centred between this group's levers
            ax.add_patch(Rectangle((xa, Zt - tooth/2), xb - xa, tooth, fc='#a0aec0', ec='k', lw=0.4))
        ax.plot([Xp, Xp], [-10, nF*p + 4], color='k', lw=1.6)
    for k in range(nF):
        Z = k*p; g = k % 2
        Xp, sgn, col = [(6.0, 1, '#2b6cb0'), (-6.0, -1, '#805ad5')][g]
        tarm = 5.0
        # hub
        ax.add_patch(Rectangle((Xp - 4, Z - hub_h/2), 8, hub_h, fc=col, alpha=0.9, ec='k', lw=0.5))
        x0, x1 = sorted([Xp + sgn*3, Xp + sgn*(P.r_t + 3)])
        ax.add_patch(Rectangle((x0, Z - tarm/2), x1 - x0, tarm, fc=col, alpha=0.75, ec='k', lw=0.5))
        xt = Xp + sgn*P.r_t
        ax.add_patch(Rectangle((xt - 1.2, Z - 1.25), 2.4, 2.5, fc='#dd6b20', ec='k', lw=0.5, zorder=5))
        xs = Xp + sgn*P.r_s
        ax.add_patch(Rectangle((xs - 7, Z - h_sol/2), 14, h_sol, fc='#cbd5e0', ec='#4a5568', lw=0.6, alpha=0.5, zorder=0, ls='--'))
        ax.text(x1 + 1.5 if sgn > 0 else x0 - 1.5, Z - 1, f'finger {k}  (Z = {Z:.0f})', fontsize=7, ha='left' if sgn > 0 else 'right')
    ax.text(0, nF*p + 6, 'pivot wires + comb\nsegments (grey teeth)', fontsize=8, ha='center')
    ax.set_xlim(-75, 75); ax.set_ylim(-14, nF*p + 12); ax.set_aspect('equal')
    ax.set_xlabel('X [mm]'); ax.set_ylabel('Z [mm]')
    ax.set_title(f'Elevation seen along Y: lever stack for finger pitch p = {p} mm with flat solenoids {h_sol} mm high (dashed grey, behind the arms).\n'
                 f'2 groups facing away from each other (even fingers -> +X, odd -> -X), X-disjoint, so a hub may be {hub_h:.1f} mm tall '
                 f'(pitch {2*p:.0f} mm inside a group).\nOrange = finger tips at their own Z; tips of the two groups are {2*(6+P.r_t):.0f} mm apart in X '
                 '(firmware adds a per-finger X offset).', fontsize=9)
    fig.tight_layout(); fig.savefig(fn, dpi=130); plt.close(fig)

if __name__ == '__main__':
    plan_view(); rear_elevation()
