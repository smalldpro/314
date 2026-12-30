"""Alpenglow on the Dents du Midi above a sea of fog, with a village on a wooded island.

paint() puts together what sunset_terrain.py and sunset_village.py made. export.py calls it.
"""
import json
import os
import sys

import cv2
import numpy as np

import forest as F
import paint as P
from sunset_terrain import FOG, HORIZON, UNIT, WIDE

DEEP = 1.95
W, H = round(UNIT * WIDE), round(UNIT * DEEP)
MID = W // 2


def across():
    return np.linspace(-WIDE / 2, WIDE / 2, W)[None, :] * np.ones((H, 1))


def sky():
    y, x = np.linspace(0, DEEP, H)[:, None] * np.ones((1, W)), across()
    warm = P.smooth(-1.6, 1.7, x) * .085                              # the sun went down on the right
    t = y + warm + P.noise((H, W), 520, 4, 3, 2.6) * .018
    s = P.ramp(t, [(0, '#3E4A78'), (.12, '#54598A'), (.24, '#7A6E9C'), (.34, '#AC839F'), (.43, '#DB9F98'), (.52, '#F3BC93'), (.62, '#FAD49E')])
    # Long clouds, lit from below
    bands = P.noise((H, W), 46, 19, 5, 10, .55) + .6 * P.noise((H, W), 230, 20, 2, 4)
    where = np.exp(-((y - .185) / .05) ** 2) * .75 + np.exp(-((y - .335) / .055) ** 2) + np.exp(-((y - .06) / .03) ** 2) * .3
    cloud = P.smooth(.35, 1.6, bands) * where
    below = P.noise((H, W), 46, 19, 5, 10, .55) - np.roll(P.noise((H, W), 46, 19, 5, 10, .55), 7, 0)
    glow = P.ramp(y + warm, [(0, '#8C7BA6'), (.18, '#D596A0'), (.32, '#FBBE97'), (.5, '#FFE0AC')])
    dark = P.ramp(y + warm, [(0, '#4C5080'), (.2, '#8A6F9A'), (.4, '#C98F9A'), (.6, '#EDB596')])
    return P.mix(s, P.mix(dark, glow, P.smooth(-.25, .35, below)), np.clip(cloud, 0, 1) * .72)


def land(d, on, n):
    r, z = d['r'], d['z']
    lit = d['shadow'] * (.8 * d['fine'] + .2 * d['form'])
    glow = P.smooth(.04, .52, lit)                                    # how much of the last sun a face catches
    sky_light = .55 * d['fill'] * (.4 + .6 * d['open']) + .25 * d['open']
    steep, crease, gully = P.blur_inside(d['steep'], on, 1.6), P.blur_inside(d['crease'], on, 1.2), P.blur_inside(d['gully'], on, 1.6)
    hold = (52 - steep) / 11 + 2.6 * crease + 1.6 * gully - .25
    snow = P.smooth(-.12, .36, hold + .25 * n) * P.smooth(1950, 2550, z + 170 * n + 300 * np.clip(gully, -1, 1))
    rock = P.ramp(sky_light, [(.1, '#3F3F68'), (.35, '#565280'), (.6, '#746A93'), (.85, '#9484A2')])
    white = P.ramp(sky_light, [(.1, '#6E6FA0'), (.35, '#8C89B4'), (.6, '#ADA3C4'), (.85, '#CBBBCD')])
    rock = P.mix(rock, P.ramp(lit, [(0, '#A0607A'), (.35, '#D67F74'), (.7, '#F3A57E'), (1, '#FFC893')]), glow)
    white = P.mix(white, P.ramp(lit, [(0, '#D596A4'), (.35, '#F7AE96'), (.7, '#FFCDA4'), (1, '#FFE6C0')]), glow)
    wood = P.ramp(sky_light, [(.1, '#33375C'), (.5, '#4B4B72'), (.9, '#6E648A')])
    wood = P.mix(wood, P.rgb('#B8736F'), glow * .6)
    im = P.mix(rock, white, snow)
    im = P.mix(im, wood, P.smooth(1980, 1760, z + 130 * n) * P.smooth(50, 38, steep))
    far = np.clip(1 - np.exp(-np.maximum(r - 7000, 0) / 42000), 0, .8)
    im = P.mix(im, P.rgb('#D9A3A8'), far)
    return im


def fog(work, back, d):
    """The sea of fog, lit from the right, over whatever lies behind it."""
    f = np.load(f'{work}/sunset/fog.npz')
    h = back.shape[0]
    pad = lambda a: np.concatenate([a, np.repeat(a[-1:], h - a.shape[0], 0)], 0)
    r, near, mid, far = (pad(f[k]) for k in ('r', 'near', 'mid', 'far'))
    x = across()
    seen = ~np.isnan(r)
    r = np.nan_to_num(r, nan=1e6)
    tr = np.full((h, W), 1e7, np.float32)
    tr[:d['r'].shape[0]] = np.nan_to_num(d['r'], nan=1e7)
    # The sun nearly grazes the fog: slopes that face it glow, the others lie in lavender shade
    turn = np.nan_to_num(1.0 * near + 1.3 * mid + 2.4 * far)
    turn = P.blur(turn, 1.2)
    lit = .47 - 1.25 * turn + .10 * x                                 # slopes fall away from the sun where turn is above 0
    lit = lit + .10 * P.smooth(3000, 14000, r)
    tone = P.ramp(lit, [(0, '#8F7FA9'), (.22, '#A891B5'), (.42, '#C5A6BC'), (.6, '#E0B9B6'), (.8, '#F6CFB2'), (1.1, '#FFE6C4')])
    haze = np.clip(1 - np.exp(-np.maximum(r - 1500, 0) / 16000), 0, .8)
    tone = P.mix(tone, P.rgb('#F0BFAE'), haze)
    # Where the land stands only just above the fog, the fog laps over it
    z = np.full((h, W), 1e4, np.float32)
    z[:d['z'].shape[0]] = np.nan_to_num(d['z'], nan=1e4)
    lap = P.smooth(FOG + 230, FOG + 20, z + 70 * P.noise((h, W), 42, 33, 4, 4)) * (tr < 1e6)
    front = P.blur((seen & (r < tr)).astype(np.float32), 1.0)
    im = P.mix(back, P.rgb('#E9B9AE'), lap * .92)
    return P.mix(im, tone, front)


