"""Small helpers on top of the pcbnew API for the scripted board layouts."""
import os
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I

KICAD_FP = "/usr/share/kicad/footprints"
LAYER = {"F": pcbnew.F_Cu, "G": pcbnew.In1_Cu, "P": pcbnew.In2_Cu, "B": pcbnew.B_Cu}


def P(x, y):
    return VECTOR2I(FromMM(float(x)), FromMM(float(y)))


class Board:
    def __init__(self, schematic, local_lib):
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(4)
        self.s, self.local_lib = schematic, local_lib
        self.fp, self.net = {}, {}
        for name in sorted(schematic.netlist()):
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.net[name] = n
        self.padnet = {(r, p): n for n, pins in schematic.netlist().items() for r, p in pins}

    def rules(self, clearance=0.127, track=0.127, via=0.45, drill=0.2, edge=0.3):
        d = self.b.GetDesignSettings()
        d.m_MinClearance, d.m_TrackMinWidth = FromMM(clearance), FromMM(track)
        d.m_ViasMinSize, d.m_MinThroughDrill, d.m_ViasMinAnnularWidth = FromMM(via), FromMM(drill), FromMM(0.1)
        d.m_HoleClearance, d.m_HoleToHoleMin, d.m_CopperEdgeClearance = FromMM(0.2), FromMM(0.25), FromMM(edge)
        nc = d.m_NetSettings.m_DefaultNetClass
        nc.SetClearance(FromMM(clearance)); nc.SetTrackWidth(FromMM(0.15))
        nc.SetViaDiameter(FromMM(via)); nc.SetViaDrill(FromMM(drill))

    def place(self, ref, x, y, rot=0, side="B"):
        part = next(p for p in self.s.parts if p["ref"] == ref)
        lib, name = part["fp"].split(":")
        path = self.local_lib if lib == "camera" else f"{KICAD_FP}/{lib}.pretty"
        f = pcbnew.FootprintLoad(path, name)
        f.SetReference(ref)
        f.SetValue(part["value"])
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        self.b.Add(f)
        f.SetPosition(P(x, y))
        if side == "B":
            f.Flip(P(x, y), True)          # mirror left-right, as when turning the board over
        f.SetOrientationDegrees(rot)
        if part["dnp"]:
            f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        for pad in f.Pads():
            n = self.padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(self.net[n])
        f.Reference().SetVisible(False)   # too dense for reference text; see the Fab layers
        f.Value().SetVisible(False)
        self.fp[ref] = f
        return f

    def extra(self, lib, name, ref, x, y):
        """A footprint that is not in the schematic (mounting hole, fiducial)."""
        f = pcbnew.FootprintLoad(f"{KICAD_FP}/{lib}.pretty", name)
        f.SetReference(ref)
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
                        | pcbnew.FP_BOARD_ONLY)
        self.b.Add(f)
        f.SetPosition(P(x, y))
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        return f

    def pad(self, ref, num, k=0):
        """Centre (mm) of the k-th pad with this number."""
        p = [p for p in self.fp[ref].Pads() if p.GetNumber() == str(num)][k]
        return ToMM(p.GetPosition().x), ToMM(p.GetPosition().y)

    def track(self, net, layer, pts, w=0.15, lock=True):
        for a, c in zip(pts, pts[1:]):
            if a == c:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(FromMM(w))
            t.SetLayer(LAYER[layer]); t.SetNet(self.net[net]); t.SetLocked(lock)
            self.b.Add(t)

    def via(self, net, x, y, d=0.45, drill=0.2, lock=True):
        for v in self.b.GetTracks():        # never two vias of one net on (nearly) the same spot
            if v.GetClass() == "PCB_VIA" and v.GetNetname() == net and \
                    abs(ToMM(v.GetPosition().x) - x) < 0.55 and abs(ToMM(v.GetPosition().y) - y) < 0.55:
                return (ToMM(v.GetPosition().x), ToMM(v.GetPosition().y))
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(P(x, y)); v.SetWidth(FromMM(d)); v.SetDrill(FromMM(drill))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(self.net[net]); v.SetLocked(lock)
        self.b.Add(v)
        return (x, y)

    def _outline(self, z, pts):
        o = z.Outline(); o.NewOutline()
        for x, y in pts:
            o.Append(FromMM(x), FromMM(y))

    def zone(self, net, layer, pts, prio=0, clearance=0.2, solid=False, min_w=0.15, name=""):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(LAYER[layer])
        z.SetNet(self.net[net])
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(FromMM(clearance)); z.SetMinThickness(FromMM(min_w))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(FromMM(0.2)); z.SetThermalReliefSpokeWidth(FromMM(0.25))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(name)
        self._outline(z, pts)
        self.b.Add(z)
        return z

    def keepout(self, layers, pts, tracks=True, vias=True, pour=False, name=""):
        z = pcbnew.ZONE(self.b)
        ls = pcbnew.LSET()
        for l in layers:
            ls.AddLayer(LAYER[l])
        z.SetIsRuleArea(True); z.SetLayerSet(ls)
        z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowCopperPour(pour)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetZoneName(name)
        self._outline(z, pts)
        self.b.Add(z)

    def edge(self, pts, w=0.1, layer=pcbnew.Edge_Cuts):
        for a, c in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*c))
            s.SetLayer(layer); s.SetWidth(FromMM(w))
            self.b.Add(s)

    def text(self, s, x, y, layer, size=1.0, mirror=False, rot=0):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(size * 0.15))
        t.SetMirrored(mirror); t.SetTextAngleDegrees(rot)
        self.b.Add(t)

    def fill(self):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())

    def save(self, path):
        pcbnew.SaveBoard(path, self.b)
