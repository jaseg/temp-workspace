"""Differential pairs as roller coasters.

Where the two wires of a pair run side by side, they become the two rails of a coaster track: the rails sit exactly
where the wires are, so the schematic stays true, and the track lifts off the ground in between. Long straights
get vertical loops, corkscrews (the rails twist round each other, a twisted pair) and airtime hills; a corner
with room around it becomes a helix. Each family of pairs (SEND_..., RET_..., ...) gets its own kind of coaster:
steel loopers, wooden coasters, mine trains, log flumes and bobsleds. Long tracks have a station at one end and a
train somewhere along them."""

import math
from dataclasses import dataclass, field

import numpy as np

from . import palette as pal
from .park import WIRE_Z
from .raster import shade

KINDS = ['steel', 'wooden', 'mine', 'flume', 'bobsled', 'steel']
STEP = 0.3        # frame spacing along the track (mm)


@dataclass
class Piece:
    axis: str         # 'h' or 'v'
    c: float          # the centreline's y (h) or x (v)
    lo: float
    hi: float
    gauge: float

    def end(self, which):
        t = self.lo if which == 0 else self.hi
        return (t, self.c) if self.axis == 'h' else (self.c, t)


@dataclass
class Frame:
    C: np.ndarray                 # centreline point (3D)
    N: np.ndarray                 # rail offset direction (3D, length 1, or longer at a mitred corner)
    U: np.ndarray                 # the track's up
    s: float = 0.0                # distance along the plan
    tag: str = ''                 # '', 'loop', 'screw', 'helix', 'corner'
    support: bool = False


@dataclass
class Track:
    name: str
    nets: tuple
    kind: str
    colour: tuple
    colour2: tuple
    gauge: float
    plan: list                    # centreline vertices (2D)
    frames: list = field(default_factory=list)
    length: float = 0.0
    features: list = field(default_factory=list)


