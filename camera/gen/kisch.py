"""Small KiCad 7 schematic drawing library.

Each part declares the net every pin is meant to be on (the intent). The
drawing itself is made of explicit wires, junctions, power symbols and
labels. verify.py then checks that the netlist KiCad extracts from the
drawing groups the pins exactly as the intent says, so a missing or
misplaced wire is caught.
"""
import json
import math
import os
import re
import uuid
import csv
from collections import defaultdict

KICAD_SYM_DIR = "/usr/share/kicad/symbols"
NS = uuid.UUID("6a1f6f0e-5d5b-4f0b-9c55-0c0ffee0c0de")


# ---------------------------------------------------------------- s-expr
class Sym(str):
    """Bare (unquoted) atom."""


def parse(text):
    tok = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)')
    pos, stack, cur = 0, [], []
    for m in tok.finditer(text):
        t = m.group(1)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(Sym(t))
    return cur[0]


def dump(x, ind=0):
    if isinstance(x, list):
        flat = "(" + " ".join(dump(i) for i in x) + ")"
        if len(flat) < 100 or ind > 6:
            return flat
        pad = "\n" + "  " * (ind + 1)
        return "(" + dump(x[0]) + "".join(pad + dump(i, ind + 1) for i in x[1:]) + "\n" + "  " * ind + ")"
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, (int, float)):
        return ("%.4f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)
    return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def S(*a):
    return [Sym(a[0])] + list(a[1:])


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


# ---------------------------------------------------------------- symbols
_libs = {}


def lib_symbol(lib_id):
    """Return a flattened (no 'extends') copy of a stock library symbol."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        tree = parse(open(f"{KICAD_SYM_DIR}/{lib}.kicad_sym").read())
        _libs[lib] = {c[1]: c for c in find(tree, "symbol")}
    src = _libs[lib][name]
    ext = find(src, "extends")
    if ext:
        parent = _libs[lib][ext[0][1]]
        body = [c for c in parent[2:] if not (isinstance(c, list) and c[0] == "property")]
        props = find(src, "property")
        out = S("symbol", lib_id) + [c for c in body if c[0] != "symbol"] + props
        for unit in find(parent, "symbol"):
            out.append(S("symbol", unit[1].replace(parent[1], name, 1)) + unit[2:])
    else:
        out = S("symbol", lib_id) + src[2:]
    return out


BOX = {}


def box_symbol(lib_id, units, ref="U", pin_len=5.08):
    """Build a rectangular symbol. units: list of (left_pins, right_pins),
    each pin = (number, name, electrical_type)."""
    name = lib_id.split(":")[1]
    fx = lambda sz=1.27, hide=False: S("effects", S("font", S("size", sz, sz))) + ([Sym("hide")] if hide else [])
    out = S("symbol", lib_id, S("in_bom", Sym("yes")), S("on_board", Sym("yes")),
            S("property", "Reference", ref, S("at", 0, 2.54, 0), fx()),
            S("property", "Value", name, S("at", 0, 0, 0), fx()),
            S("property", "Footprint", "", S("at", 0, 0, 0), fx(hide=True)),
            S("property", "Datasheet", "", S("at", 0, 0, 0), fx(hide=True)))
    for ui, (left, right) in enumerate(units, 1):
        wl = max([len(p[1]) for p in left if p] + [1]) * 1.3
        wr = max([len(p[1]) for p in right if p] + [1]) * 1.3
        half = round((wl + wr + 6) / 2 / 2.54 + 0.5) * 2.54
        rows = max(len(left), len(right))
        top = round(rows / 2) * 2.54
        BOX[(lib_id, ui)] = (half, top + 2.54)
        u = S("symbol", f"{name}_{ui}_1",
              S("rectangle", S("start", -half, top + 2.54), S("end", half, top - rows * 2.54),
                S("stroke", S("width", 0.254), S("type", Sym("default"))), S("fill", S("type", Sym("background")))))
        for side, pins in ((0, left), (1, right)):
            for i, p in enumerate(pins):
                if p is None:
                    continue
                num, pname, etype = p
                x = half + pin_len if side else -half - pin_len
                u.append(S("pin", Sym(etype), Sym("line"), S("at", x, top - i * 2.54, 180 if side else 0),
                           S("length", pin_len), S("name", pname, fx(1.0)), S("number", str(num), fx(1.0))))
        out.append(u)
    return out


def symbol_pins(sym):
    name = sym[1].split(":")[1]
    pins = []
    for unit in find(sym, "symbol"):
        m = re.match(re.escape(name) + r"_(\d+)_(\d+)$", unit[1])
        ui = int(m.group(1))
        for p in find(unit, "pin"):
            at = find(p, "at")[0]
            pins.append(dict(unit=ui, type=str(p[1]), x=float(at[1]), y=float(at[2]), a=int(float(at[3])),
                             name=find(p, "name")[0][1], number=find(p, "number")[0][1]))
    return pins


# ---------------------------------------------------------------- schematic
G = 1.27
TWO_PIN = {"R": "Device:R", "C": "Device:C", "L": "Device:L", "FB": "Device:FerriteBead"}
METRIC = {"0201": "0603Metric", "0402": "1005Metric", "0603": "1608Metric",
          "0805": "2012Metric", "1206": "3216Metric"}


# Generic passives: (kind, value, size) -> (LCSC number, manufacturer part). Each was looked up on
# LCSC and was in stock when chosen; resistors are 1 %, capacitors X5R / X7R (10n: C0G).
PASSIVES = {
    ("R", "0R", "0402"): ("C17168", "0402WGF0000TCE"), ("R", "0R", "0603"): ("C21189", "0603WAF0000T5E"),
    ("R", "33R", "0402"): ("C25105", "0402WGF330JTCE"), ("R", "1k", "0402"): ("C11702", "0402WGF1001TCE"),
    ("R", "1.2k", "0402"): ("C25862", "0402WGF1201TCE"), ("R", "1.8k", "0402"): ("C25871", "0402WGF1801TCE"),
    ("R", "4.7k", "0402"): ("C25900", "0402WGF4701TCE"), ("R", "5.1k", "0402"): ("C25905", "0402WGF5101TCE"),
    ("R", "10k", "0402"): ("C25744", "0402WGF1002TCE"), ("R", "15k", "0402"): ("C25756", "0402WGF1502TCE"),
    ("R", "18k", "0402"): ("C25762", "0402WGF1802TCE"), ("R", "27k", "0402"): ("C25771", "0402WGF2702TCE"),
    ("R", "47k", "0402"): ("C25792", "0402WGF4702TCE"), ("R", "100k", "0402"): ("C25741", "0402WGF1003TCE"),
    ("R", "120k", "0402"): ("C25750", "0402WGF1203TCE"), ("R", "453k", "0402"): ("C27009", "0402WGF4533TCE"),
    ("R", "499R", "0201"): ("C138137", "RC0201FR-07499RL"),
    ("C", "220p", "0402"): ("C1530", "0402B221K500NT"), ("C", "10n", "0402"): ("C3855387", "GRM1555C1E103JE01D"),
    ("C", "100n", "0402"): ("C307331", "CL05B104KB54PNC"), ("C", "220n", "0201"): ("C5142561", "TCC0201X5R224K6R3ZT"),
    ("C", "1u", "0402"): ("C52923", "CL05A105KA5NQNC"), ("C", "4.7u", "0603"): ("C19666", "CL10A475KO8NNNC"),
    ("C", "10u", "0603"): ("C96446", "CL10A106MA8NRNC"), ("C", "22u", "0805"): ("C45783", "CL21A226MAQNNNE"),
}


def two_pin_fp(kind, size):
    if kind == "R":
        return f"Resistor_SMD:R_{size}_{METRIC[size]}"
    if kind == "C":
        return f"Capacitor_SMD:C_{size}_{METRIC[size]}"
    return f"Inductor_SMD:L_{size}_{METRIC[size]}"


def _xf(x, y, rot, mirror):
    """Symbol coordinates (y up) -> screen offset, as KiCad does it: rotate, then mirror."""
    t = math.radians(rot)
    X = x * math.cos(t) - y * math.sin(t)
    Y = x * math.sin(t) + y * math.cos(t)
    if mirror == "y":
        X = -X
    if mirror == "x":
        Y = -Y
    return round(X, 3), round(-Y, 3)


class Part:
    def __init__(self, ref, x, y, rot, mirror, pins):
        self.ref, self.x, self.y, self.rot, self.mirror, self.pins = ref, x, y, rot, mirror, pins

    def _find(self, key):
        key = str(key)
        hit = [p for p in self.pins if p["number"] == key] or [p for p in self.pins if p["name"] == key]
        if not hit:
            raise KeyError(f"{self.ref}: no pin {key}")
        return hit

    def pt(self, p):
        dx, dy = _xf(p["x"], p["y"], self.rot, self.mirror)
        return (round(self.x + dx, 3), round(self.y + dy, 3))

    def __getitem__(self, key):
        return self.pt(self._find(key)[0])

    def all(self, key):
        return [self.pt(p) for p in self._find(key)]

    def out(self, key):
        """Unit vector pointing away from the body at this pin."""
        p = self._find(key)[0]
        a = math.radians(p["a"])
        dx, dy = _xf(-math.cos(a), -math.sin(a), self.rot, self.mirror)
        return (round(dx), round(dy))


class Schematic:
    def __init__(self, name, title, paper="A2", rev="0.2"):
        self.name, self.title, self.paper, self.rev = name, title, paper, rev
        self._n = 0
        self.root = self._uuid("root")
        self.libsyms, self.items, self.parts = {}, [], []
        self.nets = defaultdict(list)
        self.refn = defaultdict(int)
        self.segs, self.pinpts = [], []

    def _uuid(self, tag=None):
        self._n += 1
        return str(uuid.uuid5(NS, f"{self.name}/{tag or self._n}"))

    def use(self, lib_id, custom=None):
        if lib_id not in self.libsyms:
            self.libsyms[lib_id] = custom if custom else lib_symbol(lib_id)
        return self.libsyms[lib_id]

    # -- annotations and graphics
    def text(self, s, x, y, size=1.8, bold=False, italic=False, color=None):
        """Free text; (x, y) is the top-left corner. Newlines allowed."""
        font = S("font", S("size", size, size))
        if bold:
            font.append(Sym("bold"))
        if italic:
            font.append(Sym("italic"))
        if color:
            font.append(S("color", *color, 1))
        self.items.append(S("text", s, S("at", x, y, 0),
                            S("effects", font, S("justify", Sym("left"), Sym("top"))), S("uuid", self._uuid())))

    def rect(self, x1, y1, x2, y2, width=0.15, dash=False, fill=None, color=None):
        st = S("stroke", S("width", width), S("type", Sym("dash" if dash else "solid")))
        if color:
            st.append(S("color", *color, 1))
        fl = S("fill", S("type", Sym("color")), S("color", *fill, 1)) if fill else S("fill", S("type", Sym("none")))
        self.items.append(S("rectangle", S("start", x1, y1), S("end", x2, y2), st, fl, S("uuid", self._uuid())))

    def line(self, pts, width=0.2, dash=False, color=None):
        st = S("stroke", S("width", width), S("type", Sym("dash" if dash else "solid")))
        if color:
            st.append(S("color", *color, 1))
        self.items.append(S("polyline", S("pts", *[S("xy", *p) for p in pts]), st,
                            S("fill", S("type", Sym("none"))), S("uuid", self._uuid())))

    def block(self, x1, y1, x2, y2, title, note=None):
        """Framed functional block with a title bar."""
        self.rect(x1, y1, x2, y2, width=0.25, fill=(252, 251, 244), color=(110, 110, 110))
        self.rect(x1, y1, x2, y1 + 7, width=0.25, fill=(222, 228, 236), color=(110, 110, 110))
        self.text(title, x1 + 2.5, y1 + 1.8, 3.2, bold=True, color=(30, 40, 70))
        if note:
            self.text(note, x1 + 2.5, y1 + 9.5, 1.8, italic=True, color=(60, 60, 60))

    def table(self, x, y, widths, rows, size=1.6, head=True):
        """Ruled table of text cells; the first row is a header."""
        rh, w_all = size * 1.9, sum(widths)
        for i, row in enumerate(rows):
            cx = x
            for w, c in zip(widths, row):
                self.text(c, cx + 1, y + i * rh + size * 0.45, size, bold=(head and i == 0), color=(30, 30, 30))
                cx += w
        self.rect(x, y, x + w_all, y + len(rows) * rh, fill=(255, 255, 255), color=(70, 70, 70))
        if head:
            self.line([(x, y + rh), (x + w_all, y + rh)], 0.15, color=(70, 70, 70))
        cx = x
        for w in widths[:-1]:
            cx += w
            self.line([(cx, y), (cx, y + len(rows) * rh)], 0.1, color=(70, 70, 70))
        return y + len(rows) * rh

    def heading(self, s, x, y, size=2.0):
        self.text(s, x, y, size, bold=True, color=(30, 40, 70))

    def note(self, s, x, y, size=1.8):
        self.text(s, x, y, size, italic=True, color=(60, 60, 60))

    # -- wires and labels
    def wire(self, *pts, mode="hv"):
        """Polyline through pts; a diagonal step becomes two segments (hv: horizontal first)."""
        pts = [(round(p[0], 3), round(p[1], 3)) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                c = (b[0], a[1]) if mode == "hv" else (a[0], b[1])
                self._seg(a, c)
                self._seg(c, b)
            elif a != b:
                self._seg(a, b)
        return pts[-1]

    def _seg(self, a, b):
        a, b = (round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))
        if a == b:
            return
        self.segs.append((a, b))

    def label(self, pt, net, d=(1, 0), stub=0.0, glob=False, shape="passive"):
        """Net label at pt, or at the end of a stub of the given length in direction d."""
        end = (pt[0] + d[0] * stub, pt[1] + d[1] * stub)
        if stub:
            self._seg(pt, end)
        a = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[tuple(d)]
        just = Sym("right") if a in (180, 270) else Sym("left")
        if glob:
            self.items.append(S("global_label", net, S("shape", Sym(shape)), S("at", end[0], end[1], a),
                                S("effects", S("font", S("size", 1.27, 1.27)), S("justify", just)),
                                S("uuid", self._uuid())))
        else:
            self.items.append(S("label", net, S("at", end[0], end[1], a),
                                S("effects", S("font", S("size", 1.27, 1.27)), S("justify", just, Sym("bottom"))),
                                S("uuid", self._uuid())))
        return end

    def netname(self, pt, net):
        """Put a net name on a wire; the text starts at pt and sits above the wire."""
        self.items.append(S("label", net, S("at", pt[0], pt[1], 0),
                            S("effects", S("font", S("size", 1.27, 1.27)), S("justify", Sym("left"), Sym("bottom"))),
                            S("uuid", self._uuid())))

    # -- parts
    def part(self, lib_id, at, pins, ref=None, value=None, fp="", unit=1, rot=0, mirror=None,
             lcsc="", mpn="", dnp=False, custom=None, prefix=None, txt=None, anchor=None, hide_value=False):
        """pins: {pin name or number: intended net | None (no-connect)}."""
        sym = self.use(lib_id, custom)
        props = {p[1]: p[2] for p in find(sym, "property")}
        if ref is None:
            prefix = prefix or props.get("Reference", "U")
            self.refn[prefix] += 1
            ref = f"{prefix}{self.refn[prefix]}"
        value = value or props.get("Value", lib_id.split(":")[1])
        allp = symbol_pins(sym)
        mine = [p for p in allp if p["unit"] in (0, unit)]
        x0, y0 = at
        if anchor is not None:
            ap = Part(ref, 0, 0, rot, mirror, mine)[anchor]
            x0, y0 = round(x0 - ap[0], 3), round(y0 - ap[1], 3)
        part = Part(ref, x0, y0, rot, mirror, mine)
        node = S("symbol", S("lib_id", lib_id), S("at", x0, y0, rot))
        if mirror:
            node.append(S("mirror", Sym(mirror)))
        node += [S("unit", unit), S("in_bom", Sym("yes")), S("on_board", Sym("yes")),
                 S("dnp", Sym("yes" if dnp else "no")), S("uuid", self._uuid())]
        pts = [part.pt(p) for p in mine] or [(x0, y0)]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        power = ref.startswith("#")
        libpos = {p[1]: find(p, "at")[0] for p in find(sym, "property")}
        if txt:
            # KiCad mirrors the justification of fields on symbols turned by 90 or 180 degrees
            (rx, ry), (vx, vy) = (x0 + txt[0], y0 + txt[1]), (x0 + txt[0], y0 + txt[1] + 2.0)
            just = "right" if (rot in (90, 180)) != (mirror == "y") else "left"
        elif power:
            (rx, ry), (vx, vy), just = (x0, y0), (x0, y0 - 3.56), "center"
        elif (lib_id, unit) in BOX:
            half, top = BOX[(lib_id, unit)]
            (rx, ry), (vx, vy), just = (x0 - half, y0 - top - 3.6), (x0 - half, y0 - top - 1.4), "left"
        elif lib_id in TWO_PIN.values():
            if rot in (0, 180):
                dx = 2.9 if lib_id == "Device:C" else 2.2
                (rx, ry), (vx, vy), just = (x0 + dx, y0 - 1.2), (x0 + dx, y0 + 1.2), "left"
            else:
                dy = 3.7 if lib_id == "Device:FerriteBead" else 2.7
                (rx, ry), (vx, vy), just = (x0, y0 - dy), (x0, y0 + dy), "center"
        elif rot == 0 and not mirror:
            r, v = [[float(c) for c in libpos[k][1:3]] for k in ("Reference", "Value")]
            (rx, ry), (vx, vy) = (x0 + r[0], y0 - r[1]), (x0 + v[0], y0 - v[1])
            just = None
        else:
            (rx, ry), (vx, vy), just = (min(xs), min(ys) - 4.6), (min(xs), min(ys) - 2.6), "left"

        libj = {}
        for p in find(sym, "property"):
            j = [str(c[1]) for e in find(p, "effects") for c in find(e, "justify")]
            libj[p[1]] = j[0] if j else "center"

        ta = 90 if rot in (90, 270) else 0   # field angles are relative to the symbol

        def fx(hide, prop=None):
            j = just or libj.get(prop, "center")
            e = S("effects", S("font", S("size", 1.27, 1.27)))
            if j != "center":
                e.append(S("justify", Sym(j)))
            return e + ([Sym("hide")] if hide else [])
        shown = value + (" DNP" if dnp else "")
        node += [S("property", "Reference", ref, S("at", rx, ry, ta), fx(power, "Reference")),
                 S("property", "Value", shown, S("at", vx, vy, ta), fx(hide_value, "Value")),
                 S("property", "Footprint", fp, S("at", x0, y0, 0), fx(True)),
                 S("property", "Datasheet", props.get("Datasheet", ""), S("at", x0, y0, 0), fx(True)),
                 S("property", "LCSC", lcsc, S("at", x0, y0, 0), fx(True)),
                 S("property", "MPN", mpn, S("at", x0, y0, 0), fx(True))]
        used = set()
        for p in mine:
            key = p["number"] if p["number"] in pins else p["name"]
            if key not in pins:
                if p["type"] == "no_connect":
                    continue
                raise KeyError(f"{ref} ({lib_id}) pin {p['number']} '{p['name']}' not assigned")
            used.add(key)
            if pins[key] is None:
                self.items.append(S("no_connect", S("at", *part.pt(p)), S("uuid", self._uuid())))
            else:
                self.nets[pins[key]].append((ref, p["number"]))
                self.pinpts.append(part.pt(p))
        extra = set(pins) - used
        if extra:
            raise KeyError(f"{ref} ({lib_id}) has no pins {sorted(extra)} in unit {unit}")
        for p in allp:
            node.append(S("pin", p["number"], S("uuid", self._uuid())))
        node.append(S("instances", S("project", self.name,
                                     S("path", "/" + self.root, S("reference", ref), S("unit", unit)))))
        self.items.append(node)
        if unit == 1:
            self.parts.append(dict(ref=ref, value=value, fp=fp, lcsc=lcsc, mpn=mpn, dnp=dnp))
        return part

    def pwr(self, net, pt, rot=0):
        """Power symbol with its pin at pt. Rails point up, GND points down (rot=0)."""
        if net == "GND":
            lib_id, custom = "power:GND", None
        else:
            lib_id = f"camera:{net}"
            custom = None
            if lib_id not in self.libsyms:
                src = lib_symbol("power:+3V3")
                custom = parse(dump(src).replace("power:+3V3", lib_id).replace("+3V3", net))
        self.refn["#PWR"] += 1
        self.part(lib_id, pt, {"1": net}, ref=f"#PWR{self.refn['#PWR']:03d}", value=net, rot=rot, custom=custom,
                  hide_value=(net == "GND"))
        return pt

    def flag(self, pt, net, rot=0):
        self.refn["#FLG"] += 1
        self.part("power:PWR_FLAG", pt, {"1": net}, ref=f"#FLG{self.refn['#FLG']:03d}", rot=rot, hide_value=True)

    def two(self, kind, value, at, n1, n2, rot=0, size="0402", fp=None, **kw):
        """Two-pin part. rot=0: pin 1 on top; rot=90: pin 1 on the left."""
        lib = TWO_PIN.get(kind, kind)
        fp = fp or two_pin_fp(kind if kind in ("R", "C") else "L", "0603" if kind == "FB" else size)
        if (kind, value.split()[0], size) in PASSIVES and "lcsc" not in kw:
            kw["lcsc"], kw["mpn"] = PASSIVES[(kind, value.split()[0], size)]
        return self.part(lib, at, {"1": n1, "2": n2}, value=value, fp=fp, rot=rot, **kw)

    def shunt(self, kind, value, pt, net, to="GND", up=False, drop=2.54, **kw):
        """Hang a two-pin part from pt (on net) down to GND, or up to a rail. If 'to' is
        neither GND nor a rail (rails start with '+' or are in self.rails), the far
        end is left for the caller. Returns (part, far point)."""
        x, y = pt
        if up:
            p = self.two(kind, value, (x, y - drop - 3.81), to, net, **kw)
            self.wire(pt, p["2"])
            far = p["1"]
        else:
            p = self.two(kind, value, (x, y + drop + 3.81), net, to, **kw)
            self.wire(pt, p["1"])
            far = p["2"]
        if to == "GND" and not up:
            self.pwr("GND", far)
        elif to.startswith("+") or to in getattr(self, "rails", ()):
            self.pwr(to, far, rot=0 if up else 180)
        return p, far

    def series(self, kind, value, pt, n1, n2, d=1, lead=2.54, **kw):
        """Put a two-pin part in line, horizontally, starting 'lead' away from pt.
        n1 is the net at pt. Returns the far end."""
        x, y = pt
        cx = x + d * (lead + 3.81)
        p = self.two(kind, value, (cx, y), n1 if d > 0 else n2, n2 if d > 0 else n1, rot=90, **kw)
        near, far = (p["1"], p["2"]) if d > 0 else (p["2"], p["1"])
        self.wire(pt, near)
        return far

    def nc(self, pt):
        self.items.append(S("no_connect", S("at", *pt), S("uuid", self._uuid())))

    # -- output
    def _wires(self):
        """Split every wire where another wire ends or a pin lands on it (KiCad only
        connects at segment ends) and put a junction dot on each such point."""
        ends = defaultdict(int)
        for a, b in self.segs:
            ends[a] += 1
            ends[b] += 1
        pts = set(ends) | set(self.pinpts)
        dots = set(p for p, n in ends.items() if n >= 3)
        dots |= set(p for p, n in ends.items() if n == 2 and p in self.pinpts)
        out = []
        for a, b in self.segs:
            ax = 0 if a[1] == b[1] else 1
            lo, hi = sorted((a[ax], b[ax]))
            cut = sorted(p for p in pts if p[1 - ax] == a[1 - ax] and lo < p[ax] < hi)
            dots |= set(cut)
            chain = sorted([a, b] + cut, key=lambda p: p[ax])
            for p, q in zip(chain, chain[1:]):
                out.append(S("wire", S("pts", S("xy", *p), S("xy", *q)),
                             S("stroke", S("width", 0), S("type", Sym("default"))), S("uuid", self._uuid())))
        out += [S("junction", S("at", *p), S("diameter", 0), S("color", 0, 0, 0, 0), S("uuid", self._uuid()))
                for p in sorted(dots)]
        return out

    def write(self, path):
        doc = S("kicad_sch", S("version", 20230121), S("generator", Sym("camera_gen")), S("uuid", self.root),
                S("paper", self.paper),
                S("title_block", S("title", self.title), S("rev", self.rev)),
                S("lib_symbols", *self.libsyms.values()), *self._wires(), *self.items,
                S("sheet_instances", S("path", "/", S("page", "1"))))
        open(path, "w").write(dump(doc) + "\n")

    def write_project(self, path):
        if os.path.exists(path) and "board" in (old := json.load(open(path))):
            old["sheets"] = [[self.root, ""]]      # a project that already holds board rules keeps them
            json.dump(old, open(path, "w"), indent=2, sort_keys=True)
            return
        open(path, "w").write('{\n  "meta": {"filename": "%s.kicad_pro", "version": 1},\n'
                              '  "sheets": [["%s", ""]]\n}\n' % (self.name, self.root))

    def write_bom(self, path):
        groups = defaultdict(list)
        for p in self.parts:
            if p["ref"].startswith("#"):
                continue
            groups[(p["value"], p["fp"], p["mpn"], p["lcsc"], p["dnp"])].append(p["ref"])
        key = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
        rows = sorted(groups.items(), key=lambda kv: key(sorted(kv[1], key=key)[0]))
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Refs", "Qty", "Value", "Footprint", "MPN", "LCSC", "DNP"])
            for (value, fp, mpn, lcsc, dnp), refs in rows:
                refs = sorted(refs, key=key)
                w.writerow([" ".join(refs), len(refs), value, fp.split(":")[-1], mpn, lcsc, "DNP" if dnp else ""])

    def netlist(self):
        """Intended {net: sorted [(ref, pin)]}, power symbols and flags left out."""
        out = {}
        for net, pins in self.nets.items():
            pins = sorted(set(p for p in pins if not p[0].startswith("#")))
            if pins:
                out[net] = pins
        return out

    def check(self):
        return sorted(n for n, p in self.netlist().items() if len(p) < 2)
