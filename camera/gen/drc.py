"""Run KiCad's design rule check on a board and fail on anything but footprint-library and silkscreen-at-edge notices.

usage: python3 gen/drc.py board.kicad_pcb report.txt
"""
import collections
import re
import sys

import pcbnew

# footprints are placed by script, not from a table; edge connectors' outlines overhang the board edge
IGNORE = ("lib_footprint_issues", "lib_footprint_mismatch", "silk_edge_clearance")

board = pcbnew.LoadBoard(sys.argv[1])
pcbnew.WriteDRCReport(board, sys.argv[2], pcbnew.EDA_UNITS_MILLIMETRES, True)
text = open(sys.argv[2]).read()
found = collections.Counter(re.findall(r"^\[(\w+)\]", text, re.M))
bad = {k: n for k, n in found.items() if k not in IGNORE}
print("drc:", dict(found) or "clean")
for block in re.split(r"\n(?=\[)", text):
    if block.startswith("[") and not block[1:].startswith(IGNORE):
        print(block.strip())
sys.exit(1 if bad else 0)
