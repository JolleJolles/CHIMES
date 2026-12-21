"""Simplified planar Boids steering, inspired by Reynolds (1987).

Separation uses inverse squared distance, alignment matches neighbouring
velocities, and cohesion moves towards their centroid. The fixed gains match
the documented GeoPatternLab reference adaptation; see docs/models.md. The
engine subsequently applies the configured minimum and maximum speed.
Concept: https://doi.org/10.1145/37401.37406
Numerical reference: https://geopatternlab.com/assets/Flocking-BjiUDGEy.js
"""
import numpy as np


def boids(vel, diff, dists, in_fov, n_self, r_a_arr, cohesion_weight, alignment_weight, separation_weight):
    """Combine the three steering forces in a single velocity update."""
    # GeoPatternLab Flocking-BjiUDGEy.js, pointer off, one update.
    # Preserve its fixed gains and distance-dependent separation;
    # Do not normalise away the distance-dependent force magnitude.
    neighbours = (dists > 0) & (dists < r_a_arr[:, None]) & in_fov
    neighbour_count = neighbours.sum(axis=1)
    counts = np.maximum(neighbour_count, 1)[:, None]
    offset = -np.column_stack(((diff[:, :, 0] * neighbours).sum(axis=1),
                               (diff[:, :, 1] * neighbours).sum(axis=1))) / counts
    matching = neighbours @ vel / counts - vel[:n_self]
    safe_squared = np.where(neighbours, dists ** 2, 1.)
    away = np.column_stack(((diff[:, :, 0] / safe_squared * neighbours).sum(axis=1),
                            (diff[:, :, 1] / safe_squared * neighbours).sum(axis=1)))
    acceleration = (.008 * cohesion_weight[:, None] * offset
                    + .05 * alignment_weight[:, None] * matching
                    + 12. * separation_weight[:, None] * away)
    acceleration[neighbour_count == 0] = 0.
    steered_velocity = vel[:n_self] + acceleration
    soc = dict(des_x=steered_velocity[:, 0], des_y=steered_velocity[:, 1],
               n_repulsion=neighbour_count, ori_mask=neighbours,
               n_ori=neighbour_count)
    return soc, steered_velocity
