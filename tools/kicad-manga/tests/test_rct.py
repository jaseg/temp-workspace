"""Sanity checks for the isometric theme park style."""

import xml.etree.ElementTree as ET
from pathlib import Path

from kicad_manga import config
from kicad_manga.rct import font as pfont
from kicad_manga.rct.parts import colour_code
from kicad_manga.rct.render import build_svg
from kicad_manga.rct.scene import Scene
from kicad_manga.kicad import load

FIXTURE = Path(__file__).parent / 'fixtures' / 'demo.kicad_sch'


def test_renders_demo():
    cfg = config.load()
    cfg['style'] = 'rct'
    cfg['rct']['px_per_tile'] = 24
    svg, park = build_svg(FIXTURE, cfg)
    root = ET.fromstring(svg)
    ns = '{http://www.w3.org/2000/svg}'
    assert root.findall(f'.//{ns}image')
    texts = root.find(f".//{ns}g[@id='text']")
    assert texts is not None and len(texts) > 0
    assert park.image.size[0] > 100


def test_scene_nets():
    sc = Scene(load(FIXTURE))
    assert sc.segs and all(s.net != -1 for s in sc.segs)
    assert sc.symbols


def test_diff_pair_names():
    class Fake(Scene):
        def __init__(self, names):
            self.net_names = dict(enumerate(names))
    pairs = Fake(['USB_DP', 'USB_DM', 'TX_P', 'TX_N', 'CLK+', 'CLK-', 'SDA']).diff_pairs()
    assert sorted(pairs.values()) == ['CLK', 'TX', 'USB']


def test_colour_code():
    assert colour_code('10k')[2] == colour_code('10k')[2]
    assert len(colour_code('4k7')) == 3


def test_font_covers_ascii():
    for c in map(chr, range(32, 127)):
        assert c in pfont.GLYPHS, c
    assert pfont.width('~{RST}') == pfont.width('RST')
