"""Extract OSM features around a UTM point from a .pbf into JSON (UTM 30N / EPSG:25830 coords).

usage: extract_osm.py <pbf> <cx> <cy> <half> <out.json>
Keeps: highway ways (+ tags), highway nodes (crossings, signals, lamps...), natural=tree, amenity/street furniture
nodes, landuse/leisure/pedestrian areas.
"""

import sys, json, os
import osmium

sys.path.insert(0, os.path.dirname(__file__))
from utm import latlon_to_utm

pbf, cx, cy, half, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
x0, x1, y0, y1 = cx - half, cx + half, cy - half, cy + half

KEEP_NODE = {'highway', 'natural', 'amenity', 'barrier', 'traffic_sign', 'man_made', 'leisure', 'crossing'}
KEEP_AREA = {'landuse', 'leisure', 'amenity', 'area:highway', 'place'}


def inside(x, y, m=0):
    return x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m


class H(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.ways, self.nodes = [], []

    def node(self, n):
        if not n.tags or not any(k in n.tags for k in KEEP_NODE):
            return
        x, y = latlon_to_utm(n.location.lat, n.location.lon)
        if inside(x, y):
            self.nodes.append({'id': n.id, 'xy': [round(x - cx, 3), round(y - cy, 3)], 'tags': dict(n.tags)})

    def way(self, w):
        t = w.tags
        if not ('highway' in t or any(k in t for k in KEEP_AREA)):
            return
        pts, ids, hit = [], [], False
        try:
            for nd in w.nodes:
                x, y = latlon_to_utm(nd.location.lat, nd.location.lon)
                pts.append([round(x - cx, 3), round(y - cy, 3)])
                ids.append(nd.ref)
                hit = hit or inside(x, y, 60)
        except osmium.InvalidLocationError:
            return
        if hit:
            self.ways.append({'id': w.id, 'pts': pts, 'nodes': ids, 'tags': dict(t)})


h = H()
h.apply_file(pbf, locations=True, idx='flex_mem')
json.dump({'center_utm': [cx, cy], 'half': half, 'ways': h.ways, 'nodes': h.nodes}, open(out, 'w'))
from collections import Counter

print('ways', len(h.ways), 'nodes', len(h.nodes))
print(Counter(w['tags'].get('highway', '-') for w in h.ways).most_common())
print(Counter((k, v) for n in h.nodes for k, v in n['tags'].items() if k in KEEP_NODE).most_common(25))
