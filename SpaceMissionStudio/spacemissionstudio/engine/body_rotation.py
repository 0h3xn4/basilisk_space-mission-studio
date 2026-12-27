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
#

"""How a run's central body lies and turns, for the 3D view (42 review
I42-47, decision VW-13): the IAU rotation models of SPICE's ``pck00010``
(Archinal et al. 2011), evaluated without SPICE. A live run uses SPICE in
its own thread, and SPICE serves one thread only.

``[PN] = R3(W) R1(90 deg - dec) R3(90 deg + ra)`` (NAIF, "PCK Required
Reading"), with the pole's right ascension and declination and the prime
meridian W as polynomials in time plus the nutation and libration terms of
the body's system.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path

import numpy as np

from .body_frames import POLE_FRAMES
from .time_system import tdb_seconds_past_j2000

_NAIF_ID = {"sun": 10, "mercury": 199, "venus": 299, "moon": 301, "mars barycenter": 499, "jupiter barycenter": 599,
            "eros": 2000433}
_DAY_S = 86400.0
_CENTURY_S = 36525.0 * _DAY_S


@functools.lru_cache(maxsize=2)
def _constants(path: str) -> dict[str, np.ndarray]:
    """The ``BODY...`` numbers of the text kernel ``path``, by name."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    data = "".join(part.split(r"\begintext")[0] for part in text.split(r"\begindata")[1:])
    return {name: np.array([float(number) for number in re.sub("[dD]", "E", numbers).replace(",", " ").split()])
            for name, numbers in re.findall(r"(BODY\d+_\w+)\s*=\s*\(([^)]*)\)", data)}


def _kernel() -> str | None:
    from . import kernels

    status = kernels.cached_statuses([kernels.DEFAULT_KERNELS[3]])[0]  # pck00010; never a download
    return str(status.path) if status.available else None


def _turn(angle_rad: np.ndarray, axis: int) -> np.ndarray:
    """R1 or R3 (``axis`` 0 or 2) of each angle, as SPICE names them: they
    turn the axes, not the vector."""
    c, s = np.cos(angle_rad), np.sin(angle_rad)
    out = np.zeros((len(angle_rad), 3, 3))
    j, k = (axis + 1) % 3, (axis + 2) % 3
    out[:, axis, axis] = 1.0
    out[:, j, j], out[:, j, k], out[:, k, j], out[:, k, k] = c, s, -s, c
    return out


def body_dcm(central_body: str, epoch_utc: str, times_s) -> np.ndarray | None:
    """``[PN]`` (n, 3, 3) of ``central_body``'s ``IAU_...`` frame at
    ``times_s`` [s] past ``epoch_utc``; None for the Earth (it has its own
    frames, ``scene3d.earth_fixed_frames``), or without the kernel."""
    path = _kernel() if central_body in POLE_FRAMES else None
    if path is None:
        return None
    known, body = _constants(path), _NAIF_ID[central_body]
    seconds = tdb_seconds_past_j2000(epoch_utc) + np.atleast_1d(np.asarray(times_s, dtype=float))  # [s] TDB
    centuries, days = seconds / _CENTURY_S, seconds / _DAY_S
    system = known.get(f"BODY{body // 100}_NUT_PREC_ANGLES", np.zeros(0)).reshape(-1, 2)  # [deg], [deg/century]
    phases = np.radians(system[:, 0] + np.outer(centuries, system[:, 1]))  # (n, terms)

    def angle(name: str, time: np.ndarray, wave) -> np.ndarray:  # [rad]
        total = sum(c * time ** k for k, c in enumerate(known[f"BODY{body}_{name}"]))
        terms = known.get(f"BODY{body}_NUT_PREC_{name.removeprefix('POLE_')}", np.zeros(0))
        return np.radians(total + wave(phases[:, :len(terms)]) @ terms)

    ra, dec = angle("POLE_RA", centuries, np.sin), angle("POLE_DEC", centuries, np.cos)
    return _turn(angle("PM", days, np.sin), 2) @ _turn(np.pi / 2.0 - dec, 0) @ _turn(np.pi / 2.0 + ra, 2)
