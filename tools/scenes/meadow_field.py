"""The flower meadow in front of the Eiger. Run with Blender's Python:  python meadow_field.py OUT [draft]

A draft is only good for looking at: it is 40% as large."""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import flowers  # noqa: E402
import houses  # noqa: E402
import stage  # noqa: E402
import trees  # noqa: E402
from meadow_ground import EYE, FALL, place, smooth  # noqa: E402
from meadow_terrain import FOCAL, HORIZON  # noqa: E402

W, H = stage.W, stage.H
out, draft = sys.argv[1], 'draft' in sys.argv
rng = np.random.default_rng(5)


def scatter(child, spots, sizes, turns, name):
    """Copies child to every spot, by putting a small square there for Blender to instance on."""
    k = len(spots)
    if not k:
        return
    c, s = np.cos(turns) * sizes / 2, np.sin(turns) * sizes / 2
    corners = np.stack([np.stack([-c + s, -s - c], -1), np.stack([c + s, s - c], -1), np.stack([c - s, s + c], -1), np.stack([-c - s, -s + c], -1)], 1)
    points = np.concatenate([corners + spots[:, None, :2], np.repeat(spots[:, None, 2:], 4, 1)], -1).reshape(-1, 3)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], [tuple(range(i * 4, i * 4 + 4)) for i in range(k)])
    parent = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(parent)
    child.parent = parent
    parent.instance_type, parent.use_instance_faces_scale = 'FACES', True
    parent.show_instancer_for_render = False


def noise(x, y, size, seed):
    r = np.random.default_rng(seed)
    return sum(np.sin(x / size * r.uniform(.6, 2) + y / size * r.uniform(-2, 2) + r.uniform(0, 6.28)) for _ in range(5)) / 2.2


s = trees.setup()
s.cycles.max_bounces = 4
s.cycles.transparent_max_bounces = 4

# Bare ground under the grass
r_line = np.concatenate([np.geomspace(.35, 60, 170), np.linspace(61, 150, 60)])
a_line = np.linspace(-1.52, 1.52, 640)
aa, rr = np.meshgrid(a_line, r_line)
points = place(rr, aa)
n, m = rr.shape
mesh = bpy.data.meshes.new('ground')
k = np.arange((n - 1) * (m - 1))
i, j = np.divmod(k, m - 1)
quads = np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], -1)
mesh.from_pydata(points.reshape(-1, 3).tolist(), [], quads.tolist())
layer = mesh.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT')
speck = rng.random(rr.shape)[..., None]
base = flowers.lin('#6E8C47') + (flowers.lin('#A3AF63') - flowers.lin('#6E8C47')) * np.clip(.5 + .35 * noise(points[..., 0], points[..., 1], 6, 3) + .5 * (speck[..., 0] - .5), 0, 1)[..., None]
near = smooth(16, 3, rr)[..., None]
base = base * (1 - .62 * near) * (.85 + .3 * speck)
layer.data.foreach_set('color', np.concatenate([base, np.ones((n, m, 1))], -1).astype(np.float32).reshape(-1))
mesh.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
mesh.materials.append(stage.material('soil', '#FFFFFF'))
s.collection.objects.link(bpy.data.objects.new('ground', mesh))

# Grass: tufts spaced so that they look equally dense at every distance, and low near the viewer, so that the flowers stand above them
leaf = flowers.leafy()
count, near_share = 72000 if not draft else 45000, .17
u = rng.random(count)
r = np.where(rng.random(count) < near_share, np.sqrt(.48 ** 2 + rng.random(count) * (3 ** 2 - .48 ** 2)), 3 * np.exp(u * math.log(80 / 3)))
a = rng.uniform(-1.5, 1.5, count)
calm = np.exp(-(a / .40) ** 4) * smooth(2.3, 2.9, r) * smooth(7.5, 5.6, r)              # lower still where the digits stand
size = (.60 + .40 * smooth(4.5, 13, r) + .10 * np.maximum(r - 6, 0) ** .75) * rng.uniform(.7, 1.3, count) * (1 - .25 * calm)
spots = place(r, a)
which = rng.integers(0, 9, count)
for v in range(9):
    scatter(flowers.grass(100 + v).mesh(f'grass{v}', leaf), spots[which == v] - [0, 0, .004], size[which == v], rng.uniform(0, 6.28, (which == v).sum()), f'tufts{v}')

