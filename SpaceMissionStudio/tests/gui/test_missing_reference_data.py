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
"""A run without its reference data: the window offers the download (E2E-16)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = [pytest.mark.requires_gui, pytest.mark.requires_basilisk]

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def test_a_run_without_its_reference_data_offers_the_download(qtbot, monkeypatch):
    """A first start with "Not now", then Run, ended in the Log with a
    Python traceback. Home shows its card with the download instead."""
    from spacemissionstudio.engine import gravity_field, kernels
    from spacemissionstudio.gui.main_window import MainWindow

    def not_installed(*_args, **_kwargs):
        raise kernels.KernelError("support-data file GGM03S.txt is not installed")

    monkeypatch.setattr(gravity_field, "attach", not_installed)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.show()
    assert window.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    card = window.load_scenario_widget.reference_card
    assert card.isHidden()
    window.on_run()
    qtbot.waitUntil(lambda: bool(window.run_problems), timeout=30000)
    assert "GGM03S.txt is not installed" in window.run_problems[-1]
    qtbot.waitUntil(lambda: not card.isHidden() and window.shell.current_area() == "home", timeout=5000)
    assert card.fetch_button.isEnabled()


def test_only_missing_data_counts_as_missing_data():
    """Another failure still opens the Log."""
    from spacemissionstudio.engine.service import SimulationServiceError
    from spacemissionstudio.engine.spaceweather import SpaceWeatherError, SpaceWeatherMissing
    from spacemissionstudio.gui.run_worker import is_missing_reference_data

    def wrapped(cause):
        try:
            raise SimulationServiceError("the run stopped") from cause
        except SimulationServiceError as exc:
            return exc

    assert is_missing_reference_data(wrapped(SpaceWeatherMissing("none")))
    assert not is_missing_reference_data(wrapped(SpaceWeatherError("the file cannot be read")))
    assert not is_missing_reference_data(ValueError("x"))
