"""The game-like windows in the page's corners, outside the land: the park's name and the title block, a legend,
a map of the park and the park's status. They are vector drawings with the pixel font, in a look of our own."""

import base64
import io
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

from .. import kicad
from ..svg import num, tag
from . import font as pfont
from . import palette as pal

PANEL = (78, 96, 120)
PANEL_HI = (140, 160, 186)
PANEL_LO = (34, 42, 56)
TITLE = (150, 62, 46)
TITLE_HI = (200, 104, 80)
INK = (255, 255, 255)
INK_DIM = (210, 220, 236)
INSET = (46, 56, 72)

KIND_NAMES = {'steel': 'Steel looping coaster', 'wooden': 'Wooden coaster', 'mine': 'Mine train',
              'flume': 'Log flume', 'bobsled': 'Bobsled coaster'}


def rgb(c):
    return '#%02x%02x%02x' % tuple(int(v) for v in c[:3])


class UI:
    def __init__(self, park, sch, path, cfg):
        self.p = park
        self.sch = sch
        self.path = path
        self.cfg = cfg

    # -- pieces -----------------------------------------------------------------------------
    def label(self, text, x, y, px, col=INK, align='left', shadow=True):
        w, _ = pfont.lines_size(text)
        ox = {'left': 0, 'center': -w / 2, 'right': -w}[align]
        d = pfont.path(text)
        out = []
        if shadow:
            out.append(tag('path', d=d, fill=rgb(PANEL_LO), transform=f'translate({num(ox + 1)} 1)'))
        out.append(tag('path', d=d, fill=rgb(col), transform=f'translate({num(ox)} 0)'))
        return tag('g', out, transform=f'translate({num(x)} {num(y)}) scale({num(px)})')

    def window(self, x, y, w, h, title, px, body):
        """A window: bevelled panel, title bar with a close box, then body (already placed)."""
        b = px
        tb = 13 * px
        out = [
            tag('rect', x=x, y=y, width=w, height=h, fill=rgb(PANEL_LO)),
            tag('rect', x=x, y=y, width=w - b, height=h - b, fill=rgb(PANEL_HI)),
            tag('rect', x=x + b, y=y + b, width=w - 2 * b, height=h - 2 * b, fill=rgb(PANEL)),
            tag('rect', x=x + b, y=y + b, width=w - 2 * b, height=tb, fill=rgb(TITLE)),
            tag('rect', x=x + b, y=y + b, width=w - 2 * b, height=b, fill=rgb(TITLE_HI)),
            self.label(title, x + w / 2, y + b + 3 * px, px, align='center'),
        ]
        cx = x + w - b - tb + px
        out += [tag('rect', x=cx, y=y + b + px, width=tb - 2 * px, height=tb - 2 * px, fill=rgb(PANEL_LO)),
                tag('rect', x=cx, y=y + b + px, width=tb - 3 * px, height=tb - 3 * px, fill=rgb((200, 60, 50))),
                self.label('x', cx + (tb - 3 * px) / 2, y + b + 3 * px, px, align='center', shadow=False)]
        return tag('g', out + body)

    def corners(self):
        """(x, y) page positions of the land's four corners: top, right, bottom, left."""
        p = self.p
        X0, Y0, X1, Y1 = p.land
        return (p.page(X0, Y0), p.page(X1, Y0, -p.T), p.page(X1, Y1, -p.T), p.page(X0, Y1, -p.T))

    def fit(self, corner, aspect, frac=0.8):
        """The largest window of width/height `aspect` in a corner triangle of the page, as (x, y, w, h)."""
        p = self.p
        m = p.margin * 0.5
        top, right, bottom, left = self.corners()
        W, H = p.page_w, p.page_h
        if corner == 'tl':
            ax, ay = top[0] - m, left[1] - m          # legs of the free triangle
            ox, oy, sx, sy = m, m, 1, 1
        elif corner == 'tr':
            ax, ay = W - top[0] - m, right[1] - m
            ox, oy, sx, sy = W - m, m, -1, 1
        elif corner == 'bl':
            ax, ay = bottom[0] - m, H - left[1] - m
            ox, oy, sx, sy = m, H - m, 1, -1
        else:
            ax, ay = W - bottom[0] - m, H - right[1] - m
            ox, oy, sx, sy = W - m, H - m, -1, -1
        # w / ax + h / ay <= frac with w = aspect h
        h = frac / (aspect / ax + 1 / ay)
        w = aspect * h
        x = ox if sx > 0 else ox - w
        y = oy if sy > 0 else oy - h
        return x, y, w, h

    # -- the windows ---------------------------------------------------------------------------------
    def draw(self):
        self.p.ui += [self.title_window(), self.legend_window(), self.map_window(), self.status_window()]

    def title_window(self):
        sch = self.sch
        tb = sch.title_block
        stem = re.sub(r'^[0-9a-f]{8}-', '', Path(self.path).stem)
        title = self.cfg['title'].get('title') or (tb.title if tb is not None else '') or stem
        sub = self.cfg['title'].get('subtitle') or kicad.title_comment(tb, 1)
        rows = []
        if tb is not None:
            for k, v in (('Company', tb.company), ('Revision', tb.rev), ('Date', tb.date)):
                if v:
                    rows.append((k, str(v)))
        rows.append(('Paper', kicad.paper_name(sch)))
        pages = [p.page for p in sch.sheet_instances]
        if pages and pages[0]:
            rows.append(('Sheet', str(pages[0])))
        lines = 4 + len(rows) + (1 if sub else 0)
        tw = max(pfont.width(title) * 2 + 16, max(pfont.width(f'{k}: {v}') for k, v in rows) + 16, 160)
        aspect = tw / ((lines + 2) * 11 + 14)
        x, y, w, h = self.fit('tl', aspect, 0.85)
        px = w / tw
        body = []
        cy = y + 18 * px
        body.append(self.label(title, x + w / 2, cy, px * 2, col=(255, 232, 120), align='center'))
        cy += 22 * px
        if sub:
            body.append(self.label(sub, x + w / 2, cy, px, col=INK_DIM, align='center'))
            cy += 12 * px
        body.append(tag('rect', x=x + 6 * px, y=cy, width=w - 12 * px, height=px, fill=rgb(PANEL_LO)))
        cy += 6 * px
        for k, v in rows:
            body.append(self.label(f'{k}:', x + 8 * px, cy, px, col=INK_DIM))
            body.append(self.label(v, x + w - 8 * px, cy, px, align='right'))
            cy += 11 * px
        return self.window(x, y, w, h, 'Park information', px, body)

    def legend_window(self):
        p = self.p
        co = getattr(p, 'coasters', None)
        kinds = {}
        if co is not None:
            for tr in co.tracks:
                kinds.setdefault(tr.kind, []).append(pal.family(tr.name))
        items = []
        for k, fams in kinds.items():
            fams = sorted(set(f for f in fams if f))
            items.append(('coaster', k, f'{KIND_NAMES[k]}: {", ".join(fams)[:60]}'))
        items += [
            ('note', None, 'Diff pairs are coasters: the two rails are the two wires'),
            ('wire', (200, 120, 220), 'Cable: a wire on little posts, 4 to a tile'),
            ('wire', pal.GROUND_WIRE, 'Ground cable (dark), supply cables warm colours'),
            ('box', (150, 146, 136), 'IC: a ride or stall on its body, pin names on the plot'),
            ('box', (214, 48, 44), 'Op amp: big-top tent;  connector: entrance gate'),
            ('box', (222, 196, 150), 'Resistor: barrier in its colour code'),
            ('box', (60, 150, 200), 'Capacitor: two signboards facing each other'),
            ('box', (50, 110, 50), 'Inductor / ferrite: a row of bushes'),
            ('box', (255, 230, 120), 'LED: lamp post;  test point: balloon'),
            ('box', (226, 52, 36), 'Supply: flag pole;  ground: drain'),
            ('box', (210, 40, 40), 'No-connect: red cross;  crossing cables hop'),
        ]
        tw = max(pfont.width(t) for _, _, t in items) + 40
        th = len(items) * 11 + 26
        x, y, w, h = self.fit('tr', tw / th, 0.8)
        px = w / tw
        body = []
        cy = y + 20 * px
        for kind, c, text in items:
            ix = x + 8 * px
            if kind == 'coaster':
                col = {'steel': (214, 48, 44), 'wooden': (150, 140, 130), 'mine': (120, 120, 130),
                       'flume': (52, 110, 180), 'bobsled': (236, 236, 240)}[c]
                tie = {'steel': (110, 30, 30), 'wooden': (110, 72, 40), 'mine': (96, 64, 36),
                       'flume': (120, 80, 40), 'bobsled': (150, 150, 160)}[c]
                for i in range(6):
                    body.append(tag('rect', x=ix + (2 + i * 3) * px, y=cy - px, width=px, height=9 * px,
                                    fill=rgb(tie)))
                body.append(tag('rect', x=ix, y=cy, width=20 * px, height=2 * px, fill=rgb(col)))
                body.append(tag('rect', x=ix, y=cy + 5 * px, width=20 * px, height=2 * px, fill=rgb(col)))
            elif kind == 'wire':
                body.append(tag('rect', x=ix, y=cy + 3 * px, width=20 * px, height=2 * px, fill=rgb(c)))
            elif kind == 'box':
                body.append(tag('rect', x=ix + 5 * px, y=cy, width=9 * px, height=7 * px, fill=rgb(c),
                                stroke=rgb(PANEL_LO), stroke_width=px * .6))
            body.append(self.label(text, ix + 26 * px, cy, px, col=INK if kind != 'note' else (255, 232, 120)))
            cy += 11 * px
        return self.window(x, y, w, h, 'Legend', px, body)

    def map_window(self):
        """A small map of the park, turned like the view."""
        p = self.p
        X0, Y0, X1, Y1 = p.land
        s = 1.6     # mm per map pixel
        mw, mh = int((X1 - X0) / s) + 1, int((Y1 - Y0) / s) + 1
        img = np.zeros((mh, mw, 3), np.uint8)
        img[:] = pal.GRASS[2]
        sc = getattr(p, 'scenery', None)
        if sc is not None:
            yy, xx = np.mgrid[0:mh, 0:mw]
            wx, wy = X0 + (xx + .5) * s, Y0 + (yy + .5) * s
            wt = sc.water_at(wx, wy)
            img[wt == 2] = pal.WATER[1]
            if hasattr(sc, 'path'):
                pt = sc.path_at(wx, wy)
                img[pt > 0] = pal.PATH[2]

        def put(x, y, c):
            i, j = int((x - X0) / s), int((y - Y0) / s)
            if 0 <= i < mw and 0 <= j < mh:
                img[j, i] = c

        def line(a, b, c):
            n = int(math.dist(a, b) / s) + 1
            for k in range(n + 1):
                put(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, c)
        for sg in p.sc.segs:
            line(sg.a, sg.b, p.net_colour(sg.net))
        co = getattr(p, 'coasters', None)
        if co is not None:
            for tr in co.tracks:
                for a, b in zip(tr.plan, tr.plan[1:]):
                    line(a, b, tr.colour)
        for sym in p.sc.symbols:
            if sym.kind in ('ic', 'connector', 'opamp'):
                x0, y0, x1, y1 = sym.bbox
                for yv in np.arange(y0, y1, s):
                    line((x0, yv), (x1, yv), pal.BRIGHT[pal.h(sym.ref + sym.lib_id) % len(pal.BRIGHT)])
        im = Image.fromarray(img).rotate(-45, resample=Image.NEAREST, expand=True, fillcolor=(20, 22, 30))
        im = im.resize((im.width, max(1, im.height // 2)), Image.NEAREST)
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        href = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
        # the window in font pixels: 200 wide, the map scaled to fit
        mwp = 184
        mhp = mwp * im.height / im.width
        aspect = 200 / (mhp + 28)
        x, y, w, h = self.fit('bl', aspect, 0.8)
        px = w / 200
        body = [tag('rect', x=x + 6 * px, y=y + 18 * px, width=(mwp + 4) * px, height=(mhp + 4) * px,
                    fill=rgb(INSET)),
                tag('image', x=x + 8 * px, y=y + 20 * px, width=mwp * px, height=mhp * px,
                    preserveAspectRatio='none', href=href,
                    style='image-rendering:pixelated;image-rendering:crisp-edges;image-rendering:optimizeSpeed')]
        return self.window(x, y, w, h, 'Map', px, body)

    def status_window(self):
        p = self.p
        st = p.stats
        co = getattr(p, 'coasters', None)
        kinds = {}
        if co is not None:
            for tr in co.tracks:
                kinds[tr.kind] = kinds.get(tr.kind, 0) + 1
        rides = sum(1 for s in p.sc.symbols if s.kind in ('ic', 'opamp', 'connector'))
        nets = len({sg.net for sg in p.sc.segs})
        rows = [('Coasters', str(st.get('tracks', 0))),
                ('Vertical loops', str(st.get('loops', 0))),
                ('Corkscrews', str(st.get('corkscrews', 0))),
                ('Helixes', str(st.get('helixes', 0))),
                ('Airtime hills', str(st.get('hills', 0))),
                ('Rides and stalls', str(rides)),
                ('Parts', str(sum(1 for s in p.sc.symbols if s.kind != 'power'))),
                ('Nets', str(nets)),
                ('Guests', str(st.get('guests', 0) + st.get('path_guests', 0))),
                ('Trees', str(st.get('trees', 0)))]
        tw = 170
        th = len(rows) * 11 + 26
        x, y, w, h = self.fit('br', tw / th, 0.75)
        px = w / tw
        body = []
        cy = y + 20 * px
        for k, v in rows:
            body.append(self.label(k, x + 8 * px, cy, px, col=INK_DIM))
            body.append(self.label(v, x + w - 8 * px, cy, px, col=(255, 232, 120), align='right'))
            cy += 11 * px
        return self.window(x, y, w, h, 'Park status', px, body)
