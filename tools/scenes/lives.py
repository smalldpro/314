"""Makes the films of the lives: how a life looks and how it is lost, one for each theme.

Run with Blender's Python, once for each theme and then once to put the pictures together:
    python tools/scenes/lives.py THEME WORK [PICTURE...]
    python tools/scenes/lives.py pack WORK
"""

import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy, mathutils
import stage, trees, flowers

FRAMES, SIZE = 96, 144
ease = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
part = lambda f, a, b: float(ease((f / (FRAMES - 1) - a) / (b - a)))  # how far something is that lasts from a to b
lin = lambda c: np.array(stage.linear(c))


def scene(sky, strength, lights, wide, centre, pitch, turn=0):
    s = trees.setup()
    s.render.film_transparent = True
    s.cycles.max_bounces = 5
    s.cycles.transparent_max_bounces = 96
    s.render.threads_mode, s.render.threads = 'FIXED', 2
    s.view_settings.view_transform, s.view_settings.look = 'Standard', 'None'
    eye = bpy.data.cameras.new('eye')
    eye.type, eye.ortho_scale = 'ORTHO', wide
    eye.clip_end = 1e6
    cam = bpy.data.objects.new('eye', eye)
    s.collection.objects.link(cam)
    s.camera = cam
    p, a = math.radians(pitch), math.radians(turn)
    cam.rotation_euler = (math.pi / 2 - p, 0, -a)
    cam.location = np.array(centre) + 40 * wide * np.array([-math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p)])
    s.render.resolution_x = s.render.resolution_y = SIZE
    s.render.resolution_percentage = 100
    stage.gradient_sky(sky, strength)
    for i, (way, power, colour, soft) in enumerate(lights):
        trees.lamp(f'sun{i}', way, power, colour, soft)
    s.cycles.samples, s.cycles.use_denoising = 160, True
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'PNG', 'RGBA', '16'
    return s


