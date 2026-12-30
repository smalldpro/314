"""Brushes: light on terrain, colour ramps, noise, grain and layers. Pictures are arrays of rows × columns × 3, from 0 to 1."""
import math

import cv2
import numpy as np
from scipy import ndimage


def rgb(text):
    return np.array([int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, amount):
    if np.ndim(amount) == 2:
        amount = amount[..., None]
    return a + (b - a) * amount


def ramp(x, stops):
    """Colours for x from [(position, '#RRGGBB'), ...]."""
    at = [s[0] for s in stops]
    colours = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(x, at, colours[:, i]) for i in range(3)], -1).astype(np.float32)


def noise(shape, size, seed, octaves=4, stretch=1.0, rough=.5):
    """Smooth random values, about -1 to 1. size is the width of the largest blobs in pixels; stretch makes them longer sideways."""
    rng = np.random.default_rng(seed)
    out, total, amp = np.zeros(shape, np.float32), 0, 1.0
    for _ in range(octaves):
        rows, cols = max(2, int(shape[0] / size) + 3), max(2, int(shape[1] / size / stretch) + 3)
        small = rng.standard_normal((rows, cols)).astype(np.float32)
        big = cv2.resize(small, (int(cols * size * stretch) + 1, int(rows * size) + 1), interpolation=cv2.INTER_CUBIC)
        out += amp * big[:shape[0], :shape[1]]
        total += amp * amp
        amp *= rough
        size = max(1, size / 2)
    return out / math.sqrt(total) / 1.1


class Ground:
    """Slopes, light and hollows of a Terrain, read at the points a View sees."""

    def __init__(self, terrain):
        self.t = terrain
        self.maps = {}

    def _slope(self, sigma):
        if sigma not in self.maps:
            g = ndimage.gaussian_filter(self.t.grid, sigma / self.t.step) if sigma else self.t.grid
            gy, gx = np.gradient(g, self.t.step)
            self.maps[sigma] = (gx.astype(np.float32), (-gy).astype(np.float32))
        return self.maps[sigma]

    def _hollow(self, sigma):
        key = ('hollow', sigma)
        if key not in self.maps:
            self.maps[key] = (ndimage.gaussian_filter(self.t.grid, sigma / self.t.step) - self.t.grid) / sigma
        return self.maps[key]

    def read(self, grid, seen):
        t = self.t
        ok = ~np.isnan(seen['r'])
        out = np.zeros(ok.shape, np.float32)
        x = (seen['e'][ok] - t.e0) / t.step - .5
        y = (t.n1 - seen['n'][ok]) / t.step - .5
        out[ok] = ndimage.map_coordinates(grid, [y, x], order=1, mode='nearest')
        return out

    def slope(self, seen, sigma=0):
        """East and north slope: rise over run."""
        gx, gy = self._slope(sigma)
        return self.read(gx, seen), self.read(gy, seen)

    def hollow(self, seen, sigma):
        """Above 0 in gullies, below 0 on ribs and ridges."""
        return self.read(self._hollow(sigma), seen)

    def lit(self, seen, azimuth, height, sigma=0):
        """How squarely the light falls, 0 to 1, before shadows."""
        gx, gy = self.slope(seen, sigma)
        a, h = math.radians(azimuth), math.radians(height)
        lx, ly, lz = math.sin(a) * math.cos(h), math.cos(a) * math.cos(h), math.sin(h)
        return np.clip((lz - gx * lx - gy * ly) / np.sqrt(1 + gx ** 2 + gy ** 2), 0, 1)

    def shadow(self, seen, azimuth, height, reach=5000, soft=.035):
        """1 in the light, 0 where other ground stands in the way. soft blurs the edge with distance."""
        ok = ~np.isnan(seen['r'])
        e, n, z = seen['e'][ok], seen['n'][ok], seen['z'][ok] + 1.5
        a, rise = math.radians(azimuth), math.tan(math.radians(height))
        clear = np.full(e.shape, 9.0, np.float32)
        d = 6.0
        while d < reach:
            ground = self.t.height(e + d * math.sin(a), n + d * math.cos(a))
            clear = np.minimum(clear, (z + d * rise - ground) / d)
            d *= 1.07
        out = np.ones(ok.shape, np.float32)
        out[ok] = smooth(-soft, soft, clear)
        return out

    def openness(self, seen, reach=900, directions=10):
        """How much sky a point sees, 0 to 1."""
        ok = ~np.isnan(seen['r'])
        e, n, z = seen['e'][ok], seen['n'][ok], seen['z'][ok] + .5
        total = np.zeros(e.shape, np.float32)
        for k in range(directions):
            a = 2 * math.pi * (k + .5) / directions
            highest = np.zeros(e.shape, np.float32)
            d = 8.0
            while d < reach:
                highest = np.maximum(highest, (self.t.height(e + d * math.sin(a), n + d * math.cos(a)) - z) / d)
                d *= 1.55
            total += 1 - highest / np.sqrt(1 + highest ** 2)
        out = np.ones(ok.shape, np.float32)
        out[ok] = total / directions
        return out


