"""Builds the villages: timber chalets, granaries on stone discs, a church, walls, a jetty and a boat.

Everything is made of small flat pieces collected in a Builder, one mesh per material, and every piece has its own tint,
so logs, roof slabs and planks all differ a little. Sizes are in metres; a house stands on z = 0 and its front faces -y.
"""
import math
from collections import defaultdict

import bpy
import numpy as np


class Builder:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.parts = defaultdict(lambda: ([], [], []))      # material → corners, faces, tints
        self.place(0, 0, 0, 0)
        self.tone = {}                                      # material → three factors, so no two houses match

    def place(self, x, y, z, turn):
        """Where the next pieces go: a spot on the ground and a turn in degrees."""
        self.at = np.array([x, y, z], float)
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        self.spin = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

    def out(self, points):
        return np.asarray(points, float) @ self.spin.T + self.at

    def face(self, material, points, tint=1.0):
        corners, faces, tints = self.parts[material]
        k = len(corners)
        corners.extend(self.out(points))
        faces.append(tuple(range(k, k + len(points))))
        tints.append(np.asarray(self.tone.get(material, (1, 1, 1)), np.float32) * tint)

    def box(self, material, x0, x1, y0, y1, z0, z1, tint=1.0, vary=0.0):
        if vary:
            tint *= self.rng.uniform(1 - vary, 1 + vary)
        p = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        for f in ((0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6), (4, 5, 7, 6), (2, 3, 1, 0)):
            self.face(material, [p[i] for i in f], tint)

    def beam(self, material, a, b, thick, tint=1.0):
        """A square beam from a to b."""
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, [0, 0, 1]) if abs(d[2]) < .95 else np.cross(d, [0, 1, 0])
        u /= np.linalg.norm(u)
        v = np.cross(u, d)
        h = thick / 2
        ring = [(u * i + v * j) * h for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            self.face(material, [a + ring[i], a + ring[(i + 1) % 4], b + ring[(i + 1) % 4], b + ring[i]], tint)
        self.face(material, [a + r for r in ring], tint)
        self.face(material, [b + r for r in ring[::-1]], tint)

    def build(self, materials, collection):
        things = {}
        for name, (corners, faces, tints) in self.parts.items():
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata([tuple(c) for c in corners], [], faces)
            layer = mesh.color_attributes.new('tint', 'FLOAT_COLOR', 'CORNER')
            values = np.repeat(np.array(tints, np.float32), [len(f) for f in faces], axis=0)
            layer.data.foreach_set('color', np.concatenate([values, np.ones((len(values), 1), np.float32)], 1).reshape(-1))
            mesh.materials.append(materials[name if name in materials else 'glass'])
            mesh.update()
            thing = bpy.data.objects.new(name, mesh)
            collection.objects.link(thing)
            things[name] = thing
        return things


def window(b, x, z, w, h, y, light=None, shutters=None, cross=True):
    """A window in the front wall, which stands at y. light is the number of the light that shines in it."""
    f = .09
    b.box('frame', x - f, x + w + f, y - .07, y + .02, z - f, z, .95)
    b.box('frame', x - f, x + w + f, y - .06, y + .02, z + h, z + h + f, 1)
    b.box('frame', x - f, x, y - .06, y + .02, z, z + h, 1)
    b.box('frame', x + w, x + w + f, y - .06, y + .02, z, z + h, 1)
    b.box('frame', x - f * 1.6, x + w + f * 1.6, y - .14, y, z - f * 1.7, z - f, .9)
    name = 'glass' if light is None else f'light-{light:02d}'
    b.face(name, [(x, y - .015, z), (x + w, y - .015, z), (x + w, y - .015, z + h), (x, y - .015, z + h)], b.rng.uniform(.8, 1.2))
    if cross:
        b.box('frame', x + w / 2 - .03, x + w / 2 + .03, y - .05, y, z, z + h, .95)
        b.box('frame', x, x + w, y - .05, y, z + h * .56, z + h * .56 + .05, .95)
    if shutters:
        for x0 in (x - f - w * .52, x + w + f):
            b.box(shutters, x0, x0 + w * .52, y - .08, y, z - .02, z + h + .02, 1, .12)


def side(b, turn90, W, D):
    """Turns the workspace so that a side wall becomes the front. Returns the way back."""
    before = (b.at.copy(), b.spin.copy())
    q = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]) if turn90 > 0 else np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
    shift = np.array([W, 0, 0]) if turn90 > 0 else np.array([0, D, 0])
    b.at = b.at + b.spin @ shift
    b.spin = b.spin @ q
    return before


