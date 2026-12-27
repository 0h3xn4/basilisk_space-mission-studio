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

"""How the 3D view turns and lights another central body than the Earth
(``engine.body_rotation``, ``engine.orrery.sun_direction``), against SPICE.
"""

from __future__ import annotations

import math
from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.engine import kernels, orrery, scene3d
from spacemissionstudio.engine.body_frames import POLE_FRAMES
from spacemissionstudio.engine.body_rotation import body_dcm
from spacemissionstudio.engine.time_system import tdb_seconds_past_j2000

_EPOCH = "2030-05-01T00:00:00"
_TIMES_S = np.linspace(0.0, 60.0 * 86400.0, 7)  # [s]


@pytest.fixture
def spice():
    """Basilisk's SPICE with the app's kernels, and nothing loaded after."""
    from Basilisk.topLevelModules import pyswice

    loaded = [str(kernels.cached_path(kernel)) for kernel in kernels.DEFAULT_KERNELS]
    for path in loaded:
        pyswice.furnsh_c(path)
    yield pyswice
    for path in loaded:
        pyswice.unload_c(path)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", POLE_FRAMES)
def test_a_body_turns_as_spice_has_it(spice, body):
    """The same matrices as ``pxform`` from J2000 to the body's IAU frame,
    over 60 days, to 1e-9 (a few tenths of a millimetre on Mars)."""
    turned = body_dcm(body, _EPOCH, _TIMES_S)
    matrix = spice.new_doubleArray(9)
    for k, t in enumerate(_TIMES_S):
        spice.pxform_c("J2000", POLE_FRAMES[body], tdb_seconds_past_j2000(_EPOCH) + float(t), matrix)
        expected = np.array([spice.doubleArray_getitem(matrix, n) for n in range(9)]).reshape(3, 3)
        np.testing.assert_allclose(turned[k], expected, atol=1e-9)


def test_the_earth_and_a_missing_kernel_have_none(monkeypatch):
    """The Earth keeps the frames of the ground track; without the kernel
    the view draws the body unturned."""
    assert body_dcm("earth", _EPOCH, [0.0]) is None
    monkeypatch.setattr(kernels, "cached_path", lambda kernel: (_ for _ in ()).throw(kernels.KernelError("missing")))
    assert body_dcm("mars barycenter", _EPOCH, [0.0]) is None


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("body", ["mercury", "venus", "moon", "mars barycenter", "jupiter barycenter"])
def test_the_sun_is_where_the_ephemeris_has_it(spice, body):
    """Within half a degree of the ephemeris the run flies with."""
    position, light_time = spice.new_doubleArray(3), spice.new_doubleArray(1)
    spice.spkpos_c("SUN", tdb_seconds_past_j2000(_EPOCH), "J2000", "NONE", body.upper(), position, light_time)
    expected = np.array([spice.doubleArray_getitem(position, n) for n in range(3)])
    found = orrery.sun_direction(body, datetime.fromisoformat(_EPOCH), [0.0])[0]
    assert np.linalg.norm(found) == pytest.approx(1.0)
    assert math.degrees(math.acos(min(1.0, found @ expected / np.linalg.norm(expected)))) < 0.5


def test_the_sun_from_eros_and_from_the_sun():
    """Two directions that SPICE gives with NAIF's ``eros_1900_2100.bsp``
    (2026-12-27); around the Sun there is no direction to it."""
    for moment, expected in ((datetime(2000, 2, 14), [0.62159624, 0.62756642, 0.4688054]),
                             (datetime(2030, 5, 1), [-0.10221513, 0.87290815, 0.47705706])):
        found = orrery.sun_direction("eros", moment, [0.0])[0]
        assert math.degrees(math.acos(min(1.0, found @ expected))) < 0.5
    assert orrery.sun_direction("sun", datetime(2030, 5, 1), [0.0]) is None


def test_eros_has_its_own_shape():
    """The installed shape in kilometres, in the frame it turns with: about
    34 km long and a third of that across."""
    from spacemissionstudio.engine import small_bodies

    if small_bodies.shape_path(small_bodies.EROS) is None:
        pytest.skip("Eros shape model (eros007790.tab) not installed")
    vertices, triangles = scene3d._small_body_shape("eros")
    assert triangles.max() < len(vertices)
    assert 30.0 < np.ptp(vertices[:, 0]) < 36.0 and np.ptp(vertices[:, 2]) < 15.0  # [km]
    assert scene3d._small_body_shape("mars barycenter") is None
