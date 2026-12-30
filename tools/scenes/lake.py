"""Blue hour at the lake: the Matterhorn, a village on the far shore and their reflection.

paint() puts together what lake_terrain.py, lake_village.py and lake_boat.py made. export.py calls it.
"""
import glob
import json
import os
import re
import sys

import cv2
import numpy as np

import exr
import forest as F
import paint as P
from lake_terrain import FOCAL, HORIZON, UNIT, WIDE

DEEP = 1.95
W, H = round(UNIT * WIDE), round(UNIT * DEEP)
MID = W // 2
SHORE = 998                          # the row where the water starts
UP = 3.0
flip_row = lambda distance: HORIZON + FOCAL * UP / distance     # things this far away mirror around this row

HAZE = P.rgb('#7E9FAC')
SPRUCE = [(0, '#10222C'), (.25, '#1A343D'), (.5, '#29494D'), (.75, '#446661'), (1, '#7E9B86')]
LARCH = [(0, '#352F27'), (.25, '#574934'), (.5, '#86703F'), (.75, '#B4954F'), (1, '#E3C67C')]


def sky():
    y = np.linspace(0, DEEP, H)[:, None] * np.ones((1, W))
    x = np.linspace(-WIDE / 2, WIDE / 2, W)[None, :] * np.ones((H, 1))
    drift = P.noise((H, W), 520, 4, 3, 2.6) * .02
    glow = np.exp(-((x + .55) / 1.1) ** 2) * .05                     # a little warmer on the left, where the sun went
    s = P.ramp(y + drift + glow, [(0, '#1D3850'), (.16, '#284B66'), (.34, '#41708A'), (.50, '#6E9AA8'), (.61, '#A2BAB9'), (.70, '#DCC7AB'), (.80, '#EEBE93')])
    bands = P.noise((H, W), 60, 9, 5, 9, .55)
    where = np.exp(-((y - .57) / .08) ** 2) + np.exp(-((y - .34) / .06) ** 2) * .45
    cloud = P.smooth(.3, 1.5, bands + .55 * P.noise((H, W), 260, 10, 2, 4)) * where
    tone = P.ramp(y, [(.25, '#7FA3B2'), (.45, '#C6CBC0'), (.6, '#F3D9B6'), (.8, '#F5D3AA')])
    return P.mix(s, tone, cloud * .7)


def rock_and_snow(d, land, n):
    r, z = d['r'], d['z']
    last = P.smooth(2850, 3750, z + 60 * n)                 # the last sun only reaches the upper part
    lit = d['shadow'] * (.84 * d['fine'] + .16 * d['form'])
    light = np.clip(lit * (.50 + .50 * last) + .30 * d['fill'] * (.45 + .55 * d['open']) + .08 * d['open'] - .04, 0, 1.25)
    steep, crease, gully = P.blur_inside(d['steep'], land, 1.8), P.blur_inside(d['crease'], land, 1.3), P.blur_inside(d['gully'], land, 1.7)
    hold = (57 - steep) / 11 + 3.2 * crease + 1.6 * gully - .32
    snow = P.smooth(-.10, .34, hold + .25 * n) * P.smooth(2480, 2860, z + 150 * n)
    rock = P.ramp(light, [(0, '#192E42'), (.18, '#233E54'), (.36, '#36556A'), (.6, '#5C7784'), (.85, '#98A2A0'), (1.15, '#D0C5B0')])
    white = P.ramp(light, [(0, '#33577A'), (.18, '#47739A'), (.36, '#6D98B4'), (.56, '#A6C0CC'), (.78, '#E6E0D4'), (1.05, '#FFEFD6')])
    turf = P.ramp(light, [(0, '#16303C'), (.3, '#213F49'), (.6, '#385A5B'), (1.0, '#627E70')])
    im = P.mix(P.mix(rock, turf, P.smooth(2760, 2480, z + 130 * n) * P.smooth(42, 28, d['broad'])), white, snow)
    im = P.mix(im, im * P.rgb('#FFDFC0') + .02, P.smooth(.25, .75, lit) * last)
    air = (1 - np.exp(-np.maximum(r - 1800, 0) / 26000)) * (.55 + 1.0 * np.exp(-np.maximum(z - 2150, 0) / 480))
    return P.mix(im, HAZE, np.clip(air, 0, .9))


def rise(x, left, right, centre, foot=1.55):
    """A ridge that climbs from the middle to both sides, in rows. x is in units from the middle."""
    t = np.abs(x - centre)
    return np.where(x < centre, left, right) * (1 - np.exp(-(t / .62) ** foot))


