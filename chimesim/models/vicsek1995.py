"""Vicsek et al. (1995), planar fixed-speed alignment model.

Each agent aligns to the circular mean of neighbouring headings, including its
own. The engine adds uniform angular noise and moves on the old heading.
Equation 2 determines heading; Eq. 1 advances position with the previous
heading. Noise has full width eta. Reference: https://doi.org/10.1103/PhysRevLett.75.1226
See docs/models.md for assumptions and extensions.
"""
import numpy as np


def vicsek(dists, r_a_arr, in_fov, n_self, headings_all):
    """Calculate the summed heading vectors inside the interaction radius."""
    neighbours = (dists <= r_a_arr[:, None]) & in_fov
    neighbours[np.arange(n_self), np.arange(n_self)] = True
    return alignment_sum(neighbours, headings_all)


def alignment_sum(neighbours, headings_all):
    """Sum heading vectors for a supplied neighbourhood."""
    n_self = len(neighbours)
    soc = dict(des_x=neighbours @ np.cos(headings_all), des_y=neighbours @ np.sin(headings_all),
               n_repulsion=np.zeros(n_self), ori_mask=neighbours, n_ori=neighbours.sum(axis=1))
    return soc
