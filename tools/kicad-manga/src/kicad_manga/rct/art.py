"""Drawing with the game's own sprites (when the user points the tool at their game data, see `gamedata`).

The park's world is in sheet millimetres; the game's is in its own units, 32 to a tile across and one screen pixel
per unit up. A tile is `tile_mm` wide, so one game unit across is tile_mm / 32 mm and one unit up is one pixel. The
game's x and y axes are the sheet's y and x (that keeps the screen layout the same: the game draws x - y to the
right, so does the park), which makes the game's direction 0 the sheet's up, 1 right, 2 down and 3 left.

Sprites are pasted into the same depth-buffered canvas as everything else. Flat ones (land, paths, water) take the
depth of the ground under each pixel; standing ones take one depth, that of the front corner of their footprint,
like a cardboard cut-out. Only sprites from the user's files are used; nothing from the game is stored here."""

import numpy as np

from .raster import COS30

# Small scenery quadrant anchors (game units within the tile), as the game places quarter-tile scenery
QUADRANT = ((6, 6), (6, 22), (22, 22), (22, 6))

# a footpath's image by the edges (bits 0-3) and corners (bits 4-7) it joins, as the game picks it
PATH_OFFSETS = (
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0, 1, 2, 20, 4, 5, 6, 22, 8, 9, 10, 26, 12, 13, 14, 36,
    0, 1, 2, 3, 4, 5, 21, 23, 8, 9, 10, 11, 12, 13, 33, 37, 0, 1, 2, 3, 4, 5, 6, 24, 8, 9, 10, 11, 12, 13, 14, 38,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 29, 30, 34, 39, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 40,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 35, 41, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 42,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 25, 10, 27, 12, 31, 14, 43, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 28, 12, 13, 14, 44,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 45, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 46,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 32, 14, 47, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 48,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 49, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 50,
)

GRASS = 1915
EDGE_ROCK = 1579         # +0: the face on the tile's +x side (game), +5: on its +y side
WATER_MASK = 5048
WATER_OVERLAY = 5053
PEEP_WALK = 6409         # 4 directions x 6 frames
STEP = 16                # one land step, game z units

# how strongly the water tints the ground below, by the mask's level (light near the shore, deep in the middle)
WATER = [(55, 155, 151), (39, 143, 135), (27, 131, 123), (15, 119, 111), (7, 107, 99), (0, 95, 87)]


class Art:
    def __init__(self, park, game):
        self.p = park
        self.g = game
        self.cv = park.cv
        self.u = park.tile / 32                  # mm per game unit across
        self.zu = 1.0 / (COS30 * self.cv.k)      # mm per game unit up
        self._cache = {}

    # -- units ---------------------------------------------------------------------------------
    def z(self, units):
        return units * self.zu

    def at(self, x0, y0, gx, gy, gz=0.0):
        """World point of game offset (gx, gy, gz) from the world point (x0, y0, 0)."""
        return x0 + gy * self.u, y0 + gx * self.u, gz * self.zu

    # -- sprites -------------------------------------------------------------------------------
    def sprite(self, src, i, colours=(None, None, None)):
        key = (src, i, colours)
        hit = self._cache.get(key)
        if hit is None:
            sf = self.g.g1 if src == 'g1' else self.g.object(src).images
            s = sf.sprite(i)
            hit = (s, self.g.rgba(s, *colours))
            self._cache[key] = hit
        return hit

    def has(self, name):
        return self.g.object(name) is not None

    def draw(self, src, i, P, depth=None, bias=0.0, colours=(None, None, None), img=None, clip=None):
        """Draw sprite i of src ('g1' or an object name) anchored at world point P. depth: None for the anchor's
        own depth, a number, or a function of the pixel position."""
        s, im = self.sprite(src, i, colours)
        if img is not None:
            im = img
        X, Y, D = self.cv.px(*P)
        self.cv.blit(im, round(X) + s.x, round(Y) + s.y, D if depth is None else depth, bias, clip)
        return s

    def depth_at(self, x, y, z=0.0):
        return self.cv.px(x, y, z)[2]

    def flat(self, z=0.0):
        return self.cv.ground_depth(z)

    # -- land ----------------------------------------------------------------------------------
    def grass(self, x0, y0):
        self.draw('g1', GRASS, (x0, y0, 0.0), depth=self.flat(0.0))

    def edge(self, x0, y0, side, z_lo, z_hi):
        """Rock faces under the tile at (x0, y0) on its sheet +x side (side='x') or +y side, from z_lo up to z_hi
        (game units, multiples of a land step)."""
        if side == 'x':            # sheet +x is the game's +y
            img, off = EDGE_ROCK + 5, (0, 30)
            fx, fy = x0 + self.p.tile, y0 + self.p.tile / 2
        else:
            img, off = EDGE_ROCK, (30, 0)
            fx, fy = x0 + self.p.tile / 2, y0 + self.p.tile
        for h in range(int(z_lo), int(z_hi), STEP):
            d = self.depth_at(fx, fy, self.z(h + STEP / 2))
            self.draw('g1', img, self.at(x0, y0, *off, h), depth=d)

    def water(self, x0, y0, gz):
        """A water tile with its surface at game height gz: the game blends a mask over the lake bed; here the
        mask's levels pick shades of the water colour, with the sparkle overlay on top."""
        s, _ = self.sprite('g1', WATER_MASK)
        key = ('water',)
        img = self._cache.get(key)
        if img is None:
            img = np.zeros((s.h, s.w, 4), np.uint8)
            lv = s.px.astype(int)
            pal = np.array(WATER, np.uint8)
            img[..., :3] = pal[np.clip(lv, 0, len(WATER) - 1)]
            img[..., 3] = (lv > 0) * 255
            # the mask's level 0 holes inside the diamond are deep water too
            self._cache[key] = img
        P = (x0, y0, self.z(gz))
        self.draw('g1', WATER_MASK, P, depth=self.flat(self.z(gz)), img=img)
        self.draw('g1', WATER_OVERLAY, P, depth=self.flat(self.z(gz)), bias=0.002)

    # -- things standing on the land -------------------------------------------------------------
    def stand(self, src, i, x, y, z=0.0, foot=(0.0, 0.0), colours=(None, None, None), bias=0.0):
        """A standing sprite anchored at (x, y, z) whose footprint reaches foot = (dx, dy) mm towards the viewer:
        it takes the depth of that front corner."""
        d = self.depth_at(x + foot[0], y + foot[1], z)
        return self.draw(src, i, (x, y, z), depth=d, bias=bias, colours=colours)

    def peep(self, x, y, direction, frame, shirt, trousers, z=0.0):
        return self.stand('g1', PEEP_WALK + (direction & 3) * 6 + frame % 6, x, y, z, (0.3, 0.3),
                          (shirt, trousers, None))
