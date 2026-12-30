"""Extract OSM features around a UTM point from a .pbf into JSON (UTM 30N / EPSG:25830 coords).

usage: extract_osm.py <pbf> <cx> <cy> <half> <out.json>
Keeps: highway ways (+ tags), highway nodes (crossings, signals, lamps...), natural=tree, amenity/street furniture
nodes, landuse/leisure/pedestrian areas.
"""

import argparse, os, sys
from collections import Counter

import osmium

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from files import write_json
from utm import latlon_to_utm

KEEP_NODE = {'highway', 'natural', 'amenity', 'barrier', 'traffic_sign', 'man_made', 'leisure', 'crossing'}
KEEP_AREA = {'landuse', 'leisure', 'amenity', 'area:highway', 'place'}


class Extract(osmium.SimpleHandler):
    """the streets and things in a square, in metres from its centre"""

    def __init__(self, cx, cy, half):
        super().__init__()
        self.cx, self.cy, self.half = cx, cy, half
        self.ways, self.nodes = [], []

    def inside(self, x, y, margin=0.0):
        return abs(x) <= self.half + margin and abs(y) <= self.half + margin

    def local(self, location):
        x, y = latlon_to_utm(location.lat, location.lon)
        return x - self.cx, y - self.cy

    def node(self, n):
        if not n.tags or not any(k in n.tags for k in KEEP_NODE):
            return
        x, y = self.local(n.location)
        if self.inside(x, y):
            self.nodes.append({'id': n.id, 'xy': [round(x, 3), round(y, 3)], 'tags': dict(n.tags)})

    def way(self, w):
        t = w.tags
        if not ('highway' in t or any(k in t for k in KEEP_AREA)):
            return
        try:
            pts = [self.local(n.location) for n in w.nodes]
        except osmium.InvalidLocationError:  # a point outside the extract
            return
        if any(self.inside(x, y, 60) for x, y in pts):
            xy = [[round(x, 3), round(y, 3)] for x, y in pts]
            self.ways.append({'id': w.id, 'pts': xy, 'nodes': [n.ref for n in w.nodes], 'tags': dict(t)})


def main():
    p = argparse.ArgumentParser(description='streets and things of OpenStreetMap in a square')
    p.add_argument('pbf')
    p.add_argument('cx', type=float)
    p.add_argument('cy', type=float)
    p.add_argument('half', type=float, help='half the side of the square in metres')
    p.add_argument('out')
    a = p.parse_args()
    e = Extract(a.cx, a.cy, a.half)
    e.apply_file(a.pbf, locations=True, idx='flex_mem')
    write_json(a.out, {'center_utm': [a.cx, a.cy], 'half': a.half, 'ways': e.ways, 'nodes': e.nodes})
    print('ways', len(e.ways), 'nodes', len(e.nodes))
    print(Counter(w['tags'].get('highway', '-') for w in e.ways).most_common())
    print(Counter((k, v) for n in e.nodes for k, v in n['tags'].items() if k in KEEP_NODE).most_common(25))


if __name__ == '__main__':
    main()
