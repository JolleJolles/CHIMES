"""Rasterise arena walls and identify enclosed regions in model coordinates.

Coordinates and stroke widths are fractions of arena size, so drawings resize
with the arena and can be saved directly in JSON settings.
"""
import copy
import numpy as np


def _stroke_points(shape):
    points = np.asarray(shape['points'], dtype=float)
    if len(points) >= 4:
        # Close hand-drawn loops whose ends fall within two brush widths.
        tolerance = max(shape.get('width', .01) * 2, .01)
        if np.linalg.norm(points[-1] - points[0]) <= tolerance:
            points = np.vstack((points, points[0]))
    return points


def rasterise(shapes, width, height, base=None):
    """Rasterise solid wall drawings without Pillow."""
    wall = np.zeros((height, width), dtype=bool) if base is None else base.copy()
    yy, xx = np.mgrid[:height, :width]
    x, y = (xx + .5) / width, (yy + .5) / height
    for shape in shapes:
        kind = shape['kind']
        if kind == 'Region':
            seed = np.asarray(shape.get('seed'), dtype=float)
            if seed.shape != (2,) or not np.isfinite(seed).all() or np.any(seed < 0) or np.any(seed > 1):
                raise ValueError('Invalid filled region seed')
            for x0, y0, x1, y1 in shape['rectangles']:
                if not all(np.isfinite([x0, y0, x1, y1])) or not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                    raise ValueError('Invalid filled region')
                wall[round(y0 * height):round(y1 * height), round(x0 * width):round(x1 * width)] = bool(shape['solid'])
            continue
        points = _stroke_points(shape) if kind == 'Brush' else np.asarray(shape['points'], dtype=float)
        stroke = float(shape.get('width', .01))
        if (kind not in {'Brush', 'Rectangle', 'Ellipse', 'Polygon'} or points.ndim != 2 or
                points.shape[1] != 2 or len(points) < (3 if kind == 'Polygon' else 2) or not np.isfinite(points).all() or
                np.any(points < 0) or np.any(points > 1) or not np.isfinite(stroke) or stroke <= 0):
            raise ValueError('Invalid wall drawing')
        if kind == 'Brush':
            # Work in grid coordinates; the minimum radius preserves thin strokes.
            radius = max(.75, stroke * min(width, height) / 2)
            for a, b in zip(points[:-1], points[1:]):
                a, b = a * [width, height], b * [width, height]
                delta = b - a
                t = np.clip(((xx + .5 - a[0]) * delta[0] + (yy + .5 - a[1]) * delta[1]) /
                            max(float(delta @ delta), 1e-20), 0, 1)
                wall |= (xx + .5 - a[0] - t * delta[0]) ** 2 + (yy + .5 - a[1] - t * delta[1]) ** 2 <= radius ** 2
        elif kind == 'Polygon':
            # Toggle inside/outside at each crossing of a horizontal ray.
            inside = np.zeros_like(wall)
            for (ax, ay), (bx, by) in zip(points, np.roll(points, -1, axis=0)):
                if ay != by:
                    crosses = (y > ay) != (y > by)
                    inside ^= crosses & (x < ax + (y - ay) * (bx - ax) / (by - ay))
            wall |= inside
        else:
            lo, hi = points.min(axis=0), points.max(axis=0)
            if kind == 'Rectangle':
                wall |= (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])
            else:
                centre = (lo + hi) / 2
                radius = np.maximum((hi - lo) / 2, [.5 / width, .5 / height])
                wall |= ((x - centre[0]) / radius[0]) ** 2 + ((y - centre[1]) / radius[1]) ** 2 <= 1
    return wall


def fill_region(environment, point):
    """Toggle an enclosed grid region; arena edges always stop the flood fill."""
    from scipy.ndimage import label
    wall = environment._wall
    height, width = wall.shape
    x = min(width - 1, max(0, int(point[0] * width)))
    y = min(height - 1, max(0, int(point[1] * height)))
    # Reuse the last painted region when toggling it, preserving its boundary
    # instead of merging the fill with the enclosing black brush strokes.
    for shape in reversed(environment.wall_shapes):
        if shape['kind'] == 'Region' and any(
                x0 <= (x + .5) / width < x1 and y0 <= (y + .5) / height < y1
                for x0, y0, x1, y1 in shape['rectangles']):
            return dict(kind='Region', rectangles=copy.deepcopy(shape['rectangles']),
                        seed=list(point), solid=not bool(wall[y, x]))
    components, _ = label(wall == wall[y, x])
    region = components == components[y, x]
    diff = np.diff(np.pad(region.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    rectangles = []
    for row in range(height):
        for left, right in zip(np.where(diff[row] == 1)[0], np.where(diff[row] == -1)[0]):
            rectangles.append([left / width, row / height, right / width, (row + 1) / height])
    return dict(kind='Region', rectangles=rectangles, seed=list(point), solid=not bool(wall[y, x]))
