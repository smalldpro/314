"""A rowing boat, halfway across the lake. Run with Blender's Python:  python lake_boat.py OUT"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import houses  # noqa: E402
import stage  # noqa: E402
import trees  # noqa: E402
from lake_terrain import FOCAL, HORIZON  # noqa: E402

s = trees.setup()
b = houses.Builder(3)
houses.boat(b, -9.6, 158, -.12, 71, 4.6)
b.build(stage.materials({'hull': '#A8573F', 'rail': '#9A7F62'}), s.collection)
stage.camera(FOCAL, HORIZON, 3.0)
stage.gradient_sky([(-1, '#2B4150'), (-.02, '#6F8FA0'), (.04, '#B9C7C4'), (.3, '#7F9FB2'), (1, '#46627E')], 1.05)
trees.lamp('key', (-.86, -.16, .50), .95, (1.0, .95, .90), .09)
col, row = stage.pixel((-9.6, 158, 0))
stage.render(f'{sys.argv[1]}/boat-{round(col)}-{round(row)}.exr', (round(col) - 90, round(row) - 34, round(col) + 90, round(row) + 14), 256)
