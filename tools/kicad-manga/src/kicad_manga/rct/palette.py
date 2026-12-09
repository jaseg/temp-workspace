"""Colours: saturated, slightly earthy, like a 1990s park sim, but our own."""

import colorsys
import zlib

GRASS = [(54, 110, 34), (66, 126, 40), (78, 142, 46), (92, 156, 56), (106, 168, 66)]
DIRT = [(92, 62, 36), (112, 78, 46), (132, 94, 56), (150, 110, 66)]
ROCK = [(88, 84, 80), (108, 104, 98), (128, 122, 114)]
VOID = (12, 12, 16)
WATER = [(40, 92, 160), (52, 110, 180), (70, 132, 196), (120, 172, 220)]
PAVING = [(150, 146, 136), (166, 162, 150), (182, 178, 166)]
PATH = [(170, 120, 96), (184, 134, 106), (196, 148, 118)]

WHITE = (236, 236, 228)
BLACK = (24, 22, 26)
WOOD = (132, 86, 48)
WOOD_DARK = (92, 58, 32)
STEEL = (150, 156, 164)

# the bright colours rides and stalls are painted in
BRIGHT = [(214, 48, 44), (236, 128, 32), (240, 200, 40), (60, 168, 60), (40, 140, 200), (54, 76, 196),
          (140, 64, 180), (224, 92, 160), (40, 176, 168), (170, 200, 40)]

GROUND_WIRE = (52, 46, 58)
SUPPLY_WIRES = [(226, 52, 36), (240, 120, 30), (232, 180, 30), (200, 40, 100)]


def h(s):
    return zlib.crc32(str(s).encode())


def pick(seq, s):
    return seq[h(s) % len(seq)]


def hsv(hh, s, v):
    r, g, b = colorsys.hsv_to_rgb(hh % 1.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def family(name):
    """Net name family: the part before the last _ or trailing digits, so that buses share a hue."""
    import re
    n = re.sub(r'[~{}]', '', name or '')
    n = re.sub(r'[0-9]+[PN]?$', '', n)
    n = re.sub(r'_[^_]*$', '', n) if '_' in n else n
    return n or name


def net_colour(name, kind):
    if kind == 'ground':
        return GROUND_WIRE
    if kind == 'supply':
        return pick(SUPPLY_WIRES, name)
    fam = family(name)
    hue = (h(fam) % 360) / 360
    # keep away from the grass greens so wires read on the lawn
    if 0.2 < hue < 0.42:
        hue = (hue + 0.33) % 1
    return hsv(hue + (h(name) % 7 - 3) * 0.012, 0.55 + (h(name) % 3) * 0.1, 0.95)


RESISTOR_BANDS = [(20, 20, 20), (120, 70, 30), (210, 40, 40), (240, 130, 30), (240, 220, 40), (50, 160, 60),
                  (40, 90, 210), (150, 60, 190), (130, 130, 130), (250, 250, 250)]