def back(b, before):
    b.at, b.spin = before


def slab_roof(b, W, D, eaves, rise, over=1.15, front=1.25, slab=(.75, .62), material='slab', thick=.2, rake='board'):
    """A gable roof whose ridge runs front to back, covered in overlapping slabs."""
    half = W / 2 + over
    low = eaves - over * rise
    length = half * math.hypot(1, rise)
    ux, uz = 1 / math.hypot(1, rise), rise / math.hypot(1, rise)
    for hand in (-1, 1):
        at = lambda s, y, up=0: (W / 2 + hand * (half - s * ux) - hand * up * uz * -1, y, low + s * uz + up * ux)
        # The boards under the slabs
        y0, y1 = -front, D + front * .8
        b.face('under', [at(0, y0), at(length, y0), at(length, y1), at(0, y1)], .8)
        b.face(material, [at(0, y0), at(0, y1), at(0, y1, thick * .6), at(0, y0, thick * .6)], .7)
        rows = int(length / slab[1])
        for r in range(rows + 1):
            s0 = r * length / (rows + 1)
            s1 = s0 + length / (rows + 1) * 1.22
            y = y0 - b.rng.uniform(0, .4)
            while y < y1:
                w = slab[0] * b.rng.uniform(.65, 1.45)
                a, c = max(y, y0), min(y + w - .03, y1)
                if c - a > .08:
                    lift = b.rng.uniform(0, .05)
                    drop = b.rng.uniform(0, .07)
                    s_top = min(s1, length + .06)
                    up0, up1 = thick + lift, thick * .45 + lift
                    t = b.rng.uniform(.78, 1.22)
                    b.face(material, [at(s0 - drop, a, up0), at(s0 - drop, c, up0), at(s_top, c, up1), at(s_top, a, up1)], t)
                    b.face(material, [at(s0 - drop, a, up0 - .1), at(s0 - drop, c, up0 - .1), at(s0 - drop, c, up0), at(s0 - drop, a, up0)], t * .8)
                y += w
        # The board along the edge of the roof, front and back
        for y, d in ((y0, -.05), (y1, .05)):
            p, q = np.array(at(0, y + d, -.1)), np.array(at(length, y + d, -.1))
            b.face(rake, [p, q, q + [0, 0, .3], p + [0, 0, .3]], 1)
    ridge = low + length * uz
    b.box(material, W / 2 - .22, W / 2 + .22, -front, D + front * .8, ridge + thick * .6, ridge + thick * 1.2, .9)
    return ridge


def logs(b, W, D, z0, z1, rise=None, apex=None, material='timber', row=.21, inset=0.0, under=None):
    """Walls of squared logs whose ends cross at the corners. Above the eaves the front and back become gables.

    under is how high the roof boards are above the side walls."""
    z, i = z0, 0
    x0, x1, y0, y1, poke = inset, W - inset, inset, D - inset, .2
    while z < z1 - .02:
        t = b.rng.uniform(.78, 1.18)
        top = min(z + row - .025, z1)
        b.box(material, x0, x1, y0, y1, z, top, t)
        for a, c in ((x0, x0 + poke), (x1 - poke, x1)) if i % 2 else ((y0, y0 + poke), (y1 - poke, y1)):       # the ends, one row to the sides and one to the front
            for end in ((y0 - poke, y0), (y1, y1 + poke)) if i % 2 else ((x0 - poke, x0), (x1, x1 + poke)):
                b.box(material, *((a, c, *end) if i % 2 else (*end, a, c)), z, top, t * 1.06)
        b.box('gap', x0 + .03, x1 - .03, y0 + .03, y1 - .03, z + row - .03, z + row, 1)
        z += row
        i += 1
    if rise:
        for y in (y0 + .04, y1 - .04):                      # closed behind the logs, so that no daylight shows
            b.face('gap', [(x0, y, z1 - .2), (x1, y, z1 - .2), (x1, y, under - .01), (W / 2, y, under - .01 + (W / 2 - x0) * rise), (x0, y, under - .01)], 1)
        while z < apex:
            t = b.rng.uniform(.78, 1.18)
            half = (apex - z) / rise
            half1 = max(0, (apex - z - row) / rise)
            for y in (y0, y1):
                b.face(material, [(W / 2 - half, y, z), (W / 2 + half, y, z), (W / 2 + half1, y, z + row - .02), (W / 2 - half1, y, z + row - .02)], t)
            z += row