def shrink(picture, factor):
    h, w = picture.shape[:2]
    return cv2.resize(picture, (round(w / factor), round(h / factor)), interpolation=cv2.INTER_AREA)


def blur(a, s, sy=None):
    return cv2.GaussianBlur(np.asarray(a, np.float32), (0, 0), s, sigmaY=sy if sy else s)


def blur_inside(a, ok, s):
    """A blur that ignores the sky, so ridges keep a clean edge."""
    return blur(np.where(ok, np.nan_to_num(a), 0), s) / np.maximum(blur(ok, s), 1e-3)


def paint_land(d, back, colour):
    """Real terrain over back. colour(part, land, noise) paints a piece of it, given the values of terrain.npz."""
    W = back.shape[1]
    h = d['r'].shape[0]
    n = noise((h, W), 60, 1, 3)
    on = ~np.isnan(d['r'])
    rows, cols = ndimage.distance_transform_edt(~on, return_distances=False, return_indices=True)      # the nearest land to each pixel
    d = {k: np.nan_to_num(v[rows, cols]) for k, v in d.items()}
    out = back.copy()
    step, side = 620, 12
    twice = lambda v: cv2.resize(v, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    for x0 in range(0, W, step):                            # in strips, at twice the size, so that snow gets smooth edges
        a, b = max(0, x0 - side), min(W, x0 + step + side)
        part = {k: twice(v[:, a:b]) for k, v in d.items()}
        cover = np.clip((blur(twice(on[:, a:b].astype(np.float32)), 2.2) - .5) * 3.2 + .5, 0, 1)       # a skyline without steps
        im = shrink(mix(twice(back[:h, a:b]), colour(part, cover > .5, twice(n[:, a:b])), cover), 2)
        out[:h, x0:min(W, x0 + step)] = im[:, x0 - a:x0 - a + min(W, x0 + step) - x0]
    return out


def layer(path, box, size, exposure=2.05, extra=None, tint='#3F6379', strength=.14, colourful=.92):
    """A Blender render, in the picture's colours. extra is light to add, before the colours are set."""
    import exr
    v = exr.read(path)
    alpha = v[..., 3].clip(0, 1)
    c = v[..., :3] / np.maximum(alpha, .02)[..., None] * exposure
    if extra is not None:
        c = c + extra
    strongest = c.max(-1, keepdims=True)                              # bright lights keep their colour instead of turning white
    c = c / np.maximum(1 + strongest * .30, strongest)
    c = np.clip(c, 0, 1) ** (1 / 2.2)
    grey = c @ np.array([.3, .59, .11], np.float32)
    c = mix(grey[..., None] * np.ones(3, np.float32), c, colourful)
    c = mix(c, rgb(tint), strength)
    full, cover = np.zeros((*size, 3), np.float32), np.zeros(size, np.float32)
    full[box[1]:box[3], box[0]:box[2]], cover[box[1]:box[3], box[0]:box[2]] = c, alpha
    return full, cover


def finish(im, seed=77, amount=1.0):
    """Print grain and a gentle curve."""
    g, k = np.random.default_rng(seed).standard_normal((2, *im.shape[:2])).astype(np.float32)
    grain = .7 * blur(g, .7) / .4 + .5 * blur(k, 1.6) / .18
    bright = im @ np.array([.3, .59, .11], np.float32)
    im = im + (amount * grain * (.0085 + .008 * np.sqrt(np.clip(bright, 0, 1))))[..., None]
    return np.clip(im, 0, 1)
