"""The shape of the flower meadow: the 3D field stands on it, and the game plants its flowers on it."""
import numpy as np

EYE = .62                    # metres: sitting in the grass
FALL = .098                  # how steeply the meadow drops away


def smooth(a, c, t):
    t = np.clip((t - a) / (c - a), 0, 1)
    return t * t * (3 - 2 * t)


def ground(r, a):
    """Height of the meadow, for a distance and an angle from the middle."""
    fall = FALL - .030 * smooth(-.12, -.5, a) + .012 * np.sin(a * 6.1 + .6) - .035 * smooth(.55, 1.2, a) - .03 * smooth(-.7, -1.3, a)
    edge = 66 + 16 * np.sin(a * 3.3 + 2) + 7 * np.sin(a * 9.1)
    x, y = r * np.sin(a), r * np.cos(a)
    bumps = .10 * np.sin(x / 2.1 + 1.3 * np.sin(y / 3.7)) * np.sin(y / 2.9 + .7) + .22 * np.sin(x / 7.3 + 2) * np.cos(y / 8.9 + x / 21)
    return -EYE - fall * r + bumps * smooth(4, 16, r) - .012 * np.maximum(r - edge, 0) ** 1.75


def place(r, a):
    return np.stack([r * np.sin(a), r * np.cos(a), ground(r, a)], -1)
