"""Turns the scenes into the game's files: pictures in art/ and their places in js/scenes.js.

Run with Blender's Python:  python export.py WORK [lake meadow sunset]

A painted scene is 3720 × 2340, with the middle of the digits on row 1122. Phones get a tall piece of it, wider screens a wide piece. Places are measured in its pixels, from the middle and the top.
"""
import importlib
import json
import math
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

import drift

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(os.path.dirname(HERE))
SHAPES = {'tall': ((1320, 2340), 1), 'wide': ((3600, 2340), 1 / 1.2)}
SMALL = {'lake': (-540, 262, 540, 982), 'meadow': (-560, 340, 580, 1100), 'sunset': (-560, 290, 580, 1050)}
STEP = 12                    # one height of land every 12 pixels


def picture(a):
    return Image.fromarray((a * 255 + .5).astype(np.uint8))


def save(image, name, quality, most=400):
    """Until the file is at most this many KB, the quality goes down, but not below 70, and then the picture gets smaller."""
    path = f'{GAME}/art/{name}.webp'
    whole, share = image, 1.0
    while True:
        image.save(path, quality=quality, method=6, alpha_quality=80)
        size = os.path.getsize(path) // 1024
        if size <= most:
            break
        if quality > 70:
            quality -= 2
        else:
            share -= .05
            image = whole.resize((round(whole.width * share), round(whole.height * share)), Image.LANCZOS)
    print(f'  {name}.webp {image.width} × {image.height}, {size} KB, quality {quality}', flush=True)


def paint(job):
    name, work, lit = job
    return importlib.import_module(name).paint(work, lit)


def glows(name, work, dark, pool):
    """Each light as a small see-through picture that turns the dark scene into the lit one, all packed into one file."""
    spots = importlib.import_module(name).lights(work)
    spots = [(n, [int(math.floor(v)) for v in box[:2]] + [int(math.ceil(v)) for v in box[2:]]) for n, box in spots]
    groups = []                                             # lights that do not touch each other can be painted at the same time
    for spot in spots:
        free = next((g for g in groups if all(spot[1][0] > o[1][2] or spot[1][2] < o[1][0] for o in g)), None)
        if free is None:
            groups.append(free := [])
        free.append(spot)
    pieces = []
    for group, (lit, _) in zip(groups, pool.map(paint, [(name, work, [n for n, _ in g]) for g in groups])):
        for n, (x0, y0, x1, y1) in group:
            a, b = dark[y0:y1, x0:x1], lit[y0:y1, x0:x1]
            more = np.clip(b - a, 0, None)
            yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
            edge = np.minimum(np.minimum(xx, x1 - x0 - 1 - xx), np.minimum(yy, y1 - y0 - 1 - yy)) / 16.
            alpha = (more / np.maximum(1 - a, .02)).max(-1) * np.clip(edge, 0, 1)
            alpha = np.where(alpha < .012, 0, alpha)
            colour = np.where(alpha[..., None] > 0, a + more / np.maximum(alpha, .012)[..., None], np.array([1, .8, .5]))
            pieces.append((x0, y0, np.dstack([colour, alpha]).clip(0, 1)))
    # The ones nearest the middle come first, but not in a neat row
    order = np.random.default_rng(4).random(len(pieces)) * 420
    pieces = [p for _, p in sorted(zip([abs(p[0] + p[2].shape[1] / 2 - dark.shape[1] / 2) + o for p, o in zip(pieces, order)], pieces), key=lambda v: v[0])]
    wide, x, y, tall, places = 1024, 0, 0, 0, []
    for _, _, p in pieces:
        if x + p.shape[1] > wide:
            x, y, tall = 0, y + tall, 0
        places.append((x, y))
        x, tall = x + p.shape[1], max(tall, p.shape[0])
    sheet = np.zeros((y + tall, wide, 4))
    for (x, y), (_, _, p) in zip(places, pieces):
        sheet[y:y + p.shape[0], x:x + p.shape[1]] = p
    save(picture(sheet), f'{name}-lights', 74)
    middle = dark.shape[1] // 2
    return {'sheet': [wide, sheet.shape[0]], 'lights': [[x0 - middle, y0, p.shape[1], p.shape[0], x, y] for (x0, y0, p), (x, y) in zip(pieces, places)]}


