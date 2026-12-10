"""Everything around the circuit: lakes, woods, flowers and the park's guests.

The free land is found on a 1 mm grid: cables, parts, text and coaster tracks are marked with some clearance, and
the distance to the nearest of them decides what goes where: lakes in the widest open spaces, woods of round
trees and conifers where a noise field says so, single trees, bushes and flowers elsewhere, and guests near the
rides and the coaster stations."""

import math

import numpy as np

from . import palette as pal
from .parts import FONT_MM
from . import font as pfont
from .park import value_noise
from .raster import shade

CELL = 1.0


class Scenery:
    def __init__(self, park):
        self.p = park
        self.cv = park.cv
        self.sc = park.sc
        X0, Y0, X1, Y1 = park.land
        self.X0, self.Y0 = X0, Y0
        self.nx, self.ny = int(math.ceil((X1 - X0) / CELL)), int(math.ceil((Y1 - Y0) / CELL))
        self.occ = np.zeros((self.ny, self.nx), bool)
        self.hard = np.zeros((self.ny, self.nx), bool)       # parts: paths go round them
        self.lake = np.zeros((self.ny, self.nx), bool)
        self.rng = np.random.default_rng(park.cfg.get('seed', 42))

    # -- where things are -----------------------------------------------------------------------
    def cell(self, x, y):
        return int((x - self.X0) / CELL), int((y - self.Y0) / CELL)

    def mark_rect(self, x0, y0, x1, y1, pad=0.0, hard=False):
        i0, j0 = self.cell(min(x0, x1) - pad, min(y0, y1) - pad)
        i1, j1 = self.cell(max(x0, x1) + pad, max(y0, y1) + pad)
        i0, j0 = max(i0, 0), max(j0, 0)
        i1, j1 = min(i1, self.nx - 1), min(j1, self.ny - 1)
        if i1 >= i0 and j1 >= j0:
            self.occ[j0:j1 + 1, i0:i1 + 1] = True
            if hard:
                self.hard[j0:j1 + 1, i0:i1 + 1] = True

    def mark_seg(self, a, b, pad):
        L = math.dist(a, b)
        n = max(1, int(L / (CELL * 0.7)))
        for k in range(n + 1):
            t = k / n
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            self.mark_rect(x, y, x, y, pad)

    def plan(self):
        sc, p = self.sc, self.p
        for s in sc.segs:
            self.mark_seg(s.a, s.b, 1.6)
        for s in sc.symbols:
            x0, y0, x1, y1 = s.bbox
            self.mark_rect(x0, y0, x1, y1, 2.2 if s.kind != 'power' else 1.5, hard=s.kind != 'power')
            for q in s.pins:
                self.mark_seg(q.a, q.b, 1.2)
            for t in s.texts:
                self.mark_text(t)
            if s.kind == 'power':
                self.mark_rect(s.pos[0], s.pos[1], s.pos[0], s.pos[1], 3)
        for t in sc.texts:
            self.mark_text(t)
        for j in sc.junctions + sc.no_connects:
            self.mark_rect(j[0], j[1], j[0], j[1], 1.5)
        co = getattr(p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                for a, b in zip(tr.plan, tr.plan[1:]):
                    self.mark_seg(a, b, tr.gauge / 2 + 2.5)
                for f in tr.frames[::5]:
                    self.mark_rect(f.C[0], f.C[1], f.C[0], f.C[1], tr.gauge / 2 + 2.5)
        self.dist = distance(self.occ)
        self.circuit = self.occ.copy()      # what scenery must not hide
        self.lakes()
        self.paths()
        # what the paths took is no longer free
        self.occ |= self.path_cells_mask()
        self.dist = distance(self.occ)

    def mark_text(self, t):
        w, hgt = pfont.lines_size(t.text)
        L = w * t.size * FONT_MM
        H = hgt * t.size * FONT_MM
        x, y = t.pos
        if round(t.angle) % 180 == 90:
            self.mark_rect(x - H, y - L, x + H, y + L, 0.8)
        else:
            self.mark_rect(x - L, y - H, x + L, y + H, 0.8)

    def lakes(self):
        """Ponds where the open land is widest."""
        d = self.dist.copy()
        n = 0
        noise = value_noise(np.arange(self.nx)[None, :] / 9.0 + 0 * np.arange(self.ny)[:, None],
                            np.arange(self.ny)[:, None] / 9.0 + 0 * np.arange(self.nx)[None, :], 21)
        while n < 6:
            j, i = np.unravel_index(np.argmax(d), d.shape)
            r = d[j, i]
            if r < 18:
                break
            R = min(r - 7, 45)
            yy, xx = np.mgrid[0:self.ny, 0:self.nx]
            rr = np.hypot(xx - i, (yy - j) * 1.3)
            shape = rr < R * (0.7 + 0.5 * noise)
            shape &= self.dist > 5
            self.lake |= shape
            d[np.hypot(xx - i, yy - j) < r * 2.2] = 0
            n += 1
        self.water_tiles = None
        if self.p.art is not None:
            self.tile_lakes()
        self.lake_dist = distance(self.lake)
        self.p.water = self       # the ground pass paints the water

    def tile_lakes(self):
        """With the game's tiles, water fills whole tiles: those mostly under a pond and clear of the circuit."""
        t = self.p.tile
        X0, Y0, X1, Y1 = self.p.land
        nx, ny = int(round((X1 - X0) / t)), int(round((Y1 - Y0) / t))
        k = t / CELL
        wt = np.zeros((ny, nx), bool)
        lake = np.zeros_like(self.lake)
        for j in range(ny):
            for i in range(nx):
                a0, a1, b0, b1 = int(i * k), int((i + 1) * k), int(j * k), int((j + 1) * k)
                blk = self.lake[b0:b1, a0:a1]
                if blk.size and blk.mean() > 0.5 and not self.occ[b0:b1, a0:a1].any():
                    wt[j, i] = True
                    lake[b0:b1, a0:a1] = True
        self.water_tiles = wt
        self.lake = lake

    # -- footpaths -----------------------------------------------------------------------------
    def paths(self):
        """A footpath network on a half-tile grid linking the rides, stalls, gates and coaster stations, through
        open land where it can (crossing cables and tracks costs more, parts are in the way)."""
        import heapq
        P = self.p.tile if self.p.art is not None else self.p.tile / 2
        self.P = P
        X0, Y0, X1, Y1 = self.p.land
        gw, gh = int(round((X1 - X0) / P)), int(round((Y1 - Y0) / P))
        self.gw, self.gh = gw, gh
        cost = np.ones((gh, gw))
        blocked = np.zeros((gh, gw), bool)
        k = P / CELL
        for j in range(gh):
            for i in range(gw):
                win = np.s_[int(j * k):int((j + 1) * k), int(i * k):int((i + 1) * k)]
                blk, hard, lake = self.occ[win], self.hard[win], self.lake[win]
                if hard.any() or lake.any():
                    blocked[j, i] = True
                elif blk.any():
                    cost[j, i] = 7.0
        targets = []
        for s in self.sc.symbols:
            if s.kind in ('ic', 'connector', 'opamp', 'hole'):
                x0, y0, x1, y1 = s.bbox
                targets.append(((x0 + x1) / 2, y1 + 3))
        co = getattr(self.p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                if tr.length > 40:
                    targets.append(tr.plan[0])
        cells = []
        for x, y in targets:
            i, j = int((x - X0) // P), int((y - Y0) // P)
            best = None
            for r in range(0, 6):
                for dj in range(-r, r + 1):
                    for di in range(-r, r + 1):
                        if max(abs(di), abs(dj)) != r:
                            continue
                        a, b = i + di, j + dj
                        if 0 <= a < gw and 0 <= b < gh and not blocked[b, a] and cost[b, a] < 2:
                            best = (a, b)
                            break
                    if best:
                        break
                if best:
                    break
            if best:
                cells.append(best)
        path = np.zeros((gh, gw), bool)
        if not cells:
            self.path = path
            return
        cells = sorted(set(cells), key=lambda c: (c[0] - gw / 2) ** 2 + (c[1] - gh / 2) ** 2)
        path[cells[0][1], cells[0][0]] = True
        for c in cells[1:]:
            if path[c[1], c[0]]:
                continue
            # cheapest way from c to the network
            dist = {c: 0.0}
            prev = {}
            pq = [(0.0, c)]
            found = None
            while pq:
                d, (i, j) = heapq.heappop(pq)
                if d > dist.get((i, j), 1e18):
                    continue
                if path[j, i]:
                    found = (i, j)
                    break
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a, b = i + di, j + dj
                    if not (0 <= a < gw and 0 <= b < gh) or blocked[b, a]:
                        continue
                    step = 0.35 if path[b, a] else cost[b, a]
                    # prefer going straight on
                    if (i, j) in prev:
                        pi, pj = prev[(i, j)]
                        if (i - pi, j - pj) != (di, dj):
                            step += 0.6
                    nd = d + step
                    if nd < dist.get((a, b), 1e18) and nd < 400:
                        dist[(a, b)] = nd
                        prev[(a, b)] = (i, j)
                        heapq.heappush(pq, (nd, (a, b)))
            if found is None:
                continue
            n = found
            while n != c:
                path[n[1], n[0]] = True
                n = prev[n]
            path[c[1], c[0]] = True
        self.path = path
        self.p.paths = self

    def path_cells_mask(self):
        out = np.zeros_like(self.occ)
        k = self.P / CELL
        js, is_ = np.nonzero(self.path)
        for j, i in zip(js, is_):
            out[int(j * k):int((j + 1) * k), int(i * k):int((i + 1) * k)] = True
        return out

    # the game's directions 0..3 (sheet up, right, down, left) as steps on the path grid
    DIRS = ((0, -1), (1, 0), (0, 1), (-1, 0))

    def path_on(self, i, j):
        return 0 <= i < self.gw and 0 <= j < self.gh and bool(self.path[j, i])

    def draw_path_tile(self, i, j, x0, y0):
        """A footpath tile from the game's path object, its image picked from the edges and corners it joins."""
        if not self.path_on(i, j):
            return
        from .art import PATH_OFFSETS
        edges = corners = 0
        for d, (di, dj) in enumerate(self.DIRS):
            if self.path_on(i + di, j + dj):
                edges |= 1 << d
        for d in range(4):
            (ai, aj), (bi, bj) = self.DIRS[d], self.DIRS[(d + 1) % 4]
            if edges >> d & 1 and edges >> ((d + 1) % 4) & 1 and self.path_on(i + ai + bi, j + aj + bj):
                corners |= 1 << d
        art = self.p.art
        art.draw(self.path_object(), PATH_OFFSETS[edges | corners << 4], (x0, y0, 0.0), depth=art.flat(0.0),
                 bias=0.01)

    def path_object(self):
        if not hasattr(self, '_path_obj'):
            art = self.p.art
            self._path_obj = next((n for n in ('TARMAC', 'PATHASH', 'PATHCRZY', 'PATHDIRT') if art.has(n)), None)
        return self._path_obj

    def path_at(self, x, y):
        """For ground pixels: 0 none, 1 path, 2 path edge."""
        P = self.P
        X0, Y0 = self.p.land[:2]
        fx, fy = (x - X0) / P, (y - Y0) / P
        i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
        ok = (i >= 0) & (i < self.gw) & (j >= 0) & (j < self.gh)
        ii, jj = np.clip(i, 0, self.gw - 1), np.clip(j, 0, self.gh - 1)
        on = self.path[jj, ii] & ok
        lx, ly = fx - i, fy - j
        e = 0.09

        def nb(di, dj):
            a, b = np.clip(ii + di, 0, self.gw - 1), np.clip(jj + dj, 0, self.gh - 1)
            inside = (ii + di >= 0) & (ii + di < self.gw) & (jj + dj >= 0) & (jj + dj < self.gh)
            return self.path[b, a] & inside
        edge = ((lx < e) & ~nb(-1, 0)) | ((lx > 1 - e) & ~nb(1, 0)) | ((ly < e) & ~nb(0, -1)) | \
               ((ly > 1 - e) & ~nb(0, 1))
        out = np.zeros(x.shape, np.int8)
        out[on] = 1
        out[on & edge] = 2
        return out

    def water_at(self, x, y):
        """For ground pixels at world (x, y): 0 land, 1 shore, 2 water."""
        i = ((x - self.X0) / CELL).astype(int)
        j = ((y - self.Y0) / CELL).astype(int)
        ok = (i >= 0) & (i < self.nx) & (j >= 0) & (j < self.ny)
        out = np.zeros(x.shape, np.int8)
        ii, jj = np.clip(i, 0, self.nx - 1), np.clip(j, 0, self.ny - 1)
        lk = self.lake[jj, ii] & ok
        near = (self.lake_dist[jj, ii] <= 1.6) & ok & ~lk
        out[near] = 1
        out[lk] = 2
        return out

    # -- drawing ------------------------------------------------------------------------------------
    def draw(self):
        if self.p.art is not None:
            from .scenery_art import ArtScenery
            ArtScenery(self).draw()
            return
        self.furniture()
        self.trees()
        self.guests()

    def furniture(self):
        """Lamps, benches and bins along the paths, and guests walking on them."""
        if not hasattr(self, 'path'):
            return
        cv, rng, P = self.cv, self.rng, self.P
        X0, Y0 = self.p.land[:2]
        js, is_ = np.nonzero(self.path)
        n = 0
        for j, i in zip(js, is_):
            x0, y0 = X0 + i * P, Y0 + j * P
            # an edge with grass beyond it gets the furniture
            for di, dj in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                a, b = i + di, j + dj
                if 0 <= a < self.gw and 0 <= b < self.gh and self.path[b, a]:
                    continue
                if (i * 7 + j * 3 + di * 5 + dj) % 4:
                    continue
                cx = x0 + P / 2 + di * P * 0.42
                cy = y0 + P / 2 + dj * P * 0.42
                what = (i * 13 + j * 7) % 5
                if what in (0, 1):            # lamp
                    cv.line((cx, cy, 0), (cx, cy, 3.4), (50, 54, 60), 1)
                    cv.sphere((cx, cy, 3.6), 0.35, (255, 236, 150), flat=True)
                elif what == 2:               # bin
                    cv.box(cx - .35, cy - .35, 0, cx + .35, cy + .35, .9, (60, 110, 60))
                else:                         # bench, along the path's edge
                    if di:
                        cv.box(cx - .3, cy - 1.0, .35, cx + .3, cy + 1.0, .6, (150, 100, 56))
                        cv.box(cx + di * .3 - .1, cy - 1.0, .35, cx + di * .3 + .1, cy + 1.0, 1.1, (130, 86, 48))
                    else:
                        cv.box(cx - 1.0, cy - .3, .35, cx + 1.0, cy + .3, .6, (150, 100, 56))
                        cv.box(cx - 1.0, cy + dj * .3 - .1, .35, cx + 1.0, cy + dj * .3 + .1, 1.1, (130, 86, 48))
            for _ in range(int(rng.integers(0, 3))):
                gx, gy = x0 + rng.uniform(0.8, P - 0.8), y0 + rng.uniform(0.8, P - 0.8)
                self.guest(gx, gy)
                n += 1
        self.p.stats['path_guests'] = n

    def free(self, x, y, r):
        i, j = self.cell(x, y)
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            return False
        return self.dist[j, i] * CELL >= r and not self.lake[j, i] and self.lake_dist[j, i] > r * 0.6

    def trees(self):
        rng = self.rng
        X0, Y0, X1, Y1 = self.p.land
        area = (X1 - X0) * (Y1 - Y0)
        n = int(area / 9)
        xs = rng.uniform(X0 + 1, X1 - 1, n)
        ys = rng.uniform(Y0 + 1, Y1 - 1, n)
        wood = value_noise(xs / 40.0, ys / 40.0, 5)
        conif = value_noise(xs / 60.0, ys / 60.0, 9)
        spots = {}
        placed = []
        for x, y, w, c in zip(xs, ys, wood, conif):
            i, j = self.cell(x, y)
            if not (0 <= i < self.nx and 0 <= j < self.ny):
                continue
            room = self.dist[j, i] * CELL
            # woods away from the circuit, lawns with a tree here and there close to it
            dense = w > 0.5 and room > 9
            if not dense and rng.random() > (0.05 if room > 5 else 0.0):
                continue
            r = 2.2 if dense else 2.6
            if not self.free(x, y, r):
                continue
            key = (int(x / 2.6), int(y / 2.6))
            if any((key[0] + a, key[1] + b) in spots for a in (-1, 0, 1) for b in (-1, 0, 1)):
                continue
            spots[key] = True
            placed.append((x, y, 'conifer' if c > 0.58 else ('blossom' if rng.random() < 0.08 else 'round')))
        # bushes and flowers in the smaller gaps
        m = int(area / 14)
        bx = rng.uniform(X0 + 1, X1 - 1, m)
        by = rng.uniform(Y0 + 1, Y1 - 1, m)
        for x, y in zip(bx, by):
            if rng.random() < 0.5 and self.free(x, y, 1.2):
                placed.append((x, y, 'flowers' if rng.random() < 0.55 else 'bush'))
        placed.sort(key=lambda t: t[0] + t[1])
        for x, y, kind in placed:
            getattr(self, 'tree_' + kind)(x, y)
        self.p.stats['trees'] = sum(1 for t in placed if t[2] in ('round', 'conifer', 'blossom'))

    def tree_round(self, x, y):
        cv = self.cv
        rng = self.rng
        h = rng.uniform(3.0, 5.0)
        r = rng.uniform(1.4, 2.1)
        cv.line((x, y, 0), (x, y, h), (96, 64, 36), 2)
        col = pal.GRASS[int(rng.integers(0, 2))]
        col = shade(col, rng.uniform(0.85, 1.05))
        cv.sphere((x, y, h + r * 0.4), r, col, noise=0.12, seed=int(rng.integers(1 << 30)))
        cv.sphere((x + r * .45, y + r * .2, h - r * .15), r * .7, shade(col, .95), noise=0.12,
                  seed=int(rng.integers(1 << 30)))

    def tree_blossom(self, x, y):
        cv = self.cv
        rng = self.rng
        h = rng.uniform(2.6, 4.0)
        r = rng.uniform(1.4, 1.9)
        cv.line((x, y, 0), (x, y, h), (90, 56, 40), 2)
        col = pal.pick([(236, 150, 190), (250, 200, 220), (240, 230, 120)], f'{x:.2f}')
        cv.sphere((x, y, h + r * 0.4), r, col, noise=0.1, seed=int(rng.integers(1 << 30)))

    def tree_conifer(self, x, y):
        cv = self.cv
        rng = self.rng
        h = rng.uniform(5.0, 8.0)
        r = rng.uniform(1.3, 1.8)
        col = shade((40, 96, 52), rng.uniform(0.85, 1.1))
        cv.line((x, y, 0), (x, y, 1.2), (90, 60, 36), 2)
        tiers = 3
        for t in range(tiers):
            z0 = 0.8 + t * (h - 0.8) / (tiers + 0.6)
            rr = r * (1 - t * 0.25)
            apex = (x, y, z0 + (h - 0.8) / tiers * 1.4)
            n = 8
            for k in range(n):
                a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
                p0 = (x + rr * math.cos(a0), y + rr * math.sin(a0), z0)
                p1 = (x + rr * math.cos(a1), y + rr * math.sin(a1), z0)
                cv.poly([p0, p1, apex], col)

    def tree_bush(self, x, y):
        col = shade(pal.GRASS[1], self.rng.uniform(0.75, 0.95))
        self.cv.sphere((x, y, 0.5), self.rng.uniform(0.6, 0.9), col, noise=0.15, seed=int(self.rng.integers(1 << 30)))

    def tree_flowers(self, x, y):
        rng = self.rng
        col = pal.pick([(230, 60, 60), (250, 220, 60), (250, 250, 250), (200, 90, 200), (250, 140, 40)],
                       f'{x:.3f}{y:.3f}')
        for _ in range(5):
            dx, dy = rng.uniform(-0.8, 0.8, 2)
            self.cv.dot((x + dx, y + dy, 0.15), (40, 100, 30), 1)
            self.cv.dot((x + dx, y + dy, 0.35), col, 1)

    def guests(self):
        """Guests strolling about near the rides and coaster stations."""
        rng = self.rng
        spots = []
        for s in self.sc.symbols:
            if s.kind in ('ic', 'connector', 'opamp'):
                x0, y0, x1, y1 = s.bbox
                spots.append(((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2 + 6, 14))
        co = getattr(self.p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                if tr.length > 40:
                    a = tr.plan[0]
                    spots.append((a[0], a[1], 9, 8))
        n = 0
        for cx, cy, r, count in spots:
            for _ in range(count * 3):
                a = rng.uniform(0, 2 * math.pi)
                d = rng.uniform(r * 0.5, r)
                x, y = cx + d * math.cos(a), cy + d * math.sin(a)
                if not self.free(x, y, 0.8):
                    continue
                self.guest(x, y)
                n += 1
                count -= 1
                if count <= 0:
                    break
        # and a few wanderers
        X0, Y0, X1, Y1 = self.p.land
        for _ in range(400):
            x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
            if self.free(x, y, 1.2):
                self.guest(x, y)
                n += 1
        self.p.stats['guests'] = n

    def guest(self, x, y):
        cv = self.cv
        rng = self.rng
        shirt = pal.BRIGHT[int(rng.integers(0, len(pal.BRIGHT)))]
        legs = pal.pick([(40, 40, 70), (70, 50, 40), (30, 30, 30), (90, 90, 120)], f'{x:.3f}')
        skin = pal.pick([(240, 200, 160), (210, 160, 120), (160, 110, 80), (110, 76, 56)], f'{y:.3f}')
        cv.line((x, y, 0), (x, y, 0.55), legs, 1)
        cv.line((x, y, 0.6), (x, y, 1.15), shirt, 2)
        cv.dot((x, y, 1.45), skin, 2)
        if rng.random() < 0.15:          # a balloon
            col = pal.BRIGHT[int(rng.integers(0, len(pal.BRIGHT)))]
            cv.line((x + .2, y - .2, 1.2), (x + .3, y - .3, 2.6), (220, 220, 220), 1)
            cv.sphere((x + .3, y - .3, 2.9), 0.35, col)


def distance(occ):
    """Chebyshev-ish distance (in cells) from each free cell to the nearest occupied one, by repeated dilation."""
    d = np.where(occ, 0, 10 ** 6).astype(np.int32)
    cur = occ.copy()
    k = 0
    while not cur.all() and k < 120:
        k += 1
        nb = cur.copy()
        nb[1:, :] |= cur[:-1, :]
        nb[:-1, :] |= cur[1:, :]
        nb[:, 1:] |= cur[:, :-1]
        nb[:, :-1] |= cur[:, 1:]
        if k % 2 == 0:           # diagonals every other step: close to round
            nb[1:, 1:] |= cur[:-1, :-1]
            nb[:-1, :-1] |= cur[1:, 1:]
            nb[1:, :-1] |= cur[:-1, 1:]
            nb[:-1, 1:] |= cur[1:, :-1]
        new = nb & ~cur
        d[new] = k
        cur = nb
    if not occ.any():
        d[:] = 120
    return d
