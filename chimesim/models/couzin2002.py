"""Couzin et al. (2002), collective memory and spatial sorting.

Repulsion has priority (Eq. 1). Outside repulsion, disjoint orientation and
attraction zones contribute unit heading and position vectors (Eqs. 2–3).
Their sum determines the desired direction; a factor of one half when both
zones contain neighbours does not change its angle. The engine applies
heading noise, the turning limit and speed in a synchronous planar update.
Rows represent focal agents and columns represent potential neighbours.
Reference: https://doi.org/10.1006/jtbi.2002.3065
"""
import numpy as np


def couzin2002(vel, diff, dists, in_fov, n_self,
                  r_r_arr, r_o_arr, r_a_arr, headings_all=None, repulsion_visible=None, attraction_start=None):
    """Couzin 2002 zone-based social forces."""
    zor = (dists < r_r_arr[:, None]) & (in_fov if repulsion_visible is None else repulsion_visible)
    zoo = (dists >= r_r_arr[:, None]) & (dists < r_o_arr[:, None])  & in_fov
    inner = r_o_arr if attraction_start is None else np.maximum(r_r_arr, attraction_start)
    zoa = (dists >= inner[:, None]) & (dists < r_a_arr[:, None])  & in_fov

    return zonal_direction(vel, diff, dists, n_self, zor, zoo, zoa, headings_all)


def zonal_direction(vel, diff, dists, n_self, zor, zoo, zoa, headings_all=None):
    """Sum repulsion, alignment and attraction vectors for supplied zone masks.

    Repulsion takes precedence. Without social neighbours the current velocity
    determines the desired direction. The same calculation serves metric and
    Voronoi-filtered zones, preserving their distinct neighbour selection.
    """
    n_zor = zor.sum(axis=1)
    n_zoo = zoo.sum(axis=1)
    n_zoa = zoa.sum(axis=1)

    safe_d      = np.where((dists == 0) | np.isinf(dists), 1.0, dists)[:, :, None]
    unit_away   =  diff / safe_d
    unit_toward = -unit_away

    rep_x = (unit_away[:, :, 0]  * zor).sum(axis=1)
    rep_y = (unit_away[:, :, 1]  * zor).sum(axis=1)

    h_all = np.arctan2(vel[:, 1], vel[:, 0]) if headings_all is None else headings_all
    ori_x = (np.cos(h_all)[None, :] * zoo).sum(axis=1)
    ori_y = (np.sin(h_all)[None, :] * zoo).sum(axis=1)

    att_x = (unit_toward[:, :, 0] * zoa).sum(axis=1)
    att_y = (unit_toward[:, :, 1] * zoa).sum(axis=1)

    has_soc = (n_zoo > 0) | (n_zoa > 0)
    soc_x = np.where(n_zoo > 0, ori_x, 0.0) + np.where(n_zoa > 0, att_x, 0.0)
    soc_y = np.where(n_zoo > 0, ori_y, 0.0) + np.where(n_zoa > 0, att_y, 0.0)

    des_x = np.where(n_zor > 0, rep_x, np.where(has_soc, soc_x, vel[:n_self, 0]))
    des_y = np.where(n_zor > 0, rep_y, np.where(has_soc, soc_y, vel[:n_self, 1]))

    return dict(des_x=des_x, des_y=des_y,
                n_repulsion=n_zor, ori_mask=zoo, n_ori=n_zoo)
