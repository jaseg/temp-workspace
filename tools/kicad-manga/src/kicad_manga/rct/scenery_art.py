"""The park's scenery from the game's own objects: trees, shrubs and flowers on the tile grid, lamps, benches and
bins along the footpaths, and guests. Used when the user gives their game data (see `art`).

Nothing tall may stand in front of the circuit: before a tree goes down, the pixels it would cover are traced back
to the ground behind it, and if any of them belong to a cable, part or coaster a smaller plant is tried instead."""

import math

import numpy as np

from .art import QUADRANT
from .park import value_noise
from .raster import COS30, R2

DECIDUOUS = ['TCO', 'TSB', 'TL0', 'TL3', 'TMP', 'TEL', 'TCT', 'TCY', 'TAP', 'TBP', 'TWN', 'TWP', 'TH1', 'TWW',
             'TM2', 'TMC']
CONIFERS = ['TCF', 'TRF', 'TNS']
SMALL_TREES = ['TF1', 'TF2', 'TMG', 'TCE', 'TAS', 'TVL']
QUARTER_TREES = ['TRF2', 'TS0', 'TS1', 'TS2', 'TS3', 'TLC', 'TLP', 'TAC']
SHRUBS = ['TSH0', 'TSH1', 'TSH2', 'TSH4', 'TSH5']
FLOWERS = ['TG15', 'TG16', 'TG17', 'TG18', 'TG20', 'TG21']
FLOWER_BEDS = ['TG1', 'TG2', 'TG3', 'TG4', 'TG5', 'TG6', 'TG7', 'TG8', 'TG9', 'TG10', 'TG11', 'TG12']
LAMPS = ['LAMP1', 'LAMP2', 'LAMP3', 'LAMP4']
BENCHES = ['BENCH1', 'BENCHLOG', 'BENCHSTN']
BINS = ['LITTER1', 'LITTERWW']

# where path additions stand on a tile, per unconnected edge (game directions 0..3), in game units
LAMP_AT = ((2, 16), (16, 30), (30, 16), (16, 2))
BENCH_AT = ((7, 16), (16, 25), (25, 16), (16, 7))

# guests' clothes: game colour numbers
SHIRTS = [2, 4, 6, 7, 9, 12, 14, 17, 18, 20, 21, 24, 26, 28, 30]
TROUSERS = [0, 1, 3, 10, 13, 22, 25, 1, 0]


