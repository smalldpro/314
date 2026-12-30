"""The Matterhorn from the Stellisee: light, shadow, slope and hollows for every pixel. Run once; lake.py paints it."""
import math
import sys

import numpy as np

import paint as P
import terrain as T
import view as V

UNIT, WIDE = 1200, 3.1
FOCAL = UNIT / (2 * math.tan(math.radians(16.5 / 2)))
HORIZON = .80 * UNIT
AZIMUTH, LIGHT, FILL = 249.75, (152, 27), (350, 38)        # the low sun, and the glow of the sky on the shaded side

if __name__ == '__main__':
    e, n = T.to_grid(7.8006, 46.0131)
    cells = T.wedge(e, n, 250, 31, 0, 14500)
    ground = T.Terrain(cells, 2, (e - 14500, n - 10500, e + 900, n + 4500))
    eye = float(ground.height([e], [n])[0]) + 3
    seen = V.View(e, n, eye, AZIMUTH, round(UNIT * WIDE), round(UNIT * .9), HORIZON, FOCAL).look(ground.height, V.distances(1000, 15000, 2.0))
    G = P.Ground(ground)
    fine, broad = G.slope(seen, 3), G.slope(seen, 14)
    np.savez(sys.argv[1],
             fine=G.lit(seen, *LIGHT), form=G.lit(seen, *LIGHT, 9), shadow=G.shadow(seen, *LIGHT), open=G.openness(seen),
             steep=np.degrees(np.arctan(np.hypot(*fine))), broad=np.degrees(np.arctan(np.hypot(*broad))),
             fill=G.lit(seen, *FILL, 3), crease=G.hollow(seen, 6), gully=G.hollow(seen, 14), bowl=G.hollow(seen, 45), r=seen['r'], z=seen['z'])
