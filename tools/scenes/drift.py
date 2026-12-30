"""What moves slowly over the pictures: glints on the lake, clouds over the meadow, mist over the sunset. Each repeats sideways without a seam."""
import numpy as np

import paint as P


def seamless(rows, wide, size, seed, octaves, stretch, rough=.5, over=420):
    n = P.noise((rows, wide + over), size, seed, octaves, stretch, rough)
    t = P.smooth(0, over, np.arange(over))[None, :]
    n[:, :over] = n[:, wide:] * (1 - t) + n[:, :over] * t           # the right edge goes on at the left
    return n[:, :wide]


def layer(colour, alpha):
    return np.dstack([np.ones(alpha.shape + (1,), np.float32) * P.rgb(colour), alpha.astype(np.float32)])


def lake():
    """Two sets of glints, one above the other, that take turns. Rows 1015 to 1600 of the picture."""
    rows, wide = 585, 1440
    y = np.arange(rows)[:, None]
    sets = []
    for seed in (3, 11):
        fine = seamless(rows, wide, 4, seed, 2, 24)
        broad = seamless(rows, wide, 9, seed + 1, 2, 26)
        patches = seamless(rows, wide, 120, seed + 2, 2, 3)
        streaks = P.smooth(1.0, 2.6, fine) * P.smooth(260, 0, y) + P.smooth(1.0, 2.6, broad) * P.smooth(40, 330, y)
        behind_digits = 1 - .62 * P.smooth(25, 60, y) * P.smooth(185, 150, y)
        sets.append(streaks * P.smooth(-.5, 1.0, patches) * P.smooth(0, 14, y) * P.smooth(rows, rows - 200, y) * behind_digits * .42)
    return layer('#D9ECEB', np.concatenate(sets))


def meadow():
    """High, thin clouds. Rows 20 to 330."""
    rows, wide = 310, 2600
    y = np.arange(rows)[:, None] / rows
    bands = seamless(rows, wide, 46, 5, 5, 8, .55) + .7 * seamless(rows, wide, 200, 6, 2, 4)
    return layer('#FFFDF4', P.smooth(.45, 2.3, bands) * P.smooth(0, .35, y) * P.smooth(1, .6, y) * .62)


def sunset():
    """Mist. Rows 900 to 1520."""
    rows, wide = 620, 2600
    y = np.arange(rows)[:, None] / rows
    forms = seamless(rows, wide, 150, 21, 5, 4.2, .52) + .35 * seamless(rows, wide, 40, 22, 3, 5)
    return layer('#F3D9D4', P.smooth(-.1, 2.0, forms) * P.smooth(0, .42, y) * P.smooth(1, .5, y) * .62)
