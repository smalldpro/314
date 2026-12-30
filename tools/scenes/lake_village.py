"""The village on the far shore of the lake. Run with Blender's Python:  python lake_village.py OUT [draft | dark]

draft is quick and shows only the middle; dark renders the village again but keeps the lights that are there."""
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

UP = 3.0                                                    # the camera above the water
FOCAL = stage.UNIT / (2 * math.tan(math.radians(16.5 / 2)))
HORIZON = .80 * stage.UNIT
out, draft = sys.argv[1], 'draft' in sys.argv

rng = np.random.default_rng(12)
wave = [(rng.uniform(.02, .16), rng.uniform(0, 6.28), rng.uniform(.3, 1)) for _ in range(9)]
shore = lambda x: 332 + 5 * np.sin(x * .021 + 1) + 2.2 * np.sin(x * .083) + .8 * np.sin(x * .31 + 2) + .0011 * x ** 2


def smooth(a, c, t):
    t = np.clip((t - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


def height(x, y):
    d = y - shore(x)
    rise = np.where(d < 0, d * .22, .75 * (1 - np.exp(-np.maximum(d, 0) / 1.6)) + .085 * np.minimum(np.maximum(d, 0), 75) + 11 * np.tanh(26 / 11 * smooth(34, 150, np.abs(x + 6)) * smooth(18, 110, d)))
    bumps = sum(a * .16 * np.sin(x * f * 1.9 + p) * np.cos(y * f * 1.4 + p * 2) for f, p, a in wave)
    return rise + bumps * np.clip(d / 9, 0, 1) - .1


def colour(x, y, z):
    d = y - shore(x)
    n = sum(a * np.sin(x * f * 9 + p) * np.cos(y * f * 7 + p * 3) for f, p, a in wave) / 4
    speck = np.random.default_rng(5).random(x.shape)
    grass = np.array(stage.linear('#66734A'))
    dry = np.array(stage.linear('#8B8052'))
    mud = np.array(stage.linear('#6A6458'))
    c = grass + (dry - grass) * np.clip(.42 + n + (speck - .5) * .7, 0, 1)[..., None]
    edge = np.clip(1 - np.abs(d - .3) / 1.1, 0, 1)[..., None]
    return (c + (mud - c) * edge) * (.8 + .4 * speck)[..., None]


s = trees.setup()
s.cycles.max_bounces = 5
made = stage.materials()
b = houses.Builder(7)
z = lambda x, y: float(height(np.array([x]), np.array([y]))[0])
taken = []
next_light = [0]


LIGHTS = 32


def light(chance=.75, most=3):
    """Lights for one house: at most three, so that every house gets some."""
    left = [most]

    def give():
        if next_light[0] < LIGHTS and left[0] and b.rng.random() < chance:
            next_light[0] += 1
            left[0] -= 1
            return next_light[0] - 1
        return None
    return give


def chalet(x, y, turn, lit=.5, W=9.4, D=8.6, **kw):
    """x and y are the middle of the house: metres from the centre line, and metres from the eye."""
    taken.append((x, y, .62 * max(W, D) + 1.6))
    fx, fy = houses.middle(x, y, turn, D)
    houses.chalet(b, fx, fy, z(x, y - 2) + .25, turn, W=W, D=D, light=light(lit) if lit else None, **kw)


def granary(x, y, turn, D=5.4, **kw):
    taken.append((x, y, 5))
    fx, fy = houses.middle(x, y, turn, D)
    houses.granary(b, fx, fy, z(x, y - 1) + .1, turn, D=D, **kw)


# Front row, then up the hill
chalet(-31.5, 348, 21, W=10, wood='brown', balconies=[0])
granary(-19.4, 345, -24, wood='silver')
chalet(-7.4, 350, 9, W=9.6, wood='honey', balconies=[1])
chalet(9.4, 347, -76, W=8, D=10.4, floors=1, rise=.5, wood='dark', lit_side=1)
granary(20.4, 349, 28, W=4.7, wood='brown')
chalet(32, 350, -19, W=10.4, wood='red', balconies=[0, 1])
taken += [(-15, 384, 7), (-5, 385, 8)]
houses.church(b, -16.5, 381, z(-16, 383) + .3, 9, tower=12.6, spire=10.2, nave=11.5, light=light(1, 2))
chalet(-41, 372, 74, W=8.6, D=10.6, wood='dark', lit_side=-1)
chalet(-27.5, 370, -14, W=8.4, wood='silver', lit=.5)
chalet(5.6, 374, 26, W=9.2, wood='dark', lit=.5)
chalet(19, 372, -12, W=8.6, floors=3, wood='honey', lit=.5)
granary(30.6, 373, 36, wood='silver')
chalet(42, 376, -48, W=9.2, D=10, wood='brown', lit=.5, lit_side=1)
chalet(29, 399, -22, W=8.6, wood='red', lit=.5)
granary(-33, 399, 18)
chalet(13.4, 403, 68, W=7.8, D=9.4, floors=1, wood='honey', lit=.4, lit_side=-1)
# Further along the shore, seen on wide screens
row = ((-59, 353, 24, 'c'), (-73, 368, 9, 'g'), (-88, 362, 66, 'c'), (-106, 376, 16, 'c'), (-124, 369, 32, 'g'),
       (57, 355, -30, 'g'), (71, 366, -24, 'c'), (86, 382, -70, 'c'), (103, 374, -28, 'g'), (128, 396, -20, 'c'))
for (x, y, turn, kind), wood in zip(row, ('red', 'dark', 'honey', 'brown', 'silver') * 2):
    (chalet(x, y, turn, lit=0, wood=wood) if kind == 'c' else granary(x, y, turn, wood=wood))

# Shore: stones, a fence, a jetty and two boats
points = []
for x in np.arange(-190, 190, .55):
    if b.rng.random() < .62:
        d = b.rng.normal(-.1, .55)
        y = float(shore(x)) + d
        points.append((x + b.rng.uniform(-.3, .3), y, z(x, y) + .02))
houses.stones(b, points, (.16, .62))
houses.stones(b, [(x, float(shore(x)) + b.rng.uniform(-1.6, 1.2), -.05) for x in b.rng.uniform(-185, 185, 60)], (.5, 1.15))
for line in (((-46, 352), (-38.5, 350), (-23.5, 355), (-13, 356)), ((14, 358), (24, 360), (37, 358), (47, 361)), ((-98, 352), (-70, 353), (-50, 356))):
    houses.fence(b, [(x, y, z(x, y)) for x, y in line])
b.tone = {}
houses.jetty(b, 1.4, float(shore(1.4)) + 1.6, 0, 4, 10)
houses.boat(b, 4.2, float(shore(3)) - 9, -.12, 78)
houses.boat(b, 23.6, float(shore(23)) + .3, .12, 64)
b.build({**made, **{f'light-{i:02d}': stage.material(f'light-{i:02d}', '#000000', glow=(1, .62, .27)) for i in range(LIGHTS)}}, s.collection)

# Trees: a few by the houses, more up the slope
spots = []
def room(x, y, gap):
    return all(math.hypot(x - a, y - c) > r + gap for a, c, r in taken)
for _ in range(9000):
    x, y = rng.uniform(-205, 205), rng.uniform(346, 470)
    back = np.clip((y - 372) / 45, 0, 1)
    side = np.clip((abs(x) - 44) / 30, 0, 1)
    middle = 1 - side
    if rng.random() > (.05 + .85 * max(back, side * .55)) * (1 - .55 * middle):
        continue
    if not room(x, y, 1.2) or (y < 372 and abs(x) < 42 and not room(x, y, 3.5)):
        continue
    if any(math.hypot(x - q[0], y - q[1]) < 3.4 + 1.5 * (1 - back) for q in spots):
        continue
    larch = rng.random() < .2
    tall = rng.uniform(7, 16) * (.62 + .5 * side) * (1 if rng.random() > .15 else .5)
    spots.append((x, y, z(x, y) - .15, tall, 'larch' if larch else 'spruce'))
print(len(spots), 'trees,', next_light[0], 'lights')
stage.plant(stage.tree_kinds({'spruce': '#2F4638', 'larch': '#93753A'}, 5 if draft else 10), spots)

ground = stage.material('grass', '#FFFFFF')
stage.ground_mesh(height, colour, np.arange(-215, 215, .5), np.concatenate([np.arange(322, 350, .35), np.arange(350, 480, .8)]), mat=ground)

stage.camera(FOCAL, HORIZON, UP)
sky = stage.gradient_sky([(-1, '#2B4150'), (-.02, '#6F8FA0'), (.04, '#B9C7C4'), (.3, '#7F9FB2'), (1, '#46627E')], 1.05)
key = trees.lamp('key', (-.86, -.16, .50), .95, (1.0, .95, .90), .09)
tops = [stage.pixel(p) for p in ((0, 340, 0), (0, 381, 20))]
print('shoreline at row %.0f, church tip near row %.0f' % (tops[0][1], tops[1][1]))

glows = [m for m in bpy.data.materials if m.name.startswith('light-')]
power = lambda m, v: setattr(m.node_tree.nodes['Emission'].inputs[1], 'default_value', v)
for m in glows:
    power(m, .02)
box = (0, 520, stage.W, 1020) if not draft else (round(stage.W / 2 - 660), 640, round(stage.W / 2 + 660), 1020)
os.makedirs(out, exist_ok=True)
stage.render(f'{out}/village.exr', box, 40 if draft else 160)
meta = {'box': box, 'lights': []}
if 'dark' in sys.argv:
    meta['lights'] = json.load(open(f'{out}/village.json'))['lights']
elif not draft:
    sky.inputs[1].default_value = 0
    key.data.energy = 0
    for m in glows:
        power(m, 0)
    for i, m in enumerate(glows):
        thing = bpy.data.objects.get(m.name)
        if not thing:
            continue
        p = np.array([stage.pixel(v.co) for v in thing.data.vertices])
        (x0, y0), (x1, y1) = p.min(0), p.max(0)
        area = [int(max(0, x0 - 60)), int(max(0, y0 - 60)), int(min(stage.W, x1 + 60)), int(min(stage.H, y1 + 60))]
        power(m, 5.5)
        stage.render(f'{out}/light-{i:02d}.exr', area, 64 if draft else 200)
        power(m, 0)
        meta['lights'].append({'n': i, 'box': area, 'window': [float(x0), float(y0), float(x1), float(y1)]})
json.dump(meta, open(f'{out}/village.json', 'w'))
