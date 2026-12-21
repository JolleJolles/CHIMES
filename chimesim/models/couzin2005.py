"""Couzin et al. (2005), effective leadership and decision-making.

The social direction follows Eqs. 1–2. The
alignment and attraction zones have identical outer and inner radii, and the
alignment sum includes the focal agent. Informed agents combine the unit social direction with a weighted
preferred direction (Eq. 3). A zero weight gives uninformed behaviour.
Reference: https://doi.org/10.1038/nature03236
"""
import numpy as np
from chimesim.models.couzin2002 import couzin2002


def couzin2005(vel, diff, dists, in_fov, n_self, r_r_arr, r_a_arr,
               headings_all, headings, repulsion_visible, preferred_direction, information_weight):
    """Shared alignment/attraction zone with the focal heading included."""
    soc = couzin2002(vel, diff, dists, in_fov, n_self, r_r_arr, r_a_arr, r_a_arr,
                        headings_all, repulsion_visible, attraction_start=r_r_arr)
    # Equation 2 includes the focal heading in the alignment sum.
    use = (soc["n_repulsion"] == 0) & soc["ori_mask"].any(axis=1)
    soc["des_x"] = np.where(use, soc["des_x"] + np.cos(headings), soc["des_x"])
    soc["des_y"] = np.where(use, soc["des_y"] + np.sin(headings), soc["des_y"])
    # Equation 3: normalise social direction before adding directional information.
    informed = information_weight > 0
    if informed.any():
        x, y = soc["des_x"], soc["des_y"]
        length = np.hypot(x, y)
        social_x = np.divide(x, length, out=np.cos(headings), where=length > 1e-10)
        social_y = np.divide(y, length, out=np.sin(headings), where=length > 1e-10)
        combined_x = social_x + information_weight * np.cos(preferred_direction)
        combined_y = social_y + information_weight * np.sin(preferred_direction)
        combined_length = np.hypot(combined_x, combined_y)
        # A cancelled direction retains the current heading, as for zero social vectors.
        soc["des_x"] = np.where(informed, np.divide(combined_x, combined_length,
                                out=np.cos(headings), where=combined_length > 1e-10), x)
        soc["des_y"] = np.where(informed, np.divide(combined_y, combined_length,
                                out=np.sin(headings), where=combined_length > 1e-10), y)
    return soc
