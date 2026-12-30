"""A small invented airport, asked for the way the tileset pipeline asks for real ones (scripts/airport.py): runway, taxiways, an
apron, a terminal with gates, a hangar, a shed and a car park.

usage: python tests/airport_case.py <folder>      writes request.json and dem.tif
"""

import sys

import hill

X, Y = 500000.0, 4100000.0  # anywhere


def poly(x0, y0, x1, y1):
    return {'exterior': [[X + x, Y + y] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))], 'holes': []}


def line(i, kind, width, *pts, ref=''):
    return {'id': i, 'kind': kind, 'ref': ref, 'width': width, 'pts': [[X + x, Y + y] for x, y in pts]}


def house(ref, building, p, name='', **k):
    return {
        'ref': ref,
        'osm_ids': [ref],
        'building': building,
        'name': name,
        'height': None,
        'levels': None,
        'polys': [p],
        **k,
    }


def request(**more):
    return {
        'contract': 1,
        'name': 'nowhere',
        'crs': 'EPSG:25830',
        'dem': '',
        'part': None,
        'lettering': 'Nowhere',
        'code': 'XXX',
        'aircraft': 1.0,
        'look': {},
        'field': [poly(-900, -500, 900, 400)],
        'aprons': [{'id': 'a', 'ref': '', 'surface': '', **poly(-260, 0, 260, 150)}],
        'lines': [
            line('r', 'runway', 45, (-900, -300), (900, -300), ref='09/27'),
            line('t', 'taxiway', 23, (-600, -60), (600, -60), ref='A'),
            line('u', 'taxiway', 23, (0, -60), (0, 40), ref='B'),
        ],
        'points': [
            {'id': f'g{i}', 'kind': 'gate', 'ref': str(i + 1), 'xy': [X - 100 + 50 * i, Y + 150]} for i in range(5)
        ],
        'buildings': [
            house('t1', 'terminal', poly(-140, 150, 140, 200), 'Terminal'),
            house('h1', 'hangar', poly(170, 151, 250, 215)),
            house('s1', 'service', poly(-200, 160, -192, 166)),
        ],
        'ways': [],
        'areas': [{'tag': 'parking', 'name': '', 'polys': [poly(-130, 230, 90, 300)]}],
        'nodes': [],
        **more,
    }


def write(folder):
    hill.write_heights(folder, X, Y, 1250, lambda x: 20 + 0 * x)
    return hill.write_request(folder, {**request(), 'dem': 'dem.tif'})


if __name__ == '__main__':
    print(write(sys.argv[1]))
