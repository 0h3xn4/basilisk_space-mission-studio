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

r"""The element frame E of an orbit around a body other than the Earth
(audit 2026-12 SIM-07, decision EF-1).

Classical elements need a reference plane. By default the app refers them
to the Earth's mean equator of J2000 (frame N, EME2000), whatever the
central body: a "polar" orbit around Mars is then 37 degrees from polar.
With ``orbit.element_frame`` set to ``"body_equator"`` the elements are
referred to frame E instead:

* **z** is the central body's rotation pole at the scenario epoch, from
  the IAU rotation model in the bundled ``pck00010`` (SPICE ``pxform``
  from J2000 to ``IAU_<BODY>``; the Moon's and Jupiter's include the
  model's periodic terms);
* **x** is the ascending node of the body's equator on the EME2000
  equator, ``z_N x z_E`` (the IAU convention for a body's equator);
* **y** completes the right-handed set.

E is inertial: the pole is read once, at the epoch, and kept for the run
(the body's equator "of the epoch"). GMAT's ``BodyInertial`` axes are
built the same way, with the pole at J2000 instead of the epoch.

Basilisk-free on import; :func:`dcm_NE` reads the pole through Basilisk's
SPICE (``pyswice``) on first use for a body and epoch.
"""

from __future__ import annotations

import functools
import math

import numpy as np

from ..schema.scenario import ELEMENT_FRAMES  # noqa: F401 -- "eme2000" (as before) or "body_equator" (frame E)

DEFAULT_ELEMENT_FRAME = "eme2000"

#: The SPICE body-fixed frame whose pole each central body's E takes.
#: A barycentre takes its planet's pole. The Earth has none: its IAU pole
#: at J2000 is N's z axis (pck00010: right ascension 0, declination 90),
#: so E would have no node and nothing to add.
POLE_FRAMES = {
    "sun": "IAU_SUN",
    "mercury": "IAU_MERCURY",
    "venus": "IAU_VENUS",
    "moon": "IAU_MOON",
    "mars barycenter": "IAU_MARS",
    "jupiter barycenter": "IAU_JUPITER",
    "eros": "IAU_EROS",
}


class BodyFrameError(Exception):
    """The body has no element frame E, or its pole could not be read."""


def has_body_equator(central_body: str) -> bool:
    """Whether ``central_body`` offers the ``body_equator`` element frame."""
    return central_body in POLE_FRAMES


def frame_from_pole(pole_n) -> np.ndarray:
    """``dcm_NE`` (E components to N components: the columns are E's axes in
    N) of the frame whose z axis is the unit vector ``pole_n`` and whose x
    axis is the ascending node ``z_N x pole`` on N's equator."""
    z = np.asarray(pole_n, dtype=float)
    z = z / np.linalg.norm(z)
    node = np.cross([0.0, 0.0, 1.0], z)
    if np.linalg.norm(node) < 1e-12:
        raise BodyFrameError("the pole lies along the EME2000 pole, so the body's equator has no node")
    x = node / np.linalg.norm(node)
    y = np.cross(z, x)
    return np.column_stack([x, y, z])


def pole_from_angles(right_ascension_deg: float, declination_deg: float) -> np.ndarray:
    """The unit vector in N of the direction at ``right_ascension_deg`` and
    ``declination_deg`` (EME2000)."""
    ra, dec = math.radians(right_ascension_deg), math.radians(declination_deg)
    return np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])


@functools.lru_cache(maxsize=32)
def _pole_n(central_body: str, epoch_utc: str) -> tuple[float, float, float]:
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.topLevelModules import pyswice

    from . import kernels
    from .time_system import utc_iso_to_spice_string

    paths = [kernels.cached_path(kernels.DEFAULT_KERNELS[0]), kernels.cached_path(kernels.DEFAULT_KERNELS[3])]
    for path in paths:
        pyswice.furnsh_c(str(path))
    try:
        et = pyswice.new_doubleArray(1)
        rotation = pyswice.new_doubleArray(9)
        try:
            pyswice.str2et_c(utc_iso_to_spice_string(epoch_utc), et)
            pyswice.pxform_c("J2000", POLE_FRAMES[central_body], float(pyswice.doubleArray_getitem(et, 0)), rotation)
            row = [float(pyswice.doubleArray_getitem(rotation, 6 + k)) for k in range(3)]  # dcm_PN's z row
        finally:
            pyswice.delete_doubleArray(et)
            pyswice.delete_doubleArray(rotation)
    finally:
        for path in reversed(paths):
            pyswice.unload_c(str(path))
    return row[0], row[1], row[2]


def dcm_NE(central_body: str, epoch_utc: str) -> np.ndarray:
    """``dcm_NE`` of ``central_body``'s element frame E at ``epoch_utc``
    (the scenario epoch, ISO UTC): ``v_N = dcm_NE v_E``."""
    if not has_body_equator(central_body):
        raise BodyFrameError(f"{central_body!r} has no body-equator element frame; "
                             f"the bodies that have one are {', '.join(POLE_FRAMES)}")
    return frame_from_pole(_pole_n(central_body, epoch_utc))


def element_dcm(orbit, central_body: str, epoch_utc: str | None) -> np.ndarray | None:
    """``dcm_NE`` for an orbit whose elements are in frame E, else None (EME2000
    elements, or an orbit that is not given by elements)."""
    if getattr(orbit, "element_frame", DEFAULT_ELEMENT_FRAME) != "body_equator":
        return None
    if orbit.type != "classical_elements":
        return None
    if epoch_utc is None:
        raise BodyFrameError("body-equator elements need the scenario epoch: the pole is read at the epoch")
    return dcm_NE(central_body, epoch_utc)


def frame_title(central_body: str) -> str:
    """How a result names frame E of ``central_body``."""
    body = central_body.replace(" barycenter", "").capitalize()
    return f"{body} equator at the epoch (IAU pole, node on the EME2000 equator)"