class ArtScenery:
    def __init__(self, scenery):
        self.s = scenery
        self.p = scenery.p
        self.art = scenery.p.art
        self.cv = scenery.cv
        self.rng = np.random.default_rng(self.p.cfg.get('seed', 42) + 1)
        have = self.art.has
        self.lists = {k: [n for n in v if have(n)] for k, v in dict(
            deciduous=DECIDUOUS, conifers=CONIFERS, small=SMALL_TREES, quarter=QUARTER_TREES, shrubs=SHRUBS,
            flowers=FLOWERS, beds=FLOWER_BEDS, lamps=LAMPS, benches=BENCHES, bins=BINS).items()}
        self.screen = self.screen_mask()

    def pick(self, kind, key=None):
        names = self.lists[kind]
        if not names:
            return None
        if key is None:
            return names[int(self.rng.integers(len(names)))]
        return names[key % len(names)]

    # -- what must stay visible -----------------------------------------------------------------
    def screen_mask(self):
        """The circuit's cells plus, for things standing up (parts, coaster track in the air), the ground cells
        that lie behind them on screen."""
        s = self.s
        m = s.circuit.copy()
        lift = COS30 * R2           # a point z up shows where the ground (z * lift) further back does

        def mark(x, y, pad):
            i, j = s.cell(x, y)
            r = int(math.ceil(pad))
            j0, j1, i0, i1 = max(0, j - r), min(s.ny, j + r + 1), max(0, i - r), min(s.nx, i + r + 1)
            if j1 > j0 and i1 > i0:
                m[j0:j1, i0:i1] = True
        for sym in self.p.sc.symbols:
            x0, y0, x1, y1 = sym.bbox
            h = 12.0 if sym.kind in ('ic', 'connector', 'opamp') else 4.0
            for t in np.arange(0, h * lift, 1.0):
                for x in np.arange(x0, x1 + 0.1, 1.0):
                    mark(x - t, y1 - t, 1)
                for y in np.arange(y0, y1 + 0.1, 1.0):
                    mark(x1 - t, y - t, 1)
        co = getattr(self.p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                for f in tr.frames[::2]:
                    x, y, z = f.C
                    for t in np.arange(0, (z + 2.0) * lift, 1.0):
                        mark(x - t, y - t, 2)
        return m

    def hides(self, src, i, x, y):
        """Would sprite i of src standing at (x, y) cover any of the circuit?"""
        s, img = self.art.sprite(src, i)
        X, Y, _ = self.cv.px(x, y, 0.0)
        left, top = round(X) + s.x, round(Y) + s.y
        gy, gx = np.mgrid[0:s.h:3, 0:s.w:3]
        opaque = img[gy, gx, 3] > 0
        if not opaque.any():
            return False
        wx, wy = self.cv.unproject_ground(left + gx[opaque] + 0.5, top + gy[opaque] + 0.5, 0.0)
        behind = (wx + wy) < (x + y) + 1.0
        ii = ((wx - self.s.X0) / 1.0).astype(int)
        jj = ((wy - self.s.Y0) / 1.0).astype(int)
        ok = behind & (ii >= 0) & (ii < self.s.nx) & (jj >= 0) & (jj < self.s.ny)
        return bool(self.screen[jj[ok], ii[ok]].any())

    # -- drawing ------------------------------------------------------------------------------
    def draw(self):
        self.p.stats['trees'] = 0
        self.p.stats['guests'] = 0
        self.p.stats['path_guests'] = 0
        self.path_additions()
        self.plants()
        self.guests()

    def path_additions(self):
        s, art = self.s, self.art
        if not hasattr(s, 'path') or s.P != self.p.tile:
            return
        X0, Y0 = self.p.land[:2]
        t = self.p.tile
        for j, i in zip(*np.nonzero(s.path)):
            x0, y0 = X0 + i * t, Y0 + j * t
            kind = (i * 7 + j * 3) % 7
            if kind in (0, 3):
                name, where, foot = self.pick('lamps', 0), LAMP_AT, 0.4
            elif kind == 1:
                name, where, foot = self.pick('bins', 0), BENCH_AT, 0.8
            elif kind in (2, 5):
                name, where, foot = self.pick('benches', 0), BENCH_AT, 1.2
            else:
                continue
            if name is None:
                continue
            for d, (di, dj) in enumerate(s.DIRS):
                if s.path_on(i + di, j + dj):
                    continue
                x, y, _ = art.at(x0, y0, *where[d])
                art.stand(name, 1 + d, x, y, 0.0, (foot, foot))

    def tile_free(self, i, j, pad=0):
        s = self.s
        t = self.p.tile
        k = t / 1.0
        a0, a1 = max(0, int((i - pad) * k)), min(s.nx, int((i + 1 + pad) * k))
        b0, b1 = max(0, int((j - pad) * k)), min(s.ny, int((j + 1 + pad) * k))
        return not s.occ[b0:b1, a0:a1].any() and not s.lake[b0:b1, a0:a1].any()

    def plants(self):
        s, art, rng = self.s, self.art, self.rng
        X0, Y0, X1, Y1 = self.p.land
        t = self.p.tile
        nx, ny = int(round((X1 - X0) / t)), int(round((Y1 - Y0) / t))
        on = (lambda a, b: s.path_on(a, b)) if s.P == t else (lambda a, b: False)
        trees = 0
        for j in range(ny):
            for i in range(nx):
                if on(i, j) or (s.water_tiles is not None and s.water_tiles[j, i]):
                    continue
                x0, y0 = X0 + i * t, Y0 + j * t
                cx, cy = x0 + t / 2, y0 + t / 2
                wood = float(value_noise(np.array(cx / 45.0), np.array(cy / 45.0), 5))
                conif = float(value_noise(np.array(cx / 70.0), np.array(cy / 70.0), 9))
                near_path = any(on(i + di, j + dj) for di, dj in s.DIRS)
                if self.tile_free(i, j):
                    deep = self.tile_free(i, j, 1)
                    p_tree = 0.9 if (wood > 0.48 and deep) else (0.25 if deep else 0.12)
                    if near_path and rng.random() < 0.12 and self.lists['beds']:
                        x, y, _ = art.at(x0, y0, 3, 3)
                        name = self.pick('beds')
                        if not self.hides(name, 0, x, y):
                            art.stand(name, 0, x, y, 0.0, (8, 8))
                            continue
                    if rng.random() < p_tree:
                        if self.full_tree(x0, y0, 'conifers' if conif > 0.56 else 'deciduous'):
                            trees += 1
                            continue
                trees += self.quarters(x0, y0)
        self.p.stats['trees'] = trees

    def full_tree(self, x0, y0, kind):
        art, rng = self.art, self.rng
        x, y, _ = art.at(x0, y0, 15, 15)
        x += rng.uniform(-0.6, 0.6)
        y += rng.uniform(-0.6, 0.6)
        for k in (kind, 'small'):
            name = self.pick(k)
            if name is None:
                continue
            rot = int(rng.integers(4))
            if not self.hides(name, rot, x, y):
                art.stand(name, rot, x, y, 0.0, (1.5, 1.5))
                return True
        return False

    def quarters(self, x0, y0):
        """Up to four small plants in the tile's quarters, where the land is free."""
        art, rng, s = self.art, self.rng, self.s
        n = 0
        for q in range(4):
            x, y, _ = art.at(x0, y0, *QUADRANT[q])
            if not s.free(x, y, 2.2):
                continue
            r = rng.random()
            if r < 0.10:
                kind = 'quarter'
            elif r < 0.30:
                kind = 'shrubs'
            elif r < 0.42:
                kind = 'flowers'
            else:
                continue
            name = self.pick(kind)
            rot = int(rng.integers(4))
            if name is None or self.hides(name, rot, x, y):
                continue
            art.stand(name, rot, x, y, 0.0, (1.0, 1.0))
            n += kind == 'quarter'
        return n

    def guests(self):
        s, art, rng = self.s, self.art, self.rng
        X0, Y0 = self.p.land[:2]
        t = self.p.tile
        n = 0
        spots = []
        if hasattr(s, 'path') and s.P == t:
            for j, i in zip(*np.nonzero(s.path)):
                for _ in range(int(rng.choice([0, 0, 1, 1, 2, 3]))):
                    # walk along the path: pick a direction it continues in
                    dirs = [d for d, (di, dj) in enumerate(s.DIRS) if s.path_on(i + di, j + dj)] or [0, 1, 2, 3]
                    d = int(rng.choice(dirs))
                    lane = rng.choice([10, 22])
                    along = rng.uniform(4, 28)
                    gx, gy = (along, lane) if d in (0, 2) else (lane, along)
                    x, y, _ = art.at(X0 + i * t, Y0 + j * t, gx, gy)
                    spots.append((x, y, d))
                    n += 1
        self.p.stats['path_guests'] = n
        m = 0
        for sym in self.p.sc.symbols:
            if sym.kind not in ('ic', 'connector', 'opamp'):
                continue
            x0, y0, x1, y1 = sym.bbox
            cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2 + 6
            for _ in range(30):
                a = rng.uniform(0, 2 * math.pi)
                d = rng.uniform(r * 0.6, r)
                x, y = cx + d * math.cos(a), cy + d * math.sin(a)
                if s.free(x, y, 1.0):
                    spots.append((x, y, int(rng.integers(4))))
                    m += 1
                    if m % 8 == 0:
                        break
        self.p.stats['guests'] = m
        spots.sort(key=lambda q: q[0] + q[1])
        for x, y, d in spots:
            art.peep(x, y, d, int(rng.integers(6)), int(rng.choice(SHIRTS)), int(rng.choice(TROUSERS)))
