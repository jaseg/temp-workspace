"""Land pattern for the TE 2309413-1 DDR4 SO-DIMM socket (260 positions, 0.5 mm pitch).

Dimensions are from the "RECOMMEND PCB LAYOUT" view of TE customer drawing
C-2309413 (sheet 2), seen from the component side. The origin is the midpoint
between the two locating holes; the drawing's datum X is the 1.6 mm hole next
to pin 1.
"""
import sys

HOLE_SPAN = 68.80            # between the locating holes
ROW_Y = 4.10                 # each pad row from the hole line
PAD = (0.30, 1.75)
PITCH = 0.50
KEY_GAP = 2.50               # centre to centre across the key (72 pads on the pin-1 side)
PIN1_X, PIN2_X = 1.025, 1.275   # first pad of each row from datum X
PEG = (2.00, 3.50)
PEG_X = 3.35                 # outside each hole
PEG_Y_PIN1, PEG_Y_PIN259 = 12.00, 8.00


def pad_xy(n):
    i = (n - 1) // 2
    first = PIN1_X if n % 2 else PIN2_X
    x = HOLE_SPAN / 2 - first - PITCH * i - (KEY_GAP - PITCH if i >= 72 else 0)
    return round(x, 4), (-ROW_Y if n % 2 else ROW_Y)


def footprint():
    out = ['(footprint "SODIMM-260_TE_2309413-1" (version 20221018) (generator camera_gen)',
           '  (layer "F.Cu")',
           '  (descr "TE 2309413-1 DDR4 SO-DIMM socket, 260 pos, 0.5 mm pitch, 9.2 mm height, land pattern per TE drawing C-2309413")',
           '  (tags "SODIMM DDR4 260 socket")',
           '  (attr smd)',
           '  (fp_text reference "REF**" (at 0 -7.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
           '  (fp_text value "SODIMM-260_TE_2309413-1" (at 0 16) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    for n in range(1, 261):
        x, y = pad_xy(n)
        out.append(f'  (pad "{n}" smd rect (at {x:g} {y:g}) (size {PAD[0]} {PAD[1]}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    h = HOLE_SPAN / 2
    out.append(f'  (pad "MP" smd rect (at {h + PEG_X:g} {PEG_Y_PIN1:g}) (size {PEG[0]} {PEG[1]}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    out.append(f'  (pad "MP" smd rect (at {-h - PEG_X:g} {PEG_Y_PIN259:g}) (size {PEG[0]} {PEG[1]}) (layers "F.Cu" "F.Paste" "F.Mask"))')
    out.append(f'  (pad "" np_thru_hole circle (at {h:g} 0) (size 1.6 1.6) (drill 1.6) (layers "*.Cu" "*.Mask"))')
    out.append(f'  (pad "" np_thru_hole circle (at {-h:g} 0) (size 1.1 1.1) (drill 1.1) (layers "*.Cu" "*.Mask"))')

    def rect(x1, y1, x2, y2, layer, w):
        return [f'  (fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width {w}) (type solid)) (layer "{layer}"))'
                for a, b in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1)))]
    out += rect(-36.5, -5.4, 36.5, 5.4, "F.Fab", 0.1)                 # 73.0 mm housing over the pad rows
    out += rect(-39.5, -6.0, 39.5, 14.3, "F.CrtYd", 0.05)             # housing, latches (78 mm open) and pegs
    out += rect(-36.6, -6.0, 36.6, -5.6, "F.SilkS", 0.12)
    out.append('  (fp_text user "1" (at 35.6 -6.9) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))')
    out.append('  (fp_text user "2" (at 35.6 6.4) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))')
    out.append(')')
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    open(sys.argv[1], "w").write(footprint())