def masonry(b, W, D, z0, z1, course=.34):
    """Walls of rough stone blocks, front and sides."""
    b.box('mortar', .1, W - .1, .1, D - .1, z0, z1, 1)
    z = z0 if z0 > -.6 else -.6
    while z < z1 - .05:
        tall = min(course * b.rng.uniform(.8, 1.2), z1 - z)
        for wall in ('front', 'left', 'right'):
            u, end = -b.rng.uniform(0, .4), W if wall == 'front' else D
            while u < end:
                w = b.rng.uniform(.35, .95)
                a, c = max(u, .02), min(u + w - .035, end - .02)
                if c - a > .1:
                    t, k = b.rng.uniform(.72, 1.22), b.rng.uniform(0, .05)
                    q = {'front': [(a, .06 - k, z), (c, .06 - k, z), (c, .06 - k, z + tall - .03), (a, .06 - k, z + tall - .03)],
                         'left': [(.06 - k, c, z), (.06 - k, a, z), (.06 - k, a, z + tall - .03), (.06 - k, c, z + tall - .03)],
                         'right': [(W - .06 + k, a, z), (W - .06 + k, c, z), (W - .06 + k, c, z + tall - .03), (W - .06 + k, a, z + tall - .03)]}[wall]
                    b.face('stone', q, t)
                u += w
        z += tall


def balcony(b, W, z, deep=1.15, flowers=0.0, roof_z=None, material='timber', x0=0.0, x1=None):
    x1 = W if x1 is None else x1
    b.box(material, x0 - .1, x1 + .1, -deep, .1, z - .14, z, .8)
    b.box(material, x0 - .1, x1 + .1, -deep - .04, -deep + .05, z + .92, z + 1.02, 1.12)
    b.box(material, x0 - .1, x1 + .1, -deep - .03, -deep + .03, z + .1, z + .18, .95)
    x = x0
    while x < x1:
        b.box(material, x, x + .13, -deep - .015, -deep + .015, z + .12, z + .95, 1, .14)
        x += .19
    for hand in (x0 - .1, x1):
        b.box(material, hand, hand + .1, -deep, 0, z + .92, z + 1.0, 1)
        y = -deep
        while y < -.1:
            b.box(material, hand + .03, hand + .07, y, y + .12, z + .1, z + .95, .95, .1)
            y += .2
    for x in (x0 - .05, (x0 + x1) / 2, x1 - .05):
        if roof_z and x != (x0 + x1) / 2:                   # no post in front of the window in the gable
            b.box(material, x, x + .13, -deep - .02, -deep + .11, z, roof_z(x), .9)
        b.beam(material, (x + .06, .05, z - .75), (x + .06, -deep + .15, z - .1), .13, .8)
    if flowers and b.rng.random() < flowers:
        x = x0 + .1
        while x < x1 - .3:
            b.box('leaves', x, x + .42, -deep - .24, -deep - .03, z + .72, z + .98, 1, .25)
            for _ in range(9):
                fx, fz = b.rng.uniform(x - .03, x + .42), b.rng.uniform(z + .68, z + 1.12)
                r = b.rng.uniform(.045, .085)
                b.box('blossom', fx - r, fx + r, -deep - .3, -deep - .22, fz - r, fz + r, 1, .22)
            x += .47


TIMBER = {'dark': (.72, .68, .70), 'brown': (1, 1, 1), 'honey': (1.75, 1.5, 1.2), 'silver': (1.25, 1.45, 1.6), 'red': (1.35, 1.05, .9)}
ROOF = [(1, 1, 1), (.85, .88, .92), (1.2, 1.17, 1.1), (1.05, 1.0, .95)]


