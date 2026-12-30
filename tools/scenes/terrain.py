"""Real terrain for the scenes.

Uses swissALTI3D (2 m, Switzerland only) and falls back to Copernicus GLO-30 (30 m) abroad and far away.
Both are downloaded once into CACHE. Positions are in metres on the Swiss grid, LV95 (E, N).
"""
import io
import json
import math
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import tifffile
from pyproj import Transformer
from scipy import ndimage

CACHE = os.environ.get('SCENE_CACHE', os.path.join(os.path.dirname(__file__), 'cache'))
STAC = 'https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items'
COP = 'https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif'

to_grid = Transformer.from_crs(4326, 2056, always_xy=True).transform      # lon, lat → E, N
to_world = Transformer.from_crs(2056, 4326, always_xy=True).transform      # E, N → lon, lat


def fetch(url, tries=4):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except Exception:
            if attempt == tries - 1:
                raise


def survey_tiles(cells):
    """Downloads the 1 km squares in cells, a set of (E km, N km), and returns those that exist."""
    folder = os.path.join(CACHE, 'alti')
    os.makedirs(folder, exist_ok=True)
    path = lambda cell: os.path.join(folder, f'{cell[0]}-{cell[1]}.npy')
    listing = os.path.join(folder, 'missing.json')
    missing = {tuple(c) for c in json.load(open(listing))} if os.path.exists(listing) else set()
    wanted = {c for c in cells if not os.path.exists(path(c)) and c not in missing}
    if wanted:
        es, ns = [c[0] for c in wanted], [c[1] for c in wanted]
        corners = [to_world(e * 1000, n * 1000) for e in (min(es), max(es) + 1) for n in (min(ns), max(ns) + 1)]
        lons, lats = zip(*corners)
        url = f'{STAC}?bbox={min(lons):.5f},{min(lats):.5f},{max(lons):.5f},{max(lats):.5f}&limit=100'
        found = {}
        while url:
            page = json.loads(fetch(url))
            for item in page['features']:
                _, year, square = item['id'].split('_')
                cell = tuple(int(v) for v in square.split('-'))
                for name, asset in item['assets'].items():
                    if cell in wanted and '_2_2056' in name and name.endswith('.tif') and year > found.get(cell, ('', ''))[0]:
                        found[cell] = (year, asset['href'])
            url = next((link['href'] for link in page.get('links', []) if link['rel'] == 'next'), None)

        def save(cell):
            tile = tifffile.imread(io.BytesIO(fetch(found[cell][1]))).astype(np.float32)
            tile[tile < -100] = np.nan
            np.save(path(cell), tile)
        with ThreadPoolExecutor(12) as pool:
            list(pool.map(save, found))
        missing |= wanted - set(found)
        json.dump(sorted(missing), open(listing, 'w'))
        print(f'  downloaded {len(found)} squares, {len(wanted) - len(found)} are outside the survey')
    return {c for c in cells if os.path.exists(path(c))}


_cop = {}


def copernicus(lon, lat):
    """Height in metres from the 30 m model, for arrays of degrees."""
    out = np.zeros(np.shape(lon), np.float32)
    for la in np.unique(np.floor(lat)).astype(int):
        for lo in np.unique(np.floor(lon)).astype(int):
            here = (np.floor(lat) == la) & (np.floor(lon) == lo)
            if not here.any():
                continue
            if (la, lo) not in _cop:
                name = f'Copernicus_DSM_COG_10_N{la:02d}_00_E{lo:03d}_00_DEM'
                file = os.path.join(CACHE, name + '.tif')
                if not os.path.exists(file):
                    os.makedirs(CACHE, exist_ok=True)
                    with open(file, 'wb') as f:
                        f.write(fetch(COP.format(name)))
                _cop[la, lo] = tifffile.imread(file, key=0).astype(np.float32)
            tile = _cop[la, lo]
            rows, cols = tile.shape
            y = (la + 1 - lat[here]) * rows
            x = (lon[here] - lo) * cols
            out[here] = ndimage.map_coordinates(tile, [y, x], order=1, mode='nearest')
    return out


class Terrain:
    """A square window of terrain on a regular grid. height(E, N) reads it anywhere inside."""

    def __init__(self, cells, step, box):
        self.e0, self.n0, self.e1, self.n1 = box
        self.step = step
        cols, rows = round((self.e1 - self.e0) / step), round((self.n1 - self.n0) / step)
        grid = np.full((rows, cols), np.nan, np.float32)
        shrink = round(step / 2)
        for e, n in survey_tiles(cells):
            tile = np.load(os.path.join(CACHE, 'alti', f'{e}-{n}.npy'))
            if shrink > 1:
                size = 500 // shrink
                tile = tile[:size * shrink, :size * shrink].reshape(size, shrink, size, shrink).mean((1, 3))
            col, row = round((e * 1000 - self.e0) / step), round((self.n1 - (n + 1) * 1000) / step)
            r0, c0 = max(row, 0), max(col, 0)
            r1, c1 = min(row + tile.shape[0], rows), min(col + tile.shape[1], cols)
            if r0 < r1 and c0 < c1:
                grid[r0:r1, c0:c1] = tile[r0 - row:r1 - row, c0 - col:c1 - col]
        holes = np.isnan(grid)
        if holes.any():
            coarse = max(1, round(20 / step))  # the 30 m model is smooth, so read it on a coarser grid first
            rs, cs = np.arange(0, rows + coarse, coarse), np.arange(0, cols + coarse, coarse)
            ee, nn = np.meshgrid(self.e0 + (cs + .5) * step, self.n1 - (rs + .5) * step)
            lon, lat = to_world(ee, nn)
            low = copernicus(lon, lat)
            rr, cc = np.nonzero(holes)
            grid[holes] = ndimage.map_coordinates(low, [rr / coarse, cc / coarse], order=1, mode='nearest')
            # Ease the seam between the two models.
            edge = ndimage.binary_dilation(holes, iterations=6) & ndimage.binary_dilation(~holes, iterations=6)
            grid[edge] = ndimage.gaussian_filter(grid, 4)[edge]
        self.grid = grid
        self.surveyed = ~holes

    def height(self, e, n, order=1):
        x = (np.asarray(e) - self.e0) / self.step - .5
        y = (self.n1 - np.asarray(n)) / self.step - .5
        return ndimage.map_coordinates(self.grid, [y, x], order=order, mode='nearest')


def wedge(e, n, azimuth, half, near, far):
    """The 1 km squares seen from (e, n) within half degrees either side of azimuth."""
    cells = set()
    for a in np.arange(azimuth - half, azimuth + half + .01, .5):
        for r in np.arange(near, far, 250):
            cells.add((int((e + r * math.sin(math.radians(a))) // 1000), int((n + r * math.cos(math.radians(a))) // 1000)))
    return cells
