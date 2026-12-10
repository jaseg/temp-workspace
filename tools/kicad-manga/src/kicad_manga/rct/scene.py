"""The schematic as plain geometry in mm: wires and nets, symbols with their pins and bodies, labels, and the
differential pairs that become roller coasters."""

import math
import re
from dataclasses import dataclass, field

from ..circuit import UF, prop_value, ref_prefix, shape_points, unit_graphics
from ..kicad import at, fill, font, hidden, justify, lib_symbols, paper_size, rotation, stroke, xy

GROUND = re.compile(r'GND|EARTH|VSS|^0V$|CHASSIS', re.I)
SUPPLY = re.compile(r'^\+|VCC|VDD|VBUS|VBAT|^V[0-9]|[0-9]V[0-9]*$', re.I)
EPS = 0.02


def key(p):
    return (round(p[0] * 50), round(p[1] * 50))


def on_seg(p, a, b, eps=EPS):
    (px, py), (ax, ay), (bx, by) = p, a, b
    L = math.hypot(bx - ax, by - ay)
    if L < 1e-9:
        return math.hypot(px - ax, py - ay) < eps
    if abs((bx - ax) * (py - ay) - (by - ay) * (px - ax)) > eps * L:
        return False
    t = ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L ** 2
    return -eps / L <= t <= 1 + eps / L


@dataclass
class Seg:
    a: tuple
    b: tuple
    net: int = -1

    @property
    def horizontal(self):
        return abs(self.a[1] - self.b[1]) < EPS

    @property
    def vertical(self):
        return abs(self.a[0] - self.b[0]) < EPS

    @property
    def length(self):
        return math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1])


@dataclass
class Pin:
    name: str
    num: str
    a: tuple            # outer end, where wires connect
    b: tuple            # inner end, at the body
    net: int = -1
    shape: str = 'line'
    name_hidden: bool = False


@dataclass
class Text:
    text: str
    pos: tuple
    angle: float        # degrees, as in KiCad (0 reads left to right, 90 bottom to top)
    size: float
    h: str = 'left'
    v: str = 'center'
    kind: str = 'note'  # label, global, hier, ref, value, field, note, pin, power
    net: int = -1


@dataclass
class Symbol:
    ref: str
    value: str
    lib_id: str
    kind: str           # power, res, cap, ind, diode, led, xtal, opamp, ic, connector, tp, hole, nettie, tline, other
    pos: tuple
    angle: float
    pins: list
    rects: list = field(default_factory=list)       # body rectangles (x0, y0, x1, y1)
    polys: list = field(default_factory=list)       # filled body polygons
    lines: list = field(default_factory=list)       # other drawn polylines
    circles: list = field(default_factory=list)     # (cx, cy, r)
    bbox: tuple = None
    unit: int = 1
    texts: list = field(default_factory=list)
    show_pin_names: bool = True
    dnp: bool = False


