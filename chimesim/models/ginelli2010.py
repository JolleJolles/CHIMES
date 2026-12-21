"""Ginelli & Chaté (2010), metric-free alignment with vectorial noise.

Equations 1–2, https://doi.org/10.1103/PhysRevLett.105.168103.
First-shell Voronoi neighbours contribute unit headings. Noise is a random
unit vector scaled by neighbour count and noise strength. The engine moves
agents along the newly calculated heading at constant speed.
"""
import numpy as np
from chimesim.models.vicsek1995 import alignment_sum


def ginelli2010(neighbours, headings, noise, rng):
    """Apply vectorial noise to the shared alignment sum."""
    soc = alignment_sum(neighbours, headings)
    angle = rng.uniform(-np.pi, np.pi, len(neighbours))
    amplitude = noise * soc["n_ori"]
    soc["des_x"] += amplitude * np.cos(angle)
    soc["des_y"] += amplitude * np.sin(angle)
    # Isolated agents use their own heading as the local reference.
    isolated = soc["n_ori"] == 0
    soc["des_x"][isolated] = np.cos(headings[:len(neighbours)][isolated])
    soc["des_y"][isolated] = np.sin(headings[:len(neighbours)][isolated])
    return soc
