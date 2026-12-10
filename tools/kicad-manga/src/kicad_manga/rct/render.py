"""Schematic file -> isometric theme park SVG (one big pixel-art raster plus a vector text layer), and the SVG
-> PDF."""

import base64
import io

from PIL import Image

from ..kicad import load
from ..render import write_pdf as svg_to_pdf
from ..svg import num, tag
from . import font as pfont
from . import palette as pal
from .park import ANG, AX, Park
from .parts import FONT_MM, Parts
from .scene import Scene
from .coaster import Coasters
from .scenery import Scenery

PIXELATED = 'image-rendering:pixelated;image-rendering:crisp-edges;image-rendering:optimizeSpeed'
TILE = 1024

# text styles: fill, outline, banner fill, banner edge
STYLES = {
    'label': ((255, 255, 255), (30, 24, 30), None, None),
    'global': ((255, 255, 255), (60, 16, 50), (176, 52, 120), (96, 20, 64)),
    'hier': ((255, 255, 255), (16, 30, 70), (52, 100, 180), (20, 46, 100)),
    'pin': ((255, 255, 255), (24, 20, 24), None, None),
    'ref': ((255, 226, 80), (40, 28, 10), None, None),
    'value': ((170, 232, 255), (12, 30, 50), None, None),
    'power': ((255, 255, 255), (60, 10, 10), None, None),
    'note': ((255, 250, 230), (40, 34, 28), None, None),
    'sign': ((255, 226, 80), (30, 20, 10), (60, 40, 30), (30, 20, 10)),
    'ui': ((255, 255, 255), (20, 20, 20), None, None),
}


def rgb(c):
    return '#%02x%02x%02x' % tuple(int(v) for v in c[:3])


class Drawer:
    def __init__(self, park):
        self.p = park

    def tiles(self, img, ppm):
        out = []
        for y in range(0, img.height, TILE):
            for x in range(0, img.width, TILE):
                t = img.crop((x, y, min(img.width, x + TILE + 1), min(img.height, y + TILE + 1)))
                buf = io.BytesIO()
                t = t.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
                t.save(buf, 'PNG', optimize=False, compress_level=9)
                href = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
                out.append(tag('image', x=x / ppm, y=y / ppm, width=t.width / ppm, height=t.height / ppm,
                               preserveAspectRatio='none', style=PIXELATED, href=href))
        return out

    def text(self, d):
        p = self.p
        text = d['text']
        x, y = d['pos']
        X, Y = p.page(x, y, d['z'])
        ang = round(d['angle']) % 360
        vertical = ang in (90, 270)
        rot = -ANG if vertical else ANG
        fp = d['size'] * FONT_MM * AX * p.S          # page mm per font pixel
        w, hgt = pfont.lines_size(text)
        hj = d['h']
        ox = {'left': 0, 'center': -w / 2, 'right': -w}[hj]
        oy = {'top': 0, 'center': -hgt / 2, 'bottom': -hgt}[d['v']]
        fill, outline, back, edge = STYLES.get(d['style'], STYLES['note'])
        if d['style'] == 'label' and d['net'] != -1:
            back = pal.net_colour(p.sc.net_names.get(d['net'], ''), p.sc.net_kind(d['net']))
            back = tuple(int(c * 0.55) for c in back)
            edge = tuple(int(c * 0.6) for c in back)
        parts = []
        if back is not None:
            # net labels on a see-through banner, so that the park shows through
            see = d['style'] in ('label', 'global', 'hier')
            parts.append(tag('rect', x=ox - 2, y=oy - 2, width=w + 4, height=hgt + 4, fill=rgb(back),
                             fill_opacity=0.55 if see else None, stroke=rgb(edge),
                             stroke_opacity=0.7 if see else None, stroke_width=1))
        dpath = pfont.path(text, 'left' if hj == 'left' else ('right' if hj == 'right' else 'center'))
        parts.append(tag('path', d=dpath, transform=f'translate({num(ox)} {num(oy)})', fill=rgb(fill),
                         stroke=rgb(outline), stroke_width=1.6 if back is None else 0, stroke_linejoin='miter',
                         style='paint-order:stroke'))
        return tag('g', parts, transform=f'translate({num(X)} {num(Y)}) rotate({num(rot)}) scale({num(fp)})')

    def svg(self, img):
        p = self.p
        ppm = p.cv.ppm
        body = [tag('rect', x=0, y=0, width=p.page_w, height=p.page_h, fill=rgb(pal.VOID)),
                tag('g', self.tiles(img, ppm), id='park')]
        order = {'pin': 0, 'value': 1, 'ref': 2, 'note': 3, 'power': 4, 'label': 5, 'hier': 6, 'global': 6,
                 'sign': 7}
        texts = sorted((d for k, d in p.overlay if k == 'text'), key=lambda d: order.get(d['style'], 3))
        body.append(tag('g', [self.text(d) for d in texts], id='text'))
        body.extend(p.ui)
        return str(tag('svg', body, xmlns='http://www.w3.org/2000/svg', width=f'{num(p.page_w)}mm',
                       height=f'{num(p.page_h)}mm', viewBox=f'0 0 {num(p.page_w)} {num(p.page_h)}'))


def build_svg(path, cfg):
    sch = load(path)
    scene = Scene(sch)
    game = None
    if cfg['rct'].get('data'):
        from .gamedata import Game
        game = Game(cfg['rct']['data'])
        cfg['rct']['px_per_tile'] = 64          # the game's own sprite scale
    park = Park(scene, cfg, game)
    park.ui = []
    covered = {}
    if cfg['rct'].get('coasters', True):
        co = Coasters(park)
        co.build()
        covered = co.covered
        park.coasters = co
    scenery = Scenery(park)
    park.scenery = scenery
    scenery.plan()
    park.ground()
    park.wires(covered)
    park.sheet_texts()
    park.graphics()
    Parts(park).draw()
    if getattr(park, 'coasters', None):
        park.coasters.draw()
    scenery.draw()
    img = Image.fromarray(park.cv.rgb)
    from .ui import UI
    UI(park, sch, path, cfg).draw()
    svg = Drawer(park).svg(img)
    park.image = img
    return svg, park


def write_pdf(svg, path):
    svg_to_pdf(svg, [], path)
