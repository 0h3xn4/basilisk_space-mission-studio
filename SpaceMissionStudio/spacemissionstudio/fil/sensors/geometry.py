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
"""The geometry the bench's kits share (slices FIL-32 and FIL-33)."""

from __future__ import annotations

import math

import numpy as np

ORBIT_RADIUS_M = 7.0e6  # [m] the bench's body sits on the inertial x axis this far out
SUN_DISTANCE_M = 1.496e11  # [m] the Sun's distance from it

def angle_deg(a, b) -> float:
    """[deg] The angle between two vectors; 180 when one is zero."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    if not (na > 0.0 and nb > 0.0) or not (math.isfinite(na) and math.isfinite(nb)):
        return 180.0
    return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (na * nb)))))