def backdrop(work):
    d = dict(np.load(f'{work}/sunset/terrain.npz'))
    solid = ~np.isnan(d['r'])
    return fog(work, P.paint_land(d, sky(), land), d), np.minimum(np.where(solid.any(0), solid.argmax(0), 640), 640)


def island(work, lit=()):
    """The villages and woods that stand in the fog, and how much of each point the fog lets through."""
    import exr
    meta = json.load(open(f'{work}/sunset/village.json'))
    box, (low, high) = meta['box'], meta['heights']
    glow = None
    if len(lit):
        glow = np.zeros((box[3] - box[1], box[2] - box[0], 3), np.float32)
        for light in (v for v in meta['lights'] if v['n'] in lit):
            g, q = exr.read(f"{work}/sunset/light-{light['n']:02d}.exr")[..., :3], light['box']
            spot = glow[q[1] - box[1]:, q[0] - box[0]:][:g.shape[0], :g.shape[1]]
            spot += g[:spot.shape[0], :spot.shape[1]]
        glow = glow / (1 + glow * .4) * 1.15 + P.blur(glow, 6) * .30
    picture, _ = P.layer(f'{work}/sunset/village.exr', box, (H, W), exposure=1.75, extra=glow, tint='#7A6796', strength=.17, colourful=.9)
    t = exr.read(f'{work}/sunset/heights.exr')
    z = low + (high - low) * t[..., 0] / np.maximum(t[..., 3], .02) - meta['fog']         # metres above the fog
    clear, above = np.zeros((2, H, W), np.float32)
    wisps = 4.5 * P.noise((H, W), 60, 71, 4, 3.4) + 2.5 * P.noise((H, W), 18, 72, 3, 3)
    clear[box[1]:box[3], box[0]:box[2]], above[box[1]:box[3], box[0]:box[2]] = z, t[..., 3].clip(0, 1)
    shows = P.smooth(2.0, 13.0, clear + wisps * P.smooth(-3, 10, clear)) * above
    return picture, shows * (1 - .42 * P.smooth(30, 5, clear + wisps))                      # the lower slopes are veiled


def treetops(im, work, seed=12):
    """Tips of nearby spruces that stick out of the fog at the bottom, mostly at the sides."""
    rng = np.random.default_rng(seed)
    out, stands = im.copy(), []
    x = -40
    while x < W + 40:
        side = min(1, abs(x - MID) / 620)
        row = 1560 + 560 * (1 - side) ** 1.2 + rng.uniform(-30, 130) + 70 * np.sin(x / 210)
        stands.append((x, row + rng.uniform(330, 470), rng.uniform(330, 520), .10, rng.random() < .22))
        x += rng.uniform(34, 120)
    stands.sort(key=lambda v: v[1])
    cover = np.zeros((H, W), np.float32)
    F.paint_trees(out, f'{work}/trees', stands, {'spruce': [(0, '#2B2A4A'), (.5, '#474468'), (1, '#8C6F88')], 'larch': [(0, '#5A3F55'), (.5, '#9A6658'), (1, '#E0A070')]}, P.rgb('#C5A3BA'), cover, seed, flip_all=True)
    top = np.interp(np.arange(W), [t[0] for t in sorted(stands)], [t[1] - t[2] for t in sorted(stands)])
    rows = np.arange(H)[:, None]
    depth = (rows - P.blur(np.tile(top.astype(np.float32), (9, 1)), 60)[4][None, :]) + 34 * P.noise((H, W), 80, 81, 4, 3)
    return P.mix(im, out, cover * P.smooth(330, 60, depth))


def paint(work, lit=()):
    """The whole picture. lit: the numbers of the windows with a light on. Also returns the first row of land in each column."""
    im, edge = backdrop(work)
    picture, shows = island(work, lit)
    rows, x = np.arange(H)[:, None], across()
    # The fog behind the digits is soft and light, so that they are easy to read
    calm = np.exp(-(x / .5) ** 6) * P.smooth(1000, 1075, rows) * P.smooth(1330, 1210, rows)
    mean = P.blur(im, 40)
    im = P.mix(im, P.mix(mean + (im - mean) * .5, P.rgb('#E3C3CB'), .38), calm)
    im = P.mix(im, picture, shows)
    im = treetops(im, work)
    return P.finish(im, amount=.85), edge


def lights(work):
    """Where each window's light falls."""
    return [(v['n'], [v['window'][0] - 40, v['window'][1] - 40, v['window'][2] + 40, v['window'][3] + 40]) for v in json.load(open(f'{work}/sunset/village.json'))['lights']]
