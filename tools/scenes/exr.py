"""Reads the pictures that Blender saves: rows × columns × red, green, blue and cover, with the light not limited to 1."""
import numpy as np
import OpenEXR


def read(path):
    channels = OpenEXR.File(path).channels()
    if 'RGBA' in channels:
        return channels['RGBA'].pixels.astype(np.float32)
    return np.stack([channels[k].pixels for k in 'RGBA'], -1).astype(np.float32)