# Flowers, in drifts of a few kinds: scale, how many, and how long their stems are. None stand behind the digits, and few below them, where the game plants its own.
drift = {'daisy': (1.45, 1.1, 1.45), 'arnica': (1.25, .8, 1.45), 'pink': (1.15, .75, 1.45), 'gentian': (1.25, .24, 2.2), 'globeflower': (1.1, .45, 1.4), 'bellflower': (1.15, .42, 1.3), 'edelweiss': (1.25, .14, 2.0)}
total = 9500 if not draft else 6000
for kk, (kind, (scale, share, stem)) in enumerate(drift.items()):
    c = int(total * share)
    r = .78 * np.exp(rng.random(c) ** .8 * math.log(75 / .78))
    a = rng.uniform(-1.5, 1.5, c)
    p = place(r, a)
    plants = [flowers.flower(kind, 40 + kk * 7 + v, stem) for v in range(2)]
    tall = max(q[2] for plant in plants for q in plant.points) * scale * 1.2
    row = lambda up: HORIZON - FOCAL * (p[:, 2] + up) / r             # of a point that far above the ground, in the picture
    behind = (row(0) > 1050) & (row(tall) < 1200)                     # the digits take rows 1055 to 1190 on the smallest screens
    side = smooth(.29, .46, np.abs(a))
    chance = np.where(r > 6.6, .55 + .45 * smooth(6, 12, r), np.where(behind, .36 * smooth(.44, .58, np.abs(a)), .07 + .29 * side))
    keep = (noise(p[:, 0], p[:, 1], 2.2 + .10 * r, 60 + kk) > .22 - .22 * smooth(6, 28, r)) & (rng.random(c) < chance)
    r, a, p = r[keep], a[keep], p[keep]
    pick = rng.integers(0, 2, len(r))
    for v in range(2):
        q = pick == v
        scatter(plants[v].mesh(f'{kind}{v}', leaf), p[q], scale * (1 + .055 * np.maximum(r[q] - 6, 0) ** .8) * rng.uniform(.8, 1.2, q.sum()), rng.uniform(-.5, .5, q.sum()), f'{kind}s{v}')

# A hay barn with its fence, and a few spruces at the edge of the meadow
b = houses.Builder(9)
made = stage.materials({'timber': '#8A6A4E', 'slab': '#8E8F8B', 'stone': '#A7A398', 'rail': '#9A8468', 'under': '#5E4836'})
spot = lambda r, a: place(np.array(r, float), np.array(a, float))
x, y, z = spot(41, -.283)
b.tone = {}
houses.granary(b, x, y, z + .1, 24, W=5.6, D=6.2, rise=.52, tall=2.5, wood='honey')
x2, y2, z2 = spot(58, -.215)
houses.granary(b, x2, y2, z2 + .1, -32, W=4.6, D=5.0, tall=2.2, wood='silver')
x3, y3, z3 = spot(52, 1.02)
houses.granary(b, x3, y3, z3 + .1, -64, W=5.4, D=6.0, tall=2.4, wood='brown')
line = lambda pts: [tuple(spot(r, a)) for r, a in pts]
houses.fence(b, line([(37, -.40), (35.5, -.33), (36, -.25), (39, -.17), (44, -.09), (50, -.02), (57, .05)]), post=1.15, gap=2.6)
houses.fence(b, line([(46, .78), (43, .86), (42, .95), (44, 1.05), (49, 1.15)]), post=1.15, gap=2.6)
b.build(made, s.collection)
stand = []
for r, a, tall, kind in ((62, -.365, 11.5, 'spruce'), (66, -.392, 14, 'spruce'), (59, -.425, 9, 'spruce'), (70, -.455, 15, 'spruce'), (60, -.50, 12, 'spruce'), (64, -.335, 6.5, 'spruce'),
                         (68, .335, 9.5, 'spruce'), (72, .365, 13, 'spruce'), (64, .395, 8, 'spruce'), (70, .44, 12, 'spruce'), (60, .485, 6, 'larch'),
                         (66, .93, 11, 'spruce'), (70, .97, 14, 'spruce'), (63, 1.12, 9, 'larch'), (69, 1.17, 13, 'spruce'), (61, 1.24, 11, 'spruce'),
                         (63, -.78, 10, 'spruce'), (69, -.82, 13, 'spruce'), (60, -.87, 7, 'larch'), (66, -1.02, 12, 'spruce'), (71, -1.08, 14, 'spruce'), (62, -1.15, 9, 'spruce')):
    x, y, z = spot(r, a)
    stand.append((x, y, z - .15, tall * .62, kind))
stage.plant(stage.tree_kinds({'spruce': '#4F7350', 'larch': '#93A75A'}, 6), stand, 3)

pixel = stage.panorama(FOCAL, HORIZON)                      # exactly like the mountains behind
stage.gradient_sky([(-1, '#6D8A52'), (-.02, '#B9C99A'), (.05, '#E4EDE2'), (1, '#8FBBD6')], .72)
trees.lamp('sun', (-.686, .4287, .588), 4.6, (1, .93, .80), .012)
s.cycles.use_adaptive_sampling, s.cycles.adaptive_threshold = True, .04
box = (0, 660, W, H)
os.makedirs(out, exist_ok=True)
if draft:
    s.render.resolution_percentage = 40
stage.render(f'{out}/field.exr', box, 24 if draft else 36)
json.dump({'box': box}, open(f'{out}/field.json', 'w'))
print('barn at', [round(float(v)) for v in pixel(spot(41, -.283))], 'edge at', [round(float(v)) for v in pixel(spot(66, 0.0))])