def middle(x, y, turn, D):
    """The front of a house whose middle is at x, y."""
    a = math.radians(turn)
    return x + math.sin(a) * D / 2, y - math.cos(a) * D / 2


def chalet(b, x, y, z, turn, W=9.5, D=9, floors=2, rise=.46, light=None, flowers=0.0, plaster=False, small=False, material='timber', door=True, balconies=None, wood='brown', lit_side=0):
    """light is a function that returns the number of a light for a window, or None to leave it dark."""
    light = light or (lambda: None)
    b.tone = {'timber': TIMBER[wood], 'slab': ROOF[b.rng.integers(len(ROOF))], 'board': TIMBER[wood], 'plaster': [b.rng.uniform(.92, 1.06)] * 3}
    b.place(x, y, z, turn)
    b.at = b.out([(-W / 2, 0, 0)])[0]
    hb = b.rng.uniform(1.75, 2.35)
    rough = b.rng.random() < .62
    eaves = hb + floors * 2.45
    apex = eaves + W / 2 * rise
    # Stone ground floor, sometimes whitewashed, going down into the slope
    if rough:
        masonry(b, W, D, -3, hb)
    else:
        b.box('plaster', .06, W - .06, .06, D - .06, -3, hb, .92, .06)
        b.box('stone', .0, W, .0, D, -3, .45, .85)
    logs(b, W, D, hb, eaves, rise, apex - .12, material, under=eaves + .12)
    if plaster:
        b.box('plaster', -.02, W + .02, -.02, D + .02, hb, hb + 2.45, 1)
    slab_roof(b, W, D, eaves + .12, rise)
    for share in (0, .27, .5, .73, 1):                       # beam ends under the roof
        px = W * share
        pz = eaves + (W / 2 - abs(px - W / 2)) * rise - .12
        b.box(material, px - .13, px + .13, -1.05, .3, pz - .28, pz, .85)
    # Windows, in rows of two to four side by side
    shutters = b.rng.choice(['shutter', 'shutter', None])
    for floor in range(floors):
        base = hb + floor * 2.45 + .85
        count = int(b.rng.integers(2, 5)) if W > 8 else 2
        groups = [W * .5] if count < 4 and W < 9 else [W * .28, W * .72]
        each = max(1, count // len(groups)) + (0 if len(groups) == 1 else b.rng.integers(0, 2))
        for g in groups:
            shine = light()
            w, gap = .74, .2
            total = each * w + (each - 1) * gap
            for k in range(each):
                window(b, g - total / 2 + k * (w + gap), base, w, 1.05, 0, shine, shutters if each == 1 else None)
    if apex - eaves > 1.7:
        window(b, W / 2 - .33, eaves + .35, .66, .85, 0, light())
    if door:
        dx = W * b.rng.uniform(.2, .7)
        b.box('door', dx, dx + 1.0, -.03, .14, -.2, 1.72, 1)
        b.box('timber', dx - .12, dx + 1.12, -.06, .13, 1.72, 1.86, .9)
        window(b, (dx + 2.0) if dx < W * .45 else dx - 1.7, .7, .66, .7, .02, light(), None)
    # Side walls
    for hand in (1, -1):
        before = side(b, hand, W, D)
        for floor in range(floors):
            for share in (.28, .68):
                if b.rng.random() < (1 if hand == lit_side else .8):
                    window(b, D * share - .35, hb + floor * 2.45 + .9, .7, .95, 0, light() if hand == lit_side else None, shutters)
        back(b, before)
    under = lambda px: eaves + (W / 2 - abs(min(max(px, 0), W) - W / 2)) * rise - .1
    for floor in (balconies if balconies is not None else [int(b.rng.integers(0, floors))]):
        balcony(b, W, hb + floor * 2.45 + .02, flowers=flowers, roof_z=under if floor == floors - 1 else None, material=material)
    # Chimney
    cx, cy = W * b.rng.choice([.28, .7]), D * b.rng.uniform(.35, .7)
    cz = eaves + (W / 2 - abs(cx - W / 2)) * rise
    b.box('plaster', cx - .4, cx + .4, cy - .4, cy + .4, cz - .3, cz + 1.35, .85)
    for px, py in ((-.36, -.36), (.26, -.36), (-.36, .26), (.26, .26)):
        b.box('plaster', cx + px, cx + px + .1, cy + py, cy + py + .1, cz + 1.35, cz + 1.62, .7)
    b.box('slab', cx - .55, cx + .55, cy - .55, cy + .55, cz + 1.62, cz + 1.72, .9)
    return apex


def granary(b, x, y, z, turn, W=5.2, D=5.4, rise=.5, tall=2.9, wood='dark'):
    """A Stadel: a log store on posts, with round stone discs that keep mice out."""
    b.tone = {'timber': TIMBER[wood], 'slab': ROOF[b.rng.integers(len(ROOF))], 'board': TIMBER[wood]}
    b.place(x, y, z, turn)
    b.at = b.out([(-W / 2, 0, 0)])[0]
    b.box('stone', .2, W - .2, .3, D - .2, -2, .7, .9)
    for px in (.45, W - .45):
        for py in (.45, D - .45):
            b.box('timber', px - .14, px + .14, py - .14, py + .14, .7, 1.55, .9)
            disc = [(px + .52 * math.cos(a), py + .52 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
            b.face('slab', [(p, q, 1.7) for p, q in disc], 1.15)
            for i in range(10):
                (p, q), (r, s) = disc[i], disc[(i + 1) % 10]
                b.face('slab', [(p, q, 1.55), (r, s, 1.55), (r, s, 1.7), (p, q, 1.7)], 1)
    b.box('timber', -.1, W + .1, -.05, D + .05, 1.7, 1.92, .85)
    logs(b, W, D, 1.92, 1.92 + tall, rise, 1.92 + tall + W / 2 * rise - .1, under=1.92 + tall + .1)
    slab_roof(b, W, D, 1.92 + tall + .1, rise, over=.8, front=.9)
    b.box('door', W / 2 - .5, W / 2 + .5, -.05, .05, 2.1, 3.9, .7)
    b.box('timber', W / 2 - .9, W / 2 + .9, -.75, 0, 1.78, 1.9, 1.1)


def ring(cx, z, r, n=14, start=0.0, end=math.pi):
    return [(cx + r * math.cos(a), z + r * math.sin(a)) for a in np.linspace(start, end, n)]


def arch(b, name, x, z, w, h, y, tint=1.0):
    """A window with a round top."""
    pts = [(x - w / 2, z), (x + w / 2, z)] + ring(x, z + h - w / 2, w / 2, 9)
    b.face(name, [(p, y, q) for p, q in pts], tint)


def church(b, x, y, z, turn, tower=13.5, spire=10.5, nave=15, light=None, roof='shingle'):
    light = light or (lambda: None)
    b.tone = {}
    b.place(x, y, z, turn)
    T = 4.3
    b.box('white', -T / 2, T / 2, 0, T, -3, tower, 1)
    for zz in (tower * .34, tower * .66):
        b.box('stone', -T / 2 - .06, T / 2 + .06, -.06, T + .06, zz, zz + .16, 1.1)
    b.box('stone', -T / 2 - .22, T / 2 + .22, -.22, T + .22, tower - .3, tower, 1.15)
    for turn90 in (0, 1, -1):
        before = (b.at.copy(), b.spin.copy())
        if turn90:
            b.at = b.at + b.spin @ np.array([T / 2 if turn90 > 0 else -T / 2, T / 2, 0])
            b.spin = b.spin @ (np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]]) if turn90 > 0 else np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]))
            b.at = b.at + b.spin @ np.array([0, 0, 0])
            y0 = 0.0
        else:
            y0 = 0.0
        for px in (-.72, .72):                               # openings for the bells
            arch(b, 'dark', px, tower - 3.4, .95, 2.3, y0 - .02)
            b.box('stone', px - .62, px + .62, y0 - .12, y0, tower - 3.55, tower - 3.4, 1.1)
            for k in range(6):
                b.box('timber', px - .44, px + .44, y0 - .05, y0 - .02, tower - 3.3 + k * .3, tower - 3.18 + k * .3, .9)
        clock = ring(0, tower - 4.95, .98, 22, 0, 2 * math.pi)[:-1]
        b.face('dark', [(p, y0 - .03, q) for p, q in clock], 1.6)
        b.face('frame', [(p, y0 - .05, q) for p, q in ring(0, tower - 4.95, .84, 22, 0, 2 * math.pi)[:-1]], 1.05)
        b.beam('dark', (0, y0 - .07, tower - 4.95), (.33, y0 - .07, tower - 4.62), .1)
        b.beam('dark', (0, y0 - .07, tower - 4.95), (-.12, y0 - .07, tower - 4.27), .08)
        b.at, b.spin = before
    window(b, -.3, tower * .42, .6, 1.0, 0, light(), None, cross=False)
    # Spire: eight sides, laid in rows
    rows = 26
    base = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
    def corner(i, s):
        px, py = base[i % 8]
        r = (T / 2 + .3) * (1 - s) ** 1.12 + .03
        k = 1 if (px == 0 or py == 0) else 1 - .24 * smoothstep(s * 3)
        return (px * r * k, T / 2 + py * r * k, tower + spire * s)
    for row in range(rows):
        for i in range(8):
            s0, s1 = row / rows, (row + 1) / rows
            b.face(roof, [corner(i, s0), corner(i + 1, s0), corner(i + 1, s1), corner(i, s1)], b.rng.uniform(.82, 1.18))
    b.box('gold', -.05, .05, T / 2 - .05, T / 2 + .05, tower + spire - .1, tower + spire + 1.3, 1)
    b.box('gold', -.32, .32, T / 2 - .05, T / 2 + .05, tower + spire + .75, tower + spire + .87, 1)
    # Nave, to the right of the tower
    N, hall = 8.2, 5.4
    before = (b.at.copy(), b.spin.copy())
    b.at = b.at + b.spin @ np.array([T / 2, T / 2 - N / 2 + 1.2, 0])
    b.box('white', 0, nave, 0, N, -3, hall, .97)
    rise = .95
    top = hall + N / 2 * rise
    for face_x in (0, nave):
        b.face('white', [(face_x, 0, hall), (face_x, N, hall), (face_x, N / 2, top)], .97)
    for hand in (-1, 1):
        run = N / 2 + .55
        rows = 14
        for r in range(rows):
            s0, s1 = r / rows, (r + 1) / rows + .01
            x0 = -.35
            while x0 < nave + .35:
                w = b.rng.uniform(.5, .95)
                x1 = min(x0 + w, nave + .35)
                pt = lambda xx, s: (xx, N / 2 + hand * run * (1 - s), top + .2 - run * (1 - s) * rise)
                b.face(roof, [pt(x0, s0), pt(x1 - .02, s0), pt(x1 - .02, s1), pt(x0, s1)], b.rng.uniform(.8, 1.2))
                x0 += w
    for k in range(4):                                       # tall windows, lit together
        wx = nave * (k + .62) / 4.2
        arch(b, 'stone', wx, 1.35, 1.25, 3.1, -.02, 1.15)
        n = light() if k % 2 == 0 else n
        arch(b, 'glass' if n is None else f'light-{n:02d}', wx, 1.5, .92, 2.8, -.05)
        b.box('frame', wx - .025, wx + .025, -.08, -.05, 1.5, 4.2, .8)
        for zz in (2.2, 2.9, 3.6):
            b.box('frame', wx - .45, wx + .45, -.08, -.05, zz, zz + .05, .8)
    b.at, b.spin = before


