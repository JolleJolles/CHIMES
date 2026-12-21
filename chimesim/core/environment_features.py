"""Accessible zones, environmental gradients and finite resource locations.

Geometry uses normalised arena coordinates; distances use model units. Zones
modify effective traits at the starting position of each timestep. Resources
are stationary environmental targets with independent remaining quantities.
"""
import copy
import math
import numpy as np
from scipy.ndimage import distance_transform_edt
from chimesim.core.walls import rasterise

ZONE_TRAITS = {"speed_scale": "Speed", "noise": "Heading noise", "max_turn": "Maximum turn",
               "r_r": "Repulsion radius", "r_o": "Alignment radius", "r_a": "Attraction / interaction radius",
               "separation_weight": "Boids separation", "alignment_weight": "Boids alignment",
               "cohesion_weight": "Boids cohesion"}


def validate_features(zones, resources):
    """Validate and copy environment configuration before installing it."""
    zones, resources = copy.deepcopy(zones), copy.deepcopy(resources)
    if not isinstance(zones, list) or not isinstance(resources, list):
        raise ValueError("Zones and resources must be lists")
    for zone in zones:
        if not isinstance(zone, dict) or set(zone) - {"shapes", "multipliers", "radius", "strength", "gradient_radius", "gradient", "flip", "show_edges"}:
            raise ValueError("Invalid zone configuration")
        zone.setdefault("shapes", [])
        zone.setdefault("multipliers", {})
        zone.setdefault("radius", 100.)
        zone.setdefault("gradient_radius", zone["radius"])
        zone.setdefault("strength", 0.)
        zone.setdefault("gradient", False)
        zone.setdefault("flip", False)
        zone.setdefault("show_edges", True)
        if not isinstance(zone["multipliers"], dict):
            raise ValueError("Zone multipliers must be an object")
        if set(zone["multipliers"]) - ZONE_TRAITS.keys():
            raise ValueError("Unknown zone multiplier")
        if any(not math.isfinite(v) or v < 0 for v in zone["multipliers"].values()):
            raise ValueError("Zone multipliers must be finite and nonnegative")
        if any(not math.isfinite(zone[key]) or zone[key] < 0 for key in ("radius", "gradient_radius")) or not math.isfinite(zone["strength"]):
            raise ValueError("Invalid zone radius or strength")
        if not all(isinstance(zone[key], bool) for key in ("gradient", "flip", "show_edges")):
            raise ValueError("Gradient and flip must be boolean")
        if not isinstance(zone["shapes"], list) or any(not isinstance(shape, dict) or shape.get("kind") not in {"Brush", "Rectangle", "Ellipse", "Polygon"} for shape in zone["shapes"]):
            raise ValueError("Zones require drawable shapes")
        rasterise(zone["shapes"], 16, 16)
    for resource in resources:
        if not isinstance(resource, dict) or set(resource) - {"position", "radius", "strength", "quantity", "consume_radius", "consumption", "replenishment", "types"}:
            raise ValueError("Invalid resource configuration")
        point = np.asarray(resource.get("position"), dtype=float)
        if point.shape != (2,) or not np.isfinite(point).all() or np.any(point < 0) or np.any(point > 1):
            raise ValueError("Resource position must contain two coordinates between 0 and 1")
        for key, default in (("radius", 100.), ("strength", 0.), ("quantity", 0.), ("consume_radius", 10.), ("consumption", 1.), ("replenishment", 0.)):
            value = resource.setdefault(key, default)
            if not math.isfinite(value) or (key != "strength" and value < 0):
                raise ValueError(f"Invalid resource {key}")
        types = resource.setdefault("types", [])
        if not isinstance(types, list) or any(not isinstance(t, str) for t in types):
            raise ValueError("Resource types must be a list of agent names")
    return zones, resources


def distance_steering(positions, targets, radius, strength, periodic_size=None):
    """Linear distance-dependent signed force towards/away from target points.

    Positive strength repels; negative attracts. Each target contributes
    independently. Coincident points have no directional force.
    """
    positions = np.asarray(positions, dtype=float)
    targets = np.asarray(targets, dtype=float).reshape(-1, 2)
    delta = positions[:, None, :] - targets[None, :, :]
    if periodic_size is not None:
        delta -= np.round(delta / periodic_size) * periodic_size
    distance = np.linalg.norm(delta, axis=2)
    if radius <= 0 or strength == 0:
        return np.zeros_like(positions)
    unit = np.divide(delta, distance[..., None], out=np.zeros_like(delta), where=distance[..., None] > 0)
    return (unit * (strength * np.maximum(0., 1 - distance / radius))[..., None]).sum(axis=1)


