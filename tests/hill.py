"""A small invented place on a slope, asked for the way the tileset pipeline asks for real ones (scripts/district.py): map data
with what real maps have and the invented crossings of styles/ do not. A street that climbs 9 %, terraced houses, a block
around a courtyard, a church, a large building and one with parts of different heights.

usage: python tests/hill.py <folder>      writes request.json and dem.tif
"""

import json, os, sys

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import district

CRS, CX, CY = 'EPSG:25830', 440000, 4474000
SLOPE = 0.09  # metres up per metre east


def rect(x, y, w, h, holes=()):
    """corner and size, metres from the middle"""

    def ring(x, y, w, h):
        return [[CX + a, CY + b] for a, b in ((x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y))]

    return {'exterior': ring(x, y, w, h), 'holes': [ring(*q) for q in holes]}


def building(ref, *parts, use='1_residential', year=1925, **style):
    return {
        'ref': ref,
        'use': use,
        'year': year,
        'dwellings': 4,
        'units': 5,
        'parts': [{'floors_above': n, 'polys': [p]} for p, n in parts],
        **({'style': style} if style else {}),
    }


def request():
    buildings = [
        building(f'terrace{i}', (rect(-34 + i * 7.5, 5, 7.5, 11), 2 + i % 2), year=1900 + 9 * i) for i in range(4)
    ]
    buildings += [
        building('courtyard', (rect(6, 5, 24, 22, [(13, 11, 10, 9)]), 4)),
        building('church', (rect(-34, -29, 14, 24), 4), use='4_3_publicServices', year=1780, family='civic'),
        building('stepped', (rect(-16, -17, 12, 12), 5), (rect(-16, -25, 12, 8), 2), year=1968),
        building('large', (rect(6, -33, 30, 28), 5), use='4_2_retail', year=1995),
    ]

    def way(i, pts, ids, **tags):
        return {'id': i, 'pts': [[CX + x, CY + y] for x, y in pts], 'nodes': ids, 'tags': tags}

    return {
        'contract': district.CONTRACT,
        'name': 'hill',
        'crs': CRS,
        'center': [CX, CY],
        'radius': 45,
        'ring': 5,
        'dem': 'dem.tif',
        'style': 'andalusian',
        'buildings': buildings,
        'ways': [
            way('climb', [(-60, 0), (1, 0), (60, 0)], [1, 2, 3], highway='residential', name='Calle Cuesta'),
            way('level', [(1, -60), (1, 0), (1, 60)], [4, 2, 5], highway='living_street', name='Calle Llana'),
        ],
        'nodes': [
            {'id': 'n1', 'xy': [CX - 2.5, CY + 30], 'tags': {'natural': 'tree'}},
            {'id': 'n2', 'xy': [CX + 28, CY + 3.6], 'tags': {'highway': 'street_lamp'}},
        ],
    }


def write_heights(folder, cx, cy, half, height):
    """dem.tif: 2 * half metres of ground around a point; height: metres east of it -> metres above the sea"""
    import numpy as np, tifffile

    os.makedirs(folder, exist_ok=True)
    step = 5
    n = 2 * half // step
    x = -half + step * (np.arange(n) + 0.5)
    # the tags of a GeoTIFF: pixel size, and where the corner of the first pixel lies
    tifffile.imwrite(
        os.path.join(folder, 'dem.tif'),
        np.tile(height(x).astype('float32'), (n, 1)),
        extratags=[
            (33550, 'd', 3, (step, step, 0.0), True),
            (33922, 'd', 6, (0.0, 0.0, 0.0, cx - half, cy + half, 0.0), True),
        ],
    )


def write_request(folder, q):
    path = os.path.join(folder, 'request.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(q, f)
    return path


def write(folder):
    write_heights(folder, CX, CY, 250, lambda x: 600 + SLOPE * x)
    return write_request(folder, request())


if __name__ == '__main__':
    print(write(sys.argv[1]))