def smoothstep(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def stones(b, points, size=(.3, 1.1), material='stone'):
    """Rounded stones at points (x, y, z)."""
    rng = b.rng
    b.tone = {}
    b.place(0, 0, 0, 0)
    for x, y, z in points:
        r = rng.uniform(*size)
        n, m = 7, 4
        shape = rng.uniform(.75, 1.25, (m + 1, n))
        flat = rng.uniform(.45, .8)
        p = lambda i, j: (x + r * shape[i][j % n] * math.sin(math.pi * i / m) * math.cos(2 * math.pi * j / n) * 1.25,
                          y + r * shape[i][j % n] * math.sin(math.pi * i / m) * math.sin(2 * math.pi * j / n),
                          z + r * flat * shape[i][0] * math.cos(math.pi * i / m))
        t = rng.uniform(.75, 1.25)
        for i in range(m):
            for j in range(n):
                b.face(material, [p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)], t * rng.uniform(.93, 1.07))


def fence(b, points, post=1.05, gap=2.3):
    """Posts and two rails through points on the ground."""
    b.tone = {}
    b.place(0, 0, 0, 0)
    for p, q in zip(points[:-1], points[1:]):
        p, q = np.array(p, float), np.array(q, float)
        count = max(1, int(np.linalg.norm(q - p) / gap))
        for k in range(count + 1):
            c = p + (q - p) * k / count
            tall = post * b.rng.uniform(.92, 1.1)
            b.beam('rail', c - [0, 0, .3], c + [b.rng.normal(0, .04), 0, tall], .13, b.rng.uniform(.8, 1.15))
            if k:
                for h in (.42, .82):
                    b.beam('rail', before + [0, 0, h + b.rng.normal(0, .03)], c + [0, 0, h + b.rng.normal(0, .03)], .09, b.rng.uniform(.85, 1.2))
            before = c


