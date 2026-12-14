#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
"""Attitude conversions: MRP to direction cosine matrix and back.

For one MRP set and for many; Schaub and Junkins, the forms Basilisk's
``MRP2C`` and ``C2MRP`` use. One copy of each, where three modules had
their own (audit 2026-12 CQ-12)."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np


def tilde(v: Sequence[float] | np.ndarray) -> np.ndarray:
    """The cross-product matrix of ``v``: ``tilde(v) @ w == cross(v, w)``."""
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def mrp_to_dcm(sigma: np.ndarray) -> np.ndarray:
    """``[BN]`` of each MRP set in ``sigma`` (n, 3) (Schaub & Junkins)."""
    sigma = np.asarray(sigma, dtype=float).reshape(-1, 3)
    s2 = np.einsum("ij,ij->i", sigma, sigma)
    skew = np.zeros((len(sigma), 3, 3))
    skew[:, 0, 1], skew[:, 0, 2], skew[:, 1, 2] = -sigma[:, 2], sigma[:, 1], -sigma[:, 0]
    skew[:, 1, 0], skew[:, 2, 0], skew[:, 2, 1] = sigma[:, 2], -sigma[:, 1], sigma[:, 0]
    square = skew @ skew
    return np.eye(3) + (8.0 * square - 4.0 * (1.0 - s2)[:, None, None] * skew) / ((1.0 + s2) ** 2)[:, None, None]


def mrp_to_dcm_one(sigma: Sequence[float]) -> np.ndarray:
    """The direction cosine matrix [BN] of the MRP ``sigma`` (Schaub and
    Junkins; Basilisk's ``MRP2C``)."""
    s = np.asarray(sigma, dtype=float)
    s2 = float(s @ s)
    t = tilde(s)
    return np.eye(3) + (8.0 * t @ t - 4.0 * (1.0 - s2) * t) / (1.0 + s2) ** 2


def dcm_to_mrp(dcm: np.ndarray) -> np.ndarray:
    """The MRP (|sigma| <= 1) of a direction cosine matrix, through the
    quaternion with the largest component (Sheppard's method)."""
    c = np.asarray(dcm, dtype=float)
    trace = float(np.trace(c))
    b = np.array([trace, c[0, 0], c[1, 1], c[2, 2]])
    k = int(np.argmax(b))
    if k == 0:
        b0 = 0.5 * math.sqrt(1.0 + trace)
        q = np.array([b0, (c[1, 2] - c[2, 1]) / (4.0 * b0), (c[2, 0] - c[0, 2]) / (4.0 * b0),
                      (c[0, 1] - c[1, 0]) / (4.0 * b0)])
    else:
        i = k - 1
        j, m = (i + 1) % 3, (i + 2) % 3
        bi = 0.5 * math.sqrt(1.0 + 2.0 * c[i, i] - trace)
        q = np.zeros(4)
        q[1 + i] = bi
        q[0] = (c[j, m] - c[m, j]) / (4.0 * bi)
        q[1 + j] = (c[i, j] + c[j, i]) / (4.0 * bi)
        q[1 + m] = (c[m, i] + c[i, m]) / (4.0 * bi)
    if q[0] < 0.0:
        q = -q
    return q[1:] / (1.0 + q[0])
