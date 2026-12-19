"""Small grid router for the non-critical connections of the scripted layouts.

Works on a 0.1 mm grid over three routing layers.  Every copper item already on
the board (pads, tracks, vias) is an obstacle for other nets, grown by the
clearance, half the new track width and a grid allowance.  Each net is completed
one connection at a time with a shortest-path search (octilinear moves, bend
and via penalties).  "Plane" nets only need a via into their copper area.
"""
import heapq
import math
import numpy as np
import pcbnew
from pcbnew import ToMM

RES = 0.1
SLOP = 0.075                      # grid allowance added to every clearance
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


class Router:
    def __init__(self, B, half, layers=("F", "P", "B"), clearance=0.127, via=0.45, layer_cost=(13, 16, 10),
                 extra=None, keep=None):
        self.B, self.half, self.layers = B, half, layers
        self.n = int(round(2 * half / RES)) + 1
        self.cl, self.via_d = clearance, via
        self.layer_cost = layer_cost
        self.extra = extra or {}          # net -> additional spacing kept around it
        self.keep = keep or []            # (layer or None, x1, y1, x2, y2) no-go rectangles
        self.fixed = []                   # (layers, net, kind, data) obstacles that are not board items

    # ---- geometry -------------------------------------------------------------------
    def ij(self, x, y):
        return int(round((x + self.half) / RES)), int(round((y + self.half) / RES))

    def xy(self, i, j):
        return round(i * RES - self.half, 4), round(j * RES - self.half, 4)

    def shapes(self):
        """All copper on the board: (layer names, net, kind, data)."""
        out = list(self.fixed)
        name = {pcbnew.F_Cu: "F", pcbnew.In2_Cu: "P", pcbnew.B_Cu: "B"}
        for f in self.B.b.GetFootprints():
            for p in f.Pads():
                bb = p.GetBoundingBox()
                r = (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom()))
                ls = [n for l, n in name.items() if p.IsOnLayer(l)]
                if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                    ls = list(self.layers)
                    if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE or (
                            p.GetShape() == pcbnew.PAD_SHAPE_OVAL and p.GetSize().x == p.GetSize().y):       # a round through-hole pad acts like a via
                        out.append((ls, p.GetNetname(), "circ", ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2,
                                                                (r[2] - r[0]) / 2)))
                        continue
                out.append((ls, p.GetNetname(), "rect", r))
        for t in self.B.b.GetTracks():
            if t.GetClass() == "PCB_VIA":
                out.append((list(self.layers), t.GetNetname(), "circ",
                            (ToMM(t.GetPosition().x), ToMM(t.GetPosition().y), ToMM(t.GetWidth()) / 2)))
            elif t.GetLayer() in name:
                out.append(([name[t.GetLayer()]], t.GetNetname(), "seg",
                            (ToMM(t.GetStart().x), ToMM(t.GetStart().y), ToMM(t.GetEnd().x), ToMM(t.GetEnd().y),
                             ToMM(t.GetWidth()) / 2)))
        return out

    def paint(self, arr, kind, d, grow, val=True):
        n = self.n
        if kind == "rect":
            x1, y1, x2, y2 = d
            e = 1e-6                                    # cells whose centre lies inside the grown box
            i1, j1 = math.ceil((x1 - grow + self.half) / RES - e), math.ceil((y1 - grow + self.half) / RES - e)
            i2, j2 = math.floor((x2 + grow + self.half) / RES + e), math.floor((y2 + grow + self.half) / RES + e)
            if i2 >= i1 and j2 >= j1:
                arr[max(j1, 0):j2 + 1, max(i1, 0):i2 + 1] = val
            return
        if kind == "circ":
            x1, y1, r = d
            x2, y2 = x1, y1
        else:
            x1, y1, x2, y2, r = d
        r += grow
        i1, j1 = self.ij(min(x1, x2) - r, min(y1, y2) - r)
        i2, j2 = self.ij(max(x1, x2) + r, max(y1, y2) + r)
        i1, j1, i2, j2 = max(i1, 0), max(j1, 0), min(i2, n - 1), min(j2, n - 1)
        if i2 < i1 or j2 < j1:
            return
        X = (np.arange(i1, i2 + 1) * RES - self.half)[None, :]
        Y = (np.arange(j1, j2 + 1) * RES - self.half)[:, None]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = np.clip(((X - x1) * dx + (Y - y1) * dy) / L2, 0, 1) if L2 > 0 else 0
        m = (X - x1 - t * dx) ** 2 + (Y - y1 - t * dy) ** 2 <= r * r
        arr[j1:j2 + 1, i1:i2 + 1][m] = val

    def blocked(self, net, grow, shapes):
        """Per layer: cells a track centre (or via centre) of this net may not use."""
        n = self.n
        out = {l: np.zeros((n, n), bool) for l in self.layers}
        edge = int(round((0.3 + grow) / RES))
        for a in out.values():
            a[:edge, :] = a[-edge:, :] = a[:, :edge] = a[:, -edge:] = True
        for ls, nt, kind, d in shapes:
            if nt == net and net:
                continue
            g = grow + (self.extra.get(nt, 0) if kind != "rect" else 0)   # extra room around tracks, not pads
            for l in ls:
                self.paint(out[l], kind, d, g)
        for l, x1, y1, x2, y2 in self.keep:
            for k in ([l] if l else self.layers):
                self.paint(out[k], "rect", (x1, y1, x2, y2), 0)
        return out

    # ---- connectivity of what is already there --------------------------------------
    def clusters(self, net, shapes):
        """Groups of touching items of one net; each group as a list of shapes."""
        items = [s for s in shapes if s[1] == net]
        parent = list(range(len(items)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def pts(s):
            k, d = s[2], s[3]
            if k == "seg":
                return [(d[0], d[1]), (d[2], d[3])]
            if k == "circ":
                return [(d[0], d[1])]
            return [((d[0] + d[2]) / 2, (d[1] + d[3]) / 2)]      # pads stacked on one spot count as joined

        def inside(s, p):
            k, d = s[2], s[3]
            if k == "rect":
                return d[0] - 0.01 <= p[0] <= d[2] + 0.01 and d[1] - 0.01 <= p[1] <= d[3] + 0.01
            if k == "circ":
                return math.dist(p, d[:2]) <= d[2] + 0.01
            x1, y1, x2, y2, r = d
            dx, dy = x2 - x1, y2 - y1
            L2 = dx * dx + dy * dy
            t = max(0, min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / L2)) if L2 else 0
            return math.dist(p, (x1 + t * dx, y1 + t * dy)) <= r + 0.01

        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                if not set(items[a][0]) & set(items[b][0]):
                    continue
                if any(inside(items[b], p) for p in pts(items[a])) or any(inside(items[a], p) for p in pts(items[b])):
                    parent[find(a)] = find(b)
        groups = {}
        for k, s in enumerate(items):
            groups.setdefault(find(k), []).append(s)
        return list(groups.values())

    # ---- search ---------------------------------------------------------------------
    def search(self, src, dst, blk, vblk, via_goal=None, bend=6, via_cost=250):
        """src, dst: per-layer boolean maps.  Returns [(layer, i, j), ...] or None."""
        n, L = self.n, self.layers
        best, prev, heap = {}, {}, []
        lc = min(self.layer_cost)
        ld = 14 * lc // 10 - lc
        if dst is not None or via_goal is not None:   # A*: lower bound = distance to the box around the targets
            js, is_ = np.nonzero(np.logical_or.reduce([dst[l] for l in L]) if dst is not None else via_goal)
            if not len(is_):
                return None
            bi1, bi2, bj1, bj2 = int(is_.min()), int(is_.max()), int(js.min()), int(js.max())

            def h(i, j):
                dx = bi1 - i if i < bi1 else i - bi2 if i > bi2 else 0
                dy = bj1 - j if j < bj1 else j - bj2 if j > bj2 else 0
                return lc * max(dx, dy) + ld * min(dx, dy)
        else:
            def h(i, j):
                return 0
        for li, l in enumerate(L):
            for j, i in zip(*np.nonzero(src[l])):
                s = (li, int(i), int(j), 8)
                best[s] = 0
                heap.append((h(int(i), int(j)), 0, s))
        heapq.heapify(heap)
        pops = 0
        while heap:
            _, c, s = heapq.heappop(heap)
            if best.get(s, 1e18) < c:
                continue
            pops += 1
            if pops > 1500000:                    # give up instead of flooding the whole board
                return None
            li, i, j, dr = s
            l = L[li]
            if dst is not None and dst[l][j, i]:
                goal = s
                break
            if via_goal is not None and dr == 9 and via_goal[j, i]:
                goal = s
                break
            for k, (di, dj) in enumerate(DIRS):
                a, b = i + di, j + dj
                if not (0 <= a < n and 0 <= b < n) or (blk[l][b, a] and not (dst is not None and dst[l][b, a])):
                    continue
                if di and dj and blk[l][j, a] and blk[l][b, i]:
                    continue
                step = (14 if di and dj else 10) * self.layer_cost[li] // 10
                turn = 0 if dr in (8, 9) or dr == k else bend * min((k - dr) % 8, (dr - k) % 8)
                t = (li, a, b, k)
                nc = c + step + turn
                if nc < best.get(t, 1e18):
                    best[t] = nc
                    prev[t] = s
                    heapq.heappush(heap, (nc + h(a, b), nc, t))
            if not vblk[j, i] and dr != 9:
                for lj in range(len(L)):
                    if lj != li or via_goal is not None:
                        t = (lj, i, j, 9)
                        nc = c + via_cost
                        if nc < best.get(t, 1e18):
                            best[t] = nc
                            prev[t] = s
                            heapq.heappush(heap, (nc + h(i, j), nc, t))
        else:
            return None
        path = [goal]
        while path[-1] in prev:
            path.append(prev[path[-1]])
        return [(L[p[0]], p[1], p[2], p[3]) for p in reversed(path)]

    def emit(self, net, path, w):
        """Turn a cell path into tracks and vias on the board."""
        run = []
        for k, (l, i, j, dr) in enumerate(path):
            if dr == 9:                                  # arrived through a via at this cell
                if len(run) > 1:
                    self.B.track(net, run[0][0], self.simplify([p[1] for p in run]), w, lock=False)
                self.B.via(net, *self.xy(i, j), d=self.via_d, lock=False)
                run = []
            run.append((l, self.xy(i, j)))
        if len(run) > 1:
            self.B.track(net, run[0][0], self.simplify([p[1] for p in run]), w, lock=False)

    @staticmethod
    def simplify(pts):
        out = [pts[0]]
        for a, c in zip(pts[1:], pts[2:]):
            p = out[-1]
            if abs((a[0] - p[0]) * (c[1] - a[1]) - (a[1] - p[1]) * (c[0] - a[0])) > 1e-6:
                out.append(a)
        return out + [pts[-1]]

    def mask(self, group, grow=0.0):
        m = {l: np.zeros((self.n, self.n), bool) for l in self.layers}
        for ls, nt, kind, d in group:
            for l in ls:
                self.paint(m[l], kind, d, grow)
        return m

    def via_free(self, net):
        """Map of cells where a via of this net fits."""
        vb = self.blocked(net, self.cl + self.via_d / 2 + SLOP, self.shapes())
        out = np.zeros((self.n, self.n), bool)
        for a in vb.values():
            out |= a
        return ~out

    def route_plane(self, net, w, plane, only, log):
        """Give every group of the net that has no via a track to a new via inside the plane map.
        Copper of the net itself is no obstacle for it, so the obstacle maps are computed once."""
        shapes = self.shapes()
        groups = self.clusters(net, shapes)
        todo = [g for g in groups if not any(s[2] == "circ" for s in g) and (only is None or only(g))]
        if not isinstance(plane, np.ndarray):
            X = (np.arange(self.n) * RES - self.half)
            plane = np.array([[plane(x, y) for x in X] for y in X])
        blk = self.blocked(net, self.cl + w / 2 + SLOP, shapes)
        vblk = np.logical_or.reduce(list(self.blocked(net, self.cl + self.via_d / 2 + SLOP, shapes).values()))
        clear = np.logical_or.reduce(list(self.blocked("", self.cl + self.via_d / 2 + SLOP, shapes).values()))
        goal = plane & ~clear                  # new vias also stay off the net's own pads and holes
        ok = True
        for g in sorted(todo, key=len):
            src = self.mask(g, -0.05)
            for l in self.layers:
                if not src[l].any():
                    src[l] = self.mask(g)[l]
            path = self.search(src, None, blk, vblk, goal)
            if path is None:
                log(f"  !! {net}: no path from {g[0][2:]}")
                ok = False
                continue
            self.emit(net, path, w)
            i, j = path[-1][1], path[-1][2]
            goal[max(j - 7, 0):j + 8, max(i - 7, 0):i + 8] = False     # keep the next via of the net apart
        return ok

    def route(self, net, w=0.15, plane=None, only=None, log=print):
        """Join all items of a net.  plane: function (x, y) -> True, or a boolean map, of where a via
        reaches the net's copper area."""
        if plane is not None:
            return self.route_plane(net, w, plane, only, log)
        failed, ok = set(), True
        while True:
            shapes = self.shapes()
            groups = self.clusters(net, shapes)
            has_via = [any(s[2] == "circ" for s in g) for g in groups]
            if plane is not None:
                todo = [g for g, v in zip(groups, has_via)
                        if not v and (only is None or only(g)) and g[0][3] not in failed]
                if not todo:
                    return ok
                src_g = min(todo, key=len)
            else:
                if len(groups) <= 1:
                    return True
                src_g = min(groups, key=lambda g: sum(1 for s in g))
            blk = self.blocked(net, self.cl + w / 2 + SLOP, shapes)
            vb = self.blocked(net, self.cl + self.via_d / 2 + SLOP, shapes)
            vblk = np.zeros((self.n, self.n), bool)
            for a in vb.values():
                vblk |= a
            src = self.mask(src_g, -0.05)
            for l in self.layers:                  # start from cells well inside own copper
                if not src[l].any():
                    src[l] = self.mask(src_g)[l]
            dst = {l: np.zeros((self.n, self.n), bool) for l in self.layers}
            via_goal = None
            if plane is not None:
                if not isinstance(plane, np.ndarray):
                    X = (np.arange(self.n) * RES - self.half)
                    plane = np.array([[plane(x, y) for x in X] for y in X])
                via_goal = plane & ~vblk
                dst = None
            else:
                def box(g):                 # bounding box of a group
                    pts = [(d[0], d[1]) for s in g for d in [s[3]]] + \
                          [(d[2], d[3]) for s in g if s[2] != "circ" for d in [s[3]]]
                    return (min(p[0] for p in pts), min(p[1] for p in pts),
                            max(p[0] for p in pts), max(p[1] for p in pts))

                def gap(a, b):
                    return max(a[0] - b[2], b[0] - a[2], 0) + max(a[1] - b[3], b[1] - a[3], 0)
                sb = box(src_g)             # aim at the nearest other group only: keeps the search directed
                near = min((g for g in groups if g is not src_g), key=lambda g: gap(sb, box(g)))
                m = self.mask(near, -0.05)
                for l in self.layers:
                    dst[l] |= m[l]
                    if not dst[l].any():
                        dst[l] |= self.mask(near)[l]
            path = self.search(src, dst, blk, vblk, via_goal)
            if path is None:
                log(f"  !! {net}: no path from {src_g[0][2:]}")
                if plane is None:
                    return False
                failed.add(src_g[0][3])
                ok = False
                continue
            if len(path) < 2:                     # groups overlap without counting as joined
                log(f"  !! {net}: groups at {self.xy(path[0][1], path[0][2])} overlap but are not joined")
                return False
            self.emit(net, path, w)
