"""Turns terrain into what a camera sees: for every pixel, where on the ground it looks.

The camera is level and faces azimuth. unit is the size, in pixels, of one 'unit' of the picture:
the distance from its top edge down to the line that the digits are mirrored on.
"""
import math

import numpy as np

EARTH = 12742000 / .87        # curvature, less the usual bending of light in air


class View:
    """curved spreads the view evenly over the angles, like the panorama boards on Swiss summits, so the sides are not stretched."""

    def __init__(self, e, n, z, azimuth, width, height, horizon, focal, middle=.5, curved=False):
        self.curved = curved
        self.e, self.n, self.z, self.azimuth = e, n, z, azimuth
        self.w, self.h, self.horizon, self.f = width, height, horizon, focal
        self.cx = width * middle

    def rays(self):
        side = (np.arange(self.w) + .5 - self.cx) / self.f
        if self.curved:
            angle = np.radians(self.azimuth) + side
            return np.sin(angle), np.cos(angle), np.ones(self.w)
        angle = np.radians(self.azimuth) + np.arctan(side)
        return np.sin(angle), np.cos(angle), np.cos(np.arctan(side))

    def project(self, e, n, z):
        """Column, row and depth of points on the ground."""
        de, dn = np.asarray(e) - self.e, np.asarray(n) - self.n
        a = math.radians(self.azimuth)
        if self.curved:
            depth = np.hypot(de, dn)
            turn = (np.arctan2(de, dn) - a + math.pi) % (2 * math.pi) - math.pi
            return self.cx + self.f * turn, self.horizon - self.f * (np.asarray(z) - self.z - depth ** 2 / EARTH) / depth, depth
        depth = de * math.sin(a) + dn * math.cos(a)
        side = de * math.cos(a) - dn * math.sin(a)
        with np.errstate(divide='ignore', invalid='ignore'):
            col = self.cx + self.f * side / depth
            row = self.horizon - self.f * (np.asarray(z) - self.z - (de ** 2 + dn ** 2) / EARTH) / depth
        return col, row, depth

    def look(self, height, steps):
        """height(e, n) gives the ground. steps are the distances to test, in order.
        Returns distance, e, n and z for every pixel, with NaN in the sky."""
        se, cn, straight = self.rays()
        rows = np.arange(self.h) + .5
        out = {k: np.full((self.h, self.w), np.nan, np.float32) for k in 'renz'}
        block = 64
        for c0 in range(0, self.w, block):
            cols = slice(c0, min(c0 + block, self.w))
            e = self.e + steps[:, None] * se[None, cols]
            n = self.n + steps[:, None] * cn[None, cols]
            z = height(e, n)
            y = self.horizon - self.f * (z - self.z - steps[:, None] ** 2 / EARTH) / (steps[:, None] * straight[None, cols])
            top = np.minimum.accumulate(y, axis=0)
            for i in range(top.shape[1]):
                k = np.searchsorted(-top[:, i], -rows, side='left')        # first step that reaches up to this row
                seen = k < len(steps)
                k1 = np.minimum(k, len(steps) - 1)
                k0 = np.maximum(k1 - 1, 0)
                y0, y1 = y[k0, i], y[k1, i]
                with np.errstate(divide='ignore', invalid='ignore'):
                    t = np.where(y0 > y1, np.clip((y0 - rows) / (y0 - y1), 0, 1), 1)
                t = np.where(y0 > rows, t, 1)
                r = steps[k0] + (steps[k1] - steps[k0]) * t
                for key, value in (('r', r), ('e', self.e + r * se[c0 + i]), ('n', self.n + r * cn[c0 + i]), ('z', z[k0, i] + (z[k1, i] - z[k0, i]) * t)):
                    out[key][seen, c0 + i] = value[seen]
        return out


def distances(near, far, finest=2.0, growth=.00025):
    """Test distances that start fine and grow slowly, so that each step is about one pixel."""
    out, r = [], near
    while r < far:
        out.append(r)
        r += max(finest, r * growth)
    return np.array(out)
