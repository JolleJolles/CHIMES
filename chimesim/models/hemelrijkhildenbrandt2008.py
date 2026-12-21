"""Planar adaptation of Hemelrijk & Hildenbrandt (2008), equations 1–7.

https://doi.org/10.1111/j.1439-0310.2007.01459.x
Time step 0.05 s; one body length is 20 arena units. The paper does not
report numerical values for the two perception adaptation coefficients;
these are exposed as configurable parameters.
"""
import numpy as np

DT = .05
LENGTH_SCALE = 20.


def unit(vector):
    length = np.linalg.norm(vector, axis=1, keepdims=True)
    return np.divide(vector, length, out=np.zeros_like(vector), where=length > 0)


def hemelrijkhildenbrandt2008(vel, diff, dists, headings, visible, radius, traits, preferred_speed, rng):
    n = len(radius)
    forward = np.column_stack((np.cos(headings), np.sin(headings)))
    distance = dists / LENGTH_SCALE
    toward = -diff / LENGTH_SCALE
    bearing = np.arctan2(toward[:, :, 1], toward[:, :, 0])
    angle = np.abs((bearing - headings[:n, None] + np.pi) % (2 * np.pi) - np.pi)
    rr, ro, ra = (traits(key) / LENGTH_SCALE for key in ("r_r", "r_o", "r_a"))
    radius = np.clip(radius, rr, ra)
    eligible = visible & (distance < radius[:, None]) & (distance > 0)
    separation = eligible & (distance < rr[:, None]) & (angle <= np.deg2rad(150))
    alignment = eligible & (distance < ro[:, None]) & (angle <= np.deg2rad(150)) & (angle >= np.deg2rad(30))
    cohesion = eligible & (angle <= np.deg2rad(135))
    safe = np.where(np.isfinite(distance) & (distance > 0), distance, 1)
    away = -(toward / safe[:, :, None] ** 2 * separation[:, :, None]).sum(axis=1)
    align = alignment @ forward / np.maximum(alignment.sum(axis=1), 1)[:, None] - forward[:n]
    align[~alignment.any(axis=1)] = 0
    attract = (toward / safe[:, :, None] * cohesion[:, :, None]).sum(axis=1)
    force = (traits("separation_weight")[:, None] * unit(away)
             + traits("alignment_weight")[:, None] * unit(align)
             + traits("cohesion_weight")[:, None] * unit(attract))
    speed = np.linalg.norm(vel[:n], axis=1)
    force += ((preferred_speed - speed) / traits("hh_relaxation"))[:, None] * forward[:n]
    random_angle = rng.uniform(-np.pi, np.pi, n)
    force += traits("hh_noise")[:, None] * np.column_stack((np.cos(random_angle), np.sin(random_angle)))
    magnitude = np.linalg.norm(force, axis=1)
    force *= np.minimum(1, traits("hh_max_force") / np.maximum(magnitude, 1e-12))[:, None]
    velocity = vel[:n] + DT * force
    target_radius = ra - traits("hh_density_weight") * cohesion.sum(axis=1)
    gain = np.clip(DT * traits("hh_adaptation"), 0, 1)
    radius = np.clip((1 - gain) * radius + gain * target_radius, rr, ra)
    return velocity, radius


def initial_perception_radii(agents, maximum_radius):
    """Restore the adaptive perception state, or start at the configured maximum."""
    return np.array([a.adaptive_radius if a.adaptive_radius is not None
                     else maximum_radius[i] / LENGTH_SCALE for i, a in enumerate(agents)])
