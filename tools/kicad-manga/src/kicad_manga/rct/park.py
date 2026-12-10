"""The schematic as a theme park, seen in the isometric view of a 1990s park sim.

The sheet is a plot of park land. Wires are thin cables on little posts (a tile of four 2.54 mm grid steps holds
four of them), ICs are rides and stalls standing on their body outlines, passives are park furniture, and every
differential pair becomes a roller coaster whose two rails are the pair's two wires (`coaster`)."""

import math

import numpy as np

from . import palette as pal
from .raster import COS30, R2, Canvas, shade

AX = math.hypot(1 / R2, 1 / (2 * R2))      # page mm per world mm along the sheet's axes (at scale 1)
ANG = math.degrees(math.atan2(1, 2))       # the sheet's axes on the page, from horizontal
WIRE_Z = 0.7                               # cables hang this high on their posts (mm)


class Park:
    def __init__(self, scene, cfg, game=None):
        self.sc = scene
        self.cfg = cfg
        rc = cfg['rct']
        self.tile = rc['tile_mm']
        self.T = 7.0                                   # thickness of the land slab (mm)
        self.zmax = 60.0                               # headroom above the land (mm)
        self.margin = 24.0
        self.land = self.land_rect()
        X0, Y0, X1, Y1 = self.land
        # pixels per world mm, from the pixels per tile (a tile's width on screen)
        self.k = rc['px_per_tile'] / (2 * self.tile / R2)
        self.S = 1.0
        ppm = self.k / self.S
        u0, u1 = (X0 - Y1) / R2, (X1 - Y0) / R2
        v0 = (X0 + Y0) / (2 * R2) - self.zmax * COS30
        v1 = (X1 + Y1) / (2 * R2) + self.T * COS30
        self.page_w = (u1 - u0) * self.S + 2 * self.margin
        self.page_h = (v1 - v0) * self.S + 2 * self.margin
        # the origin on a whole pixel, so that the tile grid lands on whole pixels like the game's
        origin = (round((self.margin - u0 * self.S) * ppm) / ppm, round((self.margin - v0 * self.S) * ppm) / ppm)
        self.cv = Canvas(round(self.page_w * ppm), round(self.page_h * ppm), ppm, self.S, origin)
        self.art = None
        if game is not None:
            from .art import Art, STEP
            self.art = Art(self, game)
            self.T = self.art.z(2 * STEP)
        self.overlay = []        # (kind, payload) for the vector layer
        self.rng = np.random.default_rng(cfg.get('seed', 42))
        self.stats = {}

    def land_rect(self):
        """The plot of land: everything drawn on the sheet plus a few tiles around, on the tile grid."""
        sc = self.sc
        xs, ys = [], []
        for sg in sc.segs:
            xs += [sg.a[0], sg.b[0]]
            ys += [sg.a[1], sg.b[1]]
        for s in sc.symbols:
            xs += [s.bbox[0], s.bbox[2]]
            ys += [s.bbox[1], s.bbox[3]]
            for t in s.texts:
                xs.append(t.pos[0])
                ys.append(t.pos[1])
        for t in sc.texts:
            xs.append(t.pos[0])
            ys.append(t.pos[1])
        if not xs:
            return 0, 0, sc.W, sc.H
        t = self.tile
        m = self.cfg['rct'].get('border_tiles', 3)
        X0 = max(0.0, (math.floor(min(xs) / t) - m) * t)
        Y0 = max(0.0, (math.floor(min(ys) / t) - m) * t)
        X1 = min(sc.W, (math.ceil(max(xs) / t) + m) * t)
        Y1 = min(sc.H, (math.ceil(max(ys) / t) + m) * t)
        return X0, Y0, X1, Y1

    def report(self):
        st = self.stats
        return [f'{st.get("tracks", 0)} coasters: {st.get("loops", 0)} loops, {st.get("corkscrews", 0)} corkscrews, '
                f'{st.get("helixes", 0)} helixes, {st.get("hills", 0)} hills; '
                f'{st.get("trees", 0)} trees, {st.get("guests", 0) + st.get("path_guests", 0)} guests']

    # -- helpers -----------------------------------------------------------------------
    def page(self, x, y, z=0.0):
        X, Y, _ = self.cv.px(x, y, z)
        return X / self.cv.ppm, Y / self.cv.ppm

    def net_colour(self, net):
        return pal.net_colour(self.sc.net_names.get(net, str(net)), self.sc.net_kind(net))

    # -- the land ---------------------------------------------------------------------
    def ground(self):
        if self.art is not None:
            return self.ground_art()
        cv = self.cv
        X0, Y0, W, H = self.land
        gy, gx = np.mgrid[0:cv.h, 0:cv.w]
        X, Y = gx + 0.5, gy + 0.5
        x, y = cv.unproject_ground(X, Y, 0.0)
        inside = (x >= X0) & (x <= W) & (y >= Y0) & (y <= H)
        cv.rgb[:] = pal.VOID
        # grass: fine speckle plus big soft patches plus a faint checker of tiles
        rng = np.random.default_rng(7)
        speck = rng.random((cv.h, cv.w))
        patch = value_noise(x / 18.0, y / 18.0, 3) * 0.6 + value_noise(x / 6.0, y / 6.0, 11) * 0.4
        t = self.tile
        checker = ((np.floor(x / t) + np.floor(y / t)) % 2) * 0.35
        idx = 1 + patch * 2.2 + checker + (speck - 0.5) * 1.3
        idx = np.clip(np.round(idx), 0, len(pal.GRASS) - 1).astype(int)
        cols = np.array(pal.GRASS, np.uint8)[idx]
        water = getattr(self, 'water', None)
        if water is not None:
            wt = water.water_at(x, y)
            ripple = ((np.floor(X / 3) + np.floor(Y) * 2) % 11 == 0) | ((speck > 0.985))
            wcol = np.array(pal.WATER, np.uint8)[np.clip(1 + (patch * 1.5).astype(int), 0, 2)]
            wcol[ripple] = pal.WATER[3]
            shore = np.array([(196, 176, 120), (180, 160, 110), (164, 146, 100)], np.uint8)[
                np.clip((speck * 3).astype(int), 0, 2)]
            cols = np.where((wt == 2)[..., None], wcol, np.where((wt == 1)[..., None], shore, cols))
        paths = getattr(self, 'paths', None)
        if paths is not None:
            pt = paths.path_at(x, y)
            brick = ((np.floor(x / 1.27) + np.floor(y / 0.85)) % 2) * 10 - (speck > 0.9) * 12
            pc = np.clip(np.array(pal.PATH[1], float)[None, None, :] + brick[..., None], 0, 255).astype(np.uint8)
            cols = np.where((pt == 1)[..., None], pc, np.where((pt == 2)[..., None],
                                                                 np.array(pal.PATH[0], np.uint8) * 0 + 
                                                                 np.array((120, 84, 64), np.uint8), cols))
        cv.rgb[inside] = cols[inside]
        D = ((x + y) * COS30 / R2).astype(np.float32)
        cv.depth[inside] = D[inside]
        self.ground_xy = (x, y)
        # the edges of the plot: earth, then rock
        T = self.T

        def strata(xw, yw, zw, xs, ys):
            band = np.floor((-zw) / 1.6 + 0.3 * np.sin((xw + yw) / 3.0)).astype(int)
            ramp = np.where(band < 2, 0, 1)
            base = np.where(ramp[:, None] == 0,
                            np.array(pal.DIRT, float)[np.clip(3 - band % 4, 0, 3)],
                            np.array(pal.ROCK, float)[np.clip(band % 3, 0, 2)])
            n = (np.sin(xs * 1.7 + ys * 0.9) * 0.5 + 0.5) > 0.82
            return np.where(n[:, None], base * 0.85, base)

        def side(pts, normal):
            k = 0.82 if normal[1] else 0.62
            cv.poly(pts, None, tex=lambda *a: np.clip(strata(*a) * k, 0, 255), lit=False)
        side([(W, Y0, -T), (W, H, -T), (W, H, 0), (W, Y0, 0)], (1, 0, 0))
        side([(X0, H, -T), (W, H, -T), (W, H, 0), (X0, H, 0)], (0, 1, 0))
        # a grass lip along the top edge
        cv.line((W, Y0, -0.05), (W, H, -0.05), pal.GRASS[0], 1)
        cv.line((X0, H, -0.05), (W, H, -0.05), pal.GRASS[0], 1)

    def ground_art(self):
        """The land from the game's own tiles: grass, water a step down, paths, and rock along the plot's edges."""
        from .art import STEP
        art, cv, t = self.art, self.cv, self.tile
        X0, Y0, X1, Y1 = self.land
        cv.rgb[:] = pal.VOID
        nx, ny = int(round((X1 - X0) / t)), int(round((Y1 - Y0) / t))
        sc = getattr(self, 'scenery', None)
        water = sc.water_tiles if sc is not None and getattr(sc, 'water_tiles', None) is not None \
            else np.zeros((ny, nx), bool)
        paths = getattr(self, 'paths', None)
        bottom = -2 * STEP
        for j in range(ny):
            for i in range(nx):
                x0, y0 = X0 + i * t, Y0 + j * t
                if water[j, i]:
                    art.water(x0, y0, -STEP)
                    if i == nx - 1:
                        art.edge(x0, y0, 'x', bottom, -STEP)
                    if j == ny - 1:
                        art.edge(x0, y0, 'y', bottom, -STEP)
                    continue
                art.grass(x0, y0)
                if paths is not None:
                    paths.draw_path_tile(i, j, x0, y0)
                for side, di, dj, last in (('x', 1, 0, i == nx - 1), ('y', 0, 1, j == ny - 1)):
                    if last:
                        art.edge(x0, y0, side, bottom, 0)
                    elif water[j + dj, i + di]:
                        art.edge(x0, y0, side, -STEP, 0)

    # -- wires ------------------------------------------------------------------------
    def wires(self, covered):
        """Cables on posts. covered: {seg index: [(t0, t1)]} parts that a coaster's rails replace."""
        sc, cv = self.sc, self.cv
        hops = crossings(sc.segs, sc.junctions)
        for k, s in enumerate(sc.segs):
            col = self.net_colour(s.net)
            spans = subtract([(0.0, 1.0)], covered.get(k, []))
            L = s.length
            for t0, t1 in spans:
                if (t1 - t0) * L < 0.05:
                    continue
                pts = []
                sorted({t0, t1} | {t for t in hops.get(k, []) if t0 < t < t1})
                hop_ts = [t for t in hops.get(k, []) if t0 < t < t1]
                # sample with bumps where this cable hops over another
                n = max(2, int((t1 - t0) * L / 0.25))
                for i in range(n + 1):
                    t = t0 + (t1 - t0) * i / n
                    z = WIRE_Z
                    for th in hop_ts:
                        d = abs(t - th) * L
                        if d < 1.1:
                            z += 0.9 * math.cos(d / 1.1 * math.pi / 2) ** 2
                    pts.append((s.a[0] + (s.b[0] - s.a[0]) * t, s.a[1] + (s.b[1] - s.a[1]) * t, z))
                # shadow on the grass, posts, then the cable
                a, b = pts[0], pts[-1]
                cv.line((a[0] + .25, a[1] + .25, 0.01), (b[0] + .25, b[1] + .25, 0.01), shade(pal.GRASS[0], .7), 1)
                for i in range(0, n + 1, max(1, int(5.08 / 0.25))):
                    p = pts[i]
                    cv.line((p[0], p[1], 0), (p[0], p[1], p[2]), (70, 60, 50), 1)
                cv.polyline(pts, shade(col, 0.6), 2, bias=-0.01)
                cv.polyline(pts, col, 1)
        for j in sc.junctions:
            net = sc.net_at(j)
            col = self.net_colour(net) if net != -1 else pal.WHITE
            cv.line((j[0], j[1], 0), (j[0], j[1], WIRE_Z + 0.3), (70, 60, 50), 1)
            cv.sphere((j[0], j[1], WIRE_Z + 0.4), 0.45, col)
        for p in sc.no_connects:        # a little red "keep out" cross
            for d in ((1, 1), (1, -1)):
                cv.line((p[0] - d[0] * .8, p[1] - d[1] * .8, 0.5), (p[0] + d[0] * .8, p[1] + d[1] * .8, 0.5),
                        (210, 40, 40), 2)

    def graphics(self):
        """The sheet's own drawings (lines, boxes, circles, arcs, Béziers): low fences along their outline, in the
        line's colour if it has one, with a bed of flowers inside filled shapes."""
        cv = self.cv
        for kind, pts, col, filled in self.sc.graphics:
            rail = col and tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) or (236, 228, 210)
            if filled and len(pts) > 3:
                from .parts import is_convex
                ring = pts[:-1] if math.dist(pts[0], pts[-1]) < 1e-6 else pts
                if is_convex(ring):
                    cv.prism(ring, 0, 0.15, (120, 84, 56), (100, 70, 46))
            # posts every 1.27 mm of length, two rails
            acc = 0.0
            for a, b in zip(pts, pts[1:]):
                L = math.dist(a, b)
                if L < 1e-6:
                    continue
                n = int((acc + L) / 1.27)
                k0 = int(acc / 1.27)
                for k in range(k0 + 1, n + 1):
                    t = (k * 1.27 - acc) / L
                    x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                    cv.line((x, y, 0), (x, y, 1.3), shade(rail, .7), 1)
                acc += L
                for z in (0.6, 1.2):
                    cv.line((a[0], a[1], z), (b[0], b[1], z), rail, 1)

    def pin_wire(self, p, z=WIRE_Z):
        col = self.net_colour(p.net) if p.net != -1 else (200, 200, 200)
        a, b = p.a, p.b
        self.cv.line((a[0], a[1], z), (b[0], b[1], z), shade(col, 0.6), 2, bias=-0.01)
        self.cv.line((a[0], a[1], z), (b[0], b[1], z), col, 1)

    # -- text overlay ------------------------------------------------------------------
    def sheet_texts(self):
        """Net labels (a little signpost at the label's anchor, the name on a banner in the net's colour) and the
        sheet's free text notes."""
        for t in self.sc.texts:
            if t.kind in ('label', 'global', 'hier'):
                x, y = t.pos
                col = self.net_colour(t.net) if t.net != -1 else (200, 200, 200)
                self.cv.line((x, y, 0), (x, y, WIRE_Z + 0.9), (90, 70, 50), 1)
                self.cv.box(x - .25, y - .25, WIRE_Z + 0.9, x + .25, y + .25, WIRE_Z + 1.3, col)
                self.text(t.text, t.pos, t.angle, t.size, t.h, t.v, t.kind, z=WIRE_Z, net=t.net)
            else:
                self.text(t.text, t.pos, t.angle, t.size, t.h, t.v, 'note', z=0.0)

    def text(self, text, pos, angle, size, h='left', v='center', style='label', z=0.0, net=-1, back=None):
        if not text:
            return
        self.overlay.append(('text', dict(text=text, pos=pos, angle=angle, size=size, h=h, v=v, style=style,
                                          z=z, net=net, back=back)))


