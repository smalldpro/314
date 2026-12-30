"""Eiger, Mönch and Jungfrau from Allmendhubel above Mürren: light, shadow, slope and hollows for every pixel. Run once."""
import math
import sys

import numpy as np

import paint as P
import terrain as T
import view as V

UNIT, WIDE = 1200, 3.1
FOCAL = 1289                                                # 44 degrees across a phone
HORIZON = .665 * UNIT
AZIMUTH, LIGHT, FILL = 100, (42, 36), (330, 45)
PLACE = (7.8850, 46.5650)

if __name__ == '__main__':
    e, n = T.to_grid(*PLACE)
    half = math.degrees(UNIT * WIDE / 2 / FOCAL)
    far = float(sys.argv[2]) if len(sys.argv) > 2 else 14500
    ground = T.Terrain(T.wedge(e, n, AZIMUTH, half + 1, 0, far), 2, (e - 1500, n - 15000, e + 15000, n + 13500))
    eye = 1965                                              # just above the little summit, which would hide the Jungfrau
    view = V.View(e, n, eye, AZIMUTH, round(UNIT * WIDE), round(UNIT * .95), HORIZON, FOCAL, curved=True)
    seen = view.look(ground.height, V.distances(1250, 16500, 2.0))
    G = P.Ground(ground)
    fine, broad = G.slope(seen, 3), G.slope(seen, 14)
    np.savez(sys.argv[1],
             fine=G.lit(seen, *LIGHT), form=G.lit(seen, *LIGHT, 9), shadow=G.shadow(seen, *LIGHT), open=G.openness(seen),
             steep=np.degrees(np.arctan(np.hypot(*fine))), broad=np.degrees(np.arctan(np.hypot(*broad))),
             fill=G.lit(seen, *FILL, 3), crease=G.hollow(seen, 6), gully=G.hollow(seen, 14), bowl=G.hollow(seen, 45), r=seen['r'], z=seen['z'],
             e=seen['e'] - e, n=seen['n'] - n)
    print('eye', round(eye))
    for name, lon, lat in (('Eiger', 8.0053, 46.5775), ('Mönch', 7.9973, 46.5586), ('Jungfrau', 7.9625, 46.5367)):
        pe, pn = T.to_grid(lon, lat)
        near = np.arange(-60, 61, 4)
        ee, nn = np.meshgrid(pe + near, pn + near)
        zz = ground.height(ee, nn)
        k = np.unravel_index(zz.argmax(), zz.shape)
        c, r, d = view.project(ee[k], nn[k], zz[k])
        print(f'{name}: {zz[k]:.0f} m, column {c - view.cx:+.0f} from the middle, row {r:.0f}, {d / 1000:.1f} km away')
