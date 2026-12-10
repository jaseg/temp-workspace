"""Sprites from the user's own copy of the game, read from a data folder or zip that the user points the tool at
(`--data`, or `data = [...]` under [rct]). Nothing from the game ships with this tool.

- `g1.dat` (RCT2's Data folder) and `g2.dat` (OpenRCT2's data folder) are sprite files: a count, the size of the
  pixel data, a table of 16-byte entries (offset, width, height, x and y offset, flags, zoomed offset), then the
  pixel data. Pixels are indices into the game palette, raw or run-length encoded per row; palette entries hold
  the colours themselves.
- Object files (`ObjData/*.DAT`) are "Sawyer"-encoded chunks holding a header, strings and a sprite table of the
  same shape as g1."""

import fnmatch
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


# -- object files ----------------------------------------------------------------------------------------

def sawyer_chunk(data, pos=0):
    """Decode one Sawyer chunk at pos: (bytes, position after it)."""
    enc = data[pos]
    n = struct.unpack_from('<I', data, pos + 1)[0]
    src = data[pos + 5:pos + 5 + n]
    end = pos + 5 + n
    if enc == 0:
        return bytes(src), end
    if enc == 3:
        out = bytearray(len(src))
        code = 1
        for i, b in enumerate(src):
            out[i] = ((b >> code) | (b << (8 - code))) & 0xff
            code = (code + 2) & 7
        return bytes(out), end
    out = _rle(src)
    if enc == 2:
        out = _repeat(out)
    return bytes(out), end


def _rle(src):
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        b = src[i]
        if b & 0x80:
            out += bytes([src[i + 1]]) * (257 - b)
            i += 2
        else:
            out += src[i + 1:i + 2 + b]
            i += 2 + b
    return out


def _repeat(src):
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        b = src[i]
        if b == 0xFF:
            out.append(src[i + 1])
            i += 2
        else:
            count = (b & 7) + 1
            start = len(out) + (b >> 3) - 32
            for k in range(count):
                out.append(out[start + k])
            i += 1
    return out


class GameObject:
    """A legacy object file (ObjData/*.DAT): its header, the decoded chunk and its sprite table."""

    def __init__(self, data):
        self.flags = struct.unpack_from('<I', data, 0)[0]
        self.name = data[4:12].decode('latin-1').strip()
        self.type = self.flags & 0x0f
        self.chunk, _ = sawyer_chunk(data, 16)
        self.images = self.find_images()

    def find_images(self):
        """The sprite table is the last thing in the chunk: find the (count, size) header that ends exactly at
        the chunk's end."""
        c = self.chunk
        L = len(c)
        for p in range(L - 8, -1, -1):
            n, size = struct.unpack_from('<II', c, p)
            if 0 < n < 20000 and p + 8 + 16 * n + size == L:
                return SpriteFile(c[p:])
        return None


class Game:
    """The user's game data: g1 sprites, the palette and its colour ramps, and objects by name."""

    def __init__(self, paths):
        self.src = DataSource(paths)
        g1 = self.src.read('data/g1.dat')
        if g1 is None:
            raise ValueError('game data: no Data/g1.dat found in ' + ', '.join(map(str, paths)) +
                             ' (point --data at your RCT2 folder or a zip of it)')
        self.g1 = SpriteFile(g1)
        pal = np.zeros((256, 3), np.uint8)
        for i, first, cols in self.g1.palette_entries():
            if len(cols) > 200:
                pal[first:first + len(cols)] = cols
                break
        self.palette = pal
        self._objects = {}

    def ramp(self, colour):
        """The 12 palette indices of colour (0..31), as the game's palette map for it remaps them."""
        m = self.g1.sprite(4915 + colour).px.ravel()
        return m[243:255]

    def colour_rgb(self, colour, shade=6):
        return tuple(int(v) for v in self.palette[self.ramp(colour)[shade]])

    def object(self, name):
        name = name.upper()
        if name not in self._objects:
            data = self.src.read(f'objdata/{name}.dat')
            self._objects[name] = GameObject(data) if data is not None else None
        return self._objects[name]

    def remapped(self, sprite, primary=None, secondary=None, tertiary=None):
        """A sprite's palette indices with the remappable ranges (243-254, 202-213, 46-57) set to colours."""
        px = sprite.px.copy()
        for colour, lo in ((primary, 243), (secondary, 202), (tertiary, 46)):
            if colour is None:
                continue
            r = self.ramp(colour)
            m = (sprite.px >= lo) & (sprite.px < lo + 12)
            px[m] = r[sprite.px[m] - lo]
        return px

    def rgba(self, sprite, primary=None, secondary=None, tertiary=None):
        px = self.remapped(sprite, primary, secondary, tertiary)
        img = np.zeros((sprite.h, sprite.w, 4), np.uint8)
        img[..., :3] = self.palette[px]
        img[..., 3] = (sprite.px != 0) * 255
        return img
