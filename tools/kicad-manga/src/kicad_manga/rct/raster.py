"""A tiny z-buffered rasteriser for the isometric view.

The camera looks at the sheet in the classic 2:1 "isometric" pixel-art projection: the sheet's x axis runs down to
the right, its y axis down to the left, and z (height, in mm) straight up. Everything is drawn without
anti-aliasing, so edges come out as the stair-stepped lines of pixel art.

World coordinates are mm on the sheet (y down, like KiCad) plus a height z in mm."""

import math

import numpy as np

R2 = math.sqrt(2)
COS30 = math.cos(math.radians(30))

# light from the upper left of the screen, a bit in front
_L = np.array([-0.35, 0.55, 1.0])
LIGHT = _L / np.linalg.norm(_L)
_TOP = LIGHT[2]


def shade(rgb, k):
    """rgb scaled by k (k > 1 lightens towards white)."""
    r, g, b = rgb[:3]
    if k <= 1:
        return (int(r * k), int(g * k), int(b * k))
    t = min(1.0, k - 1)
    return (int(r + (255 - r) * t), int(g + (255 - g) * t), int(b + (255 - b) * t))


def light(normal):
    """Brightness for a face with this normal: 1 for a flat top, less for the sides."""
    n = np.asarray(normal, float)
    ln = np.linalg.norm(n)
    if ln == 0:
        return 1.0
    d = float(n @ LIGHT) / ln
    return 0.5 + 0.5 * max(-0.2, d) / _TOP