class Scene:
    def __init__(self, sch):
        self.sch = sch
        self.W, self.H = paper_size(sch)
        self.libs = lib_symbols(sch)
        self.segs = []
        self.symbols = []
        self.texts = []
        self.junctions = [xy(j.at) for j in sch.junctions]
        self.no_connects = [xy(n.at) for n in sch.no_connects]
        self.net_names = {}
        self.graphics = []      # (kind, [points], stroke colour or None, filled)
        self.build()

    def lib(self, sym):
        return self.libs.get(sym.lib_name or sym.lib_id) or self.libs.get(sym.lib_id)

    def inside(self, p, margin=0):
        return -margin <= p[0] <= self.W + margin and -margin <= p[1] <= self.H + margin

    # -------------------------------------------------------------------------
    def build(self):
        for w in self.sch.wires:
            pts = [xy(p) for p in w.points]
            for a, b in zip(pts, pts[1:]):
                if self.inside(a) and self.inside(b) and a != b:
                    self.segs.append(Seg(a, b))
        for sym in self.sch.symbols:
            s = self.symbol(sym)
            if s is not None and self.inside(s.pos):
                self.symbols.append(s)
        self.nets()
        self.labels()
        for s in self.symbols:
            self.fields(s)
        self.sheet_graphics()
        for t in self.sch.texts:
            if self.inside(xy(t.at)) and t.text.strip():
                size, *_ = font(t)
                h, v = justify(t)
                self.texts.append(Text(t.text.replace('\\n', '\n'), xy(t.at), rotation(t), size, h, v, 'note'))

    def sheet_graphics(self):
        """Lines, boxes, circles, arcs and Béziers drawn on the sheet, as polylines."""
        sch = self.sch
        items = [('polyline', g) for g in sch.polylines] + [('rectangle', g) for g in sch.rectangles] + \
            [('circle', g) for g in sch.circles] + [('arc', g) for g in sch.arcs] + \
            [('bezier', g) for g in sch.beziers]
        for ra in getattr(sch, 'rule_areas', []) or []:
            if ra.polyline is not None and ra.polyline.points:
                items.append(('rule_area', ra.polyline))
        for kind, g in items:
            pts = shape_polyline(kind, g)
            if len(pts) < 2:
                continue
            _, _, col = stroke(g)
            ftype, _ = fill(g)
            self.graphics.append((kind, pts, col, ftype not in ('none', None)))

    def nets(self):
        """Union wires, pins, labels and power symbols into nets."""
        n = len(self.segs)
        pin_list = [(s, p) for s in self.symbols for p in s.pins]
        labels = [(lab, k) for lab, k in self.all_labels() if self.inside(at(lab))]
        uf = UF(n + len(pin_list) + len(labels))
        ends = {}
        for k, s in enumerate(self.segs):
            for p in (s.a, s.b):
                ends.setdefault(key(p), []).append(k)
        for ks in ends.values():
            for k in ks[1:]:
                uf.union(ks[0], k)
        # endpoints on another segment's interior (T joints)
        grid = {}
        for k, s in enumerate(self.segs):
            x0, x1 = sorted((s.a[0], s.b[0]))
            y0, y1 = sorted((s.a[1], s.b[1]))
            for gx in range(int(x0 // 10), int(x1 // 10) + 1):
                for gy in range(int(y0 // 10), int(y1 // 10) + 1):
                    grid.setdefault((gx, gy), []).append(k)

        def segs_at(p):
            for k in grid.get((int(p[0] // 10), int(p[1] // 10)), ()):
                s = self.segs[k]
                if on_seg(p, s.a, s.b):
                    yield k
        for k, s in enumerate(self.segs):
            for p in (s.a, s.b):
                for o in segs_at(p):
                    uf.union(k, o)
        for j, (s, p) in enumerate(pin_list):
            for o in segs_at(p.a):
                uf.union(n + j, o)
        pin_at = {}
        for j, (s, p) in enumerate(pin_list):
            pin_at.setdefault(key(p.a), []).append(n + j)
        for ks in pin_at.values():
            for k in ks[1:]:
                uf.union(ks[0], k)
        by_name = {}
        base = n + len(pin_list)
        for j, (lab, kind) in enumerate(labels):
            p = at(lab)
            for o in segs_at(p):
                uf.union(base + j, o)
            for o in pin_at.get(key(p), ()):
                uf.union(base + j, o)
            by_name.setdefault(lab.text, []).append(base + j)
        for j, (s, p) in enumerate(pin_list):         # power symbols name their net
            if s.kind == 'power':
                by_name.setdefault(s.value, []).append(n + j)
        for ks in by_name.values():
            for k in ks[1:]:
                uf.union(ks[0], k)
        names = {}
        for name, ks in by_name.items():
            names.setdefault(uf.find(ks[0]), name)
        for k, s in enumerate(self.segs):
            s.net = uf.find(k)
        for j, (s, p) in enumerate(pin_list):
            p.net = uf.find(n + j)
        self.label_net = {id(lab): uf.find(base + j) for j, (lab, _) in enumerate(labels)}
        self.net_names = names
        # unnamed nets: named after a pin
        for s, p in pin_list:
            if p.net not in self.net_names and s.kind != 'power':
                self.net_names[p.net] = f'Net-({s.ref}-{p.name or p.num})'

    def net_kind(self, net):
        name = self.net_names.get(net, '')
        if GROUND.search(name):
            return 'ground'
        if SUPPLY.search(name):
            return 'supply'
        return 'signal'

    def net_at(self, p):
        for s in self.segs:
            if on_seg(p, s.a, s.b):
                return s.net
        for s in self.symbols:
            for q in s.pins:
                if key(q.a) == key(p):
                    return q.net
        return -1

    # -------------------------------------------------------------------------
    def symbol(self, sym):
        lib = self.lib(sym)
        if lib is None:
            return None
        unit = int(sym.unit or 1)
        style = int(sym.body_style or getattr(sym, 'convert', None) or 1)
        subs = [u for u in lib.units if u.unit_index in (0, unit) and u.demorgan_style in (0, style)]
        ref = prop_value(sym, 'Reference') or '?'
        value = prop_value(sym, 'Value') or ''
        xf = sym.transform_point
        pins = []
        for sub in subs:
            for pin in sub.pins:
                if pin.hide:
                    continue
                px, py, pa = float(pin.at.x), float(pin.at.y), float(pin.at.rotation or 0)
                L = float(pin.length if pin.length is not None else 2.54)
                ux, uy = math.cos(math.radians(pa)), math.sin(math.radians(pa))
                a, b = xf(px, py), xf(px + ux * L, py + uy * L)
                name = (pin.name.value or '') if pin.name is not None else ''
                num = (pin.number.value or '') if pin.number is not None else ''
                pins.append(Pin(name, num, tuple(map(float, a)), tuple(map(float, b)),
                                shape=str(getattr(pin, 'graphical_style', 'line') or 'line')))
        s = Symbol(ref, value, sym.lib_id, 'other', xy(sym.at), float(sym.at.rotation or 0), pins, unit=unit)
        s.dnp = bool(getattr(sym, 'dnp', False))
        pn = lib.pin_names
        s.show_pin_names = not (pn is not None and getattr(pn, 'hide', False))
        xs, ys = [], []
        for sub in subs:
            for kind, g in unit_graphics(sub):
                if kind == 'text':
                    continue
                pts = [tuple(map(float, xf(*p))) for p in shape_points(kind, g)]
                ftype = str(getattr(getattr(g, 'fill', None), 'type', 'none'))
                if kind == 'rectangle':
                    (x0, y0), (x1, y1) = pts
                    s.rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
                elif kind == 'polyline':
                    (s.polys if (ftype != 'none' and len(pts) > 2) else s.lines).append(pts)
                elif kind == 'bezier' or kind == 'arc':
                    s.lines.append(shape_polyline(kind, g, xf))
                elif kind == 'circle':
                    s.circles.append((*pts[0], float(g.radius or 1)))
                    r = float(g.radius or 1)
                    pts = [(pts[0][0] - r, pts[0][1] - r), (pts[0][0] + r, pts[0][1] + r)]
                for x, y in pts:
                    xs.append(x)
                    ys.append(y)
        if xs:
            s.bbox = (min(xs), min(ys), max(xs), max(ys))
        else:
            s.bbox = (s.pos[0] - 1, s.pos[1] - 1, s.pos[0] + 1, s.pos[1] + 1)
        s.kind = self.classify(s, lib)
        return s

    def classify(self, s, lib):
        p = ref_prefix(s.ref)
        name = s.lib_id.split(':')[-1].lower()
        libname = s.lib_id.split(':')[0].lower()
        n = len(s.pins)
        if lib.is_power:
            return 'power'
        if 'nettie' in name:
            return 'nettie'
        if 'tline' in name:
            return 'tline'
        if 'testpoint' in name or p == 'TP':
            return 'tp'
        if 'mountinghole' in name or p == 'H':
            return 'hole'
        if p in ('R', 'RN', 'TH', 'RT') and n == 2:
            return 'res'
        if p == 'C' and n == 2:
            return 'cap'
        if p in ('L', 'FB', 'FL') and n == 2:
            return 'ind'
        if p == 'D' and 'led' in name:
            return 'led'
        if p == 'D':
            return 'diode'
        if p in ('Y', 'X'):
            return 'xtal'
        if p == 'J' or p == 'P' or libname.startswith('connector'):
            return 'connector'
        if p == 'U' and s.polys and not s.rects and 'amplifier' in libname:
            return 'opamp'
        if p == 'U' and not s.rects and any(len(q) >= 3 for q in s.polys + s.lines) and 'amplifier' in libname:
            return 'opamp'
        if s.rects:
            return 'ic'
        return 'other'

    # -------------------------------------------------------------------------
    def all_labels(self):
        for lab in self.sch.local_labels:
            yield lab, 'label'
        for lab in self.sch.global_labels:
            yield lab, 'global'
        for lab in self.sch.hierarchical_labels:
            yield lab, 'hier'

    def labels(self):
        for lab, kind in self.all_labels():
            p = at(lab)
            if not self.inside(p):
                continue
            size, *_ = font(lab)
            h, v = justify(lab)
            self.texts.append(Text(lab.text, p, rotation(lab), size, h, v, kind, self.label_net.get(id(lab), -1)))

    def fields(self, s):
        sym = next((x for x in self.sch.symbols if prop_value(x, 'Reference') == s.ref
                    and xy(x.at) == s.pos), None)
        if sym is None:
            return
        for prop in sym.properties:
            if hidden(prop) or not prop.value or prop.key not in ('Reference', 'Value'):
                continue
            if s.kind == 'power' and prop.key == 'Reference':
                continue
            size, *_ = font(prop)
            h, v = justify(prop)
            ang = float(prop.at.rotation or 0)
            kind = 'ref' if prop.key == 'Reference' else 'value'
            if s.kind == 'power':
                kind = 'power'
            text = prop.value
            if prop.key == 'Reference' and len({u.unit_index for u in self.lib(sym).units} - {0}) > 1:
                text += chr(ord('A') + s.unit - 1)
            s.texts.append(Text(text, xy(prop.at), ang, size, h, v, kind))

    # -------------------------------------------------------------------------
    def diff_pairs(self):
        """{(net_p, net_n): base name} for nets whose names pair up as P/N, +/- or DP/DM."""
        by_name = {v: k for k, v in self.net_names.items()}
        pairs = {}
        for name, net in by_name.items():
            for pos, neg in (('P', 'N'), ('+', '-'), ('DP', 'DM'), ('_P', '_N'), ('D+', 'D-')):
                if name.endswith(pos):
                    other = name[:-len(pos)] + neg
                    if other in by_name and by_name[other] != net:
                        pairs[(net, by_name[other])] = name[:-len(pos)].rstrip('_')
                        break
        return pairs


def bezier_points(p, n=24):
    out = []
    for k in range(n + 1):
        t = k / n
        a = [(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3]
        out.append((sum(w * q[0] for w, q in zip(a, p)), sum(w * q[1] for w, q in zip(a, p))))
    return out


def arc_points(s, m, e, n=24):
    (x1, y1), (x2, y2), (x3, y3) = s, m, e
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-9:
        return [s, e]
    ux = ((x1 ** 2 + y1 ** 2) * (y2 - y3) + (x2 ** 2 + y2 ** 2) * (y3 - y1) + (x3 ** 2 + y3 ** 2) * (y1 - y2)) / d
    uy = ((x1 ** 2 + y1 ** 2) * (x3 - x2) + (x2 ** 2 + y2 ** 2) * (x1 - x3) + (x3 ** 2 + y3 ** 2) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = (math.atan2(y - uy, x - ux) for x, y in (s, m, e))
    # go from a1 to a3 the way that passes a2
    span = (a3 - a1) % (2 * math.pi)
    if (a2 - a1) % (2 * math.pi) > span:
        span -= 2 * math.pi
    return [(ux + r * math.cos(a1 + span * k / n), uy + r * math.sin(a1 + span * k / n)) for k in range(n + 1)]


def shape_polyline(kind, g, xf=None):
    """A graphic item as a list of points (closed shapes end where they start)."""
    tf = (lambda p: tuple(map(float, xf(*p)))) if xf else (lambda p: p)
    if kind in ('polyline', 'rule_area'):
        pts = [xy(q) for q in (g.points if hasattr(g, 'points') and g.points is not None else g.pts)]
        if kind == 'rule_area' and len(pts) > 2 and math.dist(pts[0], pts[-1]) > 1e-6:
            pts.append(pts[0])        # a rule area is always a closed outline
    elif kind == 'rectangle':
        (x0, y0), (x1, y1) = xy(g.start), xy(g.end)
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    elif kind == 'circle':
        (cx, cy), r = xy(g.center), float(g.radius or 1)
        pts = [(cx + r * math.cos(2 * math.pi * k / 32), cy + r * math.sin(2 * math.pi * k / 32)) for k in range(33)]
    elif kind == 'arc':
        pts = arc_points(xy(g.start), xy(g.mid), xy(g.end))
    elif kind == 'bezier':
        p = [xy(q) for q in g.points]
        if len(p) < 4:
            return p
        pts = bezier_points(p[:4])
    else:
        return []
    return [tf(p) for p in pts]