class Coasters:
    def __init__(self, park):
        self.p = park
        self.sc = park.sc
        self.cv = park.cv
        self.covered = {}
        self.tracks = []
        self.stats = {'loops': 0, 'corkscrews': 0, 'helixes': 0, 'hills': 0, 'tracks': 0}

    # -- finding the tracks ------------------------------------------------------------------
    def build(self):
        sc = self.sc
        segs = sc.segs
        by_net = {}
        for k, s in enumerate(segs):
            by_net.setdefault(s.net, []).append(k)
        pairs = sc.diff_pairs()
        for (np_, nn), name in sorted(pairs.items(), key=lambda kv: kv[1]):
            pieces = []
            for k1 in by_net.get(np_, []):
                for k2 in by_net.get(nn, []):
                    pc = self.match(k1, k2)
                    if pc is not None:
                        pieces.append(pc)
            chains = self.chains([pc for pc, _ in pieces])
            for chain, plan in chains:
                L = sum(math.dist(a, b) for a, b in zip(plan, plan[1:]))
                if L < 5.0:
                    continue
                for pc, cov in pieces:
                    if any(pc is q for q in chain):
                        for k, t0, t1 in cov:
                            self.covered.setdefault(k, []).append((t0, t1))
                fam = pal.family(name)
                kind = None
                hue = (pal.h(fam) % 360) / 360
                col = pal.hsv(hue + (pal.h(name) % 5 - 2) * 0.03, 0.75, 0.92)
                col2 = pal.hsv(hue + 0.5, 0.6, 0.95)
                tr = Track(name, (np_, nn), kind, col, col2, chain[0].gauge, plan)
                self.tracks.append(tr)
        self.assign_kinds()
        self.plan_helixes()
        for tr in self.tracks:
            self.shape(tr)
        self.stats['tracks'] = len(self.tracks)
        self.p.stats.update(self.stats)

    def plan_helixes(self):
        """Corners that become helixes. Nested corners of a bundle of tracks turning together share one centre,
        so a bundle turns in concentric helixes; a single track or a bundle gets one where nothing but cables is
        in the way, inside the turn if there's room there, else outside it."""
        corners = []
        for tr in self.tracks:
            tr.helix_plan = {}
            tr.helixes = []
            pl = tr.plan
            total = sum(math.dist(a, b) for a, b in zip(pl, pl[1:]))
            if total < 22:
                continue
            for i in range(1, len(pl) - 1):
                a, b = unit2(pl[i - 1], pl[i]), unit2(pl[i], pl[i + 1])
                if abs(a[0] * b[0] + a[1] * b[1]) > 0.1:
                    continue
                corners.append((tr, i, pl[i], a, b))
        used = set()
        for k, (tr, i, X, a, b) in enumerate(corners):
            if k in used:
                continue
            bm = (b[0] - a[0], b[1] - a[1])          # towards the inside of the turn, length sqrt(2)
            group = [(tr, i, X, 0.0)]
            for m, (tr2, i2, X2, a2, b2) in enumerate(corners):
                if m == k or m in used or a2 != a or b2 != b or tr2 is tr:
                    continue
                dx, dy = X2[0] - X[0], X2[1] - X[1]
                t = (dx * bm[0] + dy * bm[1]) / 2
                if abs(dx - bm[0] * t) < 0.05 and abs(dy - bm[1] * t) < 0.05 and abs(t) < 30:
                    group.append((tr2, i2, X2, t))
            # nested corners must be packed (no gaps of more than two pair pitches)
            group.sort(key=lambda g: g[3])
            ts = [g[3] for g in group]
            if any(t1 - t0 > 10.5 for t0, t1 in zip(ts, ts[1:])):
                continue
            g = max(gr[0].gauge for gr in group)
            R0 = max(3.0, g * 1.6)
            nets = {n for gr in group for n in gr[0].nets}
            ok = False
            for side in (1, -1):
                ref = group[-1] if side > 0 else group[0]          # innermost / outermost corner
                C = (ref[2][0] + bm[0] * R0 * side, ref[2][1] + bm[1] * R0 * side)
                Rs = [abs(gr[3] - ref[3]) + R0 for gr in group]
                # the straights next to every corner must be long enough for its radius
                if any(math.dist(gr[0].plan[gr[1] - 1], gr[2]) < R + 2 or
                       math.dist(gr[2], gr[0].plan[gr[1] + 1]) < R + 2 for gr, R in zip(group, Rs)):
                    continue
                if self.free_around(C, max(Rs) + g * 1.2, nets, group={id(gr[0]) for gr in group}):
                    for gr, R in zip(group, Rs):
                        gr[0].helix_plan[gr[1]] = (R, C, side)
                        gr[0].helixes.append((C, R + g))
                    ok = True
                    break
            if ok:
                for m, c in enumerate(corners):
                    if any(c[0] is gr[0] and c[1] == gr[1] for gr in group):
                        used.add(m)

    def assign_kinds(self):
        """Families with long tracks get the thrill rides (steel loopers first), families of short stubs the gentle
        ones."""
        fams = {}
        for tr in self.tracks:
            L = sum(math.dist(a, b) for a, b in zip(tr.plan, tr.plan[1:]))
            fams.setdefault(pal.family(tr.name), []).append(L)
        order = sorted(fams, key=lambda f: -max(fams[f]))
        thrill = ['steel', 'wooden', 'steel', 'bobsled', 'steel', 'wooden', 'mine']
        gentle = ['flume', 'mine', 'flume', 'bobsled']
        kinds, ti, gi = {}, 0, 0
        for f in order:
            if max(fams[f]) >= 30:
                kinds[f] = thrill[ti % len(thrill)]
                ti += 1
            else:
                kinds[f] = gentle[gi % len(gentle)]
                gi += 1
        for tr in self.tracks:
            tr.kind = kinds[pal.family(tr.name)]

    def match(self, k1, k2):
        a, b = self.sc.segs[k1], self.sc.segs[k2]
        if a.horizontal and b.horizontal and not a.vertical and not b.vertical:
            axis, ca, cb = 'h', a.a[1], b.a[1]
            ia, ib = sorted((a.a[0], a.b[0])), sorted((b.a[0], b.b[0]))
        elif a.vertical and b.vertical and not a.horizontal and not b.horizontal:
            axis, ca, cb = 'v', a.a[0], b.a[0]
            ia, ib = sorted((a.a[1], a.b[1])), sorted((b.a[1], b.b[1]))
        else:
            return None
        d = abs(ca - cb)
        lo, hi = max(ia[0], ib[0]), min(ia[1], ib[1])
        if not (0.3 < d <= 7.7) or hi - lo < 0.5:
            return None
        if d > 2.6 and self.between(axis, min(ca, cb), max(ca, cb), lo, hi, (a.net, b.net)):
            return None
        pc = Piece(axis, (ca + cb) / 2, lo, hi, d)

        def param(s, t):
            i = 0 if axis == 'h' else 1
            return (t - s.a[i]) / (s.b[i] - s.a[i])
        cov = [(k1, *sorted((param(a, lo), param(a, hi)))), (k2, *sorted((param(b, lo), param(b, hi))))]
        return pc, cov

    def between(self, axis, c0, c1, lo, hi, nets):
        for s in self.sc.segs:
            if s.net in nets:
                continue
            if axis == 'h' and s.horizontal and c0 < s.a[1] < c1:
                x0, x1 = sorted((s.a[0], s.b[0]))
                if x1 > lo and x0 < hi:
                    return True
            if axis == 'v' and s.vertical and c0 < s.a[0] < c1:
                y0, y1 = sorted((s.a[1], s.b[1]))
                if y1 > lo and y0 < hi:
                    return True
        return False

    def chains(self, pieces):
        """Join pieces end to end (straight on, or round a corner) into chains: [(pieces, plan points)]."""
        n = len(pieces)
        link = {}          # (i, end) -> (j, end, corner point or None)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = pieces[i], pieces[j]
                for ea in (0, 1):
                    for eb in (0, 1):
                        if (i, ea) in link or (j, eb) in link:
                            continue
                        pa, pb = a.end(ea), b.end(eb)
                        if a.axis == b.axis and abs(a.c - b.c) < 0.05 and math.dist(pa, pb) < 0.3:
                            link[(i, ea)] = (j, eb, None)
                            link[(j, eb)] = (i, ea, None)
                        elif a.axis != b.axis:
                            h, v = (a, b) if a.axis == 'h' else (b, a)
                            ph, pv = (pa, pb) if a.axis == 'h' else (pb, pa)
                            X = (v.c, h.c)
                            tol = max(a.gauge, b.gauge) * 0.75 + 0.1
                            if abs(ph[0] - X[0]) <= tol and abs(pv[1] - X[1]) <= tol \
                                    and abs(ph[1] - X[1]) < 1e-6 and abs(pv[0] - X[0]) < 1e-6:
                                link[(i, ea)] = (j, eb, X)
                                link[(j, eb)] = (i, ea, X)
        seen = set()
        out = []
        for start in range(n):
            if start in seen:
                continue
            # walk to one end of the chain
            i, e = start, 0
            visited = {start}
            while (i, e) in link:
                j, ej, _ = link[(i, e)]
                if j in visited:
                    break
                visited.add(j)
                i, e = j, 1 - ej
            # then along it
            cur, ent = i, e
            seen.add(cur)
            chain, plan = [pieces[cur]], [pieces[cur].end(ent)]
            while True:
                ex = 1 - ent
                nxt = link.get((cur, ex))
                if nxt is not None and nxt[0] not in seen:
                    j, ej, X = nxt
                    plan.append(X if X is not None else pieces[cur].end(ex))
                    cur, ent = j, ej
                    seen.add(cur)
                    chain.append(pieces[cur])
                    continue
                plan.append(pieces[cur].end(ex))
                break
            out.append((chain, simplify(plan)))
        return out

    # -- shaping the track ---------------------------------------------------------------------
    def free_around(self, c, r, nets, group=()):
        """No part or other track within r of c (cables can pass below)."""
        x, y = c
        for s in self.sc.symbols:
            if s.kind == 'power':
                continue
            x0, y0, x1, y1 = s.bbox
            if x0 - r < x < x1 + r and y0 - r < y < y1 + r:
                return False
        for tr in self.tracks:
            if id(tr) in group or set(tr.nets) <= set(nets):
                continue
            for a, b in zip(tr.plan, tr.plan[1:]):
                if dist_point_seg(c, a, b) < r + tr.gauge:
                    return False
            for hc, hr in ([] if id(tr) in group else getattr(tr, 'helixes', [])):
                if math.dist(c, hc) < r + hr:
                    return False
        return True

    def shape(self, tr):
        self.cur_nets = tr.nets
        plan = tr.plan
        g = tr.gauge
        pal.h(tr.name)
        total = sum(math.dist(a, b) for a, b in zip(plan, plan[1:]))
        small = total < 22
        hf = pal.h(pal.family(tr.name))
        # one height per family, so that bundles of pairs run side by side like a racing coaster
        cruise = 1.6 if small else (4.0 + 2.2 * (hf % 3) + (1.5 if tr.kind == 'wooden' else 0))
        if tr.kind in ('flume', 'bobsled') and not small:
            cruise *= 0.7
        art = self.p.art is not None
        if art:
            cruise = 0.0                # the game's track sits on the land; hills are built from slope pieces
        tr.runs = []
        frames = []
        s = 0.0
        up = np.array([0.0, 0.0, 1.0])
        nseg = len(plan) - 1
        dirs = [unit2(plan[i], plan[i + 1]) for i in range(nseg)]
        helix = getattr(tr, 'helix_plan', {})
        # walk the plan
        for i in range(nseg):
            A, B = np.array(plan[i], float), np.array(plan[i + 1], float)
            d = np.array([*dirs[i], 0.0])
            n2 = np.array([-d[1], d[0], 0.0])
            L = float(np.linalg.norm(B - A))
            # an inside helix starts R before the corner, an outside one R after it
            t0 = helix[i][0] * helix[i][2] if i in helix else 0.0
            t1 = L - (helix[i + 1][0] * helix[i + 1][2] if (i + 1) in helix else 0.0)
            if i > 0 and i not in helix:
                # a sharp corner: one mitred frame
                pd = np.array([*dirs[i - 1], 0.0])
                pn = np.array([-pd[1], pd[0], 0.0])
                m = pn + n2
                m = m / (1 + float(pn @ n2))
                frames.append(Frame(np.array([A[0], A[1], 0.0]), m, up, s, 'corner'))
            feats = self.features(tr, t1 - t0, small, float(A[:2] @ np.abs(d[:2])) + t0 * float(d[0] + d[1]),
                                  float(d[0] + d[1]))
            if art:
                feats = [f for f in feats if f['kind'] != 'hill']
            tr.runs.append({'i': i, 'A': A[:2].copy(), 'd': d[:2].copy(), 't0': t0, 't1': t1, 'L': L,
                            'helix_in': i in helix, 'helix_out': (i + 1) in helix, 'feats': feats})
            n = max(1, int((t1 - t0) / STEP))
            for k in range(n + 1):
                if i > 0 and i not in helix and k == 0:
                    continue
                t = t0 + (t1 - t0) * k / n
                P = A + (B - A) * (t / L)
                frames.append(Frame(np.array([P[0], P[1], 0.0]), n2, up, s + (t - t0), ''))
                # features anchored at this point
                for f in feats:
                    if f['kind'] == 'loop' and abs((t - t0) - f['at']) < (t1 - t0) / n / 2 + 1e-9:
                        frames.extend(self.loop_frames(P, d, n2, f['R'], s + (t - t0)))
                        f['done'] = True
            for f in feats:
                f['s0'] = s + f.get('from', 0)
                f['s1'] = s + f.get('to', 0)
                tr.features.append(f)
            s += t1 - t0
            if (i + 1) in helix:
                R, ctr, side = helix[i + 1]
                nd = np.array([*dirs[i + 1], 0.0])
                start = B[:2] - d[:2] * R * side
                hf, hl = self.helix_frames(start, d, nd, R, ctr, s, g, side)
                frames.extend(hf)
                tr.features.append({'kind': 'helix', 's0': s, 's1': s + hl, 'rise': 4.5 + 2.5 * (side < 0)})
                s += hl
                self.stats['helixes'] += 1
        tr.length = s
        # heights: lift from the cable height at both ends to the cruising height, plus the features
        ramp = min(max(cruise * 1.8, 3.0), s / 3)
        for f in frames:
            z = cruise
            if art:
                pass
            elif f.s < ramp:
                z = WIRE_Z + (cruise - WIRE_Z) * smooth(f.s / ramp)
            elif f.s > s - ramp:
                z = WIRE_Z + (cruise - WIRE_Z) * smooth((s - f.s) / ramp)
            for ft in tr.features:
                if ft['kind'] == 'hill' and ft['s0'] <= f.s <= ft['s1']:
                    u = (f.s - ft['s0']) / (ft['s1'] - ft['s0'])
                    z += ft['A'] * math.sin(math.pi * u) ** 2
                if ft['kind'] == 'screw' and ft['s0'] <= f.s <= ft['s1']:
                    u = (f.s - ft['s0']) / (ft['s1'] - ft['s0'])
                    z += g * 0.5 * math.sin(math.pi * u)
                    if f.tag == '':
                        f.tag = 'screw'
                        f.roll = 2 * math.pi * smooth(u)
                if ft['kind'] == 'helix' and art:
                    # up and back down within the helix, so that the track on either side stays on the land
                    if ft['s0'] <= f.s <= ft['s1']:
                        z += ft['rise'] * 1.6 * math.sin(math.pi * (f.s - ft['s0']) / (ft['s1'] - ft['s0']))
                elif ft['kind'] == 'helix' and f.s >= ft['s0']:
                    # climb all the way round, then drop back down after it
                    D = max(1.0, min(24.0, s - ramp - ft['s1']))
                    if f.s <= ft['s1']:
                        z += ft['rise'] * (f.s - ft['s0']) / (ft['s1'] - ft['s0'])
                    else:
                        z += ft['rise'] * (1 - smooth((f.s - ft['s1']) / D))
            f.C = f.C + np.array([0.0, 0.0, z])
        # supports every 5 mm of plan, not inside loops
        last = -10.0
        for f in frames:
            if f.tag in ('', 'corner', 'helix') and f.s - last >= 5.08 and f.C[2] > 1.2:
                f.support = True
                last = f.s
        tr.frames = frames

    def features(self, tr, L, small, c0, sgn):
        """Loops, corkscrews and hills for a straight of length L (positions relative to its start). They sit
        at fixed spots along the sheet's axes (c0: the straight's start coordinate on its axis, sgn: its direction), so that pairs of
        the same family running side by side loop and climb together."""
        if small or L < 14:
            return []
        out = []
        fam = pal.family(tr.name)
        hf = pal.h(fam)
        R = max(3.2, tr.gauge * 1.6) + (hf % 2)
        kind = tr.kind
        margin = 4.0

        def spots(period, phase, lo, hi):
            # positions t in [lo, hi] whose absolute coordinate along the axis is phase + k period
            if hi < lo:
                return
            a, b = sorted((c0 + sgn * lo, c0 + sgn * hi))
            k = math.ceil((a - phase) / period)
            while phase + k * period <= b:
                yield (phase + k * period - c0) * sgn
                k += 1
        taken = []
        if kind == 'steel' and L > 22:
            for t in spots(50.8, (hf % 10) * 2.54, margin + R, L - margin - R):
                out.append({'kind': 'loop', 'at': t, 'R': R})
                taken.append((t - R - 2, t + R + 2))
                self.stats['loops'] += 1
        if kind in ('steel', 'bobsled') and L > 24:
            ln = 6 * tr.gauge
            for t in spots(50.8, (hf % 7) * 2.54 + 25.4, margin, L - margin - ln):
                if any(a < t + ln and t < b for a, b in taken):
                    continue
                out.append({'kind': 'screw', 'from': t, 'to': t + ln})
                taken.append((t, t + ln))
                self.stats['corkscrews'] += 1
        if kind in ('wooden', 'mine', 'flume', 'bobsled', 'steel'):
            w = 14.0 if kind != 'mine' else 10.0
            for t in spots(25.4, (hf % 5) * 2.54, margin + w / 2, L - margin - w / 2):
                if any(a < t + w / 2 and t - w / 2 < b for a, b in taken):
                    continue
                out.append({'kind': 'hill', 'from': t - w / 2, 'to': t + w / 2, 'A': 2.0 + (hf % 3)})
                self.stats['hills'] += 1
        return out

    def loop_frames(self, P, d, n2, R, s):
        out = []
        n = int(2 * math.pi * R / STEP)
        for k in range(1, n):
            th = 2 * math.pi * k / n
            fwd = R * math.sin(th)
            # a real loop leans sideways a little so that its two legs pass each other
            side = 0.6 * math.sin(th / 2) ** 2
            C = np.array([P[0] + d[0] * fwd + n2[0] * side, P[1] + d[1] * fwd + n2[1] * side,
                          R * (1 - math.cos(th))])
            U = np.array([-math.sin(th) * d[0], -math.sin(th) * d[1], math.cos(th)])
            f = Frame(C, n2.copy(), U, s, 'loop')
            out.append(f)
        return out

    def helix_frames(self, start, d, nd, R, ctr, s, g, side):
        """A corner replaced by turns round ctr, from `start` (on the incoming line) to the outgoing line: one and
        a quarter turns the way the corner turns (side 1), or one and three quarters the other way (side -1)."""
        a0 = math.atan2(start[1] - ctr[1], start[0] - ctr[0])
        turn = 1 if (d[0] * nd[1] - d[1] * nd[0]) > 0 else -1
        if side > 0:
            sweep = turn * (math.pi / 2 + 2 * math.pi)
        else:
            sweep = -turn * (3 * math.pi / 2 + 2 * math.pi)
        L = abs(sweep) * R
        n = int(L / STEP)
        out = []
        sg = 1 if sweep > 0 else -1
        for k in range(n + 1):
            a = a0 + sweep * k / n
            C = np.array([ctr[0] + R * math.cos(a), ctr[1] + R * math.sin(a), 0.0])
            radial = np.array([math.cos(a), math.sin(a), 0.0])
            # banked towards the centre
            U = np.array([-radial[0] * 0.35, -radial[1] * 0.35, 1.0])
            U /= np.linalg.norm(U)
            out.append(Frame(C, radial * -sg, U, s + L * k / n, 'helix'))
        return out, L

    # -- drawing ------------------------------------------------------------------------------
    def draw(self):
        if self.p.art is not None:
            from .coaster_art import TrackArt
            TrackArt(self).draw()
            return
        for tr in sorted(self.tracks, key=lambda t: -t.frames[0].C[2] if t.frames else 0):
            self.draw_track(tr)

    def rails(self, tr):
        g = tr.gauge / 2
        L, R, C, U = [], [], [], []
        for f in tr.frames:
            N = f.N
            Uf = f.U
            roll = getattr(f, 'roll', 0.0)
            if roll:
                Nr = N * math.cos(roll) + Uf * math.sin(roll) * np.linalg.norm(N)
                Ur = Uf * math.cos(roll) - N / max(1e-9, np.linalg.norm(N)) * math.sin(roll)
            else:
                Nr, Ur = N, Uf
            L.append(f.C + Nr * g)
            R.append(f.C - Nr * g)
            C.append(f.C)
            U.append(Ur)
        return np.array(L), np.array(R), np.array(C), np.array(U)

    def draw_track(self, tr):
        cv = self.cv
        if not tr.frames:
            return
        Lr, Rr, C, U = self.rails(tr)
        kind = tr.kind
        rail = {'steel': tr.colour, 'wooden': (150, 140, 130), 'mine': (120, 120, 130), 'flume': (120, 80, 40),
                'bobsled': tr.colour}[kind]
        tie = {'steel': shade(tr.colour, .55), 'wooden': (110, 72, 40), 'mine': (96, 64, 36),
               'flume': (100, 66, 34), 'bobsled': (230, 230, 236)}[kind]
        support = {'steel': tr.colour2, 'wooden': (236, 230, 214), 'mine': (120, 82, 46), 'flume': (110, 76, 42),
                   'bobsled': (200, 200, 210)}[kind]
        # supports first (they're behind the track anyway thanks to depth)
        prev = None
        for k, f in enumerate(tr.frames):
            if not f.support:
                continue
            base = C[k] - U[k] * 0.5
            if kind == 'steel' or kind == 'bobsled':
                cv.line((base[0], base[1], 0), tuple(base), shade(support, .8), 2)
                cv.line((base[0], base[1], 0), tuple(base), support, 1)
                cv.box(base[0] - .35, base[1] - .35, 0, base[0] + .35, base[1] + .35, .25, (150, 150, 150))
            else:
                for P in (Lr[k], Rr[k]):
                    cv.line((P[0], P[1], 0), (P[0], P[1], P[2] - .2), support, 1)
                cv.line((Lr[k][0], Lr[k][1], Lr[k][2] * .5), (Rr[k][0], Rr[k][1], Rr[k][2] * .5), support, 1)
                if prev is not None and kind == 'wooden':
                    pk = prev
                    for P, Q in ((Lr, Lr), (Rr, Rr)):
                        cv.line((P[pk][0], P[pk][1], 0), (Q[k][0], Q[k][1], Q[k][2] - .2), shade(support, .85), 1)
                        cv.line((P[pk][0], P[pk][1], P[pk][2] - .2), (Q[k][0], Q[k][1], 0), shade(support, .85), 1)
                prev = k
        # ties
        every = max(1, int(1.1 / STEP))
        for k in range(0, len(tr.frames), every):
            a = Lr[k] - U[k] * 0.12
            b = Rr[k] - U[k] * 0.12
            cv.line(tuple(a), tuple(b), tie, 2 if kind in ('wooden', 'mine') else 1, bias=-0.02)
        # steel spine
        if kind == 'steel':
            sp = C - U * 0.55
            cv.polyline([tuple(p) for p in sp], shade(tr.colour, .5), 2, bias=-0.03)
        if kind in ('flume', 'bobsled'):
            self.trough(tr, Lr, Rr, U)
        # rails
        for P in (Lr, Rr):
            pts = [tuple(p) for p in P]
            cv.polyline(pts, shade(rail, .65), 2, bias=-0.005)
            cv.polyline([tuple(p + u * 0.08) for p, u in zip(P, U)], rail, 1)
        self.train(tr, Lr, Rr, C, U)
        if tr.length > 40:
            self.station(tr, Lr, Rr, C)

    def trough(self, tr, Lr, Rr, U):
        cv = self.cv
        water = tr.kind == 'flume'
        wall = (126, 84, 44) if water else shade(tr.colour, 1.05)
        inner = pal.WATER[1] if water else (236, 236, 240)
        for k in range(len(Lr) - 1):
            a, b, c, d = Lr[k], Lr[k + 1], Rr[k + 1], Rr[k]
            dn = U[k] * 0.7
            cv.poly([tuple(a - dn * .9), tuple(b - dn * .9), tuple(c - dn * .9), tuple(d - dn * .9)], inner,
                    lit=not water)
            cv.poly([tuple(a - dn), tuple(b - dn), tuple(b), tuple(a)], wall)
            cv.poly([tuple(d - dn), tuple(c - dn), tuple(c), tuple(d)], wall)
            if water and k % 7 == 0:
                m = (a + c) / 2 - dn * .85
                cv.dot(tuple(m), pal.WATER[3], 1, bias=0.01)

    def train(self, tr, Lr, Rr, C, U):
        if tr.length < 18 or len(C) < 30:
            return
        cv = self.cv
        h = pal.h(tr.name + 'train')
        ncar = 2 + h % 3 if tr.length > 40 else 1
        start = int(len(C) * (0.25 + (h % 50) / 100))
        car_len = 2.3 if tr.kind != 'flume' else 2.8
        step = int(car_len / STEP) + 1
        for c in range(ncar):
            k = start - c * step
            if k < 2 or k >= len(C) - 2:
                continue
            T = C[k + 1] - C[k - 1]
            if np.linalg.norm(T) < 1e-6:
                continue
            T = T / np.linalg.norm(T)
            N = (Lr[k] - Rr[k])
            N = N / (np.linalg.norm(N) or 1)
            Uk = U[k] / (np.linalg.norm(U[k]) or 1)
            ctr = C[k] + Uk * 0.55
            col = tr.colour2 if tr.kind != 'flume' else (110, 70, 36)
            if tr.kind == 'mine':
                col = (90, 90, 100)
            cv.obox(ctr, T, N, Uk, car_len / 2 - .15, tr.gauge / 2 + .3, .45, col, top=shade(col, 1.15))
            for r in (-0.5, 0.5):
                head = ctr + T * r + Uk * 0.75
                cv.sphere(tuple(head), 0.3, pal.pick([(240, 200, 160), (200, 150, 110), (150, 100, 70)], f'{k}{r}'))
                cv.dot(tuple(head - Uk * 0.45), pal.BRIGHT[(k * 3 + int(r * 4)) % 10], 2)

    def station(self, tr, Lr, Rr, C):
        """A platform with a striped roof over the first stretch of the track."""
        cv = self.cv
        n = min(len(C) - 1, int(7.0 / STEP))
        if n < 5:
            return
        a, b = C[0], C[n]
        d = b - a
        if abs(d[2]) > 2.5:
            return
        pts = np.vstack([Lr[:n], Rr[:n]])
        x0, y0 = pts[:, 0].min() - 0.9, pts[:, 1].min() - 0.9
        x1, y1 = pts[:, 0].max() + 0.9, pts[:, 1].max() + 0.9
        z = float(C[:n, 2].max())
        roof = z + 2.4
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            cv.line((x, y, 0), (x, y, roof), (90, 80, 70), 1)
        c1, c2 = tr.colour, pal.WHITE
        xs = np.arange(x0, x1 + 1e-6, 0.9) if (x1 - x0) >= (y1 - y0) else None
        if xs is not None:
            for i, xa in enumerate(xs[:-1]):
                cv.poly([(xa, y0, roof), (xs[i + 1], y0, roof), (xs[i + 1], y1, roof + .6), (xa, y1, roof + .6)],
                        c1 if i % 2 else c2)
        else:
            ys = np.arange(y0, y1 + 1e-6, 0.9)
            for i, ya in enumerate(ys[:-1]):
                cv.poly([(x0, ya, roof), (x0, ys[i + 1], roof), (x1, ys[i + 1], roof + .6), (x1, ya, roof + .6)],
                        c1 if i % 2 else c2)


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def unit2(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    return dx / L, dy / L


def simplify(plan):
    """Drop repeated points and points in the middle of a straight line."""
    pts = []
    for p in plan:
        if not pts or math.dist(pts[-1], p) > 1e-6:
            pts.append(p)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-6:
            continue
        out.append(b)
    if len(pts) > 1:
        out.append(pts[-1])
    return out


def dist_point_seg(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.dist(p, a)
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.dist(p, (ax + dx * t, ay + dy * t))
