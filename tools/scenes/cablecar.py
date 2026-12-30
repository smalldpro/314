"""The red cabin of the cable car. Run with Blender's Python:  python cablecar.py OUT"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import houses  # noqa: E402
import stage  # noqa: E402
import trees  # noqa: E402

W, H = 240, 300                                             # of the picture, which shows 6 × 7.5 metres
TOP = 6.9                                                   # the height of the cable

if __name__ == '__main__':
    s = trees.setup()
    s.render.film_transparent = True
    b = houses.Builder(2)
    b.place(0, 0, 0, 0)
    L, D, A, Z = 4.6, 2.3, .16, 2.75                        # length, depth, slant of the ends, height of the cabin

    def shell(material, z0, z1, grow0=0.0, grow1=0.0, tint=1.0):
        """A slice of the cabin with cut corners."""
        def ring(z, g):
            x, y, c = L / 2 + g, D / 2 + g, .42
            return [(-x + c, -y, z), (x - c, -y, z), (x, -y + c, z), (x, y - c, z), (x - c, y, z), (-x + c, y, z), (-x, y - c, z), (-x, -y + c, z)]
        low, high = ring(z0, grow0), ring(z1, grow1)
        for i in range(8):
            b.face(material, [low[i], low[(i + 1) % 8], high[(i + 1) % 8], high[i]], tint)
        b.face(material, high, tint)
        b.face(material, low[::-1], tint * .7)

    shell('red', 0, .18, -.34, 0, .8)
    shell('red', .18, 1.12)
    shell('white', 1.12, 1.22, .015, .015)
    shell('glass', 1.22, 2.28, 0, -.05)
    shell('red', 2.28, 2.62, -.05, -.10, 1.05)
    shell('dark', 2.62, Z, -.22, -.5, 1.2)
    for x in (-1.88, -.95, 0, .95, 1.88):                   # posts between the windows
        b.box('red', x - .045, x + .045, -D / 2 - .012, -D / 2 + .03, 1.2, 2.32, 1)
    for x in (-L / 2 - .01, L / 2 - .02):
        b.box('red', x, x + .03, -.05, .05, 1.2, 2.32, 1)
    b.box('white', -.14, .14, -D / 2 - .02, -D / 2, .40, .98, 1.1)      # the Swiss cross
    b.box('white', -.34, -.14, -D / 2 - .02, -D / 2, .56, .84, 1.1)
    b.box('white', .14, .34, -D / 2 - .02, -D / 2, .56, .84, 1.1)
    b.beam('steel', (0, 0, Z - .1), (0, 0, 5.0), .20)       # the arm, and the wheels on the cable
    b.beam('steel', (0, 0, 5.0), (0, 0, TOP - .5), .26)
    b.beam('steel', (-.62, 0, Z), (0, 0, 3.7), .09)
    b.beam('steel', (.62, 0, Z), (0, 0, 3.7), .09)
    b.box('steel', -1.5, 1.5, -.12, .12, TOP - .62, TOP - .30, .9)
    for x in (-1.25, -.75, -.25, .25, .75, 1.25):
        wheel = [(x + .21 * math.cos(a), -.16, TOP - .16 + .21 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
        b.face('dark', wheel, 1.6)
    made = stage.materials()
    made.update({'red': stage.material('red', '#C23A2E', rough=.35, shine=.10), 'steel': stage.material('steel', '#5C666B'), 'white': stage.material('white2', '#F6F1E4')})
    made['glass'] = stage.material('pane', '#35505C', rough=.08, shine=.42)
    b.build(made, s.collection)
    eye = bpy.data.cameras.new('eye')
    eye.type, eye.ortho_scale, eye.sensor_fit = 'ORTHO', 7.5, 'VERTICAL'
    cam = bpy.data.objects.new('eye', eye)
    turn, down = math.radians(24), math.radians(-4)         # seen from a little to the side and from below
    aim = np.array([0, 0, TOP - 7.5 / 2 + .18])
    cam.location = aim + 30 * np.array([math.sin(turn) * math.cos(down), -math.cos(turn) * math.cos(down), math.sin(down)])
    cam.rotation_euler = (math.pi / 2 - down, 0, turn)
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = W, H
    stage.gradient_sky([(-1, '#6F8D5C'), (-.02, '#B7C7B4'), (.05, '#EEF2E8'), (1, '#86B4D0')], .85)
    trees.lamp('sun', (-.62, -.42, .66), 3.0, (1, .94, .84), .03)
    s.cycles.samples, s.cycles.use_denoising = 256, True
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = 'OPEN_EXR', 'RGBA', '16'
    s.render.filepath = f'{sys.argv[1]}/car.exr'
    bpy.ops.render.render(write_still=True)
