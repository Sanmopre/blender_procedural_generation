"""Height of the ground, for prep.py (where the doors of a building go) and prep_site.py (the streets): both must read the same."""

import math

import numpy as np


def sampler(osm, dem, centre, box, area=None):
    """function (x, y) -> metres, local coordinates. osm: the street file, whose "relief" replaces the height model in invented
    places, and whose "blend_border" leads the smooth ground over to the measured one along the edge of the box, or of the area
    in it that is built (a shapely polygon), where that is no rectangle"""
    relief = osm.get('relief')
    X0, Y0, X1, Y1 = box
    CX, CY = centre
    if relief:
        win = np.array(relief['h'])

        def at(lx, ly):
            fc, fr = (lx - relief['x0']) / relief['step'], (ly - relief['y0']) / relief['step']
            i0, j0 = min(max(int(fr), 0), win.shape[0] - 2), min(max(int(fc), 0), win.shape[1] - 2)
            a, b = fr - i0, fc - j0
            return float(
                win[i0, j0] * (1 - a) * (1 - b)
                + win[i0, j0 + 1] * (1 - a) * b
                + win[i0 + 1, j0] * a * (1 - b)
                + win[i0 + 1, j0 + 1] * a * b
            )

        return at
    import tifffile
    from scipy import ndimage

    with tifffile.TiffFile(dem) as tf:
        pg = tf.pages[0]
        tags = {t.name: t.value for t in pg.tags.values()}
        sx, sy = tags['ModelPixelScaleTag'][:2]
        tx, ty = tags['ModelTiepointTag'][3:5]
        nodata = float(tags.get('GDAL_NODATA', -9999))
        whole = pg.asarray().astype(np.float64)
    # crop to the work area (+ blur margin)
    c0 = int((CX + X0 - 60 - tx) / sx)
    c1 = int((CX + X1 + 60 - tx) / sx) + 1
    r0 = int((ty - (CY + Y1 + 60)) / sy)
    r1 = int((ty - (CY + Y0 - 60)) / sy) + 1
    rough = whole[r0:r1, c0:c1].copy()
    rough[rough <= nodata + 1] = np.nan
    if np.isnan(rough).any():
        rough[np.isnan(rough)] = np.nanmedian(rough)
    # MDT05 has 1-2 m steps between neighbouring cells around buildings: median + gaussian (~10 m)
    smooth = ndimage.gaussian_filter(ndimage.median_filter(rough, size=3), sigma=1.6)

    def read(win, lx, ly):
        """bilinear sample at local coords (pixel-is-area)"""
        fc = (CX + lx - tx) / sx - 0.5 - c0
        fr = (ty - CY - ly) / sy - 0.5 - r0
        i0, j0 = int(math.floor(fr)), int(math.floor(fc))
        a, b = fr - i0, fc - j0
        i0 = min(max(i0, 0), win.shape[0] - 2)
        j0 = min(max(j0, 0), win.shape[1] - 2)
        return float(
            win[i0, j0] * (1 - a) * (1 - b)
            + win[i0, j0 + 1] * (1 - a) * b
            + win[i0 + 1, j0] * a * (1 - b)
            + win[i0 + 1, j0 + 1] * a * b
        )

    border = osm.get('blend_border')
    if not border:
        return lambda lx, ly: read(smooth, lx, ly)

    if area is not None:
        from shapely.geometry import Point
        from shapely.prepared import prep

        inner, inside, edge = prep(area.buffer(-border, join_style='mitre')), prep(area), area.boundary

        def depth(lx, ly):
            p = Point(lx, ly)
            return border if inner.contains(p) else edge.distance(p) if inside.contains(p) else 0.0
    else:

        def depth(lx, ly):
            return min(lx - X0, X1 - lx, ly - Y0, Y1 - ly)

    def at(lx, ly):
        k = depth(lx, ly) / border
        k = min(max(k, 0.0), 1.0)
        k = k * k * (3 - 2 * k)
        z = read(smooth, lx, ly) if k > 0 else 0.0
        return z * k + read(rough, lx, ly) * (1 - k) if k < 1 else z

    return at
