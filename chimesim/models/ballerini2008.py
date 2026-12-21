"""Ballerini et al. (2008), Figure 4 flocking simulation.

https://doi.org/10.1073/pnas.0711437105
The published planar model averages heading angles including the focal
individual, then advances along the new heading at constant speed.
Angles are unwrapped relative to the focal heading before averaging.
The optional predator term uses the transverse projection of the
inverse-distance repulsion described in the figure caption.
"""
import numpy as np


def ballerini2008(neighbours, headings, weights=None):
    """Return the heading average including the focal individual."""
    n = len(neighbours)
    relative = (headings[None, :] - headings[:n, None] + np.pi) % (2 * np.pi) - np.pi
    weighted = neighbours if weights is None else neighbours * weights
    heading = headings[:n] + (weighted * relative).sum(axis=1) / (1 + weighted.sum(axis=1))
    return heading


def predator_turn(positions, headings, predators, strength, length_scale=100.):
    """Figure 4 predator contribution, converted from arena to reference units."""
    if not predators:
        return np.zeros(len(positions))
    offset = (positions[:, None, :] - np.array([[p.x, p.y] for p in predators])[None, :, :]) / length_scale
    distance_squared = (offset ** 2).sum(axis=2)
    transverse = np.column_stack((-np.sin(headings), np.cos(headings)))
    projection = (offset * transverse[:, None, :]).sum(axis=2)
    return strength * np.divide(projection, distance_squared, out=np.zeros_like(projection),
                                where=distance_squared > 1e-12).sum(axis=1)


def update_velocity(positions, headings_all, headings, neighbours, distances,
                    selection, weighted, preferred_speed, predators, predator_strength):
    """Apply the reference heading rule, optional S6 weights and predator turn."""
    weights = None
    if weighted:
        if selection == "nearest":
            ranks = np.argsort(np.argsort(distances, axis=1), axis=1) + 1
            weights = 1. / (1 + ranks)
        else:
            weights = 1. / (1 + distances / 100.)
    heading = ballerini2008(neighbours, headings_all, weights)
    heading += predator_turn(positions, headings, predators, predator_strength)
    return preferred_speed[:, None] * np.column_stack((np.cos(heading), np.sin(heading)))
