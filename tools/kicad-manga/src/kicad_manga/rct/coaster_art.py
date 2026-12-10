"""Coaster track from the game's own track pieces (when the user gives their game data, see `art`).

The pieces are the game's narrow steel track, the one with the tightest corners: one tile per quarter turn, so a
pair's corner fits where the wires turn. Straights are laid a tile at a time along the pair's centreline and the
last piece is clipped where the pair ends; hills are built from the game's 25 degree slope pieces on tile
positions shared by a whole bundle, so that pairs running side by side climb together. Loops, corkscrews and
helixes have no piece that fits a pair's 2.54 mm gauge, so they are drawn from the track's own palette colours."""

import math


from .raster import shade

FLAT = (16900, 16901, 16900, 16901)
FLAT_TO_25 = 16914
UP25_TO_FLAT = 16918
UP25 = 16922
UP25_CHAIN = 16950
TURN1 = 16994          # left quarter turn, one tile, by direction

# (primary: ties and spine, secondary: rails, tertiary: supports), game colour numbers, per kind of coaster
SCHEMES = {
    'steel': [(28, 2, 1), (17, 6, 1), (7, 2, 6), (30, 5, 2), (14, 12, 1), (21, 28, 24)],
    'wooden': [(23, 22, 2), (24, 1, 22), (26, 22, 2)],
    'mine': [(24, 1, 23), (19, 0, 24), (16, 1, 23)],
    'flume': [(9, 10, 22), (22, 9, 23), (8, 7, 1)],
    'bobsled': [(2, 7, 1), (8, 2, 6), (31, 2, 1)],
}

DIRS = {(0, -1): 0, (1, 0): 1, (0, 1): 2, (-1, 0): 3}


def dir_code(d):
    return DIRS[(int(round(d[0])), int(round(d[1])))]


