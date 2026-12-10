"""Sprites from the user's own copy of the game, read from a data folder or zip that the user points the tool at
(`--data`, or `data = [...]` under [rct]). Nothing from the game ships with this tool.

- `g1.dat` (RCT2's Data folder) and `g2.dat` (OpenRCT2's data folder) are sprite files: a count, the size of the
  pixel data, a table of 16-byte entries (offset, width, height, x and y offset, flags, zoomed offset), then the
  pixel data. Pixels are indices into the game palette, raw or run-length encoded per row; palette entries hold
  the colours themselves.
- Object files (`ObjData/*.DAT`) are "Sawyer"-encoded chunks holding a header, strings and a sprite table of the
  same shape as g1."""

import fnmatch
import io
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FLAG_BMP = 1
FLAG_RLE = 4
FLAG_PALETTE = 8
FLAG_ZOOM = 16


@dataclass
class Sprite:
    w: int
    h: int
    x: int          # offset of the image's top-left corner from the sprite's anchor
    y: int
    px: np.ndarray  # (h, w) uint8 palette indices, 0 transparent


class DataSource:
    """One or more data folders or zips, searched in order; file names are matched without regard to case."""

    def __init__(self, paths):
        self.roots = []
        for p in paths:
            p = Path(p)
            if p.is_dir():
                files = {str(f.relative_to(p)).replace('\\', '/').lower(): f for f in p.rglob('*') if f.is_file()}
                self.roots.append(('dir', p, files))
            elif zipfile.is_zipfile(p):
                z = zipfile.ZipFile(p)
                files = {i.filename.lower(): i.filename for i in z.infolist() if not i.is_dir()}
                self.roots.append(('zip', z, files))
            else:
                raise ValueError(f'game data: {p} is neither a folder nor a zip')

    def find(self, pattern):
        """Paths (in their own case) whose lower-cased path ends with the lower-cased pattern (fnmatch)."""
        pat = '*' + pattern.lower()
        out = []
        for kind, root, files in self.roots:
            for low, real in files.items():
                if fnmatch.fnmatch(low, pat):
                    out.append((kind, root, real))
        return out

    def read(self, pattern):
        hits = self.find(pattern)
        if not hits:
            return None
        kind, root, real = hits[0]
        if kind == 'dir':
            return Path(real).read_bytes()
        return root.read(real)


class SpriteFile:
    """A g1-style sprite file."""

    def __init__(self, data, has_header=True):
        if has_header:
            n, size = struct.unpack_from('<II', data, 0)
            table = 8
        else:
            n, size, table = has_header
        self.n = n
        self.entries = [struct.unpack_from('<IhhhhHH', data, table + 16 * i) for i in range(n)]
        self.base = table + 16 * n
        self.data = data
        self._cache = {}

    def __len__(self):
        return self.n

    def raw(self, i):
        return self.entries[i]

    def sprite(self, i):
        if i in self._cache:
            return self._cache[i]
        off, w, h, xo, yo, flags, _ = self.entries[i]
        d = self.data
        start = self.base + off
        px = np.zeros((max(h, 0), max(w, 0)), np.uint8)
        if flags & FLAG_PALETTE or w <= 0 or h <= 0:
            sp = Sprite(w, h, xo, yo, px)
        elif flags & FLAG_RLE:
            for row in range(h):
                p = start + struct.unpack_from('<H', d, start + 2 * row)[0]
                while True:
                    b0, x = d[p], d[p + 1]
                    n = b0 & 0x7f
                    px[row, x:x + n] = np.frombuffer(d, np.uint8, n, p + 2)[:max(0, min(n, w - x))]
                    p += 2 + n
                    if b0 & 0x80:
                        break
            sp = Sprite(w, h, xo, yo, px)
        else:
            px[:] = np.frombuffer(d, np.uint8, w * h, start).reshape(h, w)
            sp = Sprite(w, h, xo, yo, px)
        self._cache[i] = sp
        return sp

    def palette_entries(self):
        """(first index, [(r, g, b)]) for every palette entry in the file."""
        out = []
        for i, (off, w, h, xo, yo, flags, _) in enumerate(self.entries):
            if flags & FLAG_PALETTE:
                b = self.data[self.base + off: self.base + off + 3 * w]
                cols = [(b[3 * k + 2], b[3 * k + 1], b[3 * k]) for k in range(w)]
                out.append((i, xo, cols))
        return out


def rgba(sprite, palette):
    """A sprite as an (h, w, 4) uint8 image; index 0 is transparent."""
    pal = np.asarray(palette, np.uint8)
    img = np.zeros((sprite.h, sprite.w, 4), np.uint8)
    img[..., :3] = pal[sprite.px]
    img[..., 3] = (sprite.px != 0) * 255
    return img