def hill(top, bottom, small, big, far, seed, work, meadow=.0, larch=.12, gap=.36):
    """A wooded slope. top: the row of the ridge for each column. Trees grow from small to big towards the foot."""
    rng = np.random.default_rng(seed)
    rows = np.arange(H)[:, None]
    ground = (P.ramp(P.noise((H, W), 34, seed, 4, 3) * .3 + .45, [(0, '#1D3638'), (.5, '#31504B'), (1, '#5D7562')])
              if meadow else np.ones((H, W, 3), np.float32) * P.rgb('#1B343C'))
    pasture = P.noise((H, W), 95, seed + 1, 3, 3.2)
    light = P.ramp(.5 + .22 * P.noise((H, W), 22, seed + 2, 4, 4), [(0, '#4B6B58'), (.5, '#6F8762'), (1, '#A3A878')])
    clear = P.smooth(1.05 - meadow, 1.35 - meadow, pasture) if meadow else np.zeros((H, W), np.float32)
    ground = P.mix(ground, light, clear)
    ground = P.mix(ground, HAZE, far)
    cover = P.smooth(-1, 1, rows - top[None, :]).astype(np.float32) * (rows < bottom + 40)
    stands = []
    y = top.min()
    while y < bottom:
        t = (y - top) / np.maximum(bottom - top, 1)
        size = small + (big - small) * np.clip(t, 0, 1)
        x = rng.uniform(0, 8)
        while x < W:
            i = int(x)
            if -.02 < t[i] < 1:
                tall = size[i] * rng.uniform(.62, 1.22)
                yy = y + rng.uniform(-.12, .12) * size[i]
                if clear[min(H - 1, int(yy)), i] < rng.uniform(.25, .8):
                    stands.append((x, yy + 2, tall, far * (1 - .25 * t[i]), rng.random() < larch))
            x += size[i] * gap * rng.uniform(.5, 1.6)
        y += (small + (big - small) * .4) * gap * .8
    F.paint_trees(ground, f'{work}/trees', stands, {'spruce': SPRUCE, 'larch': LARCH}, HAZE, cover, seed)
    return ground, cover


def upside_down(picture, cover, row):
    """The mirror image around a row, for the water below SHORE."""
    where = np.clip((2 * row - np.arange(H)).round().astype(int), 0, H - 1)
    return picture[where], None if cover is None else cover[where]


