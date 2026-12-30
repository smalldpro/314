"""Paints the grown trees onto a picture, thousands at a time, from the farthest to the nearest."""
import glob
import os

import cv2
import numpy as np

import paint as P

_shelf = {}


def shelf(folder):
    """Every tree picture at several sizes, as (light, alpha) pairs. Trees stand on the bottom edge."""
    if folder in _shelf:
        return _shelf[folder]
    kinds = {'spruce': [], 'larch': []}
    for file in sorted(glob.glob(os.path.join(folder, '*.png'))):
        raw = cv2.imread(file, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        alpha = raw[..., 3]
        light = np.where(alpha > .02, raw[..., 1] / np.maximum(alpha, .02), 0) ** (1 / 2.2)
        rows = np.nonzero(alpha.max(1) > .05)[0]
        light, alpha = light[rows[0]:rows[-1] + 1], alpha[rows[0]:rows[-1] + 1]
        kinds[os.path.basename(file).split('-')[0]].append((light * alpha, alpha))      # light is kept multiplied, for clean edges
    _shelf[folder] = kinds
    return kinds


def paint_trees(picture, folder, trees, colours, haze, cover=None, seed=3, flip_all=False):
    """trees: rows of (column, bottom row, height in pixels, haze 0 to 1, kind 0 spruce or 1 larch), far to near.
    colours: kind → colour ramp from dark to light. cover, if given, collects where trees stand."""
    kinds = shelf(folder)
    rng = np.random.default_rng(seed)
    h, w = picture.shape[:2]
    ramps = {k: P.ramp(np.linspace(0, 1, 256), v) for k, v in colours.items()}
    haze = P.rgb(haze) if isinstance(haze, str) else haze
    for col, bottom, tall, far, kind in trees:
        name = 'larch' if kind else 'spruce'
        light, alpha = kinds[name][rng.integers(len(kinds[name]))]
        th = max(3, int(round(tall)))
        tw = max(2, int(round(alpha.shape[1] * tall / alpha.shape[0] * rng.uniform(.9, 1.25))))
        a = cv2.resize(alpha, (tw, th), interpolation=cv2.INTER_AREA)
        g = cv2.resize(light, (tw, th), interpolation=cv2.INTER_AREA)
        if flip_all:                                          # the light comes from the right in this scene
            a, g = a[:, ::-1], g[:, ::-1]
        elif rng.random() < .3:                               # a few are turned round, for variety
            a, g = a[:, ::-1], g[:, ::-1]
        x0, y0 = int(round(col - tw / 2)), int(round(bottom - th))
        x1, y1 = x0 + tw, y0 + th
        cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if cx0 >= cx1 or cy0 >= cy1:
            continue
        a = a[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        g = g[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0] / np.maximum(a, .02)
        a = np.minimum(a * (1.35 if tall < 60 else 1.1), 1)   # small trees would thin out to nothing
        tone = ramps[name][(np.clip(g * rng.uniform(.85, 1.2), 0, 1) * 255).astype(int)] * rng.uniform(.93, 1.07)
        tone = tone + (haze - tone) * far
        patch = picture[cy0:cy1, cx0:cx1]
        patch += (tone - patch) * a[..., None]
        if cover is not None:
            cover[cy0:cy1, cx0:cx1] = np.maximum(cover[cy0:cy1, cx0:cx1], a)
    return picture
