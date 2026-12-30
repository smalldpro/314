"""Grows spruces and larches branch by branch and saves a picture of each, all different.

Run with Blender's Python:  python trees.py OUT_FOLDER
Each picture holds how much light every point gets (grey) and the tree's outline (alpha), lit from the left.
paint_trees in forest.py colours them for each scene.
"""
import math
import sys

import bpy
import numpy as np

KINDS = 26              # different trees
TALL = 560              # pixels


def tree(seed, kind='spruce', height=1.0):
    """Triangles of one tree: points (n, 3, 3). The trunk stands at 0, 0 and the tip is at height."""
    rng = np.random.default_rng(seed)
    parts = []
    larch = kind == 'larch'
    width = rng.uniform(.125, .175) if not larch else rng.uniform(.14, .19)
    bare = rng.uniform(.03, .1) if not larch else rng.uniform(.08, .2)
    levels = int(rng.integers(50, 62)) if not larch else int(rng.integers(30, 38))
    lean = rng.normal(0, .012, 2)
    bend = rng.normal(0, .02, 2)
    gap = rng.uniform(0, 2 * math.pi)                  # one side is often thinner
    thin = rng.uniform(.05, .35)

    def centre(t):
        return np.array([lean[0] * t + bend[0] * math.sin(t * 3), lean[1] * t + bend[1] * math.sin(t * 3 + 1), t]) * height

    # Trunk
    steps = np.linspace(0, .97, 14)
    ring = np.linspace(0, 2 * math.pi, 7)[:-1]
    for a, b in zip(steps[:-1], steps[1:]):
        ra, rb = .0115 * (1 - a) ** 1.25 + .0006, .0115 * (1 - b) ** 1.25 + .0006
        for i in range(6):
            p = [centre(s) + height * r * np.array([math.cos(ring[j % 6]), math.sin(ring[j % 6]), 0]) for s, r, j in ((a, ra, i), (a, ra, i + 1), (b, rb, i), (b, rb, i + 1))]
            parts += [[p[0], p[1], p[2]], [p[1], p[3], p[2]]]

    for level in range(levels):
        t = bare + (1 - bare) * (max(0, level + rng.uniform(-.3, .3)) / levels) ** .93
        t = min(max(t, .02), .995)
        up = (t - bare) / (1 - bare)                   # 0 at the lowest branches, 1 at the tip
        reach = width * (1 - up) ** (.82 if not larch else .7) * (1 if up > .06 else .72 + 4.6 * up) + .006
        count = int(rng.integers(5, 8)) if up < .93 else 4
        turn = rng.uniform(0, 2 * math.pi)
        for k in range(count):
            a = turn + 2 * math.pi * k / count + rng.normal(0, .22)
            size = reach * rng.uniform(.72, 1.18) * (1 - thin * max(0, math.cos(a - gap)))
            if rng.random() < (.05 if not larch else .12):
                size *= .4                              # a broken or missing branch
            # Low branches hang and turn up at the end; the top ones point up.
            rise = (.75 * up ** 2 - .42 * (1 - up)) if not larch else (.55 * up + .08)
            out = np.array([math.cos(a), math.sin(a), 0])
            side = np.array([-math.sin(a), math.cos(a), 0])
            root = centre(t)
            along = np.linspace(0, 1, 8)
            sag = -.20 * (1 - up) if not larch else -.05
            curve = [root + height * size * (out * s + np.array([0, 0, rise * s + sag * math.sin(s * math.pi) + (.16 * s ** 3 if not larch else .1 * s ** 2)])) for s in along]
            curve = np.array(curve)
            # The branch itself
            thick = height * .0022 * (1 - up * .6)
            for p, q in zip(curve[:-1], curve[1:]):
                parts += [[p - side * thick, p + side * thick, q]]
            # Twigs with needles on both sides, hanging down more on low branches
            twigs = max(7, int(size / width * 19)) if not larch else max(6, int(size / width * 16))
            for i in range(twigs):
                s = (i + rng.uniform(.1, .9)) / twigs
                if s < .1 and up < .8:
                    continue
                x = s * 7
                j = min(int(x), 6)
                base = curve[j] + (curve[j + 1] - curve[j]) * (x - j)
                for hand in (-1, 1):
                    long = height * max(size, .05 * (1 - .7 * up)) * rng.uniform(.28, .48) * (1.05 - .72 * s) * (1 if not larch else .8)
                    direction = out * rng.uniform(.45, .9) + side * hand * rng.uniform(.55, 1) + np.array([0, 0, rng.uniform(-.62, -.05) * (1.15 - up) if not larch else rng.uniform(-.35, .2)])
                    direction /= np.linalg.norm(direction)
                    tip = base + direction * long
                    wide = long * (rng.uniform(.17, .26) if not larch else rng.uniform(.1, .17))
                    across = np.cross(direction, [0, 0, 1])
                    across /= np.linalg.norm(across) + 1e-6
                    middle = base + direction * long * .45
                    drop = np.array([0, 0, -wide * rng.uniform(.5, 1.6)])
                    parts += [[base, middle + across * wide, tip], [base, tip, middle - across * wide + drop * .4], [base + direction * long * .1, tip, middle + drop * 1.6]]
            # A tuft at the end
            end, before = curve[-1], curve[-2]
            forward = (end - before) / (np.linalg.norm(end - before) + 1e-9)
            tuft = height * size * .16
            parts += [[end - forward * tuft + side * tuft * .4, end - forward * tuft - side * tuft * .4, end + forward * tuft]]
    # The leading shoot
    top = centre(1)
    parts += [[top + np.array([-.0035, 0, -.03]) * height, top + np.array([.0035, 0, -.03]) * height, top + np.array([0, 0, .012]) * height]]
    return np.array(parts, np.float32)


