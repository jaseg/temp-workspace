"""Minimal netlist-as-code KiCad 7 schematic writer.

Parts are placed un-rotated on a grid; every connected pin gets a short wire
stub and a net label, so connectivity is by label name. The same model is
used to emit a BOM and a reference netlist that is compared against what
kicad-cli extracts from the generated file.
"""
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
    return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"') + '"'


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


def box_symbol(lib_id, units, ref="U", pin_len=3.81):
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
        wl = max([len(p[1]) for p in left] + [1]) * 1.3
        wr = max([len(p[1]) for p in right] + [1]) * 1.3
        half = round((wl + wr + 6) / 2 / 2.54 + 0.5) * 2.54
        rows = max(len(left), len(right))
        top = round(rows / 2) * 2.54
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
class Schematic:
    def __init__(self, name, title, paper="A2", rev="0.1"):
        self.name, self.title, self.paper, self.rev = name, title, paper, rev
        self._n = 0
        self.root = self._uuid("root")
        self.libsyms, self.items, self.parts = {}, [], []
        self.nets = defaultdict(list)
        self.refn = defaultdict(int)
        self.cur = [0.0, 0.0, 0.0]  # passive cursor: x, y, row start x

    def _uuid(self, tag=None):
        self._n += 1
        return str(uuid.uuid5(NS, f"{self.name}/{tag or self._n}"))

    # -- library handling
    def use(self, lib_id, custom=None):
        if lib_id not in self.libsyms:
            self.libsyms[lib_id] = custom if custom else lib_symbol(lib_id)
        return self.libsyms[lib_id]

    # -- primitives
    def text(self, s, x, y, size=3.0):
        self.items.append(S("text", s, S("at", x, y, 0),
                            S("effects", S("font", S("size", size, size)), S("justify", Sym("left"), Sym("bottom"))),
                            S("uuid", self._uuid())))

    def _label(self, net, x, y, a):
        just = Sym("right") if a in (180, 270) else Sym("left")
        self.items.append(S("label", net, S("at", x, y, a),
                            S("effects", S("font", S("size", 1.27, 1.27)), S("justify", just, Sym("bottom"))),
                            S("uuid", self._uuid())))

    def _wire(self, x1, y1, x2, y2):
        self.items.append(S("wire", S("pts", S("xy", x1, y1), S("xy", x2, y2)),
                            S("stroke", S("width", 0), S("type", Sym("default"))), S("uuid", self._uuid())))

    # -- parts
    def part(self, lib_id, at, pins, ref=None, value=None, fp="", unit=1, stub=2.54,
             lcsc="", mpn="", dnp=False, custom=None, prefix=None):
        """pins: {pin name or number: net | None (no-connect)}. Every pin of the
        placed unit must be covered, except pins of electrical type no_connect."""
        sym = self.use(lib_id, custom)
        props = {p[1]: p[2] for p in find(sym, "property")}
        if ref is None:
            prefix = prefix or props.get("Reference", "U")
            self.refn[prefix] += 1
            ref = f"{prefix}{self.refn[prefix]}"
        value = value or props.get("Value", lib_id.split(":")[1])
        x0, y0 = at
        node = S("symbol", S("lib_id", lib_id), S("at", x0, y0, 0), S("unit", unit),
                 S("in_bom", Sym("yes")), S("on_board", Sym("yes")), S("dnp", Sym("yes" if dnp else "no")),
                 S("uuid", self._uuid()))
        fx = lambda hide: S("effects", S("font", S("size", 1.27, 1.27)), S("justify", Sym("left"))) + ([Sym("hide")] if hide else [])
        allp = symbol_pins(sym)
        mine = [p for p in allp if p["unit"] in (0, unit)]
        ys = [p["y"] for p in mine] or [0]
        xs = [p["x"] for p in mine] or [0]
        two_pin = len(allp) <= 2
        rx, ry = (x0 + 2.0, y0 - 1.3) if two_pin else (x0 + min(xs) + 3.81, y0 - max(ys) - 4.4)
        vx, vy = (x0 + 2.0, y0 + 1.3) if two_pin else (x0 + min(xs) + 3.81, y0 - max(ys) - 2.4)
        shown = value + (" DNP" if dnp else "")
        node += [S("property", "Reference", ref, S("at", rx, ry, 0), fx(False)),
                 S("property", "Value", shown, S("at", vx, vy, 0), fx(False)),
                 S("property", "Footprint", fp, S("at", x0, y0, 0), fx(True)),
                 S("property", "Datasheet", props.get("Datasheet", ""), S("at", x0, y0, 0), fx(True)),
                 S("property", "LCSC", lcsc, S("at", x0, y0, 0), fx(True)),
                 S("property", "MPN", mpn, S("at", x0, y0, 0), fx(True))]
        used = set()
        for p in mine:
            key = p["number"] if p["number"] in pins else p["name"]
            px, py = x0 + p["x"], y0 - p["y"]
            if key not in pins:
                if p["type"] == "no_connect":
                    continue
                raise KeyError(f"{ref} ({lib_id}) pin {p['number']} '{p['name']}' not assigned")
            used.add(key)
            net = pins[key]
            if net is None:
                self.items.append(S("no_connect", S("at", px, py), S("uuid", self._uuid())))
                continue
            dx, dy, la = {0: (-1, 0, 180), 180: (1, 0, 0), 90: (0, 1, 270), 270: (0, -1, 90)}[p["a"]]
            ex, ey = px + dx * stub, py + dy * stub
            if stub:
                self._wire(px, py, ex, ey)
            self._label(net, ex, ey, la)
            self.nets[net].append((ref, p["number"]))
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
        return ref

    # -- passives on an auto-advancing row
    def row(self, x, y):
        self.cur = [x, y, x]

    def _two(self, lib_id, value, n1, n2, fp, step=10.16, **kw):
        x, y, _ = self.cur
        self.cur[0] += step
        return self.part(lib_id, (x, y), {"1": n1, "2": n2}, value=value, fp=fp, stub=0, **kw)

    def R(self, value, n1, n2, size="0402", **kw):
        return self._two("Device:R", value, n1, n2, f"Resistor_SMD:R_{size}_{METRIC[size]}", **kw)

    def C(self, value, n1, n2="GND", size="0402", **kw):
        return self._two("Device:C", value, n1, n2, f"Capacitor_SMD:C_{size}_{METRIC[size]}", **kw)

    def FB(self, value, n1, n2, **kw):
        return self._two("Device:FerriteBead", value, n1, n2, "Inductor_SMD:L_0603_1608Metric", step=17.78, **kw)

    def L(self, value, n1, n2, fp, **kw):
        return self._two("Device:L", value, n1, n2, fp, step=12.7, **kw)

    def TP(self, net, **kw):
        x, y, _ = self.cur
        self.cur[0] += 7.62
        return self.part("Connector:TestPoint", (x, y), {"1": net}, value="TP",
                         fp="TestPoint:TestPoint_Pad_D1.0mm", stub=0, **kw)

    def flag(self, net):
        x, y, _ = self.cur
        self.cur[0] += 7.62
        return self.part("power:PWR_FLAG", (x, y), {"1": net}, stub=2.54)

    # -- output
    def write(self, path):
        doc = S("kicad_sch", S("version", 20230121), S("generator", Sym("camera_gen")), S("uuid", self.root),
                S("paper", self.paper),
                S("title_block", S("title", self.title), S("rev", self.rev)),
                S("lib_symbols", *self.libsyms.values()), *self.items,
                S("sheet_instances", S("path", "/", S("page", "1"))))
        open(path, "w").write(dump(doc) + "\n")

    def write_project(self, path):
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
        """{net: sorted [(ref, pin)]} without power flags."""
        out = {}
        for net, pins in self.nets.items():
            pins = sorted(set(p for p in pins if not p[0].startswith("#")))
            if pins:
                out[net] = pins
        return out

    def check(self):
        """Return a list of single-pin nets (likely typos)."""
        return sorted(n for n, p in self.netlist().items() if len(p) < 2)


METRIC = {"0201": "0603Metric", "0402": "1005Metric", "0603": "1608Metric",
          "0805": "2012Metric", "1206": "3216Metric"}