def water(layers, glow=None, seed=21):
    """What the lake shows: every layer mirrored, stirred by ripples, darker towards the viewer. layers: far to near."""
    m = None
    for picture, cover, distance in layers:
        p, c = upside_down(picture, cover, flip_row(distance))
        m = p.copy() if m is None else P.mix(m, p, c)
    rows = np.arange(H, dtype=np.float32)
    away = FOCAL * UP / np.maximum(rows - HORIZON, 2)                  # metres from the eye to this row of water
    cols = np.arange(W, dtype=np.float32) - MID
    X, Y = (cols[None, :] * away[:, None] / FOCAL), away[:, None] * np.ones((1, W), np.float32)
    stir = np.zeros((H, W), np.float32)
    for k, (length, weight) in enumerate(((3.2, 1.0), (1.3, .8), (.55, .55), (.24, .4))):     # wave lengths in metres
        size = 1024
        n = np.random.default_rng(seed + k).standard_normal((size, size)).astype(np.float32)
        n = P.blur(np.pad(n, 24, mode='wrap'), 3.0, 1.1)[24:-24, 24:-24]
        n /= n.std()
        u, v = (X / length * 6) % (size - 1), (Y / length * 3.2) % (size - 1)
        seen = np.clip(length * 1.1 / np.maximum(np.gradient(-away), 1e-4), 0, 1)[:, None]    # too small to see: fades away
        stir += weight * seen * cv2.remap(n, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR)
    near = P.smooth(SHORE, SHORE + 330, rows)[:, None]
    wind = P.smooth(.2, 1.3, P.noise((H, W), 70, seed + 9, 3, 7))      # some patches are rougher than others
    breeze = P.smooth(1040, 1078, rows) * (1 - P.smooth(1206, 1290, rows))                # a light wind crosses the lake where the digits stand
    push = stir * (1.2 + 9 * near + 5 * breeze[:, None]) * (.55 + .9 * wind)
    # Far ripples are too small to see one by one: they smear the picture up and down instead
    soft = [m, P.blur(m, .6, 3), P.blur(m, 1.6, 10), P.blur(m, 14, 34)]
    level = np.clip(.9 + 1.5 * near + .5 * wind + 1.5 * breeze[:, None], 0, 2.999)
    grid_x, grid_y = np.meshgrid(np.arange(W, dtype=np.float32), rows)
    grid_y = np.clip(grid_y + push, SHORE - 20, H - 1)
    grid_x = grid_x + push * .12
    moved = [cv2.remap(s, grid_x, grid_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for s in soft]
    out = np.zeros_like(m)
    for k in range(3):
        t = np.clip(level - k, 0, 1) if k else np.clip(level, 0, 1)
        out = moved[0] * (1 - t[..., None]) + moved[1] * t[..., None] if k == 0 else P.mix(out, moved[k + 1], t)
    deep = P.ramp(rows / UNIT, [(.83, '#33586A'), (.95, '#22424F'), (1.15, '#17323F'), (1.95, '#10252F')])[:, None, :]
    keep = (np.interp(rows, [SHORE, 1040, 1100, 1240, 1500, H], [.88, .76, .58, .52, .44, .28]) * (1 - .42 * breeze))[:, None]
    out = P.mix(np.broadcast_to(deep, out.shape), out, keep)
    if glow is not None:                                               # each lit window draws a long, broken streak towards the viewer
        streak = P.blur(upside_down(glow, None, flip_row(345))[0], 3.5, 30) * 2.6 + P.blur(upside_down(glow, None, flip_row(345))[0], 9, 55) * 2.2
        streak = streak / (1 + streak.max(-1, keepdims=True) * 1.6)
        broken = np.clip(.62 + .5 * stir * np.interp(rows, [SHORE, 1040, 1120], [.5, .9, 1.1])[:, None], .08, 1.6)
        fade = np.interp(rows, [SHORE, 1008, 1036, 1062, 1130, 1230], [.5, 1, .8, .26, .15, 0])[:, None]      # weak behind the digits
        out = 1 - (1 - out) * (1 - np.clip(streak * (broken * fade)[..., None], 0, 1) * P.rgb('#FFD9A0'))
    # Ruffled water catches the bright sky in long, thin streaks
    streaks = P.smooth(1.0, 2.1, P.noise((H, W), 9, seed + 30, 3, 26) + .5 * wind) * np.interp(rows, [SHORE, 1006, 1050, 1090, 1300], [0, .62, .34, .12, .05])[:, None]
    out = P.mix(out, P.rgb('#A9C1C2'), streaks)
    out += (stir * np.interp(rows, [SHORE, 1100, 1400, H], [.002, .008, .016, .02])[:, None])[..., None] * P.rgb('#BFE0EA')
    return out


def paint(work, lit=()):
    """The whole picture. lit: the numbers of the windows with a light on. Also returns the first row of land in each column."""
    d = dict(np.load(f'{work}/lake/terrain.npz'))
    x = np.arange(W) / UNIT - WIDE / 2
    back = sky()
    far = P.paint_land(d, back, rock_and_snow)
    rows = np.arange(H)[:, None]
    # Mist where the valley hides behind the hills
    mist = np.exp(-((rows - 800) / 62.) ** 2) * (.62 + .3 * P.noise((H, W), 60, 40, 4, 6))
    far = P.mix(far, P.rgb('#B7C4C2'), np.clip(mist, 0, .85))
    n1, n2 = P.noise((8, W), 200, 50, 5)[3], P.noise((8, W), 260, 51, 5)[3]
    a = hill(846 - rise(x, 150, 104, .03) + 11 * n1, 960, 12, 23, .60, 5, work, meadow=.32, larch=.07)
    b = hill(906 - rise(x, 104, 158, -.06) + 12 * n2, 985, 25, 46, .33, 6, work, meadow=.30, larch=.16)
    low = np.exp(-((rows - 905) / 26.) ** 2) * np.clip(.42 + .4 * P.noise((H, W), 50, 41, 4, 7), 0, 1)
    a = (P.mix(a[0], P.rgb('#9FB4B8'), low * .75), a[1])
    meta = json.load(open(f'{work}/lake/village.json'))
    box = meta['box']
    glow = shine = None
    if len(lit):
        glow = np.zeros((box[3] - box[1], box[2] - box[0], 3), np.float32)
        for light in (v for v in meta['lights'] if v['n'] in lit):
            g, q = exr.read(f"{work}/lake/light-{light['n']:02d}.exr")[..., :3], light['box']
            spot = glow[q[1] - box[1]:, q[0] - box[0]:][:g.shape[0], :g.shape[1]]        # cut off where the village picture ends
            spot += g[:spot.shape[0], :spot.shape[1]]
        shine = np.zeros((H, W, 3), np.float32)
        shine[box[1]:box[3], box[0]:box[2]] = np.minimum(glow, 3)
        glow = glow / (1 + glow * .4) * 1.15 + P.blur(glow, 9) * .38
    near = P.layer(f'{work}/lake/village.exr', box, (H, W), extra=glow)
    parts = [(far, None, 9000), (*a, 2600), (*b, 1000), (*near, 345)]
    path = glob.glob(f'{work}/lake/boat-*.exr')[0]
    col, row = map(int, re.findall(r'boat-(\d+)-(\d+)', path)[0])
    boat = P.layer(path, (col - 90, row - 34, col + 90, row + 14), (H, W))
    scene = far.copy()
    for picture, cover, _ in parts[1:]:
        scene = P.mix(scene, picture, cover)
    solid = np.concatenate([~np.isnan(d['r']), np.zeros((H - d['r'].shape[0], W), bool)]) | (a[1] > .4) | (b[1] > .4) | (near[1] > .4)
    lake = water(parts + [(*boat, FOCAL * UP / (row - HORIZON))], shine)
    scene = P.mix(scene, lake, P.smooth(SHORE - .8, SHORE + .8, rows * np.ones((1, W))))
    scene = P.mix(scene, boat[0], boat[1] * (rows < row + 1))
    return P.finish(scene, amount=.85), np.where(solid.any(0), solid.argmax(0), SHORE)


def lights(work):
    """Where each window's light falls: the window with its glow, and its reflection below."""
    return [(v['n'], [v['window'][0] - 58, v['window'][1] - 58, v['window'][2] + 58, 1236]) for v in json.load(open(f'{work}/lake/village.json'))['lights']]
