"""A grid over the plane that finds what is close to a point, for places with thousands of things in them."""

import collections, math


class Grid:
    def __init__(self, cell=8.0):
        self.cell, self.cells, self.n = cell, collections.defaultdict(list), 0

    def add(self, item, x0, y0, x1=None, y1=None):
        """item: anything, found by the box it is added with"""
        C = self.cell
        x1, y1 = x0 if x1 is None else x1, y0 if y1 is None else y1
        e = (self.n, item)
        self.n += 1
        for i in range(math.floor(x0 / C), math.floor(x1 / C) + 1):
            for j in range(math.floor(y0 / C), math.floor(y1 / C) + 1):
                self.cells[i, j].append(e)

    def at(self, x, y, reach=0.0):
        """the items whose box may be within reach of the point, in the order in which they were added"""
        return self.around(x - reach, y - reach, x + reach, y + reach)

    def around(self, x0, y0, x1, y1):
        C = self.cell
        a, b = math.floor(x0 / C), math.floor(y0 / C)
        c, d = math.floor(x1 / C), math.floor(y1 / C)
        if a == c and b == d:
            return [i for _, i in self.cells.get((a, b), ())]
        found = {n: e for i in range(a, c + 1) for j in range(b, d + 1) for n, e in self.cells.get((i, j), ())}
        return [found[n] for n in sorted(found)]
