"""Buildings for the ICs from the game's own building kit: wall pieces round the IC's body and a gabled roof of
roof pieces on top (when the user gives their game data, see `art`).

The game puts walls on tile edges and roofs on whole tiles; an IC's body is rarely a whole number of tiles, so
pieces are laid a tile at a time from both ends of each side and overlap in the middle (they look the same, so the
seam doesn't show), and the two halves of the roof are clipped where they meet at the ridge. Every piece takes its
depth from the plane it lies in (a wall's face, a roof slope), so the pieces hide each other the way the game
sorts them."""

import numpy as np

from .raster import COS30, R2

WALL_H = 32            # one storey, game units
ROOF_RISE = 32         # a roof piece climbs this much across one tile

# style: walls (plain, window, door), roof pieces (plain slope, slope with a chimney), colours
STYLES = [
    dict(name='brick', plain='WBRICK01', window='WBRICK03', door='WBRICK05', slope='RBRICK08',
         chimney='RBRICK07', colour=(None, None, None)),
    dict(name='georgian', plain='WGEORG01', window='WGEORG05', door='WGEORG03', slope='RGEORG06',
         chimney='RGEORG05', colour=(26, None, None)),
    dict(name='tudor', plain='WTUDOR01', window='WTUDOR03', door='WTUDOR05', slope='RTUDOR03',
         chimney='RTUDOR03', colour=(None, None, None),
         # two-storey Tudor houses stand on a brick ground floor, the way park builders like to do them
         lower=dict(plain='WBRICK01', window='WBRICK03', door='WBRICK05')),
]