class Canvas:
    def __init__(self, width_px, height_px, ppm, scale, origin):
        """ppm: pixels per page mm; scale: page mm per world mm along the screen axes; origin: page position (mm)
        of the world origin."""
        self.w, self.h = int(width_px), int(height_px)
        self.ppm, self.s = ppm, scale
        self.ox, self.oy = origin
        self.rgb = np.zeros((self.h, self.w, 3), np.uint8)
        self.depth = np.full((self.h, self.w), -np.inf, np.float32)
        self.k = self.ppm * self.s

    # -- projection --------------------------------------------------------------
    def px(self, x, y, z=0.0):
        """World point -> (pixel x, pixel y, depth). Depth grows towards the viewer."""
        k = self.k
        X = (x - y) / R2 * k + self.ox * self.ppm
        Y = ((x + y) / (2 * R2) - z * COS30) * k + self.oy * self.ppm
        D = (x + y) * COS30 / R2 + z * 0.5
        return X, Y, D

    def pxa(self, P):
        P = np.asarray(P, float)
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        X, Y, D = self.px(x, y, z)
        return np.stack([X, Y, D], -1)

    def unproject_ground(self, X, Y, z=0.0):
        """Pixel coordinates -> world (x, y) on the plane at height z."""
        k = self.k
        u = (X - self.ox * self.ppm) / k * R2           # x - y
        v = ((Y - self.oy * self.ppm) / k + z * COS30) * 2 * R2   # x + y
        return (u + v) / 2, (v - u) / 2

    # -- primitives --------------------------------------------------------------
    def _write(self, xs, ys, ds, cols):
        """Depth-tested scatter of pixels; when the same pixel comes up twice the nearest one wins."""
        m = (xs >= 0) & (xs < self.w) & (ys >= 0) & (ys < self.h)
        if not m.all():
            xs, ys, ds = xs[m], ys[m], ds[m]
            cols = cols[m] if cols.ndim == 2 else cols
        if xs.size == 0:
            return
        m = ds > self.depth[ys, xs] - 1e-4
        if not m.any():
            return
        xs, ys, ds = xs[m], ys[m], ds[m]
        if cols.ndim == 2:
            cols = cols[m]
        order = np.argsort(ds, kind='stable')
        xs, ys, ds = xs[order], ys[order], ds[order]
        if cols.ndim == 2:
            cols = cols[order]
        self.depth[ys, xs] = ds
        self.rgb[ys, xs] = cols

    def tri(self, A, B, C, color, tex=None, bias=0.0):
        """A flat triangle in world coordinates. color: rgb, or with tex a function (x, y, z arrays of world
        coordinates, pixel xs, ys) -> (n, 3) colours."""
        P = self.pxa([A, B, C])
        (x0, y0, d0), (x1, y1, d1), (x2, y2, d2) = P
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            return
        X0, X1 = int(math.floor(min(x0, x1, x2))), int(math.ceil(max(x0, x1, x2)))
        Y0, Y1 = int(math.floor(min(y0, y1, y2))), int(math.ceil(max(y0, y1, y2)))
        X0, Y0 = max(X0, 0), max(Y0, 0)
        X1, Y1 = min(X1, self.w - 1), min(Y1, self.h - 1)
        if X1 < X0 or Y1 < Y0:
            return
        gx, gy = np.meshgrid(np.arange(X0, X1 + 1), np.arange(Y0, Y1 + 1))
        cx, cy = gx + 0.5, gy + 0.5
        w0 = ((x1 - cx) * (y2 - cy) - (x2 - cx) * (y1 - cy)) / area
        w1 = ((x2 - cx) * (y0 - cy) - (x0 - cx) * (y2 - cy)) / area
        w2 = 1 - w0 - w1
        e = -1e-6
        m = (w0 >= e) & (w1 >= e) & (w2 >= e)
        if not m.any():
            return
        w0, w1, w2 = w0[m], w1[m], w2[m]
        xs, ys = gx[m], gy[m]
        ds = (w0 * d0 + w1 * d1 + w2 * d2 + bias).astype(np.float32)
        if tex is not None:
            A, B, C = (np.asarray(p, float) for p in (A, B, C))
            W = w0[:, None] * A + w1[:, None] * B + w2[:, None] * C
            cols = np.asarray(tex(W[:, 0], W[:, 1], W[:, 2], xs, ys), np.uint8)
        else:
            cols = np.array(color[:3], np.uint8)
        self._write(xs, ys, ds, cols)

    def poly(self, pts, color, tex=None, bias=0.0, lit=True):
        """A flat convex polygon, shaded by its normal unless lit=False."""
        if len(pts) < 3:
            return
        if lit and tex is None:
            a, b, c = (np.asarray(p, float) for p in pts[:3])
            n = np.cross(b - a, c - a)
            if n[2] < 0 or (n[2] == 0 and n @ np.array([1, 1, 0]) < 0):
                n = -n
            color = shade(color, light(n))
        for i in range(1, len(pts) - 1):
            self.tri(pts[0], pts[i], pts[i + 1], color, tex, bias)

    def face(self, pts, color, normal, bias=0.0):
        self.poly(pts, shade(color, light(normal)), bias=bias, lit=False)

    def box(self, x0, y0, z0, x1, y1, z1, top, side=None, side2=None, bias=0.0):
        """An axis-aligned box: its top and the two sides that face the camera (+x and +y)."""
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        side = side or top
        side2 = side2 or side
        self.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top, (0, 0, 1), bias)
        if z1 - z0 > 1e-6:
            self.face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], side2, (1, 0, 0), bias)
            self.face([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], side, (0, 1, 0), bias)

    def prism(self, base, z0, z1, top, side, bias=0.0, top_tex=None):
        """A vertical prism over a convex polygon in the ground plane (counter-clockwise or not)."""
        n = len(base)
        cx = sum(p[0] for p in base) / n
        cy = sum(p[1] for p in base) / n
        for i in range(n):
            a, b = base[i], base[(i + 1) % n]
            nx, ny = b[1] - a[1], -(b[0] - a[0])
            mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
            if nx * mx + ny * my < 0:
                nx, ny = -nx, -ny
            if nx + ny <= 0:       # faces away from the camera
                continue
            self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], side,
                      (nx, ny, 0), bias)
        if top is not None:
            self.poly([(p[0], p[1], z1) for p in base], top, tex=top_tex, bias=bias, lit=top_tex is None)

    def line(self, A, B, color, width=1.0, bias=0.0):
        """A line of `width` pixels between world points, drawn as a square brush stamped along it."""
        (xa, ya, da), (xb, yb, db) = self.pxa([A, B])
        L = max(abs(xb - xa), abs(yb - ya))
        n = max(2, int(math.ceil(L * 2)) + 1)
        t = np.linspace(0, 1, n)
        X = xa + (xb - xa) * t
        Y = ya + (yb - ya) * t
        D = da + (db - da) * t + bias
        r = max(0.0, (width - 1) / 2)
        offs = np.arange(-math.floor(r + 1e-9), math.floor(r + 1e-9) + 1) if r > 0 else np.array([0])
        if width > 1 and len(offs) < width:      # even widths: one more pixel on the bottom right
            offs = np.append(offs, offs[-1] + 1)
        ox, oy = np.meshgrid(offs, offs)
        xs = (np.floor(X)[:, None] + ox.ravel()[None, :]).ravel().astype(int)
        ys = (np.floor(Y)[:, None] + oy.ravel()[None, :]).ravel().astype(int)
        ds = np.repeat(D, ox.size).astype(np.float32)
        self._write(xs, ys, ds, np.array(color[:3], np.uint8))

    def polyline(self, pts, color, width=1.0, bias=0.0):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, color, width, bias)

    def dot(self, P, color, size=1, bias=0.0):
        X, Y, D = self.px(*P)
        xs, ys = np.meshgrid(np.arange(size) - size // 2, np.arange(size) - size // 2)
        self._write((xs.ravel() + int(math.floor(X))), (ys.ravel() + int(math.floor(Y))),
                    np.full(xs.size, D + bias, np.float32), np.array(color[:3], np.uint8))

    def sphere(self, C, r, color, noise=0.0, seed=0, flat=False, squash=1.0):
        """A ball (tree crowns, heads, lamps): a disc on screen with a depth bump and soft pixel shading."""
        X, Y, D = self.px(*C)
        rp = max(r * self.k, 0.7)        # the projection is orthographic, so a ball stays round
        X0, X1 = int(math.floor(X - rp)), int(math.ceil(X + rp))
        Y0, Y1 = int(math.floor(Y - rp * squash)), int(math.ceil(Y + rp * squash))
        gx, gy = np.meshgrid(np.arange(X0, X1 + 1), np.arange(Y0, Y1 + 1))
        dx = (gx + 0.5 - X) / rp
        dy = (gy + 0.5 - Y) / (rp * squash)
        rr = dx * dx + dy * dy
        m = rr <= 1.0
        if not m.any():
            return
        dx, dy, rr = dx[m], dy[m], rr[m]
        xs, ys = gx[m], gy[m]
        dz = np.sqrt(np.maximum(0, 1 - rr))
        ds = (D + dz * r).astype(np.float32)
        if flat:
            k = np.ones_like(dx)
        else:
            # light from the upper left on screen
            k = 0.62 + 0.5 * np.clip(-0.55 * dx - 0.65 * dy + 0.55 * dz, -0.2, 1.0)
        if noise:
            rng = np.random.default_rng(seed)
            k = k + rng.normal(0, noise, k.shape)
        k = np.clip(k, 0.35, 1.25)
        k = np.round(k * 6) / 6           # a few shades only, like a palette ramp
        base = np.array(color[:3], float)
        cols = np.where(k[:, None] <= 1, base * k[:, None], base + (255 - base) * (k[:, None] - 1))
        self._write(xs, ys, ds, np.clip(cols, 0, 255).astype(np.uint8))

    def obox(self, C, T, N, U, hl, hw, hh, color, top=None):
        """An oriented box centred on C with half sizes along its own axes T (length), N (width), U (height).
        Only the faces turned towards the camera are drawn."""
        C, T, N, U = (np.asarray(v, float) for v in (C, T, N, U))
        view = np.array([COS30 / R2, COS30 / R2, 0.5])
        for ax, hs, others in ((T, hl, ((N, hw), (U, hh))), (N, hw, ((T, hl), (U, hh))),
                               (U, hh, ((T, hl), (N, hw)))):
            for sgn in (1, -1):
                nrm = ax * sgn
                if nrm @ view <= 0:
                    continue
                c = C + nrm * hs
                (a, ha), (b, hb) = others
                pts = [tuple(c + a * ha * i + b * hb * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                col = top if (top is not None and ax is U and sgn > 0) else color
                self.face(pts, col, nrm)

    def blit(self, img, left, top, depth, bias=0.0, clip=None):
        """Draw an RGBA sprite (h, w, 4) with its top-left pixel at (left, top). depth: a number (the whole sprite
        at one depth, like a cardboard cut-out standing at its anchor) or a function (xs, ys) -> depths."""
        h, w = img.shape[:2]
        ys, xs = np.nonzero(img[..., 3])
        if xs.size == 0:
            return
        cols = img[ys, xs, :3]
        xs = xs + int(round(left))
        ys = ys + int(round(top))
        if clip is not None:
            keep = clip(xs + 0.5, ys + 0.5)
            xs, ys, cols = xs[keep], ys[keep], cols[keep]
            if xs.size == 0:
                return
        if callable(depth):
            ds = np.asarray(depth(xs + 0.5, ys + 0.5), np.float32) + bias
        else:
            ds = np.full(xs.size, depth + bias, np.float32)
        self._write(xs, ys, ds, cols)

    def ground_depth(self, z=0.0):
        """A depth function for sprites lying flat at height z (mm)."""
        def f(X, Y):
            x, y = self.unproject_ground(X, Y, z)
            return (x + y) * COS30 / R2 + z * 0.5
        return f
