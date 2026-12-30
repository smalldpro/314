"""Alpine flowers and grass, petal by petal. Sizes are in metres; every plant grows from 0, 0, 0.

Run with Blender's Python to make the pictures of single flowers that the game plants:  python flowers.py OUT [kinds]
"""
import math
import os
import sys

import bpy
import bmesh  # noqa: I001 (it comes with bpy)
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import stage  # noqa: E402
import trees  # noqa: E402

KINDS = ['gentian', 'daisy', 'arnica', 'pink', 'edelweiss', 'globeflower', 'bellflower', 'alpenrose']
lin = lambda text: np.array(stage.linear(text))


class Plant:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.points, self.faces, self.colours = [], [], []

    def face(self, points, colour):
        k = len(self.points)
        self.points.extend(np.asarray(points, float))
        self.faces.append(tuple(range(k, k + len(points))))
        self.colours.append(np.asarray(colour) if not isinstance(colour, str) else lin(colour))

    def strip(self, line, across, widths, colours):
        """A ribbon along line, widths[i] wide in the direction across[i]."""
        line = np.asarray(line, float)
        for i in range(len(line) - 1):
            a, b = across[i] * widths[i] / 2, across[i + 1] * widths[i + 1] / 2
            quad = [line[i] - a, line[i] + a, line[i + 1] + b, line[i + 1] - b]
            self.face(quad if widths[i + 1] > 1e-5 else quad[:3], colours[i])

    def tube(self, line, thick, colours, sides=6):
        """A round stalk along line."""
        line = np.asarray(line, float)
        ways = np.gradient(line, axis=0)
        rings = []
        for at, way in zip(line, ways):
            way = way / np.linalg.norm(way)
            x = np.cross(way, [.9, .1, .3] if abs(way[2]) > .5 else [0, 0, 1.0])
            x /= np.linalg.norm(x)
            y = np.cross(way, x)
            rings.append([at + (x * math.cos(k * 2 * math.pi / sides) + y * math.sin(k * 2 * math.pi / sides)) * thick / 2 for k in range(sides)])
        for i in range(len(line) - 1):
            for k in range(sides):
                n = (k + 1) % sides
                self.face([rings[i][k], rings[i][n], rings[i + 1][n], rings[i + 1][k]], colours[i])

    def stem(self, height, lean=.03, thick=.0028, colour='#6F8F4E', steps=8):
        a = self.rng.uniform(0, 6.28)
        t = np.linspace(0, 1, steps)
        line = np.stack([math.cos(a) * lean * t ** 2, math.sin(a) * lean * t ** 2, height * t], -1)
        self.tube(line, thick, [lin(colour) * (.8 + .3 * v) for v in t])
        self.line = line
        return line[-1]

    def along(self, share):
        """A point on the stem: 0 at the ground, 1 at the top."""
        t = np.linspace(0, 1, len(self.line))
        return np.array([np.interp(share, t, self.line[:, k]) for k in range(3)])

    def leaf(self, at, angle, length, width, up=.5, droop=.6, colour='#5F8347', steps=9):
        out, side = np.array([math.cos(angle), math.sin(angle), 0]), np.array([-math.sin(angle), math.cos(angle), 0])
        t = np.linspace(0, 1, steps)
        line = [at + out * length * v + np.array([0, 0, length * (up * v - droop * v * v)]) for v in t]
        self.strip(line, [side] * steps, [width * math.sin(math.pi * min(v * .86 + .12, 1)) for v in t], [lin(colour) * (.8 + .4 * v) for v in t])

    def petal(self, at, up, angle, length, width, lift, curl, inner, outer, blunt=.8, steps=10):
        """A petal of a head that faces up. lift raises it, curl bends its tip back."""
        up = up / np.linalg.norm(up)
        x = np.cross(up, [0, 0, 1.0])
        x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-3 else np.array([1.0, 0, 0])
        y = np.cross(up, x)
        out, side = x * math.cos(angle) + y * math.sin(angle), -x * math.sin(angle) + y * math.cos(angle)
        t = np.linspace(0, 1, steps)
        line = [at + out * length * v + up * length * (lift * v - curl * v * v) for v in t]
        shape = [width * (.35 + .65 * math.sin(math.pi / 2 * min(1, v / .55))) * (1 if v < blunt else max(.0, 1 - ((v - blunt) / (1 - blunt)) ** 2 * (1 if blunt < .75 else .55))) for v in t]
        a, b = lin(inner) if isinstance(inner, str) else inner, lin(outer) if isinstance(outer, str) else outer
        tone = self.rng.uniform(.9, 1.08)
        middle = [p - up * w * .10 for p, w in zip(line, shape)]                     # a crease down the middle gives it form
        for s in (-1, 1):
            for i in range(steps - 1):
                c = (a + (b - a) * min(1, t[i] * 1.35)) * tone * (1 if s > 0 else .93)
                self.face([middle[i], line[i] + s * side * shape[i] / 2, line[i + 1] + s * side * shape[i + 1] / 2, middle[i + 1]], c)

    def dome(self, at, up, radius, tall, colour, rings=4, around=10, speckle=.18):
        up = up / np.linalg.norm(up)
        x = np.cross(up, [0, .2, 1.0])
        x /= np.linalg.norm(x)
        y = np.cross(up, x)
        p = lambda i, j: at + (x * math.cos(j * 2 * math.pi / around) + y * math.sin(j * 2 * math.pi / around)) * radius * math.cos(i * math.pi / 2 / rings) + up * tall * math.sin(i * math.pi / 2 / rings)
        for i in range(rings):
            for j in range(around):
                self.face([p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)], lin(colour) * self.rng.uniform(1 - speckle, 1 + speckle))

    def shell(self, at, up, radius, angle, spread, low, high, inner, outer, across=11, along=15):
        """A petal bent round a globe, between two latitudes. One edge lies a little further out, so that petals overlap."""
        up = up / np.linalg.norm(up)
        x = np.cross(up, [0, .2, 1.0])
        x /= np.linalg.norm(x)
        y = np.cross(up, x)
        a, b, tone = lin(inner), lin(outer), self.rng.uniform(.94, 1.05)

        def p(u, v):
            wide = math.sqrt(max(0, 1 - abs((v - .5) / .5) ** 2.6))        # round at both ends
            t, h = angle + u * wide * spread / 2, math.radians(low + (high - low) * v)
            r = radius * (1 + .030 * u + .02 * max(0, v - .8) / .2 - .02 * u * u)
            return at + (x * math.cos(t) + y * math.sin(t)) * r * math.cos(h) + up * r * math.sin(h) * 1.06
        us, vs = np.linspace(-1, 1, across), .5 - .5 * np.cos(np.linspace(0, math.pi, along))
        for i in range(along - 1):
            for j in range(across - 1):
                edge = max(abs(us[j]), abs(us[j + 1])) ** 3 * .35 + (vs[i] + vs[i + 1]) / 2 * .65
                self.face([p(us[j], vs[i]), p(us[j + 1], vs[i]), p(us[j + 1], vs[i + 1]), p(us[j], vs[i + 1])], (a + (b - a) * edge) * tone)

    def trumpet(self, foot, axis, size, profile, throat, lobe, notch=.4, point=1.2, turn=0.0, around=40, steps=13):
        """A flower grown in one piece, from its foot along axis. It ends in five lobes.

        profile: how far along and how wide it is, from the foot to the tip of a lobe, in shares of size.
        notch: how far the cuts between the lobes go down. point: 1 for sharp lobes, 2 for round ones."""
        axis = axis / np.linalg.norm(axis)
        x = np.cross(axis, [0, .2, 1.0])
        x /= np.linalg.norm(x)
        y = np.cross(axis, x)
        t, a, b, tone = np.linspace(0, 1, steps), lin(throat), lin(lobe), self.rng.uniform(.93, 1.07)
        far, wide = np.array(profile, float).T
        along = np.concatenate([[0], np.cumsum(np.hypot(np.diff(far), np.diff(wide)))])
        along /= along[-1]
        gap = lambda j: abs((5 * j / around) % 1 - .5) * 2              # 0 in the middle of a lobe, 1 between two lobes

        def p(i, j):
            v, angle = t[i] * (1 - notch * gap(j) ** point), turn + j * 2 * math.pi / around
            out = x * math.cos(angle) + y * math.sin(angle)
            return foot + size * (axis * np.interp(v, along, far) + out * np.interp(v, along, wide) * (1 - .10 * v * gap(j) ** 2))
        for i in range(steps - 1):
            for j in range(around):
                fold = 1 - .20 * max(0, 1 - gap(j + .5) / .25) - .18 * max(0, gap(j + .5) - .7) / .3      # a vein down each lobe
                self.face([p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)], (a + (b - a) * ((t[i] + t[i + 1]) / 2) ** 1.3) * fold * tone)
        return x, y

    def bell(self, foot, axis, size, turn):
        """One hanging flower of a bellflower."""
        axis = axis / np.linalg.norm(axis)
        x, y = self.trumpet(foot, axis, size, [(0, .05), (.05, .18), (.18, .28), (.45, .32), (.68, .36), (.85, .47), (.98, .68)], '#5F59B4', '#8A83E2', .42, 1.25, turn)
        self.tube([foot + axis * size * .3, foot + axis * size * .6, foot + axis * size * .96], .0014, [lin('#EFE7CE')] * 2)      # the pistil
        self.dome(foot + axis * size * .93, axis, .0021, .0026, '#F6EFD8', 3, 8, .05)
        self.dome(foot + axis * .0012, -axis, .0031, .0036, '#6F8F4E', 3, 8, .06)
        for k in range(5):                                             # the green cap and its five fine points
            d = x * math.cos(turn + 1.257 * k) + y * math.sin(turn + 1.257 * k)
            self.strip([foot + d * .002, foot + d * .0078 + axis * .0012, foot + d * .0118 + axis * .0068], [np.cross(d, axis)] * 3, [.0024, .0018, 0], [lin('#7C9C56'), lin('#6F8F4E')])

    def mesh(self, name, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(p) for p in self.points], [], self.faces)
        layer = mesh.color_attributes.new('tint', 'FLOAT_COLOR', 'CORNER')
        c = np.repeat(np.array(self.colours, np.float32), [len(f) for f in self.faces], axis=0)
        layer.data.foreach_set('color', np.concatenate([c, np.ones((len(c), 1), np.float32)], 1).reshape(-1))
        whole = bmesh.new()                                 # faces that touch become one smooth petal
        whole.from_mesh(mesh)
        bmesh.ops.remove_doubles(whole, verts=whole.verts, dist=2e-5)
        whole.to_mesh(mesh)
        whole.free()
        mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), bool))
        mesh.materials.append(material)
        thing = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(thing)
        return thing