def paint(name, through=0.0, shine=0.0, rough=0.5):
    """The colour of each point, times the colour of the thing, whose alpha lets it fade."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new = t.nodes.new
    out, tint, info, times, d, clear, fade = (
        new(k)
        for k in (
            'ShaderNodeOutputMaterial',
            'ShaderNodeVertexColor',
            'ShaderNodeObjectInfo',
            'ShaderNodeMix',
            'ShaderNodeBsdfDiffuse',
            'ShaderNodeBsdfTransparent',
            'ShaderNodeMixShader',
        )
    )
    tint.layer_name = 'tint'
    times.data_type, times.blend_type = 'RGBA', 'MULTIPLY'
    times.inputs[0].default_value = 1
    t.links.new(tint.outputs[0], times.inputs[6])
    t.links.new(info.outputs['Color'], times.inputs[7])
    t.links.new(times.outputs[2], d.inputs[0])
    last = d
    for kind, amount in (('ShaderNodeBsdfTranslucent', through), ('ShaderNodeBsdfAnisotropic', shine)):
        if not amount:
            continue
        g, mix = new(kind), new('ShaderNodeMixShader')
        mix.inputs[0].default_value = amount
        if through and kind.endswith('Translucent'):
            t.links.new(times.outputs[2], g.inputs[0])
        else:
            g.inputs['Roughness'].default_value = rough
        t.links.new(last.outputs[0], mix.inputs[1])
        t.links.new(g.outputs[0], mix.inputs[2])
        last = mix
    t.links.new(info.outputs['Alpha'], fade.inputs[0])
    t.links.new(clear.outputs[0], fade.inputs[1])
    t.links.new(last.outputs[0], fade.inputs[2])
    t.links.new(fade.outputs[0], out.inputs[0])
    return m


def powder():
    """Soft at its rim, so that many of them together look like a cloud."""
    m = paint('powder', 0.35)
    t = m.node_tree
    mix = next(l.from_node for l in t.links if l.to_node.type == 'OUTPUT_MATERIAL')
    rim, fit, times = t.nodes.new('ShaderNodeLayerWeight'), t.nodes.new('ShaderNodeMapRange'), t.nodes.new('ShaderNodeMath')
    rim.inputs[0].default_value = 0.5
    fit.interpolation_type = 'SMOOTHSTEP'
    fit.inputs['From Min'].default_value, fit.inputs['From Max'].default_value, fit.inputs['To Min'].default_value, fit.inputs['To Max'].default_value = (
        0.12,
        0.95,
        0.62,
        0,
    )
    times.operation = 'MULTIPLY'
    info = next(n for n in t.nodes if n.type == 'OBJECT_INFO')
    t.links.new(rim.outputs['Facing'], fit.inputs['Value'])
    t.links.new(fit.outputs[0], times.inputs[0])
    t.links.new(info.outputs['Alpha'], times.inputs[1])
    t.links.new(times.outputs[0], mix.inputs[0])
    return m


def grid(name, points, colours, mat, ring=False, keep=None):
    """A sheet through points (rows, columns, 3). With ring, its last column meets its first."""
    n, m = points.shape[:2]
    k = np.arange((n - 1) * (m if ring else m - 1))
    i, j = np.divmod(k, m if ring else m - 1)
    r = (j + 1) % m
    if keep is not None:
        q = keep[i, j] & keep[i, r] & keep[i + 1, r] & keep[i + 1, j]
        k, i, j, r = k[q], i[q], j[q], r[q]
    loops = np.stack([i * m + j, i * m + r, (i + 1) * m + r, (i + 1) * m + j], -1).reshape(-1)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n * m)
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set('vertex_index', loops)
    mesh.polygons.add(len(k))
    mesh.polygons.foreach_set('loop_start', np.arange(len(k)) * 4)
    mesh.vertices.foreach_set('co', points.astype(np.float32).reshape(-1))
    mesh.update(calc_edges=True)
    mesh.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT')
    mesh.polygons.foreach_set('use_smooth', np.ones(len(k), bool))
    mesh.materials.append(mat)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    shape(thing, points, colours)
    return thing


def shape(thing, points, colours):
    mesh = thing.data
    mesh.vertices.foreach_set('co', points.astype(np.float32).reshape(-1))
    c = np.ones((len(mesh.vertices), 4), np.float32)
    c[:, :3] = colours.reshape(-1, 3)
    mesh.color_attributes['tint'].data.foreach_set('color', c.reshape(-1))
    mesh.update()


def lake():
    """The summit of the Matterhorn from the survey, and an avalanche that takes its snow."""
    import terrain as T
    from scipy import ndimage

    E, N, step, reach = 2617060, 1091770, 9, 1500
    ground = T.Terrain({(e, n) for e in range(2615, 2620) for n in range(1089, 1094)}, 2, (E - 2100, N - 2100, E + 2100, N + 2100))
    line = np.arange(-reach, reach + 1, step)
    xx, yy = np.meshgrid(line, line)
    zz = ground.height(E + xx, N + yy)
    top = np.unravel_index(np.nanargmax(zz), zz.shape)
    E, N = E + line[top[1]], N + line[top[0]]
    zz = ground.height(E + xx, N + yy)
    high = np.nanmax(zz)
    look = math.radians(249.75)
    x = xx * math.cos(look) - yy * math.sin(look)
    y = xx * math.sin(look) + yy * math.cos(look)  # y leads away from the eye
    away = np.hypot(x * 0.92, y)
    z = zz - high + 1050 - np.maximum(0, away - 560) ** 2 / 300
    floor = 40
    gy, gx = np.gradient(ndimage.gaussian_filter(z, 1.2), step)
    steep = np.degrees(np.arctan(np.hypot(gx, gy)))
    rng = np.random.default_rng(3)
    rough = sum(ndimage.gaussian_filter(rng.normal(0, 1, z.shape), k) * k * 3.5 * w for k, w in ((2, 0.4), (5, 0.35), (12, 0.4)))
    cover = 1 / (1 + np.exp(-(58 + 11 * rough - steep) / 3.2))
    cover = np.maximum(cover, 0.0)
    keep = z > floor
    rock = lin('#A39A92') * (1 + 0.16 * rough[..., None])
    snow = np.array([0.93, 0.955, 1.0])
    s = scene([(-1, '#51708A'), (-0.05, '#86A9BC'), (0.1, '#9CC3D2'), (1, '#4E7FA3')], 0.85, [((-0.80, -0.42, 0.50), 3.4, (1, 0.87, 0.68), 0.03)], 1560, (35, 0, 500), 8)
    mat = paint('rock')
    px = np.stack([x, y, np.where(keep, z, floor - 40)], -1)
    thing = grid('peak', px, rock, mat, keep=keep)
    # the slab breaks at the top first, and the rest follows downhill
    height = (z - z.min()) / (z.max() - z.min())
    goes = 0.04 + 0.60 * (1 - np.clip((z - 100) / 950, 0, 1)) + 0.035 * rough
    ball = bpy.data.meshes.new('puff')
    import bmesh

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    bm.to_mesh(ball)
    bm.free()
    ball.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.tile([1.12, 1.14, 1.18, 1], len(ball.vertices)).astype(np.float32))
    ball.polygons.foreach_set('use_smooth', np.ones(len(ball.polygons), bool))
    ball.materials.append(powder())
    front = keep & (cover > 0.5) & (y < 250) & (away < 1000) & (z > 120)
    ks = rng.choice(np.flatnonzero(front.reshape(-1)), 900, replace=False)
    at = np.stack([v.reshape(-1)[ks] for v in (x, y, z)], -1)
    v = np.zeros((len(ks), 2))
    when = goes.reshape(-1)[ks]
    grow = rng.uniform(0.7, 1.3, len(ks))
    from scipy.interpolate import RegularGridInterpolator as RG

    ca, sa = math.cos(look), math.sin(look)
    f_z, f_x, f_y = (RG((line, line), q, bounds_error=False, fill_value=0) for q in (z, gx, gy))
    puffs = [bpy.data.objects.new('puff', ball) for _ in ks]
    for p in puffs:
        s.collection.objects.link(p)
    path = []
    SUB = 4
    k = 31 / (FRAMES - 1)
    keep_on = 0.93**k
    push = 1.55 * (1 - keep_on) / 0.07  # the same slide, however many pictures
    for f in range(FRAMES):
        for _ in range(SUB):
            t = (f + _ / SUB) / (FRAMES - 1)
            live = t > when
            xe, yn = at[:, 0] * ca + at[:, 1] * sa, -at[:, 0] * sa + at[:, 1] * ca
            q = np.stack([yn, xe], -1)
            dx, dy = f_x(q), f_y(q)
            down = -np.stack([dx * ca - dy * sa, dx * sa + dy * ca], -1)
            down /= np.maximum(1e-3, np.linalg.norm(down, axis=1, keepdims=True))
            v = np.where(live[:, None], v * keep_on + down * push, 0)
            at[:, :2] += v * k
            xe, yn = at[:, 0] * ca + at[:, 1] * sa, -at[:, 0] * sa + at[:, 1] * ca
            at[:, 2] = np.where(live, np.maximum(f_z(np.stack([yn, xe], -1)), -50), at[:, 2])
        age = np.clip((t - when) / 0.36, 0, 1)
        path.append((at.copy(), np.where(live, (20 + 88 * age**0.7) * grow * np.clip((1 - age) / 0.45, 0, 1) ** 0.6 * np.clip((at[:, 2] - 20) / 170, 0, 1) ** 0.7, 0)))

    def frame(f):
        t = f / (FRAMES - 1)
        left = cover * ease((goes - t) / 0.09 + 1)
        dull = part(f, 0.15, 1)
        c = rock * (1 - left[..., None]) * (1 - dull * np.array([0.44, 0.42, 0.36])) + snow * left[..., None]
        q = px.copy()
        q[..., 2] += np.where(keep, 14 * left, 0)
        shape(thing, q, c)
        for p, place, size in zip(puffs, *path[f]):
            p.location, p.scale, p.hide_render = place + [0, 0, size * 0.45], (size,) * 3, bool(size < 1)

    return s, frame


def meadow():
    """An edelweiss that sheds its large petals and wilts."""
    s = scene(
        [(-1, '#8FA878'), (-0.02, '#C6D3B0'), (0.05, '#EDF3EA'), (1, '#9CC6DE')], 0.8, [((-0.50, -0.72, 0.62), 4.3, (1, 0.97, 0.90), 0.04)], 0.084, (0, 0, -0.002), 0
    )
    mat = paint('petal', 0.30)
    rng = np.random.default_rng(8)
    up = np.array([0, -0.94, 0.34])
    up /= np.linalg.norm(up)
    middle = np.zeros(3)
    things = []

    def one(draw):
        p = flowers.Plant(int(rng.integers(1e6)))
        draw(p)
        return p.mesh('part', mat)

    side = np.cross(up, [0, 0, 1.0])
    side /= np.linalg.norm(side)
    over = np.cross(side, up)
    big, small = [], []
    for ring, n, size, lift in ((big, 8, 1.0, 0.0), (small, 7, 0.70, 0.16)):
        for k in range(n):
            a = 2 * math.pi * (k + rng.uniform(-0.12, 0.12)) / n + (0.2 if n == 7 else 0)
            tone = rng.uniform(0.93, 1.02)
            thing = one(lambda p: p.petal(middle, up, a + lift, 0.0375 * size * rng.uniform(0.88, 1.06), 0.0150 * size, 0.10 + lift, 0.22, '#E6E8D8', '#FFFFFA', 0.45))
            ring.append((thing, a, tone))
    eyes = [
        one(lambda p: p.dome(up * 0.0035 + (side * math.cos(k * math.pi / 3) + over * math.sin(k * math.pi / 3)) * 0.0074 * (k < 6), up, 0.0043, 0.0056, '#D9B545', 4, 9))
        for k in range(7)
    ]
    for thing, *_ in big + small:
        c = np.array([v.co for v in thing.data.vertices]).mean(0)
        thing['way'] = [float(v) for v in c]
    falls = [0, 3, None, 4, 1, None, 2, None]
    wilts = [b for b, k in zip(big, falls) if k is None]

    def frame(f):
        for k, (thing, a, tone) in enumerate(big):
            if falls[k] is None:
                continue
            g = part(f, 0.05 + falls[k] * 0.09, 0.05 + falls[k] * 0.09 + 0.10)
            d = max(0.0, (f / (FRAMES - 1) - 0.10 - falls[k] * 0.09) / 0.42)
            c = np.array(thing['way'])
            out = np.sign(c[0]) if abs(c[0]) > 0.003 else 1
            spin = mathutils.Quaternion((0, 1, 0), out * d * 1.5 + 0.35 * math.sin(d * 9 + k) * min(1, d * 3)) @ mathutils.Quaternion(
                (1, 0, 0), 0.7 * math.sin(d * 7 + k) * min(1, d * 2)
            )
            c2 = np.array(spin @ mathutils.Vector(c))
            thing.rotation_mode, thing.rotation_quaternion = 'QUATERNION', spin
            thing.location = (c - c2) + np.array([out * 0.006 * d + 0.0035 * math.sin(d * 8 + k * 2), -0.012 * g, -0.052 * d**1.6])
            thing.color = (*([tone * (1 - 0.12 * min(1, d))] * 3), float(np.clip((1 - d) / 0.35, 0, 1)))
            thing.hide_render = d >= 1
        w = part(f, 0.30, 1)
        for k, (thing, a, tone) in enumerate(small + wilts):
            c = np.array(thing['way'])
            axis = mathutils.Vector(np.cross(up, c / np.linalg.norm(c)))
            lag = float(ease((w * 1.4 - 0.4 * ((k * 3) % 10) / 9)))
            thing.rotation_mode = 'QUATERNION'
            droop = mathutils.Quaternion(axis, -0.62 * lag * (1.15 if c[2] > 0 else 0.75) * (1.25 if k >= 7 else 1))
            thing.rotation_quaternion = droop
            thing.scale = (1 - 0.10 * lag,) * 3
            thing.location = (0, 0, -0.004 * lag)
            thing.color = (*(tone * (1 - lag * np.array([0.50, 0.55, 0.66]))), 1)
        for e in eyes:
            e.color = (*(1 - w * np.array([0.50, 0.56, 0.52])), 1)
            e.location = (0, 0, -0.004 * w)

    return s, frame


def sunset():
    """A hot-air balloon. Its flame goes out, and without hot air it sinks into folds."""
    s = scene(
        [(-1, '#7E6A9A'), (-0.1, '#C79AB4'), (0.04, '#F0B8A0'), (0.35, '#A98BB8'), (1, '#5B4B86')],
        0.8,
        [((-0.86, -0.42, 0.24), 3.6, (1, 0.66, 0.42), 0.05)],
        2.62,
        (0, 0, 0.98),
        4,
    )
    cloth, plain = paint('cloth', 0.42), paint('plain')
    rows, cols, gores = 90, 192, 16
    u = np.linspace(0, 1, rows)
    th = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    uu, tt = np.meshgrid(u, th, indexing='ij')
    a = u * math.pi * 0.885  # from the crown down to the mouth
    r0 = np.sin(a) ** 0.92 * (1 - 0.10 * np.clip((a - 1.7), 0, 9))
    r0 = np.where(a > 1.9, np.maximum(r0, 0.17) * 1, r0)
    z0 = 1.36 + np.where(a < 1.62, 0.80 * np.cos(a), 1.02 * np.cos(a))
    r0 = np.minimum(0.86 * r0, 0.86)
    red, cream, dark = lin('#D0312F'), lin('#FBEFD8'), lin('#8E1F2B')
    stripe = np.floor(tt / (2 * math.pi) * gores).astype(int) % 2
    band = (uu > 0.40) & (uu < 0.52)
    colour = np.where(stripe[..., None] == 0, red, cream)
    colour = np.where(band[..., None], np.where(stripe[..., None] == 0, cream, red), colour)
    colour = np.where((uu < 0.07)[..., None], dark, colour)
    colour = np.where((uu > 0.95)[..., None], dark, colour)
    seam = np.abs(((tt / (2 * math.pi) * gores) % 1) - 0.5) * 2
    colour = colour * (1 - 0.28 * (seam**14))[..., None]
    rng = np.random.default_rng(5)
    ph = rng.uniform(0, 6.28, 6)

    def cloth_at(d):
        puff = 1 + 0.045 * np.abs(np.cos(tt * gores / 2 + 0)) * (1 - d)  # the panels bulge between their seams
        folds = (
            d
            * (0.20 * np.cos(5 * tt + ph[0] + 3.2 * uu) + 0.12 * np.cos(9 * tt + ph[1] - 5 * uu) + 0.07 * np.cos(16 * tt + ph[2] + 9 * uu))
            * np.sin(np.clip(uu * 1.05, 0, 1) * math.pi) ** 0.5
        )
        r = r0[:, None] * puff * (1 - 0.36 * d * np.sin(uu * math.pi) ** 0.8) * (1 + folds)
        up = (z0[:, None] - z0[-1]) / (z0[0] - z0[-1])
        tall = (z0[0] - z0[-1]) * (1 - 0.40 * d)
        bend = 1.62 * d
        way = bend * up**1.6
        n = 60
        q = np.linspace(0, 1, n)
        ang = bend * q**1.6
        cx, cz = np.concatenate([[0], np.cumsum(np.sin(ang))[:-1] / n]), np.concatenate([[0], np.cumsum(np.cos(ang))[:-1] / n])
        X = np.interp(up, q, cx) * tall
        Z = np.interp(up, q, cz) * tall
        dent = d * 0.03 * np.clip(1 - uu / 0.25, 0, 1) ** 2
        lx, ly = r * np.cos(tt), r * np.sin(tt)
        lx = np.where(lx > 0, lx * (1 - 0.74 * d * np.clip(up * 1.3, 0, 1)), lx)
        return np.stack([X + lx * np.cos(way) - dent * np.sin(way), ly * (1 - 0.15 * d), z0[-1] + Z - lx * np.sin(way) * 0.9 - dent * np.cos(way)], -1)

    bag = grid('bag', cloth_at(0), colour, cloth, ring=True)
    basket = flowers.Plant(1)
    w, b, t = 0.125, -0.20, 0.02
    for i in range(6):
        zlo, zhi = b + (t - b) * i / 6, b + (t - b) * (i + 1) / 6
        k = lin('#A9713C' if i % 2 else '#8A5930') if i < 5 else lin('#5E3420')
        g = w * (0.86 + 0.14 * i / 5)
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = [np.array([sx * g + (1 - abs(sx)) * e, sy * g + (1 - abs(sy)) * e, z]) for e, z in ((-g, zlo), (g, zlo), (g, zhi), (-g, zhi))]
            basket.face(p, k)
    for sx in (-1, 1):
        for sy in (-1, 1):
            basket.tube([np.array([sx * w, sy * w, t]), np.array([sx * 0.15, sy * 0.15, z0[-1] + 0.03])], 0.017, [lin('#5A4238')] * 2)
    basket = basket.mesh('basket', plain)
    flame = bpy.data.lights.new('flame', 'POINT')
    flame.color, flame.shadow_soft_size = (1, 0.52, 0.18), 0.12
    fire = bpy.data.objects.new('flame', flame)
    fire.location = (0, 0, z0[-1] + 0.45)
    s.collection.objects.link(fire)

    def frame(f):
        t = f / (FRAMES - 1)
        flicker = 1 if f == 0 else max(0.0, (1 - t / 0.24)) * (0.55 + 0.45 * math.cos(t * 42))
        d = part(f, 0.14, 0.92)
        d = d + 0.05 * math.sin(max(0, t - 0.5) * 14) * d * (1 - t) * 2
        shape(bag, cloth_at(d), colour * (1 - part(f, 0.1, 0.9) * np.array([0.52, 0.56, 0.46])))
        basket.color = (*(1 - part(f, 0.1, 0.9) * np.array([0.45, 0.5, 0.4])), 1)
        flame.energy = 30 * flicker

    return s, frame


def pack(work):
    """Puts a soft shadow behind each picture and all of a film into one file."""
    from PIL import Image, ImageFilter

    art = os.path.join(HERE, '../../art')
    Z = SIZE
    k = Z / 160
    for t, dark in (('lake', (8, 24, 38)), ('meadow', (30, 52, 40)), ('sunset', (34, 14, 44))):
        o = Image.new('RGBA', (12 * Z, 8 * Z))
        for n in range(96):
            a = np.asarray(Image.open(f'{work}/{t}-{n:02d}.png').convert('RGBA')).astype(float)
            if t == 'lake':
                y = np.arange(Z)[:, None] / k
                a[..., 3] *= np.clip((139 - y) / 24, 0, 1) ** 1.2  # its foot fades into mist
            if t == 'meadow':
                a[..., 3] *= np.clip((Z - 1 - np.arange(Z)[:, None]) / 16, 0, 1)  # petals fade where they leave the picture
            im = Image.fromarray(a.round().astype(np.uint8))
            s = np.zeros((Z, Z, 4))
            s[..., :3] = dark
            s[..., 3] = np.roll(np.asarray(im.getchannel('A').filter(ImageFilter.GaussianBlur(3.5 * k))).astype(float), 3, 0) * 0.5
            edge = np.minimum(1, np.minimum(np.arange(Z), np.arange(Z)[::-1]) / 6)
            s[:4, :, 3] = 0
            s[..., 3] *= edge * edge[:, None]
            c = Image.fromarray(s.round().astype(np.uint8))
            c.alpha_composite(im)
            o.paste(c, (n % 12 * Z, n // 12 * Z))
        o.save(f'{art}/{t}-lives.webp', quality=86, alpha_quality=90, method=6)


if __name__ == '__main__':
    theme, out, *some = sys.argv[1:]
    os.makedirs(out, exist_ok=True)
    if theme == 'pack':
        pack(out)
        sys.exit()
    s, frame = {'lake': lake, 'meadow': meadow, 'sunset': sunset}[theme]()
    for f in map(int, some) if some else range(FRAMES):
        frame(f)
        s.render.filepath = f'{out}/{theme}-{f:02d}.png'
        bpy.ops.render.render(write_still=True)
