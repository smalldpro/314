"""A summer morning above Mürren: Eiger, Mönch and Jungfrau, a flower meadow and the red cable car.

paint() puts together what meadow_terrain.py and meadow_field.py made. export.py calls it.
"""
import json
import os
import sys

import cv2
import numpy as np

import forest as F
import paint as P
from meadow_ground import ground
from meadow_terrain import FOCAL, HORIZON, UNIT, WIDE

DEEP = 1.95
SHARP = 1440                 # below this row the grass goes out of focus
W, H = round(UNIT * WIDE), round(UNIT * DEEP)
MID = W // 2
HAZE = P.rgb('#C3D6D8')
SPRUCE = [(0, '#1E3B3A'), (.25, '#2A4E47'), (.5, '#3F6A55'), (.75, '#6A8F63'), (1, '#A8BE7D')]
LARCH = [(0, '#465E45'), (.5, '#849A63'), (1, '#C6CC8E')]


def sky():
    y = np.linspace(0, DEEP, H)[:, None] * np.ones((1, W))
    x = np.linspace(-WIDE / 2, WIDE / 2, W)[None, :] * np.ones((H, 1))
    glow = np.exp(-((x + .8) / .9) ** 2) * .07
    s = P.ramp(y + glow + P.noise((H, W), 520, 4, 3, 2.6) * .015, [(0, '#78ABC2'), (.15, '#8DBACB'), (.32, '#AFCFD5'), (.46, '#D2E0D9'), (.60, '#F0E8D2')])
    # High, thin clouds drawn out by the wind, and a few soft banks above the peaks
    bands = P.noise((H, W), 54, 9, 5, 8, .55) + .55 * P.noise((H, W), 240, 10, 2, 4)
    where = np.exp(-((y - .16) / .075) ** 2) * .8 + np.exp(-((y - .36) / .06) ** 2) * .9
    return P.mix(s, P.ramp(y, [(0, '#E9F0EA'), (.45, '#FFF9EA')]), P.smooth(.35, 1.7, bands) * where * .8)


def land(d, on, n):
    r, z = d['r'], d['z']
    lit = d['shadow'] * (.82 * d['fine'] + .18 * d['form'])
    # Walls in the shade are not flat: water streaks run down them and layers of limestone cross them
    wall = P.smooth(46, 62, d['broad'])
    streak = np.sin(d['e'] / 17 + 2 * np.sin(d['n'] / 29)) * np.sin(d['n'] / 13 + 1.7 * np.sin(d['e'] / 41))
    layers = np.sin(z / 21 + 3 * n + .6 * np.sin(d['e'] / 90)) + .6 * np.sin(z / 8.3 + 5 * n)
    light = np.clip(.80 * lit + wall * (.035 * streak + .028 * layers) - .16 * np.clip(d['crease'], -.3, .4) + .40 * d['fill'] * (.4 + .6 * d['open']) + .10 * d['open'] - .02, 0, 1.25)
    steep, crease, gully = P.blur_inside(d['steep'], on, 1.8), P.blur_inside(d['crease'], on, 1.3), P.blur_inside(d['gully'], on, 1.7)
    hold = (55 - steep) / 11 + 3.0 * crease + 1.5 * gully - .30
    snow = P.smooth(-.10, .34, hold + .25 * n) * P.smooth(2480, 3050, z + 190 * n + 420 * np.clip(gully, -1, 1))
    rock = P.ramp(light, [(0, '#41606F'), (.2, '#54737F'), (.4, '#78909A'), (.62, '#A3AFAC'), (.85, '#CFCBB8'), (1.15, '#EEE5CC')])
    white = P.ramp(light, [(0, '#7DA6BE'), (.2, '#95B9CB'), (.4, '#B9D2DA'), (.6, '#DDE8E4'), (.8, '#F8F3E4'), (1.05, '#FFFBEC')])
    grass = P.ramp(light, [(0, '#446657'), (.25, '#5F8263'), (.5, '#87A06E'), (.75, '#B1BC84'), (1.05, '#D8D6A2')])
    green = P.smooth(50, 36, steep - 9 * gully) * P.smooth(2520, 2180, z + 170 * n)
    im = P.mix(P.mix(rock, grass, green), white, snow)
    wood = woods(d, n)
    im = P.mix(im, P.ramp(light, [(0, '#1F403D'), (.4, '#33594B'), (.8, '#5B7B5E'), (1.1, '#879E74')]), wood * .92)
    return P.mix(im, HAZE, air(r, z)[..., None])


def air(r, z):
    return np.clip((1 - np.exp(-np.maximum(r - 900, 0) / 15000)) * (.62 + .55 * np.exp(-np.maximum(z - 900, 0) / 700)), 0, .85)


def woods(d, n):
    """Where forest stands: below the tree line, on slopes too steep to mow but not too steep to grow."""
    z = d['z']
    patch = .6 * np.sin(d['e'] / 310 + 1.3 * np.sin(d['n'] / 420)) + .5 * np.sin(d['n'] / 230 + 1.7 * np.sin(d['e'] / 530)) + .8 * n
    return P.smooth(1990, 1820, z + 90 * n) * P.smooth(.05, .5, patch + (d['broad'] - 21) / 11) * P.smooth(58, 47, d['broad'])


