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

"""The task rates on the Environment page (slice TR-R4-08, decisions
TRATE-1 to TRATE-3): "Environment every" and "Flight software every",
empty as "Every step", kept by the form, and a note when a rate is not a
whole number of dynamics steps."""

import pytest

pytestmark = pytest.mark.requires_gui


@pytest.fixture(autouse=True)
def _no_real_cached_fetch(monkeypatch):
    from spacemissionstudio.engine import spaceweather as sw

    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: None)


def _dialog(qtbot, **rates):
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    dialog = PropagationSetupDialog(GravityConfig(), SimSettings(dynamics_task_rate_s=10.0, **rates),
                                    SpaceWeatherConfig())
    qtbot.addWidget(dialog)
    return dialog


def test_empty_rates_show_every_step_and_stay_empty(qtbot):
    dialog = _dialog(qtbot)
    for spin in (dialog.environment_rate_spin, dialog.fsw_rate_spin):
        assert spin.value() == 0.0 and spin.specialValueText() == "Every step"
    settings = dialog.to_sim_settings()
    assert settings.environment_task_rate_s is None and settings.fsw_task_rate_s is None


def test_the_form_keeps_and_edits_the_rates(qtbot):
    dialog = _dialog(qtbot, environment_task_rate_s=60.0, fsw_task_rate_s=20.0)
    assert dialog.environment_rate_spin.value() == 60.0 and dialog.fsw_rate_spin.value() == 20.0
    dialog.fsw_rate_spin.setValue(30.0)
    settings = dialog.to_sim_settings()
    assert (settings.environment_task_rate_s, settings.fsw_task_rate_s) == (60.0, 30.0)
    settings.validate()


def test_a_rate_between_steps_is_named_under_the_fields(qtbot):
    dialog = _dialog(qtbot)
    assert dialog.task_rate_note.isHidden()
    dialog.environment_rate_spin.setValue(15.0)
    assert not dialog.task_rate_note.isHidden()
    assert "environment rate must be a whole number of dynamics steps" in dialog.task_rate_note.text()
    dialog.environment_rate_spin.setValue(20.0)
    assert dialog.task_rate_note.isHidden()


def test_the_rates_are_reachable_by_their_field_paths(qtbot):
    dialog = _dialog(qtbot)
    assert dialog.field_widget("sim_settings.environment_task_rate_s") is dialog.environment_rate_spin
    assert dialog.field_widget("sim_settings.fsw_task_rate_s") is dialog.fsw_rate_spin
