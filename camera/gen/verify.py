"""Compare the generator's own netlist with the one KiCad extracts from the
generated schematic. Usage: verify.py <board module> <kicad netlist file>"""
import sys, re, importlib
sys.path.insert(0, __file__.rsplit("/", 1)[0])
want = importlib.import_module(sys.argv[1]).build().netlist()
text = open(sys.argv[2]).read()
got = {}
for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]+)"\)(.*?)(?=\(net \(code|\Z)', text, re.S):
    pins = sorted(set(re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2))))
    pins = [p for p in pins if not p[0].startswith("#")]
    if len(pins) > 1:  # single-pin nets are KiCad's names for no-connect pins
        got[m.group(1).lstrip("/")] = pins
a = {frozenset(v) for v in want.values()}
b = {frozenset(v) for v in got.values()}
print(f"model nets: {len(a)}  kicad nets: {len(b)}  identical: {a == b}")
for name, v in want.items():
    if frozenset(v) not in b:
        print("  only in model:", name, v[:6])
for name, v in got.items():
    if frozenset(v) not in a and len(v) > 1:
        print("  only in kicad:", name, v[:6])
sys.exit(0 if a == b else 1)
