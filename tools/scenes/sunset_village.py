"""An island village in the sea of fog. Run with Blender's Python:  python sunset_village.py OUT [draft]"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import houses  # noqa: E402
import stage  # noqa: E402
import trees  # noqa: E402
from sunset_terrain import EYE, FOCAL, FOG, HORIZON  # noqa: E402

out, draft = sys.argv[1], 'draft' in sys.argv
rng = np.random.default_rng(31)
LOW = FOG - EYE                                             # the fog, seen from the eye
LIGHTS = 34
# Hills that rise out of the fog: middle, half width, half depth, height above the fog
HILLS = [(-10, 752, 66, 40, 33), (44, 744, 30, 30, 15), (108, 1190, 46, 40, 15), (-262, 1040, 58, 50, 25), (-330, 1080, 40, 50, 15), (246, 905, 52, 42, 24), (300, 930, 36, 40, 13), (-590, 1330, 80, 60, 24), (470, 1040, 60, 46, 26)]


def height(x, y):
    z = np.full(np.shape(x), LOW - 26.0)
    for cx, cy, wx, wy, tall in HILLS:
        d = np.sqrt(((x - cx) / wx) ** 2 + ((y - cy) / wy) ** 2)
        z = np.maximum(z, LOW - 26 + (tall + 26) * np.exp(-(d / 1.28) ** 2.3))
    z = z + 1.1 * np.sin(x / 9 + 1.4 * np.sin(y / 13)) * np.cos(y / 11 + .6) + .45 * np.sin(x / 3.7 + y / 5.1)
    return z


def colour(x, y, z):
    speck = np.random.default_rng(5).random(x.shape)
    n = .5 + .3 * np.sin(x / 7 + 2 * np.sin(y / 9)) + .5 * (speck - .5)
    grass, dry = np.array(stage.linear('#6E7A4C')), np.array(stage.linear('#A5915A'))
    return (grass + (dry - grass) * np.clip(n, 0, 1)[..., None]) * (.85 + .3 * speck)[..., None]


s = trees.setup()
s.cycles.max_bounces = 5
b = houses.Builder(15)
z = lambda x, y: float(height(np.array([x], float), np.array([y], float))[0])
taken, count = [], [0]


def light(chance, most):
    left = [most]

    def give():
        if count[0] < LIGHTS and left[0] and b.rng.random() < chance:
            count[0] += 1
            left[0] -= 1
            return count[0] - 1
        return None
    return give


def chalet(x, y, turn, W=10, D=9, lit=.55, most=3, **kw):
    taken.append((x, y, .62 * max(W, D) + 1.2))
    fx, fy = houses.middle(x, y, turn, D)
    houses.chalet(b, fx, fy, z(x, y - 3) + .5, turn, W=W, D=D, light=light(lit, most), **kw)


taken += [(-18, 754, 8), (-8, 755, 9)]
houses.church(b, -19, 750, z(-19, 751) + .2, 10, tower=13.5, spire=12.5, nave=13, light=light(1, 2))
for x, y, turn, W, D, floors, wood in (
        (-47, 741, 28, 10.4, 9, 2, 'honey'), (-35, 727, 12, 11, 9.4, 2, 'brown'), (-60, 727, -62, 9, 10.6, 1, 'silver'), (-20, 722, -16, 10, 9, 2, 'dark'),
        (-5, 731, 22, 10.6, 9, 2, 'honey'), (11, 721, -8, 11.4, 9.4, 2, 'red'), (17, 738, 36, 9.6, 9, 2, 'brown'), (28, 727, -30, 10, 9, 2, 'honey'),
        (43, 734, 14, 10.4, 9, 2, 'dark'), (57, 740, -58, 9, 10.4, 1, 'brown'), (-37, 756, -14, 9.4, 9, 2, 'red'), (8, 757, -26, 9.4, 9, 2, 'silver')):
    chalet(x, y, turn, W, D, floors=floors, wood=wood, lit_side=1 if turn < -40 else 0, rise=.44)
for x, y, turn, wood in ((-49, 719, 18, 'silver'), (30, 744, 20, 'dark'), (-28, 739, -30, 'brown'), (69, 733, -24, 'silver')):
    taken.append((x, y, 4.6))
    fx, fy = houses.middle(x, y, turn, 5.4)
    houses.granary(b, fx, fy, z(x, y) + .1, turn, wood=wood)
chalet(-255, 1028, 24, lit=0, wood='brown')
chalet(250, 892, -20, lit=0, wood='honey')
chalet(232, 897, 34, 9, 9, lit=0, wood='dark')
chalet(466, 1022, -18, lit=0, wood='red')
for line in (((-66, 716), (-52, 709), (-38, 713), (-26, 710)), ((-10, 712), (4, 708), (20, 711), (34, 716), (50, 722))):
    houses.fence(b, [(x, y, z(x, y)) for x, y in line], post=1.3, gap=2.8)
made = stage.materials({'plaster': '#DAD3C8', 'white': '#ECE5DA'})
b.build({**made, **{f'light-{i:02d}': stage.material(f'light-{i:02d}', '#000000', glow=(1, .60, .24)) for i in range(LIGHTS)}}, s.collection)

spots = []
def add(x, y, tall, kind, gap):
    if any(math.hypot(x - a, y - c) < r + 1.0 for a, c, r in taken) or any(math.hypot(x - q[0], y - q[1]) < gap for q in spots):
        return
    spots.append((x, y, z(x, y) - .2, tall, kind))
for k, (cx, cy, wx, wy, tall) in enumerate(HILLS):
    village = k < 2
    for _ in range(700 if village else 900):
        a, d = rng.uniform(0, 6.28), rng.uniform(0, 1) ** .5 * 1.3
        x, y = cx + wx * d * math.cos(a), cy + wy * d * math.sin(a)
        if z(x, y) < LOW - 5:
            continue
        if village and (y < cy + 2 or abs(x - cx) < wx * .72) and rng.random() > .17:
            continue                                        # the village keeps its open slope; the wood stands behind and at the sides
        add(x, y, rng.uniform(9, 17) * (.8 if village else 1) * (1 if rng.random() > .15 else .55), 'larch' if rng.random() < .28 else 'spruce', 4.0 if village else 4.6)
print(len(spots), 'trees,', count[0], 'lights')
stage.plant(stage.tree_kinds({'spruce': '#3C4A3F', 'larch': '#A97F3C'}, 5 if draft else 10), spots)

grass = stage.material('grass', '#FFFFFF')
for k, (cx, cy, wx, wy, tall) in enumerate(HILLS):
    if k != 1:
        wide = 1.7 if k else 2.0
        stage.ground_mesh(height, colour, np.arange(cx - wx * wide, cx + wx * wide, .8), np.arange(cy - wy * 1.9, cy + wy * 1.9, .8), f'hill{k}', grass)

spot = stage.panorama(FOCAL, HORIZON)
sky = stage.gradient_sky([(-1, '#A48CB4'), (-.05, '#CBA6BA'), (.02, '#F0BCA4'), (.12, '#C795A6'), (.4, '#6F6A9A'), (1, '#4A5486')], .62)
key = trees.lamp('key', (.9686, .1935, .20), 3.1, (1.0, .60, .36), .02)
glows = [m for m in bpy.data.materials if m.name.startswith('light-')]
power = lambda m, v: setattr(m.node_tree.nodes['Emission'].inputs[1], 'default_value', v)
for m in glows:
    power(m, .02)
os.makedirs(out, exist_ok=True)
box = (0, 660, stage.W, 1180) if not draft else (round(stage.W / 2 - 660), 660, round(stage.W / 2 + 660), 1180)
stage.render(f'{out}/village.exr', box, 40 if draft else 150)
stage.render_heights(f'{out}/heights.exr', box, LOW - 20, LOW + 60, LOW)
meta = {'box': box, 'heights': [LOW - 20, LOW + 60], 'fog': LOW, 'lights': []}
if not draft:
    meta['lights'] = stage.lights_apart(out, glows, spot, power, [lambda v: setattr(sky.inputs[1], 'default_value', v), lambda v: setattr(key.data, 'energy', v)])
json.dump(meta, open(f'{out}/village.json', 'w'))
