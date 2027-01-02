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
"""Fixtures of the validation tests."""

from pathlib import Path

import pytest

_CACHE = Path.home() / ".cache" / "SpaceMissionStudio"  # read before tests/conftest.py hides the home folder


@pytest.fixture
def real_earth_orientation(monkeypatch):
    """The installed IERS-based orientation of the Earth, which the other tests hide (tests/conftest.py)."""
    from spacemissionstudio.engine import earth_orientation

    folder = _CACHE / "earth_orientation"
    if not earth_orientation.installed(folder):
        pytest.skip("IERS-based Earth orientation files not installed (spacemissionstudio earth-orientation --fetch)")
    monkeypatch.setattr(earth_orientation, "DEFAULT_DIR", folder)