class Building:
    def __init__(self, park):
        self.p = park
        self.art = park.art
        self.cv = park.cv
        self.u = self.art.u
        self.T = park.tile

    # -- geometry ------------------------------------------------------------------------------
    def on_plane(self, X, Y, a, b, c, d):
        """World points under pixels (X, Y) on the plane a x + b y + c z = d, and their depths."""
        cv = self.cv
        k = cv.k
        u0 = (X - cv.ox * cv.ppm) / k * R2               # x - y
        v0 = (Y - cv.oy * cv.ppm) / k                    # (x + y) / (2 R2) - z cos30
        # x = (s + u0) / 2, y = (s - u0) / 2, z = (s / (2 R2) - v0) / cos30; solve the plane for s = x + y
        A = a / 2 + b / 2 + c / (2 * R2 * COS30)
        B = a * u0 / 2 - b * u0 / 2 - c * v0 / COS30
        s = (d - B) / A
        x, y = (s + u0) / 2, (s - u0) / 2
        z = (s / (2 * R2) - v0) / COS30
        D = s * COS30 / R2 + 0.5 * z
        return x, y, z, D

    def edge_on(self, plane):
        a, b, c, _ = plane
        return abs(a / 2 + b / 2 + c / (2 * R2 * COS30)) < 0.05

    def plane_depth(self, a, b, c, d):
        return lambda X, Y: self.on_plane(X, Y, a, b, c, d)[3]

    def spots(self, lo, hi):
        """Starts of tile-long pieces covering [lo, hi]: from lo forward and from hi back, meeting in the middle."""
        T = self.T
        n = max(1, int(np.ceil((hi - lo) / T - 1e-6)))
        if n == 1:
            return [lo] if hi - lo >= T * 0.99 else [lo, hi - T]
        out = [lo + i * T for i in range(n // 2 + n % 2)]
        out += [hi - T - i * T for i in range(n // 2)]
        return sorted(out)

    # -- the building ---------------------------------------------------------------------------
    def draw(self, x0, y0, x1, y1, style_index, storeys=1):
        st = STYLES[style_index % len(STYLES)]
        if not all(self.art.has(n) for n in (st['plain'], st['slope'])):
            st = STYLES[0]
        H = WALL_H * storeys
        self.walls(st, x0, y0, x1, y1, H)
        self.gables(st, x0, y0, x1, y1, H)
        self.roof(st, x0, y0, x1, y1, H)

    def walls(self, st, x0, y0, x1, y1, H):
        art, T = self.art, self.T
        cols = st['colour']
        storeys = H // WALL_H
        for side in ('back', 'left', 'front', 'right'):
            along_x = side in ('back', 'front')
            lo, hi = (x0, x1) if along_x else (y0, y1)
            starts = self.spots(lo, hi)
            mid = (lo + hi) / 2
            for k, p in enumerate(starts):
                for f in range(storeys):
                    z = art.z(f * WALL_H)
                    kit = st.get('lower', st) if (f == 0 and storeys > 1) else st
                    name = kit['plain']
                    if side in ('front', 'right'):
                        centre = abs(p + T / 2 - mid) < T / 2 + 1e-6
                        if f == 0 and side == 'front' and centre:
                            name = kit['door']
                        elif k % 2 == 1 or f > 0:
                            name = kit['window']
                    if not art.has(name):
                        name = kit['plain']
                    clip = self.clip_box(x0, y0, x1, y1, -1, art.z(H) + 1, self.side_plane(side, x0, y0, x1, y1))
                    self.wall_piece(name, side, p, z, x0, y0, x1, y1, cols, clip)

    def side_plane(self, side, x0, y0, x1, y1):
        u = self.u
        return {'back': (0, 1, 0, y0), 'front': (0, 1, 0, y1 - u), 'left': (1, 0, 0, x0 + u),
                'right': (1, 0, 0, x1 - u)}[side]

    def wall_piece(self, name, side, p, z, x0, y0, x1, y1, cols, clip):
        """One wall piece starting at p along the given side, z up, as the game places walls on a tile's edges."""
        u = self.u
        if side == 'back':        # sheet -y edge: game -x edge, image 1, offset (0, 0)
            P, img = (p, y0, z), 1
        elif side == 'front':     # sheet +y edge: game +x edge, image 1, offset (31, 0)
            P, img = (p, y1 - u, z), 1
        elif side == 'left':      # sheet -x edge: game -y edge, image 0, offset (2, 1)
            P, img = (x0 + u, p + 2 * u, z), 0
        else:                     # sheet +x edge: game +y edge, image 0, offset (1, 31)
            P, img = (x1 - u, p + u, z), 0
        plane = self.side_plane(side, x0, y0, x1, y1)
        self.art.draw(name, img, P, depth=self.plane_depth(*plane), bias=0.01, colours=cols, clip=clip)

    def gables(self, st, x0, y0, x1, y1, H):
        """The triangles under the roof at both ends of the ridge, from the building's own wall pieces cut to the
        roof's outline."""
        art, T = self.art, self.T
        along_x = (x1 - x0) >= (y1 - y0)
        zb = art.z(H)
        slope = art.z(ROOF_RISE) / T
        c0, c1 = (y0, y1) if along_x else (x0, x1)
        half = (c1 - c0) / 2
        zr = zb + slope * half
        n = int(np.ceil((zr - zb) / art.z(WALL_H) - 1e-6))
        kit = st
        for side in (('left', 'right') if along_x else ('back', 'front')):
            plane = self.side_plane(side, x0, y0, x1, y1)

            def keep(X, Y, plane=plane):
                x, y, z, _ = self.on_plane(X, Y, *plane)
                c = y if along_x else x
                top = zb + slope * np.minimum(c - c0, c1 - c)
                return (z >= zb - 0.1) & (z <= top + 0.1) & (c >= c0 - 0.1) & (c <= c1 + 0.1)
            for k, p in enumerate(self.spots(c0, c1)):
                for f in range(n):
                    self.wall_piece(kit['plain'], side, p, zb + f * art.z(WALL_H), x0, y0, x1, y1, st['colour'], keep)

    def clip_box(self, x0, y0, x1, y1, z0, z1, plane):
        """Keep the pixels whose point on plane lies within the box (a little slack)."""
        e = 0.15

        def keep(X, Y):
            x, y, z, _ = self.on_plane(X, Y, *plane)
            return (x >= x0 - e) & (x <= x1 + e) & (y >= y0 - e) & (y <= y1 + e) & (z >= z0 - e) & (z <= z1 + e)
        return keep

    def roof(self, st, x0, y0, x1, y1, H):
        """Two roof slopes rising from the long sides to a ridge along the middle."""
        art, T = self.art, self.T
        along_x = (x1 - x0) >= (y1 - y0)
        zb = art.z(H)
        slope = art.z(ROOF_RISE) / T          # mm up per mm in
        if along_x:
            a0, a1, c0, c1 = x0, x1, y0, y1
        else:
            a0, a1, c0, c1 = y0, y1, x0, x1
        mid = (c0 + c1) / 2
        half = (c1 - c0) / 2
        rows = max(1, int(np.ceil(half / T - 1e-6)))
        starts = self.spots(a0, a1)
        for side in (-1, 1):         # -1: the slope rising from c0, +1: from c1
            eave = c0 if side < 0 else c1
            # z = zb + slope * (distance in from the eave), as a x + b y + c z = d over the across coordinate
            m, d = (-slope, zb - slope * c0) if side < 0 else (slope, zb + slope * c1)
            plane = (0.0, m, 1.0, d) if along_x else (m, 0.0, 1.0, d)
            lo_c, hi_c = (c0, mid) if side < 0 else (mid, c1)
            zr = zb + slope * half                 # the ridge
            if self.edge_on(plane):
                # this slope faces away, seen edge-on: take depth and clipping from an upright plane along its
                # middle, cut at the ridge's height
                cm = (eave + mid) / 2
                plane = (0.0, 1.0, 0.0, cm) if along_x else (1.0, 0.0, 0.0, cm)
                lo_c, hi_c = c0 - T, c1 + T
            for r in range(rows):
                cpos = eave - side * r * T          # the row's eave-side edge
                tile_c = cpos if side < 0 else cpos - T
                z = art.z(H + r * ROOF_RISE)
                for k, p in enumerate(starts):
                    # the slope pieces carry their own gable ends; a chimney on the top row's ends
                    end = k == 0 or k == len(starts) - 1
                    name = st['slope']
                    if end and r == rows - 1 and side < 0 and art.has(st['chimney']):
                        name = st['chimney']
                    if not art.has(name):
                        name = st['slope']
                    rot = self.roof_rotation(along_x, side)
                    if along_x:
                        ox, oy = p, tile_c
                    else:
                        ox, oy = tile_c, p
                    # full-tile scenery: anchored at the tile's centre (game offset 15, 15)
                    P = (ox + 15 * self.u, oy + 15 * self.u, z)
                    if along_x:
                        box = (a0, lo_c, a1, hi_c)
                    else:
                        box = (lo_c, a0, hi_c, a1)
                    clip = self.clip_box(*box, zb - 0.3, zr + 0.05, plane)
                    art.draw(name, rot, P, depth=self.plane_depth(*plane), bias=0.02, colours=st['colour'],
                             clip=None if self.NOCLIP else clip)

    def roof_rotation(self, along_x, side):
        """A roof piece's rotation for a slope rising from the c0 side (side -1) or the c1 side (+1). Rotation r
        rises towards game direction r + 1 (0 sheet up, 1 right, 2 down, 3 left), as found by laying them out."""
        if along_x:
            rise = 2 if side < 0 else 0
        else:
            rise = 1 if side < 0 else 3
        return (rise + 1) & 3

    NOCLIP = False
