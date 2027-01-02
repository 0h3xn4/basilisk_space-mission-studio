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
"""The momentum management of the magnetic torque rods in C (cpp/controller,
decision ROD-2): the same bits as the version in Python, which an install
from source runs.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_CONTROLLER_LIBRARY."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

import rod_rig  # noqa: E402 -- the folder is on the path only now

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine import controller_extension, rod_momentum  # noqa: E402

if not os.environ.get("SMS_CONTROLLER_LIBRARY"):
    pytest.skip("SMS_CONTROLLER_LIBRARY names no build of cpp/controller", allow_module_level=True)

_TEMPLATES = _ROOT / "spacemissionstudio" / "scenarios" / "templates"


def _in_python(monkeypatch):
    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)


@pytest.mark.parametrize("rods, largest", [(1, 1e9), (2, 1e9), (3, 1.0), (4, 1e9)])
def test_both_versions_give_the_same_bits(monkeypatch, rods, largest):
    """Dipoles and wheel torques in 2000 fields, and without a field, where
    the rods reach their limit and where they do not."""
    draw = np.random.default_rng(rods)
    axes, wheels = draw.normal(size=(4, 3)), draw.normal(size=(4, 3))
    axes /= np.linalg.norm(axes, axis=1)[:, None]
    wheels /= np.linalg.norm(wheels, axis=1)[:, None]
    fields = np.vstack([draw.uniform(-3e-5, 3e-5, (2000, 3)), np.zeros(3)])  # [T]
    setup = {"rods": axes[:rods], "wheels": wheels, "speeds": [100.0, -200.0, 50.0, 300.0], "largest": largest,
             "biases": [10.0, 0.0, -20.0, 80.0], "motors": [0.01, 0.02, 0.0, -0.01]}
    in_c = controller_extension.rod_momentum()
    assert in_c is not None, "the extension does not load"
    native = rod_rig.commanded(in_c, fields, **setup)
    _in_python(monkeypatch)
    other = rod_rig.commanded(rod_momentum.module(), fields, **setup)
    assert np.any(native[0] != 0.0)
    for one, two in zip(native, other):
        np.testing.assert_array_equal(one, two)


def test_a_run_is_the_same_with_either(monkeypatch):
    """Each series of a shortened template 51, bit for bit."""

    def results():
        scenario = api.load(_TEMPLATES / "51_sun_tracking_solar_arrays.json")
        scenario.sim_settings.duration_days = 0.01
        return {name: np.asarray(series.data, float) for name, series in api.run(scenario).series.items()}

    native = results()
    _in_python(monkeypatch)
    other = results()
    assert native.keys() == other.keys()
    assert any(name.endswith("mtb_dipole_commanded") and np.any(native[name]) for name in native)
    for name in native:
        np.testing.assert_array_equal(native[name], other[name], err_msg=name)


def test_a_module_in_c_that_is_not_connected_says_so():
    """As Basilisk's modules do at the start of a run."""
    with pytest.raises(Exception, match="rwParamsInMsg"):
        controller_extension.rod_momentum().Reset(0)
