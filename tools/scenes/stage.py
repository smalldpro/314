"""The shared camera, light and materials for everything built in Blender.

A picture is measured in units: 0 is the middle, 1 is the distance from the top edge to the line that the digits are mirrored on.
Pictures are made once, WIDE units across, and cut to size at the end.
"""
import math
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, os.path.dirname(__file__))
import trees  # noqa: E402

UNIT = 1200                 # pixels in one unit
WIDE, DEEP = 3.1, 1.95      # the whole picture, in units
W, H = round(UNIT * WIDE), round(UNIT * DEEP)


def linear(text):
    c = [int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c]


def material(name, colour, rough=1.0, shine=0.0, glow=None, see_through=0.0):
    """A plain colour, multiplied by each piece's own tint."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new = t.nodes.new
    out = new('ShaderNodeOutputMaterial')
    if glow:
        e = new('ShaderNodeEmission')
        e.inputs[0].default_value = (*glow, 1)
        t.links.new(e.outputs[0], out.inputs[0])
        return m
    tint, base, times = new('ShaderNodeVertexColor'), new('ShaderNodeRGB'), new('ShaderNodeMix')
    tint.layer_name = 'tint'
    base.outputs[0].default_value = (*linear(colour), 1)
    times.data_type, times.blend_type = 'RGBA', 'MULTIPLY'
    times.inputs[0].default_value = 1
    t.links.new(base.outputs[0], times.inputs[6])
    t.links.new(tint.outputs[0], times.inputs[7])
    d = new('ShaderNodeBsdfDiffuse')
    t.links.new(times.outputs[2], d.inputs[0])
    last = d
    if shine:
        g, mixer = new('ShaderNodeBsdfAnisotropic'), new('ShaderNodeMixShader')
        g.inputs['Roughness'].default_value = rough
        mixer.inputs[0].default_value = shine
        t.links.new(d.outputs[0], mixer.inputs[1])
        t.links.new(g.outputs[0], mixer.inputs[2])
        last = mixer
    if see_through:
        g, mixer = new('ShaderNodeBsdfTranslucent'), new('ShaderNodeMixShader')
        t.links.new(times.outputs[2], g.inputs[0])
        mixer.inputs[0].default_value = see_through
        t.links.new(last.outputs[0], mixer.inputs[1])
        t.links.new(g.outputs[0], mixer.inputs[2])
        last = mixer
    t.links.new(last.outputs[0], out.inputs[0])
    return m


COLOURS = dict(
    timber='#6B4C3A', gap='#1D1512', mortar='#6B6A66', plaster='#C9C5BA', white='#DEDBD0', stone='#8F8E88', slab='#777C81', shingle='#50565F',
    under='#4A372C', board='#7B5C48', frame='#EAE5D6', door='#4E3325', shutter='#42604F', dark='#15181B', gold='#D0A84E',
    rail='#806A55', hull='#8A4B3B', leaves='#4A6B3C', blossom='#CF4A44', ground='#FFFFFF')


def materials(changes=None):
    made = {name: material(name, colour) for name, colour in {**COLOURS, **(changes or {})}.items()}
    made['glass'] = material('glass', '#22333E', rough=.12, shine=.12)
    return made


def camera(focal, horizon, up):
    """Level, at height up, looking along +y. focal and horizon are in pixels."""
    s = bpy.context.scene
    data = bpy.data.cameras.new('cam')
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', 36
    data.lens = focal / W * 36
    data.shift_y = (horizon - H / 2) / W
    data.clip_end, data.clip_start = 5000, .1
    eye = bpy.data.objects.new('cam', data)
    eye.location, eye.rotation_euler = (0, 0, up), (math.radians(90), 0, 0)
    s.collection.objects.link(eye)
    s.camera = eye
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, H, 100
    bpy.context.view_layer.update()
    return eye


def panorama(focal, horizon):
    """Like camera, but the view is spread evenly over the angles, exactly like view.View with curved=True. The eye is at 0, 0, 0."""
    s = bpy.context.scene
    data = bpy.data.cameras.new('cam')
    data.type, data.panorama_type = 'PANO', 'CENTRAL_CYLINDRICAL'
    data.central_cylindrical_range_u_min, data.central_cylindrical_range_u_max = -W / 2 / focal, W / 2 / focal
    data.central_cylindrical_range_v_min, data.central_cylindrical_range_v_max = -(H - horizon) / focal, horizon / focal
    data.central_cylindrical_radius = 1
    data.clip_start, data.clip_end = .02, 9000
    eye = bpy.data.objects.new('cam', data)
    eye.rotation_euler = (math.radians(90), 0, 0)
    s.collection.objects.link(eye)
    s.camera = eye
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, H, 100

    def spot(p):
        p = np.asarray(p, float)
        return W / 2 + focal * np.arctan2(p[..., 0], p[..., 1]), horizon - focal * p[..., 2] / np.hypot(p[..., 0], p[..., 1])
    return spot


def render_heights(path, box, low, high, sunk):
    """The height of whatever each pixel shows, as grey: 0 at low, 1 at high. What lies lower than sunk is left out."""
    m = bpy.data.materials.new('heights')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    place, split, fit, glow, end = (t.nodes.new(k) for k in ('ShaderNodeNewGeometry', 'ShaderNodeSeparateXYZ', 'ShaderNodeMapRange', 'ShaderNodeEmission', 'ShaderNodeOutputMaterial'))
    fit.inputs['From Min'].default_value, fit.inputs['From Max'].default_value = low, high
    t.links.new(place.outputs['Position'], split.inputs[0])
    t.links.new(split.outputs['Z'], fit.inputs['Value'])
    t.links.new(fit.outputs['Result'], glow.inputs[0])
    above, nothing, either = (t.nodes.new(k) for k in ('ShaderNodeMath', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader'))
    above.operation, above.inputs[1].default_value = 'GREATER_THAN', sunk
    t.links.new(split.outputs['Z'], above.inputs[0])
    t.links.new(above.outputs[0], either.inputs[0])
    t.links.new(nothing.outputs[0], either.inputs[1])
    t.links.new(glow.outputs[0], either.inputs[2])
    t.links.new(either.outputs[0], end.inputs[0])
    layer, cycles = bpy.context.view_layer, bpy.context.scene.cycles
    through = cycles.transparent_max_bounces
    layer.material_override, cycles.transparent_max_bounces = m, 64
    render(path, box, 96, denoise=False)
    layer.material_override, cycles.transparent_max_bounces = None, through


def lights_apart(folder, names, spot, power, others, samples=160, reach=60, name='village'):
    """Renders the light of every window on its own, in the dark. spot turns points into pixels; others are lamps to put out."""
    found = []
    for lamp in others:
        lamp(0)
    for m in names:
        power(m, 0)
    for i, m in enumerate(names):
        thing = bpy.data.objects.get(m.name)
        if not thing:
            continue
        x, y = spot(np.array([v.co for v in thing.data.vertices]))
        area = [int(max(0, x.min() - reach)), int(max(0, y.min() - reach)), int(min(W, x.max() + reach)), int(min(H, y.max() + reach))]
        power(m, 5.5)
        render(f'{folder}/light-{i:02d}.exr', area, samples)
        power(m, 0)
        found.append({'n': i, 'box': area, 'window': [float(x.min()), float(y.min()), float(x.max()), float(y.max())]})
    return found


def pixel(point):
    """Column and row of a point."""
    import mathutils
    s = bpy.context.scene
    c = world_to_camera_view(s, s.camera, mathutils.Vector(point))
    return c.x * W, (1 - c.y) * H


def gradient_sky(stops, strength=1.0):
    """stops: (height from -1 to 1, colour), from below to overhead."""
    w = bpy.data.worlds.new('sky')
    w.use_nodes = True
    t = w.node_tree
    coord, split, fit, colour = (t.nodes.new(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeMapRange', 'ShaderNodeValToRGB'))
    fit.inputs['From Min'].default_value = -1
    t.links.new(coord.outputs['Generated'], split.inputs[0])
    t.links.new(split.outputs['Z'], fit.inputs['Value'])
    t.links.new(fit.outputs['Result'], colour.inputs[0])
    e = colour.color_ramp.elements
    while len(e) < len(stops):
        e.new(.5)
    for element, (at, text) in zip(e, stops):
        element.position = (at + 1) / 2
    for element, (at, text) in zip(sorted(e, key=lambda x: x.position), sorted(stops)):
        element.color = (*linear(text), 1)
    back = t.nodes['Background']
    t.links.new(colour.outputs[0], back.inputs[0])
    back.inputs[1].default_value = strength
    bpy.context.scene.world = w
    return back


def render(path, box, samples=96, denoise=True):
    """Renders part of the picture. box is left, top, right, bottom in pixels."""
    s = bpy.context.scene
    r = s.render
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (box[0] + .01) / W, (box[2] + .01) / W            # a touch more, or rounding can lose a column
    r.border_min_y, r.border_max_y = 1 - (box[3] - .01) / H, 1 - (box[1] - .01) / H
    s.cycles.samples = samples
    s.cycles.use_denoising = denoise
    if denoise:
        s.cycles.denoiser = 'OPENIMAGEDENOISE'
        s.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    r.image_settings.file_format = 'OPEN_EXR'
    r.image_settings.color_mode = 'RGBA'
    r.image_settings.color_depth = '16'
    r.filepath = path
    bpy.ops.render.render(write_still=True)


def tree_kinds(colours, count=10):
    """A set of tree meshes, one unit tall, to be placed many times. colours: kind → colour."""
    kinds = {}
    for kind, colour in colours.items():
        m = trees.plain(f'needles-{kind}', 1)
        for node in m.node_tree.nodes:
            if 'Color' in node.inputs and node.type.startswith('BSDF'):
                node.inputs['Color'].default_value = (*linear(colour), 1)
        kinds[kind] = []
        for i in range(count):
            thing = trees.add_mesh(f'{kind}{i}', trees.tree(300 + i, kind), m)
            thing.hide_render = True
            kinds[kind].append(thing)
    return kinds


def plant(kinds, spots, seed=1):
    """spots: (x, y, z, height, kind)."""
    rng = np.random.default_rng(seed)
    for x, y, z, tall, kind in spots:
        source = kinds[kind][rng.integers(len(kinds[kind]))]
        thing = bpy.data.objects.new('tree', source.data)
        wide = rng.uniform(.9, 1.2)
        thing.location, thing.scale, thing.rotation_euler = (x, y, z), (tall * wide, tall * wide, tall), (rng.normal(0, .015), rng.normal(0, .015), rng.uniform(0, 6.28))
        bpy.context.scene.collection.objects.link(thing)


def ground_mesh(height, colour, xs, ys, name='ground', mat=None):
    """A sheet of ground: height(x, y) in metres and colour(x, y, z) as linear rows of three."""
    xx, yy = np.meshgrid(xs, ys)
    zz = height(xx, yy)
    n, m = xx.shape
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n * m)
    mesh.vertices.foreach_set('co', np.stack([xx, yy, zz], -1).astype(np.float32).reshape(-1))
    k = np.arange((n - 1) * (m - 1)).reshape(n - 1, m - 1)
    i, j = np.divmod(k.reshape(-1), m - 1)
    a = i * m + j
    loops = np.stack([a, a + 1, a + m + 1, a + m], -1).reshape(-1)
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set('vertex_index', loops)
    mesh.polygons.add(len(a))
    mesh.polygons.foreach_set('loop_start', np.arange(len(a)) * 4)
    mesh.update(calc_edges=True)
    layer = mesh.color_attributes.new('tint', 'FLOAT_COLOR', 'POINT')
    c = colour(xx, yy, zz).astype(np.float32).reshape(-1, 3)
    layer.data.foreach_set('color', np.concatenate([c, np.ones((len(c), 1), np.float32)], 1).reshape(-1))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(a), bool))
    if mat:
        mesh.materials.append(mat)
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(thing)
    return thing