def export(name, work, pool):
    print(name)
    im, edge = paint((name, work, ()))
    middle = im.shape[1] // 2
    for shape, ((w, h), scale) in SHAPES.items():
        piece = picture(im[:h, middle - w // 2:middle + w // 2])
        save(piece.resize((round(w * scale), round(h * scale)), Image.LANCZOS) if scale != 1 else piece, f'{name}-{shape}', 86)
    x0, y0, x1, y1 = SMALL[name]
    save(picture(im[y0:y1, middle + x0:middle + x1]).resize((360, 240), Image.LANCZOS), f'{name}-small', 82)
    moving = picture(getattr(drift, name)())
    save(moving.resize((moving.width // 2, moving.height // 2), Image.LANCZOS) if name != 'lake' else moving, f'{name}-drift', 70)
    place = {'edge': [int(v) for v in edge.reshape(-1, STEP).min(1)]}
    if name != 'meadow':
        place.update(glows(name, work, im, pool))
    else:
        place.update(meadow_things(work))
    json.dump(place, open(f'{work}/{name}.json', 'w'))


def see_through(path, exposure=1.0):
    import exr
    v = exr.read(path)
    alpha = v[..., 3:4].clip(0, 1)
    return np.concatenate([(v[..., :3] / np.maximum(alpha, .02) * exposure).clip(0, 1) ** (1 / 2.2), alpha], -1)


def meadow_things(work):
    """The flowers and the cabin, and the way the cabin goes."""
    from flowers import KINDS
    from meadow import SPANS, on_cable
    rows = [np.concatenate([see_through(f'{work}/flowers/{kind}-{v}.exr', 1.25) for kind in KINDS], 1) for v in range(2)]
    sheet = np.concatenate(rows, 0)
    tall = sheet.shape[0] // 2
    wide = sheet.shape[1] // len(KINDS)
    side = np.minimum(np.arange(wide), wide - 1 - np.arange(wide))
    sheet[..., 3] *= np.tile(np.clip((tall - np.arange(tall)) / (.13 * tall), 0, 1) ** .8, 2)[:, None]        # the feet sink into the grass
    sheet[..., 3] *= np.tile(np.clip((side - 2) / 8, 0, 1), len(KINDS))[None, :]                              # no flower reaches into the next one
    sheet = picture(sheet)
    save(sheet.resize((sheet.width * 3 // 4, sheet.height * 3 // 4), Image.LANCZOS), 'flowers', 80)
    save(picture(see_through(f'{work}/meadow/car.exr', 1.15)).resize((160, 200), Image.LANCZOS), 'car', 84)
    way = [(x, 0) for x in range(-110, 705, 50)] + [(x, 1) for x in range(705, 1580, 50)]
    return {'cable': [[x, round(on_cable(i, x))] for x, i in way]}


def write_places(work):
    """js/scenes.js. A scene that hasn't been made in WORK keeps the places it has in the game."""
    from flowers import KINDS
    path = f'{GAME}/js/scenes.js'
    old = open(path).read() if os.path.exists(path) else ''
    lines = ['/* Where things are in the pictures. Made by tools/scenes/export.py.',
             '   All pictures are ROWS high.',
             '   Columns count from the middle, rows from the top.',
             '     edge     the first row of land, for every EDGE_STEP columns',
             '     dusk     stars stand above this row, where the sky is dark enough',
             '     vanish   the row that the meadow reaches far away; flowers get larger below it',
             '     nearest  no flowers below this row, where the grass is out of focus',
             '     lights   column, row, width and height of each light, then its place in the -lights picture',
             '     cable    the way of the cable car */',
             f'const ROWS = {SHAPES["tall"][0][1]};', f'const EDGE_STEP = {STEP};', f'const FLOWERS = {len(KINDS)};', 'const SCENES = {']
    for name, start in (('lake', "mark: 'star',\n    dusk: 600"), ('meadow', "mark: 'flower',\n    vanish: 924,\n    nearest: 1600"), ('sunset', "mark: 'star',\n    dusk: 400")):
        if not os.path.exists(f'{work}/{name}.json'):
            lines += re.findall(rf'^  {name}: {{\n.*?^  }},$', old, re.S | re.M)
            continue
        place = json.load(open(f'{work}/{name}.json'))
        lines.append(f'  {name}: {{\n    {start},')
        lines += [f'    {key}: {json.dumps(value, separators=(",", ":"))},' for key, value in place.items()]
        lines.append('  },')
    lines += ['};', '']
    open(path, 'w').write('\n'.join(lines))


if __name__ == '__main__':
    work = os.path.abspath(sys.argv[1])
    os.makedirs(f'{GAME}/art', exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        for name in sys.argv[2:] or list(SMALL):
            export(name, work, pool)
    write_places(work)
