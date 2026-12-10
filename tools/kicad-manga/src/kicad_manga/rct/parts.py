"""Symbols as park things.

- ICs: rides and stalls standing on a paved plot the size of their body; the pin names are painted on the plot
  around the building. Small ones are stalls with striped awnings, square ones carousels, big ones halls.
- Op amps: triangular big-top tents pointing at their output.
- Connectors: entrance gates, with a booth per pin.
- Resistors: little striped barriers in their colour code; capacitors two signboards facing each other; inductors
  and ferrite beads a row of clipped bushes; LEDs lamp posts; test points balloons; supplies flag poles, grounds
  drains; mounting holes fountains. Anything else is its drawing raised from the ground."""

import math
import re

from . import font as pfont
from . import palette as pal
from .park import WIRE_Z
from .raster import shade

FONT_MM = 1.0 / 7 * 0.95     # world mm per font pixel, per mm of KiCad text size


def text_w(text, size):
    w, _ = pfont.lines_size(text)
    return w * size * FONT_MM


class Parts:
    def __init__(self, park):
        self.p = park
        self.cv = park.cv
        self.sc = park.sc

    def draw(self):
        for s in sorted(self.sc.symbols, key=lambda s: s.pos[0] + s.pos[1]):
            getattr(self, 'draw_' + s.kind, self.draw_other)(s)
            self.fields(s)

    # -- shared -----------------------------------------------------------------------
    def pins(self, s, z=WIRE_Z):
        for q in s.pins:
            self.p.pin_wire(q, z)

    def body_rect(self, s):
        if s.rects:
            return max(s.rects, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        return s.bbox

    def fields(self, s):
        if s.kind == 'power':
            # the supply's name right at the foot of its flag pole (or next to its drain)
            q = s.pins[0] if s.pins else None
            x, y = (q.a if q else s.pos)
            for t in s.texts:
                self.p.text(t.text, (x + 1.1, y + 1.1), 0, t.size, 'left', 'center', t.kind, z=0.2)
            return
        for t in s.texts:
            style = t.kind
            self.p.text(t.text, t.pos, t.angle, t.size, t.h, t.v, style, z=0.3)

    def pin_names(self, s, rect):
        """Pin names inside the body, next to their pins; returns how far they reach in from each side."""
        x0, y0, x1, y1 = rect
        reach = {'l': 0.0, 'r': 0.0, 't': 0.0, 'b': 0.0}
        for q in s.pins:
            if not s.show_pin_names or not q.name or q.name == '~':
                continue
            (ax, ay), (bx, by) = q.a, q.b
            dx, dy = bx - ax, by - ay
            L = math.hypot(dx, dy) or 1
            ux, uy = dx / L, dy / L                 # pointing into the body
            size = 1.0
            off = 0.6
            px, py = bx + ux * off, by + uy * off
            w = text_w(q.name, size)
            if abs(ux) > abs(uy):
                side = 'l' if ux > 0 else 'r'
                self.p.text(q.name, (px, py), 0, size, 'left' if ux > 0 else 'right', 'center', 'pin', z=0.6)
            else:
                side = 't' if uy > 0 else 'b'
                self.p.text(q.name, (px, py), 90, size, 'right' if uy > 0 else 'left', 'center', 'pin', z=0.6)
            reach[side] = max(reach[side], w + off + 0.6)
        return reach

    # -- ICs: rides and stalls ---------------------------------------------------------
    def plot(self, rect, col=pal.PAVING[1], h=0.5):
        x0, y0, x1, y1 = rect
        cv = self.cv

        def paving(xw, yw, zw, xs, ys):
            import numpy as np
            ix = np.floor(xw / 1.27).astype(int)
            iy = np.floor(yw / 1.27).astype(int)
            k = ((ix + iy) % 2) * 0.06 + ((ix * 7 + iy * 13) % 5 == 0) * -0.05
            base = np.array(col, float)
            edge = (np.abs(xw / 1.27 - np.round(xw / 1.27)) < 0.08) | (np.abs(yw / 1.27 - np.round(yw / 1.27)) < 0.08)
            k = k - edge * 0.12
            return np.clip(base[None, :] * (1 + k)[:, None], 0, 255)
        cv.poly([(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], None, tex=paving, lit=False)
        cv.face([(x1, y0, 0), (x1, y1, 0), (x1, y1, h), (x1, y0, h)], shade(col, .85), (1, 0, 0))
        cv.face([(x0, y1, 0), (x1, y1, 0), (x1, y1, h), (x0, y1, h)], shade(col, .85), (0, 1, 0))

    def draw_ic(self, s):
        rect = self.body_rect(s)
        x0, y0, x1, y1 = rect
        self.pins(s)
        self.plot(rect)
        reach = self.pin_names(s, rect)
        bx0, by0 = x0 + reach['l'] + 0.8, y0 + reach['t'] + 0.8
        bx1, by1 = x1 - reach['r'] - 0.8, y1 - reach['b'] - 0.8
        if bx1 - bx0 < 3 or by1 - by0 < 3:          # no room left: a kiosk in the middle
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            bx0, bx1 = cx - 1.5, cx + 1.5
            by0, by1 = cy - 1.5, cy + 1.5
        w, d = bx1 - bx0, by1 - by0
        if self.p.art is not None:
            from .building_art import Building
            area = w * d
            storeys = 2 if area > 700 and not self.second_storey_hides(s, (bx0, by0, bx1, by1)) else 1
            b = Building(self.p)
            b.draw(bx0, by0, bx1, by1, pal.h(s.value or s.lib_id), storeys)
            along_x = w >= d
            zs = self.p.art.z(32 * storeys) * 0.75
            if along_x:
                self.p.text(s.value or s.ref, ((bx0 + bx1) / 2, by1), 0, 1.6, 'center', 'bottom', 'sign', z=zs)
            else:
                self.p.text(s.value or s.ref, (bx1, (by0 + by1) / 2), 90, 1.6, 'center', 'bottom', 'sign', z=zs)
            return
        hsh = pal.h(s.ref + s.lib_id)
        c1 = pal.BRIGHT[hsh % len(pal.BRIGHT)]
        c2 = pal.WHITE if hsh % 3 else pal.BRIGHT[(hsh // 7) % len(pal.BRIGHT)]
        area = w * d
        if 0.75 < w / d < 1.33 and area < 900:
            self.carousel(bx0, by0, bx1, by1, c1, c2)
        elif area > 900:
            self.hall(bx0, by0, bx1, by1, c1, c2, s)
        else:
            self.stall(bx0, by0, bx1, by1, c1, c2)

    def second_storey_hides(self, sym, rect):
        """Would raising the building at rect by a storey hide a cable, label, part or coaster behind it? A point
        is hidden by a wall top at height h when it lies up to h * cos30 * sqrt 2 behind the building along the
        view (towards -x, -y); the second storey (and the roof on it) covers the band between one storey's reach
        and two storeys' reach plus the roof."""
        import math as m
        art = self.p.art
        x0, y0, x1, y1 = rect
        lift = m.cos(m.radians(30)) * m.sqrt(2)
        half = min(x1 - x0, y1 - y0) / 2
        roof = half * art.z(32) / self.p.tile
        t1 = art.z(32) * lift
        t2 = (art.z(64) + roof) * lift

        def hidden(qx, qy):
            lo = max(x0 - qx, y0 - qy, t1)
            hi = min(x1 - qx, y1 - qy, t2)
            return lo <= hi
        pts = []
        for sg in self.sc.segs:
            n = max(1, int(m.dist(sg.a, sg.b)))
            pts += [(sg.a[0] + (sg.b[0] - sg.a[0]) * k / n, sg.a[1] + (sg.b[1] - sg.a[1]) * k / n) for k in range(n + 1)]
        for t in self.sc.texts:
            pts.append(t.pos)
        for o in self.sc.symbols:
            if o is sym:
                continue
            bx0, by0, bx1, by1 = o.bbox
            pts += [(bx0, by0), (bx1, by0), (bx0, by1), (bx1, by1), ((bx0 + bx1) / 2, (by0 + by1) / 2)]
        co = getattr(self.p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                pts += [tuple(f.C[:2]) for f in tr.frames[::10]]
        return any(hidden(qx, qy) for qx, qy in pts)

    def stall(self, x0, y0, x1, y1, c1, c2):
        """Walls, and a hipped roof in stripes of two colours."""
        cv = self.cv
        w, d = x1 - x0, y1 - y0
        hw = min(6.0, 1.2 + 0.35 * min(w, d))
        cv.box(x0, y0, 0.5, x1, y1, hw, (210, 200, 180), (226, 214, 190))
        # counter openings on the visible walls
        for i in range(int(w // 3)):
            xa = x0 + 0.8 + i * 3
            cv.face([(xa, y1 + .01, hw * .45), (xa + 1.6, y1 + .01, hw * .45), (xa + 1.6, y1 + .01, hw * .85),
                     (xa, y1 + .01, hw * .85)], (60, 40, 30), (0, 1, 0))
        self.hip_roof(x0 - .4, y0 - .4, x1 + .4, y1 + .4, hw, min(w, d) * 0.45 + 1, c1, c2)

    def hip_roof(self, x0, y0, x1, y1, z, rise, c1, c2, stripes=1.6):
        cv = self.cv
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        w, d = x1 - x0, y1 - y0
        r = min(w, d) / 2
        if w >= d:
            ra, rb = (x0 + r, cy, z + rise), (x1 - r, cy, z + rise)
        else:
            ra, rb = (cx, y0 + r, z + rise), (cx, y1 - r, z + rise)
        corners = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        # faces: each edge of the base to the ridge
        if w >= d:
            faces = [(corners[0], corners[1], rb, ra), (corners[1], corners[2], rb), (corners[2], corners[3], ra, rb),
                     (corners[3], corners[0], ra)]
        else:
            faces = [(corners[0], corners[1], ra), (corners[1], corners[2], rb, ra), (corners[2], corners[3], rb),
                     (corners[3], corners[0], ra, rb)]
        import numpy as np
        for f in faces:
            a, b = np.array(f[0], float), np.array(f[1], float)
            edge = b - a
            L = np.linalg.norm(edge[:2])
            u = edge / (L or 1)
            n = np.cross(np.array(f[1], float) - np.array(f[0], float), np.array(f[2], float) - np.array(f[0], float))
            if n[2] < 0:
                n = -n
            if n[0] + n[1] + n[2] * 0.8 < -0.01:
                continue
            shade((255, 255, 255), 1)  # unused, keeps shade imported for the linter

            def tex(xw, yw, zw, xs, ys, a=a, u=u):
                t = (xw - a[0]) * u[0] + (yw - a[1]) * u[1]
                band = np.floor(t / stripes).astype(int) % 2
                return np.where(band[:, None] == 0, np.array(c1), np.array(c2))
            lt = light_of(n)
            cv.poly(list(f), None, tex=lambda *A, tex=tex, lt=lt: np.clip(tex(*A) * lt, 0, 255), lit=False)
        cv.line(ra, rb, shade(c1, .6), 1)
        # a flag on top
        top = ra if w < d else rb
        cv.line(top, (top[0], top[1], top[2] + 2.5), (80, 70, 60), 1)
        cv.poly([(top[0], top[1], top[2] + 2.5), (top[0] + 1.2, top[1] - 0.2, top[2] + 2.1),
                 (top[0], top[1], top[2] + 1.7)], c1, lit=False)

    def carousel(self, x0, y0, x1, y1, c1, c2):
        """A round platform, a ring of posts, and a striped cone roof."""
        import numpy as np
        cv = self.cv
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r = min(x1 - x0, y1 - y0) / 2
        n = 24
        ring = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        cv.prism(ring, 0.5, 1.2, (200, 170, 120), (170, 140, 100))
        hp = 1.2 + max(2.0, r * 0.55)
        for i in range(0, n, 3):
            px, py = ring[i]
            px, py = cx + (px - cx) * .85, cy + (py - cy) * .85
            cv.line((px, py, 1.2), (px, py, hp), (230, 200, 90), 1)
            # a horse (a dab of colour) by every post
            cv.sphere((px, py, 1.2 + (hp - 1.2) * (0.35 + 0.25 * (i % 2))), 0.35, pal.BRIGHT[(i * 3) % 10])
        cv.prism([(cx + (p[0] - cx) * .25, cy + (p[1] - cy) * .25) for p in ring], 1.2, hp, (220, 210, 190),
                 (200, 190, 170))
        apex = (cx, cy, hp + r * 0.7 + 1)
        for i in range(n):
            a = (*ring[i], hp)
            b = (*ring[(i + 1) % n], hp)
            nrm = np.cross(np.array(b) - np.array(a), np.array(apex) - np.array(a))
            if nrm[2] < 0:
                nrm = -nrm
            col = c1 if (i // 2) % 2 == 0 else c2
            cv.poly([a, b, apex], col)
        # scalloped edge
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            cv.sphere((m[0], m[1], hp - 0.15), 0.3, c1 if i % 2 else c2, flat=True)
        cv.line(apex, (apex[0], apex[1], apex[2] + 2.5), (80, 70, 60), 1)
        cv.poly([(apex[0], apex[1], apex[2] + 2.5), (apex[0] + 1.2, apex[1] - .2, apex[2] + 2.1),
                 (apex[0], apex[1], apex[2] + 1.7)], c2 if c2 != pal.WHITE else c1, lit=False)

    def hall(self, x0, y0, x1, y1, c1, c2, s):
        """A big ride hall: coloured walls with a band of windows, a flat roof with a parapet, and corner
        towers with pointed caps."""
        cv = self.cv
        w, d = x1 - x0, y1 - y0
        hw = min(14.0, 4 + 0.12 * min(w, d))
        wall = shade(c1, 1.15) if c1 != pal.WHITE else (220, 210, 190)
        cv.box(x0, y0, 0.5, x1, y1, hw, shade(wall, 0.8), wall)
        # windows
        for i in range(int((w - 2) // 2.6)):
            xa = x0 + 1.4 + i * 2.6
            cv.face([(xa, y1 + .01, hw * .55), (xa + 1.2, y1 + .01, hw * .55), (xa + 1.2, y1 + .01, hw * .8),
                     (xa, y1 + .01, hw * .8)], (250, 230, 140), (0, 1, 0))
        for i in range(int((d - 2) // 2.6)):
            ya = y0 + 1.4 + i * 2.6
            cv.face([(x1 + .01, ya, hw * .55), (x1 + .01, ya + 1.2, hw * .55), (x1 + .01, ya + 1.2, hw * .8),
                     (x1 + .01, ya, hw * .8)], (250, 230, 140), (1, 0, 0))
        # a door in the middle of the front
        mx = (x0 + x1) / 2
        cv.face([(mx - 1.5, y1 + .02, 0.5), (mx + 1.5, y1 + .02, 0.5), (mx + 1.5, y1 + .02, hw * .4),
                 (mx - 1.5, y1 + .02, hw * .4)], (50, 34, 28), (0, 1, 0))
        # a low hipped roof in two tones of the second colour
        roof = c2 if c2 != pal.WHITE else shade(c1, .7)
        self.hip_roof(x0 - .3, y0 - .3, x1 + .3, y1 + .3, hw, min(w, d) * 0.3 + 1, shade(roof, .95),
                      shade(roof, .75), stripes=1.27)
        # towers
        tr = min(3.0, min(w, d) * 0.12)
        for cx, cy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            n = 12
            ring = [(cx + tr * math.cos(2 * math.pi * i / n), cy + tr * math.sin(2 * math.pi * i / n))
                    for i in range(n)]
            th = hw + 3
            cv.prism(ring, 0.5, th, wall, wall)
            apex = (cx, cy, th + tr * 2.2)
            for i in range(n):
                cv.poly([(*ring[i], th), (*ring[(i + 1) % n], th), apex], c2 if c2 != pal.WHITE else c1)
        # a sign with the part's value over the door
        self.p.text(s.value or s.ref, ((x0 + x1) / 2, y1), 0, 1.6, 'center', 'bottom', 'sign', z=hw * .45)

    # -- op amps -------------------------------------------------------------------------
    def draw_opamp(self, s):
        self.pins(s)
        poly = max(s.polys + s.lines, key=len)
        pts = [p for p in poly]
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 0.01:
            pts = pts[:-1]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        hsh = pal.h(s.ref)
        c1 = pal.BRIGHT[hsh % len(pal.BRIGHT)]
        self.cv.prism(pts, 0, 0.5, pal.PAVING[1], shade(pal.PAVING[1], .8))
        inner = [(cx + (x - cx) * .8, cy + (y - cy) * .8) for x, y in pts]
        hw = 2.0
        self.cv.prism(inner, 0.5, hw, None, (226, 214, 190))
        apex = (cx, cy, hw + 6)
        import numpy as np
        for i in range(len(inner)):
            a, b = (*inner[i], hw), (*inner[(i + 1) % len(inner)], hw)
            # stripes: split each face into slices
            nsl = 8
            for k in range(nsl):
                t0, t1 = k / nsl, (k + 1) / nsl
                pa = tuple(np.array(a) + (np.array(b) - np.array(a)) * t0)
                pb = tuple(np.array(a) + (np.array(b) - np.array(a)) * t1)
                self.cv.poly([pa, pb, apex], c1 if k % 2 == 0 else pal.WHITE)
        self.cv.line(apex, (apex[0], apex[1], apex[2] + 2.5), (80, 70, 60), 1)
        self.cv.poly([(apex[0], apex[1], apex[2] + 2.5), (apex[0] + 1.2, apex[1] - .2, apex[2] + 2.1),
                      (apex[0], apex[1], apex[2] + 1.7)], c1, lit=False)

    # -- connectors: entrance gates -----------------------------------------------------------
    def draw_connector(self, s):
        self.pins(s)
        rect = self.body_rect(s)
        x0, y0, x1, y1 = rect
        self.plot(rect, (160, 120, 110))
        self.pin_names(s, rect)
        cv = self.cv
        # a booth with a little roof for each pin on the body's edge
        for q in s.pins:
            bx, by = q.b
            if not (x0 - .1 <= bx <= x1 + .1 and y0 - .1 <= by <= y1 + .1):
                continue
            col = pal.BRIGHT[pal.h(q.num) % len(pal.BRIGHT)]
            ux, uy = q.b[0] - q.a[0], q.b[1] - q.a[1]
            L = math.hypot(ux, uy) or 1
            ux, uy = ux / L, uy / L
            cx, cy = bx + ux * 0.9, by + uy * 0.9
            cv.box(cx - .5, cy - .5, 0.5, cx + .5, cy + .5, 2.2, (220, 200, 160))
            cv.poly([(cx - .7, cy - .7, 2.2), (cx + .7, cy - .7, 2.2), (cx, cy, 3.2)], col)
            cv.poly([(cx + .7, cy - .7, 2.2), (cx + .7, cy + .7, 2.2), (cx, cy, 3.2)], col)
            cv.poly([(cx - .7, cy + .7, 2.2), (cx + .7, cy + .7, 2.2), (cx, cy, 3.2)], col)
        # a big arch over the middle
        w, d = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if d > w:
            a, b = (cx, y0 + 1.5), (cx, y1 - 1.5)
        else:
            a, b = (x0 + 1.5, cy), (x1 - 1.5, cy)
        top = 9.0
        for p in (a, b):
            cv.box(p[0] - .7, p[1] - .7, 0.5, p[0] + .7, p[1] + .7, top, (200, 60, 50), (220, 80, 60))
            cv.sphere((p[0], p[1], top + .8), .8, (240, 200, 40))
        cv.box(min(a[0], b[0]) - .5, min(a[1], b[1]) - .5, top - 1.6, max(a[0], b[0]) + .5, max(a[1], b[1]) + .5,
               top - .2, (240, 220, 160), (250, 236, 180))

    # -- passives ---------------------------------------------------------------------------
    def axis(self, s):
        (a, b) = s.pins[0].b, s.pins[1].b
        return a, b

    def draw_res(self, s):
        self.pins(s)
        rect = self.body_rect(s)
        x0, y0, x1, y1 = rect
        long_x = (x1 - x0) >= (y1 - y0)
        h = 1.4
        body = (222, 196, 150) if not s.dnp else (140, 140, 140)
        self.cv.box(x0, y0, 0, x1, y1, h, body)
        bands = colour_code(s.value)
        L = (x1 - x0) if long_x else (y1 - y0)
        for i, c in enumerate(bands):
            t = 0.2 + i * 0.6 / max(1, len(bands) - 1) if len(bands) > 1 else 0.5
            if long_x:
                xa = x0 + L * t - 0.18
                self.cv.box(xa, y0 - .01, 0, xa + .36, y1 + .01, h + .02, c)
            else:
                ya = y0 + L * t - 0.18
                self.cv.box(x0 - .01, ya, 0, x1 + .01, ya + .36, h + .02, c)

    def draw_cap(self, s):
        """A little chip capacitor bridging the gap between its pins: a tan body with metal ends, and the two
        plates standing up out of it as boards, so it never reads as a break in the cable."""
        self.pins(s)
        plates = [l for l in s.lines + s.polys if len(l) >= 2 and math.dist(l[0], l[-1]) > 0.3]
        if len(s.pins) != 2:
            return self.draw_other(s)
        a, b = s.pins[0].b, s.pins[1].b
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        px, py = -uy, ux
        w = 1.0
        if plates:
            w = max(math.dist(l[0], l[-1]) for l in plates) / 2
        polar = 'pol' in s.lib_id.lower()
        body = (196, 160, 110) if not polar else (54, 70, 150)
        metal = (200, 204, 210)
        h = 1.1

        def blk(t0, t1, col, hh):
            pts = [(a[0] + ux * t0 + px * w, a[1] + uy * t0 + py * w), (a[0] + ux * t1 + px * w, a[1] + uy * t1 + py * w),
                   (a[0] + ux * t1 - px * w, a[1] + uy * t1 - py * w), (a[0] + ux * t0 - px * w, a[1] + uy * t0 - py * w)]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.cv.box(min(xs), min(ys), 0, max(xs), max(ys), hh, col)
        e = min(0.45, L * 0.3)
        blk(-0.3, e, metal, h)
        blk(e, L - e, body, h)
        blk(L - e, L + 0.3, metal, h)
        # the two plates as boards on top
        col = (60, 150, 200) if not polar else (230, 230, 240)
        for l in plates:
            p0, p1 = l[0], l[-1]
            x0, x1 = sorted((p0[0], p1[0]))
            y0, y1 = sorted((p0[1], p1[1]))
            self.cv.box(x0 - .12, y0 - .12, h, x1 + .12, y1 + .12, h + 0.7, shade(col, 1.1), col)

    def draw_ind(self, s):
        self.pins(s)
        a, b = self.axis(s)
        ferrite = 'ferrite' in s.lib_id.lower() or s.ref.upper().startswith('FB')
        col = (50, 110, 50) if not ferrite else (40, 80, 50)
        n = 4
        for i in range(n):
            t = (i + .5) / n
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            self.cv.sphere((p[0], p[1], 0.9), 0.85, col, noise=0.12, seed=i)
        if ferrite:
            self.cv.box(min(a[0], b[0]) - .3, min(a[1], b[1]) - .3, 0, max(a[0], b[0]) + .3, max(a[1], b[1]) + .3, .3,
                        (90, 70, 50))

    def draw_led(self, s):
        self.draw_other(s)
        x0, y0, x1, y1 = s.bbox
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        self.cv.line((cx, cy, 0), (cx, cy, 6), (50, 50, 60), 2)
        self.cv.sphere((cx, cy, 6.3), 0.8, (255, 230, 120), flat=True)
        self.cv.sphere((cx, cy, 6.3), 0.5, (255, 255, 220), flat=True)

    def draw_tp(self, s):
        self.pins(s)
        q = s.pins[0]
        x, y = q.b
        col = pal.BRIGHT[pal.h(s.ref) % len(pal.BRIGHT)]
        self.cv.line((x, y, 0.3), (x + .3, y - .3, 5.5), (230, 230, 230), 1)
        self.cv.sphere((x + .3, y - .3, 6.4), 1.0, col)

    def draw_hole(self, s):
        """A round pond with a fountain."""
        x0, y0, x1, y1 = s.bbox
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r = max(1.5, (x1 - x0) / 2)
        n = 20
        ring = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        self.cv.prism(ring, 0, 0.6, None, (170, 165, 150))
        self.cv.prism([(cx + (x - cx) * .85, cy + (y - cy) * .85) for x, y in ring], 0.3, 0.45, pal.WATER[2],
                      pal.WATER[1])
        for i in range(8):
            a = 2 * math.pi * i / 8
            for t in range(6):
                f = t / 5
                self.cv.dot((cx + math.cos(a) * r * .6 * f, cy + math.sin(a) * r * .6 * f,
                             0.5 + 3.0 * math.sin(math.pi * f) + 0.5), pal.WATER[3], 1)
        self.pins(s)

    def draw_power(self, s):
        q = s.pins[0] if s.pins else None
        x, y = (q.a if q else s.pos)
        name = s.value
        if pal.h(name) and re.search(r'GND|VSS|EARTH', name, re.I):
            # a drain: a dark grate in the ground
            self.cv.box(x - .9, y - .9, 0, x + .9, y + .9, 0.12, (70, 70, 74))
            for i in range(4):
                xa = x - .7 + i * .45
                self.cv.line((xa, y - .7, .13), (xa, y + .7, .13), (20, 20, 24), 1)
            if q:
                self.p.pin_wire(q)
        else:
            col = pal.net_colour(name, 'supply')
            if q:
                self.p.pin_wire(q)
            self.cv.line((x, y, 0), (x, y, 5.5), (210, 210, 200), 1)
            self.cv.sphere((x, y, 5.6), 0.3, (240, 200, 60))
            self.cv.poly([(x, y, 5.4), (x + 1.8, y - .4, 4.9), (x, y, 4.2)], col, lit=False)
            self.cv.box(x - .5, y - .5, 0, x + .5, y + .5, .4, (150, 150, 140))

    def draw_xtal(self, s):
        self.draw_other(s)
        x0, y0, x1, y1 = s.bbox
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for i in range(10):
            a = 2 * math.pi * i / 10
            for t in range(7):
                f = t / 6
                self.cv.dot((cx + math.cos(a) * 1.5 * f, cy + math.sin(a) * 1.5 * f,
                             2.2 + 2.6 * math.sin(math.pi * f)), pal.WATER[3], 1)

    def draw_other(self, s):
        """The symbol's drawing, raised a little: filled shapes as low blocks, lines as low walls."""
        self.pins(s)
        hsh = pal.h(s.lib_id)
        col = pal.BRIGHT[hsh % len(pal.BRIGHT)]
        for r in s.rects:
            self.cv.box(r[0], r[1], 0, r[2], r[3], 1.0, shade(col, .9))
        for poly in s.polys:
            pts = poly[:-1] if len(poly) > 3 and math.dist(poly[0], poly[-1]) < 0.01 else poly
            if is_convex(pts):
                self.cv.prism(pts, 0, 1.2, col, shade(col, .8))
            else:
                self.cv.polyline([(x, y, 1.0) for x, y in poly], col, 2)
        for l in s.lines:
            self.cv.polyline([(x, y, 0.8) for x, y in l], shade(col, .7), 2)
        for cx, cy, r in s.circles:
            n = 16
            ring = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
                    for i in range(n)]
            self.cv.polyline([(x, y, 0.8) for x, y in ring + ring[:1]], shade(col, .7), 1)

    draw_diode = draw_other
    draw_nettie = draw_other
    draw_tline = draw_other


def light_of(n):
    from .raster import light
    return light(n)


def is_convex(pts):
    if len(pts) < 3:
        return False
    sign = 0
    for i in range(len(pts)):
        a, b, c = pts[i], pts[(i + 1) % len(pts)], pts[(i + 2) % len(pts)]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) < 1e-9:
            continue
        if sign == 0:
            sign = 1 if z > 0 else -1
        elif (z > 0) != (sign > 0):
            return False
    return True


def colour_code(value):
    """The colour bands of a resistor value like 10k, 4k7, 100R, 1M."""
    v = (value or '').strip().replace('Ω', '').replace('ohm', '')
    m = re.match(r'^([0-9]*)[.,]?([0-9]*)\s*([RkKmM]?)([0-9]*)', v)
    if not m:
        return [pal.RESISTOR_BANDS[1], pal.RESISTOR_BANDS[0], pal.RESISTOR_BANDS[2]]
    a, b, unit, c = m.groups()
    mult = {'': 0, 'R': 0, 'k': 3, 'K': 3, 'm': 6, 'M': 6}[unit]
    if unit and c and not b:
        b = c
    digits = (a + b).lstrip('0') or '0'
    exp = mult - len(b)
    exp += max(0, len(digits) - 2)
    digits = (digits + '00')[:2]
    try:
        d1, d2 = int(digits[0]), int(digits[1])
    except ValueError:
        return [pal.RESISTOR_BANDS[0]] * 3
    exp = max(0, min(9, exp))
    return [pal.RESISTOR_BANDS[d1], pal.RESISTOR_BANDS[d2], pal.RESISTOR_BANDS[exp]]
