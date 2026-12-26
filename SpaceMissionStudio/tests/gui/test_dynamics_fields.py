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

"""The task rates, the gravity order and the atmosphere choices on the
Environment page (slices TR-R4-08, TR-R4-11 and TR-R4-13, decisions
TRATE-1 to TRATE-7, GO-1, AT-1 and AT-2): "Environment every" and "Flight
software every", empty as "Every step", kept by the form, a note when a
rate is not a whole number of dynamics steps, the order of the gravity
field, a table of your own and the constant density."""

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
    """Empty rates show "Every step" and save as empty (TRATE-1)."""
    dialog = _dialog(qtbot)
    for spin in (dialog.environment_rate_spin, dialog.fsw_rate_spin):
        assert spin.value() == 0.0 and spin.specialValueText() == "Every step"
    settings = dialog.to_sim_settings()
    assert settings.environment_task_rate_s is None and settings.fsw_task_rate_s is None


def test_the_form_keeps_and_edits_the_rates(qtbot):
    """The form shows the saved rates and saves an edited one (TRATE-1)."""
    dialog = _dialog(qtbot, environment_task_rate_s=60.0, fsw_task_rate_s=20.0)
    assert dialog.environment_rate_spin.value() == 60.0 and dialog.fsw_rate_spin.value() == 20.0
    dialog.fsw_rate_spin.setValue(30.0)
    settings = dialog.to_sim_settings()
    assert (settings.environment_task_rate_s, settings.fsw_task_rate_s) == (60.0, 30.0)
    settings.validate()


def test_a_rate_between_steps_is_named_under_the_fields(qtbot):
    """A rate that is not a whole number of dynamics steps is named under
    the fields, and the note goes when the rate fits (TRATE-1)."""
    dialog = _dialog(qtbot)
    assert dialog.task_rate_note.isHidden()
    dialog.environment_rate_spin.setValue(15.0)
    assert not dialog.task_rate_note.isHidden()
    assert "environment rate must be a whole number of dynamics steps" in dialog.task_rate_note.text()
    dialog.environment_rate_spin.setValue(20.0)
    assert dialog.task_rate_note.isHidden()


def test_the_rates_are_reachable_by_their_field_paths(qtbot):
    """Each rate's field path leads to its spin box, for Problems and
    search."""
    dialog = _dialog(qtbot)
    assert dialog.field_widget("sim_settings.environment_task_rate_s") is dialog.environment_rate_spin
    assert dialog.field_widget("sim_settings.fsw_task_rate_s") is dialog.fsw_rate_spin


def test_the_gravity_order_follows_the_degree(qtbot):
    """Order (slice TR-R4-11, decision GO-1): "Same as degree" stays empty,
    a number is kept, and it cannot pass the degree."""
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    dialog = PropagationSetupDialog(GravityConfig(central_body="earth", central_body_degree=10), SimSettings(),
                                    SpaceWeatherConfig())
    qtbot.addWidget(dialog)
    assert dialog.central_body_order_spin.specialValueText() == "Same as degree"
    assert dialog.to_gravity().central_body_order is None
    dialog.central_body_order_spin.setValue(0)
    assert dialog.to_gravity().central_body_order == 0
    dialog.central_body_degree_spin.setValue(4)
    assert dialog.central_body_order_spin.maximum() == 4
    dialog.enable_harmonics_check.setChecked(False)
    assert dialog.to_gravity().central_body_order is None and not dialog.central_body_order_spin.isEnabled()
    assert dialog.field_widget("gravity.central_body_order") is dialog.central_body_order_spin


def test_the_atmosphere_takes_your_own_table_or_a_constant_density(qtbot):
    """Table file (decision AT-1) is on only for the tabular model with
    Your own table; Constant density (decision AT-2) only for the constant
    model; each is written only when used, and kept by the form."""
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    dialog = PropagationSetupDialog(GravityConfig(), SimSettings(), SpaceWeatherConfig())
    qtbot.addWidget(dialog)
    assert not dialog.atmosphere_table_file_edit.isEnabled() and not dialog.constant_density_spin.isEnabled()
    dialog.atmosphere_model_combo.setCurrentIndex(
        [value for _label, value in dialog._atmosphere_model_items].index("tabular"))
    assert not dialog.atmosphere_table_file_edit.isEnabled()
    dialog.atmosphere_table_combo.setCurrentIndex(dialog._atmosphere_table_items.index("user"))
    assert dialog.atmosphere_table_combo.currentText() == "Your own table (a file)"
    assert dialog.atmosphere_table_file_edit.isEnabled() and dialog.atmosphere_table_file_browse_button.isEnabled()
    dialog.atmosphere_table_file_edit.setText("profile.csv")
    weather = dialog.to_space_weather()
    assert (weather.atmosphere_table, weather.atmosphere_table_file, weather.constant_density_kg_m3) == \
        ("user", "profile.csv", None)
    weather.validate()
    dialog.atmosphere_model_combo.setCurrentIndex(
        [value for _label, value in dialog._atmosphere_model_items].index("constant"))
    assert dialog.constant_density_spin.isEnabled() and not dialog.atmosphere_table_file_edit.isEnabled()
    dialog.constant_density_spin.setValue(2.0e-11)
    weather = dialog.to_space_weather()
    assert (weather.atmosphere_model, weather.constant_density_kg_m3) == ("constant", 2.0e-11)
    weather.validate()
    assert dialog.field_widget("space_weather.atmosphere_table_file") is dialog.atmosphere_table_file_edit
    assert dialog.field_widget("space_weather.constant_density_kg_m3") is dialog.constant_density_spin

    kept = PropagationSetupDialog(GravityConfig(), SimSettings(), weather)
    qtbot.addWidget(kept)
    assert kept.constant_density_spin.value() == 2.0e-11 and kept.constant_density_spin.isEnabled()


def test_the_ephemeris_choice_offers_de440s_download_while_it_is_missing(qtbot, monkeypatch):
    """Ephemeris (decisions EPH-1, EPH-3): DE430 by default, written only
    when not; DE440 shows a note and Download DE440..., which asks the main
    window's Reference data for the download; the note goes once the file
    is installed."""
    from spacemissionstudio.engine import ephemerides
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    installed = {"DE440": None}
    monkeypatch.setattr(ephemerides, "installed", lambda name="DE440", directory=None: installed[name])
    dialog = PropagationSetupDialog(GravityConfig(), SimSettings(), SpaceWeatherConfig())
    qtbot.addWidget(dialog)
    assert dialog.ephemeris_combo.currentData() == "DE430" and dialog._ephemeris_note_row.isHidden()
    assert dialog.to_sim_settings().ephemeris == "DE430"
    dialog.ephemeris_combo.setCurrentIndex(dialog.ephemeris_combo.findData("DE440"))
    assert not dialog._ephemeris_note_row.isHidden()
    assert "DE440 is not installed on this computer" in dialog.ephemeris_note.text()
    with qtbot.waitSignal(dialog.download_requested) as asked:
        dialog.ephemeris_download_button.click()
    assert asked.args == ["planetary_ephemeris"]
    installed["DE440"] = object()
    dialog.refresh_ephemeris_note()
    assert dialog._ephemeris_note_row.isHidden()
    assert dialog.to_sim_settings().ephemeris == "DE440"
    assert dialog.field_widget("sim_settings.ephemeris") is dialog.ephemeris_combo