class EnvironmentFeatures:
    """Cached zone fields and resource quantities for one arena."""

    def __init__(self, environment, zones=(), resources=()):
        self.environment = environment
        self.zones, self.resources = validate_features(list(zones), list(resources))
        self.remaining = np.array([r['quantity'] for r in self.resources], dtype=float)
        self.fields = []
        self.rebuild()

    def rebuild(self):
        env = self.environment
        spacing = (env.height / env._gh, env.width / env._gw)
        self.fields = []
        self.weights = []
        for zone in self.zones:
            inside = rasterise(zone['shapes'], env._gw, env._gh)
            if not inside.any() or inside.all():
                distance = np.full(inside.shape, np.inf)
                normals = np.zeros((*inside.shape, 2))
            else:
                # Tile periodic geometry so distances cross arena seams.
                grid = inside if env.bounded else np.tile(inside, (3, 3))
                outside_distance, nearest_inside = distance_transform_edt(~grid, sampling=spacing, return_indices=True)
                inside_distance, nearest_outside = distance_transform_edt(grid, sampling=spacing, return_indices=True)
                signed = outside_distance - inside_distance
                rows, cols = np.indices(grid.shape)
                # Direct vectors to the nearest opposite region avoid zero
                # gradients at symmetric centres and medial-axis junctions.
                gx = np.where(grid, nearest_outside[1] - cols, cols - nearest_inside[1]) * spacing[1]
                gy = np.where(grid, nearest_outside[0] - rows, rows - nearest_inside[0]) * spacing[0]
                normals = np.stack((gx, gy), axis=-1)
                length = np.linalg.norm(normals, axis=-1, keepdims=True)
                normals = np.divide(normals, length, out=np.zeros_like(normals), where=length > 0)
                distance = np.maximum(0., np.abs(signed) - min(spacing) / 2)
                if not env.bounded:
                    distance = distance[env._gh:2*env._gh, env._gw:2*env._gw]
                    normals = normals[env._gh:2*env._gh, env._gw:2*env._gw]
            self.fields.append((inside, distance, normals))
            radius = zone["gradient_radius"]
            weight = inside.astype(float)
            if zone["gradient"] and inside.any():
                # The entire drawn habitat has full influence. Only the
                # exterior fades with distance from its nearest boundary.
                if radius > 0:
                    weight = np.where(inside, 1., np.maximum(0., 1 - distance / radius))
                if zone["flip"]:
                    weight = 1 - weight
            self.weights.append(weight)

    def indices(self, positions):
        env = self.environment
        return (np.clip((positions[:, 1] / env.height * env._gh).astype(int), 0, env._gh-1),
                np.clip((positions[:, 0] / env.width * env._gw).astype(int), 0, env._gw-1))

    def weight(self, index):
        return self.weights[index]


    def multipliers(self, positions):
        indices = self.indices(positions)
        values = {}
        for i, zone in enumerate(self.zones):
            if not zone['multipliers']:
                continue
            weight = self.weight(i)[indices]
            for key, multiplier in zone['multipliers'].items():
                if multiplier == 1:
                    continue
                values[key] = values.get(key, 1.) * (1 + weight * (multiplier - 1))
        return values

    def force(self, positions, type_name, *, skip_attraction=False):
        env = self.environment
        result = np.zeros_like(positions)
        for i, zone in enumerate(self.zones):
            if not zone['strength'] or not zone['radius']:
                continue
            inside, distance, normals = self.fields[i]
            indices = self.indices(positions)
            # Attraction seeks the accessible region; once inside, the
            # target has been reached. Repulsion drives agents out of the
            # entire region, even deep inside its boundary.
            weight = np.maximum(0., 1 - distance[indices] / zone['radius'])
            weight = np.where(inside[indices], float(zone['strength'] > 0), weight)
            result += normals[indices] * (zone['strength'] * weight)[:, None]
        periodic = None if env.bounded else np.array([env.width, env.height])
        for i, resource in enumerate(self.resources):
            if skip_attraction and resource["strength"] < 0:
                continue
            if resource['quantity'] > 0 and self.remaining[i] <= 0:
                continue
            if resource['types'] and type_name not in resource['types']:
                continue
            target = np.asarray(resource['position']) * [env.width, env.height]
            force = distance_steering(positions, [target], resource['radius'], resource['strength'], periodic)
            if env.has_mask:
                visible = env.los_mask(positions, target[None,:])
                force *= visible[:, :1]
            result += force
        return result

    def resource_direction(self, positions, type_name, preferred):
        """Use the nearest available attractive resource within its response radius."""
        env = self.environment
        best = np.full(len(positions), np.inf)
        direction = preferred.copy()
        for i, resource in enumerate(self.resources):
            if resource['strength'] >= 0 or (resource['quantity'] and self.remaining[i] <= 0):
                continue
            if resource['types'] and type_name not in resource['types']:
                continue
            target = np.asarray(resource['position']) * [env.width, env.height]
            delta = target - positions
            if not env.bounded:
                size = np.array([env.width, env.height])
                delta -= np.round(delta / size) * size
            distance = np.linalg.norm(delta, axis=1)
            use = (distance > 0) & (distance < resource['radius']) & (distance < best)
            if env.has_mask:
                use &= env.los_mask(positions, target[None,:])[:,0]
            direction[use] = np.arctan2(delta[use, 1], delta[use, 0])
            best[use] = distance[use]
        return direction

    def consume(self, agents):
        env = self.environment
        for i, resource in enumerate(self.resources):
            capacity = resource['quantity']
            if not capacity:
                continue
            target = np.asarray(resource['position']) * [env.width, env.height]
            positions = np.array([[a.x, a.y] for a in agents if not resource['types'] or a.type.name in resource['types']]).reshape(-1, 2)
            delta = positions - target
            if not env.bounded:
                size = np.array([env.width, env.height])
                delta -= np.round(delta / size) * size
            near = np.linalg.norm(delta, axis=1) <= resource['consume_radius']
            if env.has_mask and near.any():
                near &= env.los_mask(positions, target[None,:])[:,0]
            count = np.count_nonzero(near)
            self.remaining[i] = min(capacity, max(0., self.remaining[i] - count * resource['consumption']) + resource['replenishment'])
