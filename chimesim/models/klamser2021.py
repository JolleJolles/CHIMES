"""Variable-speed collective movement of Klamser et al. (2021).

Equations 8–11, https://doi.org/10.3389/fphy.2021.715996.
Euler–Maruyama integration uses 0.05 reference time units per step and
20 arena pixels per reference length unit. Their product is one, so
reference velocities are numerically equal to pixels per step.
"""
import numpy as np
from chimesim.core.perception import voronoi_neighbours

DT = 0.05
LENGTH_SCALE = 20.0


def klamser2021(pos, vel, headings, n_self, preferred_speed, traits, rng,
                periodic_size=None, visible=None, external_force=None):
    """Update heading and speed from the same snapshot of social forces."""
    displacement = pos[None, :, :] - pos[:n_self, None, :]
    if periodic_size is not None:
        displacement -= np.round(displacement / periodic_size) * periodic_size
    distance = np.linalg.norm(displacement, axis=2)
    neighbours = voronoi_neighbours(pos, n_self, periodic_size) & (distance > 0)
    if visible is not None:
        neighbours &= visible
    count = np.maximum(neighbours.sum(axis=1), 1)
    direction = np.divide(displacement, distance[:, :, None],
                          out=np.zeros_like(displacement), where=distance[:, :, None] > 0)
    spacing = np.tanh(traits("distance_slope")[:, None] *
                      (distance / LENGTH_SCALE - traits("klamser_spacing")[:, None]))
    distance_force = (direction * (spacing * neighbours)[:, :, None]).sum(axis=1) / count[:, None]
    alignment_force = (neighbours @ vel - neighbours.sum(axis=1)[:, None] * vel[:n_self]) / count[:, None]
    force = traits("force_alignment")[:, None] * alignment_force + traits("force_distance")[:, None] * distance_force
    if external_force is not None:
        force += external_force
    forward = np.column_stack((np.cos(headings), np.sin(headings)))
    sideways = np.column_stack((-forward[:, 1], forward[:, 0]))
    speed = np.linalg.norm(vel[:n_self], axis=1)
    new_speed = speed + DT * (traits("klamser_relaxation") * (preferred_speed - speed)
                              + (force * forward).sum(axis=1))
    new_speed += np.sqrt(2 * DT * traits("speed_diffusion")) * rng.normal(size=n_self)
    turn = DT * (force * sideways).sum(axis=1)
    turn += np.sqrt(2 * DT * traits("angular_diffusion")) * rng.normal(size=n_self)
    new_heading = headings + turn / np.maximum(speed + traits("turn_friction"), 1e-10)
    new_speed = np.maximum(new_speed, 0)
    return new_speed[:, None] * np.column_stack((np.cos(new_heading), np.sin(new_heading))), new_heading
