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
"""The pytest fixture of the SIL test API (FSW review slice SW-13). Add
``pytest_plugins = ["spacemissionstudio.sil.pytest_plugin"]`` to a
``conftest.py``, then::

    def test_the_wheels_stay_below_their_limit(sil_run):
        run = sil_run("mission.json", "sat-1", "build/fsw_host", until_s=600)
        run.assert_signal("wheel_speed_fraction", "<", 0.9)

A run is made once per scenario, spacecraft, program and time in a test
session; later calls with the same arguments get the same
:class:`.testing.SilRun`.
"""
from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def sil_run():
    """``sil_run(scenario, spacecraft, binary, until_s=None)``: the
    :class:`spacemissionstudio.sil.testing.SilRun`, made once."""
    from .testing import run_until

    made = {}

    def run(scenario, spacecraft: str, binary, until_s: float | None = None):
        key = (str(Path(scenario).resolve()) if isinstance(scenario, (str, Path)) else id(scenario), spacecraft,
               str(binary), until_s)
        if key not in made:
            made[key] = run_until(scenario, spacecraft, binary, until_s)
        return made[key]

    return run