def jetty(b, x, y, z, turn, length=9.0):
    b.place(x, y, z, turn)
    k = 0.0
    while k < length:
        b.box('rail', -.7, .7, -k - .24, -k, .45, .52, 1, .18)
        k += .28
    for s in np.arange(.3, length, 2.2):
        for px in (-.72, .62):
            b.box('rail', px, px + .14, -s - .14, -s, -1.4, .95 if s > length - 2.4 else .5, .8, .1)


def boat(b, x, y, z, turn, length=4.4):
    """A clinker rowing boat: four planks a side, curving up at both ends, with benches and oars."""
    b.place(x, y, z, turn)
    n, planks = 18, 4
    ends = lambda s: min(max(s, 0), 1)
    beam = lambda s: .74 * math.sin(math.pi * (ends(s) * .9 + .06)) ** .6 * (1 if 0 < s < 1 else .12)
    top = lambda s: .46 + .62 * abs(2 * s - .96) ** 2.6
    keel = lambda s: .30 * abs(2 * s - .96) ** 3.2
    at = lambda s: -length / 2 + s * length + .16 * (2 * s - 1) ** 3
    def skin(s, k):                                         # k is 0 at the keel, 1 at the rim
        return beam(s) * math.sin(k * math.pi / 2) ** .8, keel(s) + (top(s) - keel(s)) * k ** 1.25
    for i in range(n):
        s0, s1 = i / n, (i + 1) / n
        for hand in (-1, 1):
            for p in range(planks):
                k0, k1 = p / planks, (p + 1) / planks + .03
                (a, u), (c, v), (d, w), (e, q) = skin(s0, k0), skin(s1, k0), skin(s1, k1), skin(s0, k1)
                out = .018 * (p + 1)
                b.face('hull', [(hand * (a + out), at(s0), u), (hand * (c + out), at(s1), v), (hand * (d + out), at(s1), w), (hand * (e + out), at(s0), q)], .82 + .09 * p)
                b.face('rail', [(hand * a * .94, at(s0), u + .03), (hand * c * .94, at(s1), v + .03), (hand * d * .94, at(s1), w), (hand * e * .94, at(s0), q)], .62)
            b.beam('rail', (hand * (beam(s0) + .05), at(s0), top(s0)), (hand * (beam(s1) + .05), at(s1), top(s1)), .09, 1.35)
    b.beam('rail', (0, at(0) - .05, keel(0) - .05), (0, at(0) - .10, top(0) + .12), .1, 1.2)
    b.beam('rail', (0, at(1) + .05, keel(1) - .05), (0, at(1) + .10, top(1) + .12), .1, 1.2)
    for s in (.24, .46, .70):
        b.box('rail', -beam(s) * .95, beam(s) * .95, at(s) - .13, at(s) + .13, .33, .38, 1.15)
    for hand in (-1, 1):                                    # oars, resting on the benches
        b.beam('rail', (hand * .28, at(.16), .47), (hand * .42, at(.9), .62), .06, 1.5)
        b.box('rail', hand * .42 - .08, hand * .42 + .08, at(.88), at(1.0), .60, .64, 1.5)
