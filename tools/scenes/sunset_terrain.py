"""The Dents du Midi from Leysin, with Mont Blanc behind: light, shadow, slope and hollows for every pixel. Run once."""
import math
import sys

import numpy as np
from scipy import ndimage

import paint as P
import terrain as T
import view as V

UNIT, WIDE = 1200, 3.1
FOCAL = 3700                                                # 15 degrees across a phone
HORIZON = .52 * UNIT
AZIMUTH, LIGHT, FILL = 199.3, (278, 9), (120, 50)           # the sun sets on the right; the sky glows from the other side
PLACE, EYE = (7.0110, 46.3430), 1560
FOG = 1480                                                  # metres above the sea


class Fog:
    """A sea of fog: long swells with smaller billows on them, in metres around the viewer."""

    def __init__(self, e, n, seed=8):
        self.e, self.n = e, n
        rng = np.random.default_rng(seed)
        self.parts = []
        for size, tall in ((1500, 15), (620, 11), (230, 5.2), (95, 2.2), (42, .8)):
            grid = ndimage.gaussian_filter(rng.standard_normal((512, 512)), 4, mode='wrap')
            grid = grid / grid.std()
            grid = np.where(grid > 0, grid, grid * .55)                 # round tops, shallow troughs
            self.parts.append((size / 16, tall, grid.astype(np.float32), rng.uniform(0, 512, 2)))

    def height(self, e, n):
        e, n = np.asarray(e) - self.e, np.asarray(n) - self.n
        r = np.hypot(e, n)
        out = np.full(e.shape, FOG, np.float32)
        for cell, tall, grid, shift in self.parts:
            calm = np.clip(r / (cell * 40), .35, 1)                     # close by, the swells are gentler
            out += tall * calm * ndimage.map_coordinates(grid, [n / cell + shift[0], e / cell * .8 + shift[1]], order=1, mode='grid-wrap')
        return out


class Two:
    """Fine terrain close by, coarse terrain beyond it."""

    def __init__(self, fine, coarse):
        self.fine, self.coarse = fine, coarse

    def height(self, e, n):
        t = self.fine
        near = (e > t.e0 + 60) & (e < t.e1 - 60) & (n > t.n0 + 60) & (n < t.n1 - 60)
        out = self.coarse.height(e, n)
        out[near] = t.height(e[near], n[near])
        return out


if __name__ == '__main__':
    e, n = T.to_grid(*PLACE)
    half = math.degrees(UNIT * WIDE / 2 / FOCAL)
    cells = T.wedge(e, n, AZIMUTH, half + 1, 5000, 27500)
    fine = T.Terrain(cells, 4, (e - 22000, n - 27500, e + 5000, n + 500))
    coarse = T.Terrain(set(), 20, (e - 42000, n - 64000, e + 12000, n + 1000))
    ground = Two(fine, coarse)
    view = V.View(e, n, EYE, AZIMUTH, round(UNIT * WIDE), round(UNIT * .95), HORIZON, FOCAL, curved=True)
    seen = view.look(ground.height, np.concatenate([V.distances(5000, 27400, 4.0), V.distances(27400, 63000, 20)]))
    G, C = P.Ground(fine), P.Ground(coarse)
    far = np.nan_to_num(seen['r']) > 27000
    pick = lambda name, *a: np.where(far, getattr(C, name)(seen, *a), getattr(G, name)(seen, *a))
    tilt = lambda size: np.degrees(np.arctan(np.hypot(*pick('slope', size))))
    np.savez(sys.argv[1],
             fine=pick('lit', *LIGHT), form=pick('lit', *LIGHT, 20), shadow=pick('shadow', *LIGHT), open=pick('openness'),
             steep=tilt(5), broad=tilt(22),
             fill=pick('lit', *FILL, 8), crease=pick('hollow', 10), gully=pick('hollow', 24), bowl=pick('hollow', 80), r=seen['r'], z=seen['z'],
             e=seen['e'] - e, n=seen['n'] - n)
    fog = Fog(e, n)
    down = V.View(e, n, EYE, AZIMUTH, round(UNIT * WIDE), round(UNIT * 1.95), HORIZON, FOCAL, curved=True)      # down to the bottom of the picture
    top = down.look(fog.height, np.concatenate([V.distances(110, 9000, .4, .0008), V.distances(9000, 45000, 12)]))
    a, h = math.radians(LIGHT[0]), math.radians(LIGHT[1])
    slope = lambda d: (fog.height(top['e'] + math.sin(a) * d, top['n'] + math.cos(a) * d) - fog.height(top['e'] - math.sin(a) * d, top['n'] - math.cos(a) * d)) / (2 * d)
    np.savez(sys.argv[1].replace('terrain', 'fog'), r=top['r'], z=top['z'], near=slope(6), mid=slope(24), far=slope(90))
    for name, lon, lat in (('Haute Cime', 6.9233, 46.1613), ('Cime de l’Est', 6.9511, 46.1686), ('Mont Blanc', 6.8652, 45.8326)):
        pe, pn = T.to_grid(lon, lat)
        near = np.arange(-160, 161, 8)
        ee, nn = np.meshgrid(pe + near, pn + near)
        zz = ground.height(ee, nn)
        k = np.unravel_index(zz.argmax(), zz.shape)
        c, r, d = view.project(ee[k], nn[k], zz[k])
        print(f'{name}: {zz[k]:.0f} m, column {c - view.cx:+.0f} from the middle, row {r:.0f}, {d / 1000:.1f} km away')
