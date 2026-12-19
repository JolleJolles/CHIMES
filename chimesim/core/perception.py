"""Snapshot visual perception, independent of movement rules and Tk.

Integrate angular silhouettes with target-centred midpoint rays. Every target
gets a minimum sample count, so small/distant bodies do not disappear between
fixed retinal bins. Occlusion is approximate and converges with resolution;
ray/body intersections and wall-grid traversal are geometric, not pixel tests.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.spatial import Delaunay, QhullError
from chimesim.core.agents import body_geometry, body_size


@dataclass
class Perception:
    """Directed observer-row / target-column arrays; angular values are radians."""
    ids: np.ndarray
    distance: np.ndarray
    angular_extent: np.ndarray
    in_fov_angle: np.ndarray
    visible_angle: np.ndarray
    visible_fraction: np.ndarray

    @property
    def visible(self):
        return self.visible_angle > 0


def _cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def _intersections(directions, centres, headings, sizes, styles):
    """Ray entry distances for circular or triangular bodies relative to the eye."""
    result = np.full((len(directions), len(centres)), np.inf)
    circles = np.flatnonzero(styles == 'Circle with tail')
    if len(circles):
        centre, radius = centres[circles], sizes[circles] / 3
        projection = directions @ centre.T
        discriminant = projection ** 2 - (np.sum(centre ** 2, axis=1) - radius ** 2)
        root = np.sqrt(np.maximum(0., discriminant))
        entry = np.maximum(0., projection - root)
        result[:, circles] = np.where((discriminant >= 0) & (projection + root >= 0), entry, np.inf)
    triangles = np.flatnonzero(styles == 'Triangle')
    if len(triangles):
        vertices = np.array([body_geometry(*centres[j], headings[j], sizes[j])['polygon']
                             for j in triangles]).reshape(-1, 3, 2)
        ends = np.roll(vertices, -1, axis=1)
        edges = ends - vertices
        denominator = _cross(directions[:, None, None, :], edges[None, :, :, :])
        safe = np.where(np.abs(denominator) > 1e-14, denominator, 1.)
        t = _cross(vertices, edges)[None, :, :] / safe
        u = _cross(vertices[None, :, :, :], directions[:, None, None, :]) / safe
        valid = (np.abs(denominator) > 1e-14) & (t >= 0) & (u >= -1e-12) & (u <= 1 + 1e-12)
        entry = np.min(np.where(valid, t, np.inf), axis=2)
        side = _cross(edges, -vertices)
        inside = (side >= -1e-12).all(axis=1) | (side <= 1e-12).all(axis=1)
        entry[:, inside] = 0.
        result[:, triangles] = entry
    return result


def perceive(agents, environment=None, *, body_style='Triangle', fov_deg=270.,
             max_distance=None, samples_per_body=32, angular_resolution_deg=.5,
             agent_occlusion=True):
    """Measure body visibility without changing agents or their interactions.

    body_style is a shared style or one style per agent. Physical size comes
    from body_size(agent.type); visual display scaling and decorative tails are ignored.
    fov_deg may be scalar or one value per observer. max_distance is a nonnegative scalar or per-observer
    centre-distance cutoff (None = unlimited). None environment means ordinary,
    nonperiodic space; an explicit periodic environment uses minimum-image bodies
    and shortest paths. Only one nearest image per target is considered.

    visible_fraction = visible_angle / full angular_extent, including loss to
    FOV, walls and nearer bodies. Angular extent is apparent angular width, not
    body surface area. Diagonal entries are zero (distance diagonal is zero).
    Equal-depth overlapping silhouettes do not occlude one another; overlapping
    bodies/eyes are a degenerate scene, not a collision model.
    """
    n = len(agents)
    if isinstance(samples_per_body, bool) or not isinstance(samples_per_body, int) or samples_per_body < 2:
        raise ValueError('samples_per_body must be an integer >= 2')
    if not np.isfinite(angular_resolution_deg) or angular_resolution_deg <= 0:
        raise ValueError('angular_resolution_deg must be positive and finite')
    ranges = None if max_distance is None else np.broadcast_to(np.asarray(max_distance, dtype=float), (n,))
    if ranges is not None and (not np.isfinite(ranges).all() or (ranges < 0).any()):
        raise ValueError('max_distance must be nonnegative and finite or None')
    fov = np.broadcast_to(np.asarray(fov_deg, dtype=float), (n,))
    if not np.isfinite(fov).all() or np.any((fov < 0) | (fov > 360)):
        raise ValueError('fov_deg must be between 0 and 360')
    styles = np.broadcast_to(np.asarray(body_style), (n,))
    if not np.isin(styles, ['Triangle', 'Circle with tail']).all():
        raise ValueError('Unknown body style')
    positions = np.array([[a.x, a.y] for a in agents], dtype=float).reshape(n, 2)
    sizes = np.array([body_size(a.type) for a in agents], dtype=float)
    headings = np.array([math.atan2(a.dy, a.dx) if math.hypot(a.dx, a.dy) > 1e-10 else a.heading for a in agents])
    if not np.isfinite(positions).all() or not np.isfinite(headings).all() or not np.isfinite(sizes).all() or (sizes <= 0).any():
        raise ValueError('Positions/headings must be finite and body sizes positive and finite')
    ids = np.array([a.unique_id for a in agents])
    distance, extent, in_fov, visible = [np.zeros((n, n)) for _ in range(4)]
    periodic = environment is not None and not environment.bounded
    arena = np.array([environment.width, environment.height]) if periodic else None
    resolution = np.deg2rad(angular_resolution_deg)
    for observer in range(n):
        offsets = positions - positions[observer]
        if periodic:
            offsets -= np.round(offsets / arena) * arena
        dist = np.linalg.norm(offsets, axis=1)
        distance[observer] = dist
        targets = np.flatnonzero((np.arange(n) != observer) &
                                (True if max_distance is None else (ranges[observer] > 0) & (dist <= ranges[observer])))
        ray_angles, ray_weights, ray_targets = [], [], []
        for local, target in enumerate(targets):
            c, size = offsets[target], sizes[target]
            bearing = math.atan2(c[1], c[0])
            if styles[target] == 'Circle with tail':
                half = math.asin(min(1., size / 3 / max(dist[target], 1e-30)))
                low, high = (-math.pi, math.pi) if dist[target] <= size / 3 else (bearing - half, bearing + half)
            else:
                polygon = np.array(body_geometry(*c, headings[target], size)['polygon']).reshape(3, 2)
                edges = np.roll(polygon, -1, axis=0) - polygon
                side = _cross(edges, -polygon)
                if (side >= -1e-12).all() or (side <= 1e-12).all():
                    low, high = -math.pi, math.pi
                else:
                    angles = np.arctan2(polygon[:, 1], polygon[:, 0])
                    angles = bearing + (angles - bearing + math.pi) % (2 * math.pi) - math.pi
                    low, high = angles.min(), angles.max()
            width = high - low
            extent[observer, target] = width
            if width <= 0 or fov[observer] == 0:
                continue
            # Clip the silhouette to FOV before sampling; this preserves narrow
            # visible slivers instead of losing them between full-body samples.
            half_fov = np.deg2rad(fov[observer]) / 2
            for turn in (-2 * math.pi, 0., 2 * math.pi):
                start = max(low, headings[observer] - half_fov + turn)
                stop = min(high, headings[observer] + half_fov + turn)
                if stop <= start:
                    continue
                angle = stop - start
                in_fov[observer, target] += angle
                count = max(samples_per_body, int(math.ceil(angle / resolution)))
                ray_angles.extend(start + (np.arange(count) + .5) * angle / count)
                ray_weights.extend([angle / count] * count)
                ray_targets.extend([local] * count)
        if not ray_angles:
            continue
        ray_angles, ray_weights, ray_targets = map(np.asarray, (ray_angles, ray_weights, ray_targets))
        # Bound temporary ray/body matrices, even for dense groups or fine sampling.
        for first in range(0, len(ray_angles), 256):
            angles = ray_angles[first:first + 256]
            directions = np.column_stack((np.cos(angles), np.sin(angles)))
            owner = ray_targets[first:first + 256]
            hits = _intersections(directions, offsets[targets], headings[targets], sizes[targets], styles[targets])
            own_hit = hits[np.arange(len(owner)), owner]
            keep = np.isfinite(own_hit)
            if agent_occlusion:
                keep &= own_hit <= hits.min(axis=1) + 1e-10
            if environment is not None and environment.has_mask and keep.any():
                selected = np.flatnonzero(keep)
                start = np.broadcast_to(positions[observer], (len(selected), 2))
                delta = directions[selected] * own_hit[selected, None]
                keep[selected] &= environment._trace(start, delta) == 1
            np.add.at(visible[observer], targets[owner[keep]], ray_weights[first:first + 256][keep])
    fraction = np.divide(visible, extent, out=np.zeros_like(visible), where=extent > 0)
    return Perception(ids, distance, extent, in_fov, visible, np.clip(fraction, 0., 1.))


def interaction_geometry(agents, pos, n_self, environment, width, height,
                         r_r_arr, r_o_arr, r_a_arr, fov_deg, repulsion_fov, detection_range):
    """Centre-distance, heading and visibility arrays used by movement rules.

    Focal agents occupy the first n_self rows of the shared snapshot. Minimum
    image distances are used in periodic arenas. Walls block sight lines.
    Body-occlusion perception is separately available through perceive().
    """
    # Pairwise distances and FOV mask
    diff    = pos[:n_self, None, :] - pos[None, :, :]   # (n_self, n_total, 2)
    bounded = environment is not None and environment.bounded
    if not bounded:
        diff[:, :, 0] -= np.round(diff[:, :, 0] / width)  * width
        diff[:, :, 1] -= np.round(diff[:, :, 1] / height) * height
    dists = np.hypot(diff[:, :, 0], diff[:, :, 1])      # (n_self, n_total)
    dists[np.arange(n_self), np.arange(n_self)] = np.inf

    headings_all = np.array([math.atan2(a.dy, a.dx) if math.hypot(a.dx, a.dy) > 1e-10
                             else a.heading for a in agents])
    headings = headings_all[:n_self]
    # Only pairs within any applicable zone can contribute to movement.
    # Preserve inclusive radius boundaries for Vicsek and exclusive caps.
    outer = np.maximum(np.maximum(r_r_arr, r_o_arr), r_a_arr)
    candidates = (dists <= outer[:, None]) & (dists < detection_range)
    # Full-circle perception needs no pairwise angles. For a smaller FOV,
    # compute the original angular expression only for eligible pairs.
    angles = None
    if 0 < fov_deg < 360 or 0 < repulsion_fov < 360:
        rows, cols = np.nonzero(candidates)
        angle_ij = np.arctan2(-diff[rows, cols, 1], -diff[rows, cols, 0])
        angles = np.abs((angle_ij - headings[rows] + np.pi) % (2 * np.pi) - np.pi)

    def visible(fov):
        if fov >= 360:
            return candidates.copy()
        mask = np.zeros_like(candidates)
        if fov > 0:
            mask[rows, cols] = angles <= np.deg2rad(fov) / 2
        return mask

    in_fov = visible(fov_deg)
    repulsion_visible = visible(repulsion_fov)
    if environment is not None:
        candidates = ((in_fov & (dists <= np.maximum(r_o_arr, r_a_arr)[:, None])) |
                      (repulsion_visible & (dists < r_r_arr[:, None])))
        los = environment.los_mask(pos[:n_self], pos, candidates=candidates)
        if los is not None:
            in_fov &= los
            repulsion_visible &= los

    return diff, dists, headings_all, headings, in_fov, repulsion_visible, bounded


def voronoi_neighbours(pos, n_self, periodic_size=None):
    """Identify first-shell Delaunay neighbours."""
    n_total = len(pos)
    # Two agents are mutual neighbours. Degenerate triangulations
    # use metric zones rather than silently losing every social interaction.
    voronoi_nb = np.ones((n_self, n_total), dtype=bool)
    if n_total >= 3:
        try:
            points = pos
            if periodic_size is not None:
                offsets = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if (x, y) != (0, 0)]
                points = np.concatenate([pos] + [pos + np.array(offset) * periodic_size
                                                  for offset in offsets])
            tri = Delaunay(points)
        except QhullError:
            return voronoi_nb
        voronoi_nb[:] = False
        # Each simplex contributes three undirected edges. Only rows of
        # focal agents in the central tile are needed; wrap neighbour IDs.
        edges = tri.simplices[:, [0, 0, 1, 1, 2, 2]]
        targets = tri.simplices[:, [1, 2, 0, 2, 0, 1]]
        focal = edges < n_self
        voronoi_nb[edges[focal], targets[focal] % n_total] = True

    return voronoi_nb