def bend(points, steps=10):
    """The same line, but round where it had corners."""
    points = np.asarray(points, float)
    t = np.linspace(0, 1, steps)[:, None]
    a, b, c, d = points
    b, c = b + (b - a) * .5, c + (c - d) * .5                 # the curve passes close to the two middle points
    return a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t ** 2 * (1 - t) + d * t ** 3


def facing(rng, tilt=.35):
    a = rng.uniform(-2.6, -.5)                              # heads turn a little towards the viewer
    return np.array([math.cos(a) * tilt, math.sin(a) * tilt, 1.0])


def flower(kind, seed, grow=1.0):
    """grow makes the stem longer, to stand above the grass."""
    p = Plant(seed)
    r = p.rng
    turn = r.uniform(0, 6.28)
    ring = lambda n, spread=.08: [turn + 2 * math.pi * k / n + r.normal(0, spread) for k in range(n)]
    if kind == 'daisy':
        top, up = p.stem(grow * r.uniform(.115, .14), .02), facing(r, .75)
        for a in ring(19, .05):
            p.petal(top, up, a, .027 * r.uniform(.9, 1.08), .0092, r.uniform(-.02, .16), .22, '#E9EBDD', '#FFFFFA', .84)
        p.dome(top, up, .0088, .0062, '#E9B62E')
        for a in ring(4, .5):
            p.leaf(np.array([0, 0, .0]), a, .08, .012, .9)
    elif kind == 'arnica':
        top, up = p.stem(grow * r.uniform(.125, .15), .015, .0034, '#7C9650'), facing(r, .65)
        for a in ring(14, .1):
            p.petal(top, up, a, .036 * r.uniform(.82, 1.1), .0098, r.uniform(-.1, .24), .3, '#EE9B1C', '#FFC437', .9)
        p.dome(top, up, .0115, .0075, '#DE8A1A')
        for a in ring(4, .3):
            p.leaf(np.zeros(3), a, .10, .034, .35)
    elif kind == 'gentian':
        top, up = p.stem(.040 * grow, .008, .004), facing(r, .95)
        way = up / np.linalg.norm(up) + [0, 0, .25]
        shape = [(0, .12), (.25, .20), (.55, .25), (.74, .33), (.86, .52), (.92, .76), (.88, 1.02)]
        p.trumpet(top, way, .031, shape, '#131E63', '#3F66DC', .36, 1.3, turn)
        way = way / np.linalg.norm(way)
        p.tube([top + way * .012, top + way * .020, top + way * .0265], .0022, [lin('#DCE3B4')] * 2)
        p.dome(top + way * .0262, way, .0027, .0022, '#F4F1CF', 3, 8, .05)
        for a in ring(7, .2):
            p.leaf(np.zeros(3), a, .05, .019, .35, .3, '#547B43')
    elif kind == 'globeflower':
        top, up = p.stem(grow * r.uniform(.12, .145), .02), facing(r, .30)
        c = top + up / np.linalg.norm(up) * .0135
        p.dome(c, up, .0122, .0125, '#F6E27A', 5, 16, .04)   # the pale heart that shows at the top
        for n, size, lift, high in ((4, .85, .35, 80), (5, .95, .0, 74), (5, 1.05, .63, 58)):
            for a in ring(n, .06):
                p.shell(c, up, .0162 * size, a + lift, 1.6, -80, high + r.uniform(-6, 5), '#DDBB2C', '#FFF08E')
        for a in ring(5, .3):
            p.leaf(np.zeros(3), a, .085, .030, .5, .5, '#5B8443')
    elif kind == 'bellflower':
        p.stem(.140 * grow, .02, .0022)
        for share, a in ((1, -2.65), (.80, -.55), (.62, -1.75)):              # one to the left, one to the right, one in front
            a += r.normal(0, .22)
            foot, d, up = p.along(share), np.array([math.cos(a), math.sin(a), 0]), np.array([0, 0, 1.0])
            stalk = [foot, foot + d * .007 + up * .008, foot + d * .017 + up * .010, foot + d * .025 + up * .004]
            p.tube(bend(stalk), .0018, [lin('#7C9C56')] * 9)
            lean = r.uniform(.25, .7)
            p.bell(stalk[-1], d * math.sin(lean) - up * math.cos(lean), .028 * r.uniform(.92, 1.06), r.uniform(0, 1.2))
        for a in ring(5, .4):
            p.leaf(np.zeros(3), a, .07, .006, 1.1, .6)
    elif kind == 'edelweiss':
        top, up = p.stem(.085 * grow, .012, .004, '#A9B796'), facing(r, .7)
        for n, size, lift in ((8, 1, .0), (7, .68, .12)):
            for a in ring(n, .12):
                p.petal(top, up, a + lift, .033 * size * r.uniform(.8, 1.12), .0115 * size, .06 + lift, .16, '#DDE0CF', '#FBFAF0', .45)
        for k in range(6):
            a = 2 * math.pi * k / 6
            u = up / np.linalg.norm(up)
            x = np.cross(u, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(u, x)
            p.dome(top + (x * math.cos(a) + y * math.sin(a)) * .0068 + u * .001, up, .0036, .0042, '#D9C26C', 3, 6)
        p.dome(top + up * .001, up, .0042, .0052, '#E2CB74', 3, 7)
        for a in ring(6, .3):
            p.leaf(np.array([0, 0, r.uniform(0, .045)]), a, .05, .009, .7, .5, '#93A582')
    elif kind == 'pink':
        for k, (dx, h) in enumerate(((0, .135 * grow), (.03, .10 * grow))):
            top, up = np.array([dx * math.cos(turn), dx * math.sin(turn), h]), facing(r, .9)
            p.tube([np.array([0, 0, .02 * k]), (top + [0, 0, .02 * k]) / 2, top], .0022, [lin('#6F8F4E')] * 2)
            for a in ring(5, .05):
                p.petal(top, up, a, .0215, .0205, .12, .2, '#C5417C', '#F096B8', .86)
            p.dome(top, up, .0028, .003, '#FBE3EC', 2, 6)
        for a in ring(6, .3):
            p.leaf(np.zeros(3), a, .075, .0045, 1.0, .5, '#7E9A78')
    elif kind == 'alpenrose':
        c = np.array([0, 0, .078 * grow])
        p.stem(.07 * grow, .0, .004, '#6B5B3F')
        for a in list(ring(9, .2)) + [v + .35 for v in ring(8, .2)]:
            p.leaf(np.array([0, 0, grow * r.uniform(.012, .062)]), a, r.uniform(.045, .062), .019, .45, .5, '#3F6B3C')
        for k in range(12):
            z = 1 - (k + .5) / 12 * 1.1
            a = k * 2.4 + turn
            d = np.array([math.sqrt(max(0, 1 - z * z)) * math.cos(a), math.sqrt(max(0, 1 - z * z)) * math.sin(a), z * .8 + .25])
            d /= np.linalg.norm(d)
            shape = [(0, .10), (.30, .24), (.58, .36), (.80, .54), (.94, .78), (.96, .98)]
            p.trumpet(c + d * .008, d, .0170 * r.uniform(.94, 1.06), shape, '#A3244C', '#F27C9A', .30, 2.0, r.uniform(0, 1.2), 30, 9)
            p.dome(c + d * .0195, d, .0017, .0034, '#FBD9DD', 3, 7)
    return p


def grass(seed, blades=42):
    """A tuft of grass, 1 at its tallest blade is about 22 cm."""
    p = Plant(seed)
    r = p.rng
    for _ in range(blades):
        a, d = r.uniform(0, 6.28), r.uniform(0, 1) ** .6 * .075
        base = np.array([math.cos(a) * d, math.sin(a) * d, 0])
        lean = r.uniform(0, 6.28) if r.random() < .5 else a
        tall, bend = r.uniform(.09, .215), r.uniform(.1, .75)
        out, side = np.array([math.cos(lean), math.sin(lean), 0]), np.array([-math.sin(lean), math.cos(lean), 0])
        t = np.linspace(0, 1, 5)
        line = [base + out * tall * bend * v ** 2 + np.array([0, 0, tall * v * (1 - .28 * bend * v)]) for v in t]
        w = r.uniform(.0026, .0052)
        tone = lin('#7FA34E') * (1 - (h := r.uniform(0, 1)) * .55) + lin('#B9B96A') * h * .55
        p.strip(line, [side] * 5, [w * .8, w, w * .9, w * .6, .0004], [tone * (.62 + .5 * v) for v in t[:-1]])
    return p


def leafy(name='leaf', through=.42):
    """Thin and alive: some light shines through."""
    return stage.material(name, '#FFFFFF', see_through=through)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    s = trees.setup()
    s.render.film_transparent = True
    s.cycles.max_bounces = 6
    m = leafy()
    w, h, tall = 176, 256, .205                              # each picture, and how many metres it is high
    eye = bpy.data.cameras.new('eye')
    eye.type, eye.ortho_scale, eye.sensor_fit = 'ORTHO', tall, 'VERTICAL'
    cam = bpy.data.objects.new('eye', eye)
    pitch = math.radians(14)
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = w, h
    stage.gradient_sky([(-1, '#7E9A5C'), (-.02, '#B9C99A'), (.05, '#EAF0E4'), (1, '#9CC4DC')], .75)
    trees.lamp('sun', (-.686, .15, .70), 3.4, (1, .94, .82), .03)
    s.cycles.samples, s.cycles.use_denoising = 256, True
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'OPEN_EXR', 'RGBA', '16'
    s.render.film_transparent = True
    for i, kind in enumerate(KINDS):
        if sys.argv[2:] and kind not in sys.argv[2:]:
            continue
        for v in range(2):
            thing = flower(kind, 40 + i * 7 + v).mesh(f'{kind}{v}', m)
            size = {'gentian': 1.55, 'edelweiss': 1.35, 'alpenrose': 1.3}.get(kind, 1.1)
            thing.scale = (size,) * 3
            cam.rotation_euler = (math.pi / 2 - pitch, 0, 0)
            centre = np.array([0, 0, tall / 2 * math.cos(pitch) - .006])
            cam.location = centre + np.array([0, -2 * math.cos(pitch), 2 * math.sin(pitch)])
            s.render.filepath = f'{out}/{kind}-{v}.exr'
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(thing)