def add_mesh(name, triangles, material=None):
    mesh = bpy.data.meshes.new(name)
    count = len(triangles)
    mesh.vertices.add(count * 3)
    mesh.vertices.foreach_set('co', triangles.reshape(-1))
    mesh.loops.add(count * 3)
    mesh.loops.foreach_set('vertex_index', np.arange(count * 3))
    mesh.polygons.add(count)
    mesh.polygons.foreach_set('loop_start', np.arange(count) * 3)
    mesh.update(calc_edges=True)
    mesh.validate()
    thing = bpy.data.objects.new(name, mesh)
    if material:
        mesh.materials.append(material)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def plain(name, grey):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    nodes.clear()
    out, front, through, both = (nodes.new(k) for k in ('ShaderNodeOutputMaterial', 'ShaderNodeBsdfDiffuse', 'ShaderNodeBsdfTranslucent', 'ShaderNodeMixShader'))
    for n in (front, through):
        n.inputs['Color'].default_value = (grey, grey, grey, 1)
    both.inputs[0].default_value = .22
    m.node_tree.links.new(front.outputs[0], both.inputs[1])
    m.node_tree.links.new(through.outputs[0], both.inputs[2])
    m.node_tree.links.new(both.outputs[0], out.inputs[0])
    return m


def setup(samples=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.samples = samples
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 3
    s.render.film_transparent = True
    s.view_settings.view_transform = 'Raw'
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.render.image_settings.color_depth = '16'
    return s


def lamp(name, towards, strength, colour=(1, 1, 1), size=.06):
    """A sun shining from the direction towards, a vector pointing at the light."""
    import mathutils
    data = bpy.data.lights.new(name, 'SUN')
    data.energy, data.color, data.angle = strength, colour, size
    thing = bpy.data.objects.new(name, data)
    thing.rotation_euler = mathutils.Vector(towards).to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(thing)
    return thing


def world(colour, strength):
    w = bpy.data.worlds.new('sky')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (*colour, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = strength
    bpy.context.scene.world = w


def main(folder, only=None):
    s = setup()
    world((1, 1, 1), .55)
    lamp('key', (-.86, -.42, .55), 2.5)
    needles = plain('needles', .62)
    cam = bpy.data.cameras.new('cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 1.08
    eye = bpy.data.objects.new('cam', cam)
    eye.location, eye.rotation_euler = (0, -5, .53), (math.radians(90), 0, 0)
    s.collection.objects.link(eye)
    s.camera = eye
    s.render.resolution_x, s.render.resolution_y = int(TALL * .5), TALL
    for i in range(KINDS):
        if only and i not in only:
            continue
        kind = 'larch' if i >= 18 else 'spruce'
        thing = add_mesh('tree', tree(100 + i, kind), needles)
        s.render.filepath = f'{folder}/{kind}-{i:02d}.png'
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(thing, do_unlink=True)


if __name__ == '__main__':
    main(sys.argv[1], [int(v) for v in sys.argv[2:]] or None)