def distant_trees(im, d, work, seed=4):
    rng = np.random.default_rng(seed)
    n = P.noise(d['r'].shape, 60, 1, 3)
    chance = np.where(np.isnan(d['r']), 0, woods({k: np.nan_to_num(d[k], nan=9e3) for k in ('e', 'n', 'z', 'broad')}, n))
    r = np.nan_to_num(d['r'], nan=1e5)
    tall = FOCAL * 27 / r
    chance = chance * np.clip(1 / (tall * .42 * np.maximum(tall * .30, 1.1)), 0, .3)
    rows, cols = np.nonzero(rng.random(chance.shape) < chance)
    order = np.argsort(-r[rows, cols])
    rows, cols = rows[order], cols[order]
    far = air(r[rows, cols], d['z'][rows, cols])
    stands = zip(cols + rng.uniform(-.5, .5, len(cols)), rows + 1, tall[rows, cols] * rng.uniform(.65, 1.2, len(cols)), far, rng.random(len(cols)) < .1)
    print(len(cols), 'distant trees')
    return F.paint_trees(im, f'{work}/trees', stands, {'spruce': SPRUCE, 'larch': LARCH}, HAZE, seed=seed)


# The cable car: over the valley to a pylon on the right, then on towards the peaks. Columns count from the middle.
SPANS = [((-640, 905), (705, 566), 52), ((705, 566), (1900, 318), 40)]


def on_cable(span, x):
    (x0, y0), (x1, y1), sag = SPANS[span]
    t = (x - x0) / (x1 - x0)
    return y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)


def cable(im):
    """Two ropes and a pylon, drawn four times as large and shrunk, so that the lines are thin and smooth."""
    k = 4
    mask = np.zeros((760 * k, W * k), np.uint8)             # rows 300 to 1060
    at = lambda x, y: (round((x + MID) * k), round((y - 300) * k))
    line = lambda pts, wide: cv2.polylines(mask, [np.array([at(*p) for p in pts], np.int32)], False, 255, wide, cv2.LINE_AA)
    for i, ((x0, _), (x1, _), _) in enumerate(SPANS):
        xs = np.linspace(x0, x1, 160)
        line([(x, on_cable(i, x)) for x in xs], 8)
        line([(x, on_cable(i, x) + 7 + 9 * np.sin(np.pi * (x - x0) / (x1 - x0))) for x in xs], 4)
    for side in (-1, 1):                                    # a steel pylon, narrow at the top
        line([(705 + side * 23, 980), (705 + side * 7, 575)], 14)
    for j in range(11):
        t0, t1 = j / 11, (j + 1) / 11
        leg = lambda t, side: (705 + side * (23 - 16 * t), 980 - 405 * t)
        line([leg(t0, -1), leg(t1, 1)], 6)
        line([leg(t0, 1), leg(t1, -1)], 6)
    line([(677, 572), (733, 572)], 20)
    small = cv2.resize(mask, (W, 760), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    im[300:1060] = P.mix(im[300:1060], P.rgb('#465A62'), small * .86)
    return im


def backdrop(work):
    d = dict(np.load(f'{work}/meadow/terrain.npz'))
    im = P.paint_land(d, sky(), land)
    im = distant_trees(im, d, work)
    np.save(f'{work}/meadow/backdrop.npy', im.astype(np.float32))       # takes a while, so it is kept
    return im


def paint(work, lit=()):
    """The whole picture, and the first row of meadow in each column, behind the barns."""
    im = backdrop(work) if not os.path.exists(f'{work}/meadow/backdrop.npy') else np.load(f'{work}/meadow/backdrop.npy')
    box = json.load(open(f'{work}/meadow/field.json'))['box']
    field, cover = P.layer(f'{work}/meadow/field.exr', box, (H, W), exposure=2.35, tint='#F1E8B8', strength=.09, colourful=.86)
    # Behind the edge of the meadow the valley drops away, so the air there is brighter
    rows = np.arange(H)[:, None]
    edge = np.where(cover > .6, rows, H).min(0)                       # the first row of the meadow in each column
    edge = P.blur(np.tile(np.minimum(edge, 960).astype(np.float32), (9, 1)), 30)[4]
    valley = np.exp(-np.maximum(edge[None, :] - rows, 0) / 75.) * .42
    im = P.mix(im, P.rgb('#DCE6DC'), valley)
    # The sun falls on the grass behind the digits, and the blades there stand out less, so that they are easy to read
    x = np.abs(np.arange(W) - MID)[None, :] / UNIT
    wander = P.noise((H, W), 170, 61, 3, 2)                           # an uneven edge, like light between clouds
    calm = np.exp(-(x * (1 + .12 * wander) / .52) ** 4) * P.smooth(965, 1068, rows + 22 * wander) * P.smooth(1310, 1192, rows + 22 * wander)
    mean = P.blur(field, 13)
    even = P.mix(mean + (field - mean) * .62, P.rgb('#C9D9A2'), .22)
    field = P.mix(field, even, calm)
    # The nearest grass is out of focus, as in a photograph: it stays calm behind the keypad, and the files are much smaller
    for further, soft in ((0, 1.2), (200, 1.8), (420, 2.6)):
        field = P.mix(field, P.blur(field, soft), P.smooth(SHARP + further, SHARP + further + 230, rows) * np.ones((1, W)))
    im = P.mix(cable(im), field, cover)
    a = (np.arange(W) + .5 - MID) / FOCAL
    r = np.geomspace(2, 90, 400)[:, None]
    edge = (HORIZON - FOCAL * ground(r, a[None, :]) / r).min(0)
    return P.finish(im, amount=.85), edge