class TrackArt:
    def __init__(self, coasters):
        self.co = coasters
        self.p = coasters.p
        self.art = coasters.p.art
        self.cv = coasters.cv
        self.T = self.p.tile
        self.u = self.art.u

    def draw(self):
        from . import palette as pal
        for tr in self.co.tracks:
            fam = pal.h(pal.family(tr.name))
            schemes = SCHEMES.get(tr.kind, SCHEMES['steel'])
            tr.scheme = schemes[fam % len(schemes)]
        self.co.stats['hills'] = 0
        for tr in self.co.tracks:
            self.track(tr)
        for tr in self.co.tracks:
            self.features(tr)
        self.p.stats.update(self.co.stats)

    # -- laying the pieces ---------------------------------------------------------------------
    def track(self, tr):
        runs = tr.runs
        if not runs:
            return
        half = 16 * self.u
        n = len(runs)
        # which sharp corners get a turn piece: both sides need half a tile of straight
        avail = [r['t1'] - r['t0'] for r in runs]
        turn = [False] * n           # turn[k]: a turn piece between run k and k + 1
        for k in range(n - 1):
            if runs[k]['helix_out']:
                continue
            need_a = half + (half if k > 0 and turn[k - 1] else 0)
            if avail[k] >= need_a - 1e-6 and avail[k + 1] >= half - 1e-6:
                turn[k] = True
        for k, r in enumerate(runs):
            a, b = r['t0'], r['t1']
            if k > 0 and turn[k - 1]:
                a += half
            if k < n - 1 and turn[k]:
                b -= half
            # short jogs without a turn piece: the straights reach into the corner so that they meet
            if k > 0 and not turn[k - 1] and not runs[k]['helix_in']:
                a -= tr.gauge / 2
            if k < n - 1 and not turn[k] and not runs[k]['helix_out']:
                b += tr.gauge / 2
            spans = [(a, b)]
            for f in r['feats']:
                if f['kind'] == 'screw':
                    spans = cut(spans, f['from'] + r['t0'], f['to'] + r['t0'])
            for lo, hi in spans:
                self.straight(tr, r, lo, hi)
            if k < n - 1 and turn[k]:
                self.turn(tr, r, runs[k + 1])

    def colours(self, tr):
        return tr.scheme

    def straight(self, tr, r, lo, hi):
        """Track along run r from lo to hi (distances from the run's start), with hills where a whole number of
        tiles fits on the bundle's shared tile positions."""
        if hi - lo < 0.3:
            return
        A, d = r['A'], r['d']
        dc = dir_code(d)
        axis = 0 if d[0] else 1
        sgn = float(d[axis])
        c0 = float(A[axis])
        tl = self.T
        # absolute positions (along the axis) of the land's tile boundaries inside [lo, hi]: pairs side by side
        # share them, so a bundle's hills line up
        X0 = self.p.land[axis]
        a_abs, b_abs = sorted((c0 + sgn * lo, c0 + sgn * hi))
        k0 = math.ceil((a_abs - X0) / tl - 1e-9)
        k1 = math.floor((b_abs - X0) / tl + 1e-9)
        hills = []
        if not small_track(tr) and k1 - k0 >= 5:
            # hills of 4 or 6 tiles, a tile of flat between them
            k = k0 + 1
            big = tr.kind in ('steel', 'wooden')
            while True:
                size = 6 if big and k + 6 <= k1 - 1 else 4
                if k + size > k1 - 0:
                    break
                hills.append((k, size))
                k += size + 1 + (k % 2)
        # flat stretches between the hills
        flats = []
        pos = a_abs
        for k, size in hills:
            flats.append((pos, X0 + k * tl))
            pos = X0 + (k + size) * tl
        flats.append((pos, b_abs))
        for p0, p1 in flats:
            self.flat_run(tr, axis, float(A[1 - axis]), p0, p1, dc)
        for k, size in hills:
            self.hill(tr, axis, float(A[1 - axis]), X0 + k * tl, size, dc, sgn)

    def tile_origin(self, axis, c, p):
        """World (x, y) of the min corner of the tile whose span along axis starts at p and that is centred on the
        line at c across it."""
        h = 16 * self.u
        if axis == 0:
            return p, c - h
        return c - h, p

    def flat_run(self, tr, axis, c, p0, p1, dc):
        if p1 - p0 < 0.2:
            return
        tl = self.T
        art = self.art
        n = max(1, math.ceil((p1 - p0) / tl - 1e-6))
        for k in range(n):
            q0 = p0 + k * tl
            q1 = min(q0 + tl, p1)
            x, y = self.tile_origin(axis, c, q0)
            clip = None
            if q1 - q0 < tl - 1e-6:
                clip = self.clip_along(axis, q0, q1, 0.0)
            art.draw('g1', FLAT[dc], (x, y, 0.0), depth=art.flat(0.0), bias=0.02, colours=tr.scheme, clip=clip)

    def clip_along(self, axis, lo, hi, z):
        cv = self.cv

        def keep(X, Y):
            wx, wy = cv.unproject_ground(X, Y, z)
            w = wx if axis == 0 else wy
            return (w >= lo - 0.05) & (w <= hi + 0.05)
        return keep

    def hill(self, tr, axis, c, p_start, size, dc, sgn):
        """A hill of `size` tiles starting at p_start (the low end along the axis) in the direction of travel."""
        tl = self.T
        art = self.art
        # pieces in travel order: (image base, direction used for the image, base height in units)
        if size == 6:
            up = [(FLAT_TO_25, dc, 0), (UP25_CHAIN, dc, 8), (UP25_TO_FLAT, dc, 24)]     # up to 32 units
        else:
            up = [(FLAT_TO_25, dc, 0), (UP25_TO_FLAT, dc, 8)]                           # up to 16 units
        down = [(UP25 if img == UP25_CHAIN else img, (dc + 2) & 3, h) for img, _, h in reversed(up)]
        pieces = up + down
        # tiles in travel order: from the start of travel
        idx = list(range(size)) if sgn > 0 else list(range(size - 1, -1, -1))
        for (img, dd, h), t in zip(pieces, idx):
            x, y = self.tile_origin(axis, c, p_start + t * tl)
            zmid = art.z(h + 6)
            art.draw('g1', img + dd, (x, y, art.z(h)), depth=art.flat(zmid), bias=0.03, colours=tr.scheme)
            # a post under the piece's middle
            if h >= 8:
                cx, cy = (x + tl / 2, y + tl / 2)
                col = self.art.g.colour_rgb(tr.scheme[2], 5)
                self.cv.line((cx, cy, 0), (cx, cy, art.z(h + 2)), shade(col, .7), 2)
                self.cv.line((cx, cy, 0), (cx, cy, art.z(h + 2)), col, 1, bias=0.01)
        self.co.stats['hills'] += 1

    def turn(self, tr, r, nxt):
        """A one-tile quarter turn at the corner between run r and the next one."""
        din, dout = dir_code(r['d']), dir_code(nxt['d'])
        if (dout - din) % 4 == 3:
            k = din               # a left turn
        elif (dout - din) % 4 == 1:
            k = (din - 1) % 4     # a right turn is the left turn piece seen from its other end
        else:
            return
        corner = r['A'] + r['d'] * r['L']
        h = 16 * self.u
        self.art.draw('g1', TURN1 + k, (corner[0] - h, corner[1] - h, 0.0), depth=self.art.flat(0.0), bias=0.02,
                      colours=tr.scheme)

    # -- the flourishes, from the track's own colours --------------------------------------------
    def features(self, tr):
        frames = tr.frames
        if not frames:
            return
        g = self.art.g
        rail = g.colour_rgb(tr.scheme[1], 7)
        rail_dark = g.colour_rgb(tr.scheme[1], 3)
        tie = g.colour_rgb(tr.scheme[0], 6)
        spine = g.colour_rgb(tr.scheme[0], 3)
        Lr, Rr, C, U = self.co.rails(tr)
        tags = [f.tag for f in frames]
        k = 0
        while k < len(frames):
            if tags[k] not in ('loop', 'screw', 'helix'):
                k += 1
                continue
            j = k
            while j < len(frames) and tags[j] == tags[k]:
                j += 1
            a, b = max(0, k - 1), min(len(frames), j + 1)
            cv = self.cv
            if tags[k] in ('loop', 'helix'):
                sp = C[a:b] - U[a:b] * 0.45
                cv.polyline([tuple(p) for p in sp], shade(spine, .8), 2, bias=-0.03)
            for t in range(a, b, 4):
                cv.line(tuple(Lr[t] - U[t] * .1), tuple(Rr[t] - U[t] * .1), tie, 1, bias=-0.02)
            for P in (Lr[a:b], Rr[a:b]):
                cv.polyline([tuple(p) for p in P], rail_dark, 2, bias=-0.005)
                cv.polyline([tuple(p + u * 0.06) for p, u in zip(P, U[a:b])], rail, 1)
            if tags[k] == 'helix':
                # posts under the helix
                for t in range(a, b, 16):
                    if C[t][2] > 1.0:
                        col = g.colour_rgb(tr.scheme[2], 5)
                        cv.line((C[t][0], C[t][1], 0), tuple(C[t] - U[t] * .5), shade(col, .7), 2)
                        cv.line((C[t][0], C[t][1], 0), tuple(C[t] - U[t] * .5), col, 1, bias=0.01)
            k = j


def small_track(tr):
    return tr.length < 22


def cut(spans, lo, hi):
    out = []
    for a, b in spans:
        if hi <= a or lo >= b:
            out.append((a, b))
            continue
        if lo > a:
            out.append((a, lo))
        if hi < b:
            out.append((hi, b))
    return out