def crossings(segs, junctions):
    """{seg index: [t]} where a horizontal cable crosses a vertical one of another net without a junction: the
    horizontal one hops over."""
    jkeys = {(round(x * 50), round(y * 50)) for x, y in junctions}
    hs = [(k, s) for k, s in enumerate(segs) if s.horizontal and not s.vertical]
    vs = [(k, s) for k, s in enumerate(segs) if s.vertical and not s.horizontal]
    out = {}
    vs_sorted = sorted(vs, key=lambda ks: ks[1].a[0])
    xs = [s.a[0] for _, s in vs_sorted]
    import bisect
    for k, s in hs:
        y = s.a[1]
        x0, x1 = sorted((s.a[0], s.b[0]))
        i0, i1 = bisect.bisect_left(xs, x0 + 0.05), bisect.bisect_right(xs, x1 - 0.05)
        for _, v in vs_sorted[i0:i1]:
            if v.net == s.net:
                continue
            y0, y1 = sorted((v.a[1], v.b[1]))
            if y0 + 0.05 < y < y1 - 0.05:
                x = v.a[0]
                if (round(x * 50), round(y * 50)) in jkeys:
                    continue
                out.setdefault(k, []).append((x - s.a[0]) / (s.b[0] - s.a[0]))
    return out


def subtract(spans, cuts):
    out = list(spans)
    for c0, c1 in cuts:
        c0, c1 = sorted((c0, c1))
        nxt = []
        for a, b in out:
            if c1 <= a or c0 >= b:
                nxt.append((a, b))
                continue
            if c0 > a:
                nxt.append((a, c0))
            if c1 < b:
                nxt.append((c1, b))
        out = nxt
    return out


def value_noise(x, y, seed):
    """Smooth value noise in [0, 1] on a unit lattice."""
    rng = np.random.default_rng(seed)
    perm = rng.random((257, 257))
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    xi, yi = xi % 256, yi % 256
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b = perm[yi, xi], perm[yi, xi + 1]
    c, d = perm[yi + 1, xi], perm[yi + 1, xi + 1]
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
