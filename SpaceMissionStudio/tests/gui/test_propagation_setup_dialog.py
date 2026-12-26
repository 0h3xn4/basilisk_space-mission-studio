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
"""Tests for gui.propagation_setup_dialog.PropagationSetupDialog."""

import pytest

pytestmark = pytest.mark.requires_gui
_CODE = 0x0100  # Qt.ItemDataRole.UserRole: a body's code beside its label (UI-08)


@pytest.fixture(autouse=True)
def _no_real_cached_fetch(monkeypatch):
    """Real bug, found on a real (non-sandbox) dev machine: the dialog's
    own __init__ calls ``engine.spaceweather.cached_fetch_path()``
    directly (see that module's own prefill logic) to decide whether to
    pre-fill ``local_file_edit`` -- un-isolated, this reads the ACTUAL
    on-disk cache (``~/.cache/SpaceMissionStudio/spaceweather/...``),
    which is empty in an ephemeral sandbox (where this test suite always
    happened to pass) but genuinely populated on a real, persistent dev
    machine that has actually run the startup-fetch flow before --
    silently breaking every test built on the plain ``dialog`` fixture
    (e.g. ``test_defaults_round_trip``, which assumes a pristine
    ``SpaceWeatherConfig()`` with ``local_file_path=None``). Defaults
    every test in this file to "no cache" so results don't depend on
    what some other, unrelated command happened to leave on disk; the
    three tests that specifically exercise the prefill behavior already
    apply their own ``monkeypatch.setattr(sw, "cached_fetch_path", ...)``
    override, which simply takes precedence over this one.
    """
    from spacemissionstudio.engine import spaceweather as sw

    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: None)


def _dialog(gravity=None, sim_settings=None, space_weather=None):
    from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    return PropagationSetupDialog(
        gravity or GravityConfig(), sim_settings or SimSettings(), space_weather or SpaceWeatherConfig(),
    )


@pytest.fixture
def dialog(qtbot):
    d = _dialog()
    qtbot.addWidget(d)
    return d


def test_atmosphere_drag_group_title_escapes_its_ampersand(dialog):
    """Regression guard: QGroupBox("Atmosphere & drag") (a single "&")
    used to render as visibly broken ("Atmosphere _drag" in a rendered
    screenshot) because Qt treats a lone "&" in a group box title as a
    mnemonic marker, consuming it instead of displaying it -- found by
    actually rendering this dialog headless and looking at the PNG, not
    by reading the source. "&&" is Qt's own escape for a literal "&";
    QGroupBox.title() returns the raw (still-escaped) string Qt stores,
    not the rendered/mnemonic-resolved text -- confirmed directly here,
    not assumed -- so the regression to guard against is the single-"&"
    form reappearing, not asserting against rendered pixels.
    """
    from PySide6.QtWidgets import QGroupBox

    titles = [gb.title() for gb in dialog.findChildren(QGroupBox)]
    assert "Atmosphere && drag" in titles
    assert "Atmosphere & drag" not in titles


def test_srp_pointer_label_gets_its_full_wrapped_height_not_clipped(app_look, dialog):
    """Regression guard for a real rendering bug, found by actually
    looking at this dialog (not just reading the code): the SRP-pointer
    QLabel inside the "Atmosphere & drag" group used to be added via
    QFormLayout.addRow(single_widget), which did not reserve it its full
    wrapped height -- its geometry() was 27px tall while its own
    heightForWidth() said it needed 68px, silently clipping 2 of its 3
    lines. Moved to a plain QVBoxLayout.addWidget() (the same mechanism
    this dialog's own top-level intro_label already used successfully),
    which doesn't have that negotiation problem.
    """
    from PySide6.QtWidgets import QLabel

    dialog.show()
    for _ in range(3):
        from PySide6.QtWidgets import QApplication

        QApplication.processEvents()

    srp_labels = [w for w in dialog.findChildren(QLabel) if "set per spacecraft" in w.text()]
    assert srp_labels, "expected to find the SRP-pointer QLabel"
    label = srp_labels[0]
    needed_height = label.heightForWidth(label.geometry().width())
    assert label.geometry().height() >= needed_height


def test_no_group_is_squashed_below_its_minimum_height(app_look, dialog):
    """Regression guard: the three groups need ~800 px of height. On an
    800 px-tall screen (this offscreen test platform's own default, and a
    common laptop height) the window got clamped and Qt squashed the
    "Atmosphere & drag" rows until their text was cut off. The content
    now sits in a QScrollArea, so every group keeps at least its own
    minimum height and the dialog scrolls instead -- and is still wide
    enough that no horizontal scrolling is ever needed.
    """
    from PySide6.QtWidgets import QApplication, QGroupBox, QScrollArea

    dialog.show()
    for _ in range(3):
        QApplication.processEvents()

    for group in dialog.findChildren(QGroupBox):
        assert group.height() >= group.minimumSizeHint().height(), group.title()

    scroll = dialog.findChildren(QScrollArea)[0]
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width()


def test_defaults_round_trip(dialog):
    """A new dialog gives the default gravity, simulation and space-weather
    settings."""
    got_gravity = dialog.to_gravity()
    got_sim = dialog.to_sim_settings()
    got_sw = dialog.to_space_weather()
    from spacemissionstudio.schema.scenario import GravityConfig, SimSettings, SpaceWeatherConfig

    assert got_gravity == GravityConfig()
    assert got_sim == SimSettings()
    assert got_sw == SpaceWeatherConfig()


def test_cache_dir_round_trips(qtbot):
    """Regression test for a real gap found by audit: cache_dir had no
    editor at all, so a hand-edited scenario that already set it would
    silently lose it on save through this dialog.
    """
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    d = _dialog(space_weather=SpaceWeatherConfig(cache_dir="/tmp/custom-sw-cache"))
    qtbot.addWidget(d)
    assert d.cache_dir_edit.text() == "/tmp/custom-sw-cache"
    assert d.to_space_weather().cache_dir == "/tmp/custom-sw-cache"


def test_cache_dir_blank_stays_none(dialog):
    """A blank cache folder gives no cache folder."""
    assert dialog.cache_dir_edit.text() == ""
    assert dialog.to_space_weather().cache_dir is None


def test_central_body_removed_from_third_body_choices(dialog):
    """The central body is not offered as a third body."""
    dialog.central_body_combo.setCurrentIndex(dialog.central_body_combo.findData("sun"))
    choices = [dialog.third_body_list.item(i).data(_CODE)
               for i in range(dialog.third_body_list.count())]  # the bodies' codes (UI-08)
    assert "sun" not in choices
    assert "earth" in choices


def test_third_body_perturbers_round_trip(qtbot):
    """The Sun and Moon as third bodies open checked and come back."""
    from spacemissionstudio.schema.scenario import GravityConfig

    d = _dialog(gravity=GravityConfig(central_body="earth", third_body_perturbers=["sun", "moon"]))
    qtbot.addWidget(d)
    assert sorted(d.to_gravity().third_body_perturbers) == ["moon", "sun"]


def test_space_weather_local_file_field_enabled_only_for_local_file_source(dialog):
    """The file field is enabled only for the local_file source."""
    assert not dialog.local_file_edit.isEnabled()
    dialog.space_weather_source_combo.setCurrentText("Your own file")
    assert dialog.local_file_edit.isEnabled()
    dialog.space_weather_source_combo.setCurrentText("Bundled with the app")
    assert not dialog.local_file_edit.isEnabled()


def test_the_source_shows_display_labels_and_keeps_the_file_values(dialog):
    """Source shows words, not the file's values "bundled" and "local_file";
    the scenario still gets the values (audit 2026-12 UX-15)."""
    combo = dialog.space_weather_source_combo
    assert [combo.itemText(i) for i in range(combo.count())] == ["Bundled with the app", "Your own file"]
    assert "local_file" not in dialog.local_file_edit.placeholderText()
    assert dialog.to_space_weather().source == "bundled"
    combo.setCurrentText("Your own file")
    assert dialog.to_space_weather().source == "local_file"


def test_local_file_field_prefills_from_a_cached_startup_fetch_when_empty(qtbot, monkeypatch, tmp_path):
    """An empty file field is filled with the file fetched at start-up."""
    from spacemissionstudio.engine import spaceweather as sw
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    cached = tmp_path / "SW-All.csv"
    cached.write_text("DATE\n")
    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: cached)

    d = _dialog(space_weather=SpaceWeatherConfig(source="local_file"))
    qtbot.addWidget(d)

    assert d.local_file_edit.text() == str(cached)


def test_cached_fetch_is_suggested_only_once_the_source_is_local_file(qtbot, monkeypatch, tmp_path):
    """Real bug, found on a real user's machine: the cached path was
    pre-filled for EVERY scenario, so opening this dialog on a bundled
    -source scenario and clicking OK wrote the user's own absolute cache
    path into it (and into any file they then saved and shared)."""
    from spacemissionstudio.engine import spaceweather as sw

    cached = tmp_path / "SW-All.csv"
    cached.write_text("DATE\n")
    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: cached)

    d = _dialog()  # default source: bundled
    qtbot.addWidget(d)
    assert d.local_file_edit.text() == ""
    assert d.to_space_weather().local_file_path is None  # open + OK changes nothing

    d.space_weather_source_combo.setCurrentText("Your own file")
    assert d.local_file_edit.text() == str(cached)


def test_local_file_field_does_not_override_an_explicit_local_file_path(qtbot, monkeypatch, tmp_path):
    """A file the scenario names is kept, not replaced by the fetched one."""
    from spacemissionstudio.engine import spaceweather as sw
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    cached = tmp_path / "SW-All.csv"
    cached.write_text("DATE\n")
    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: cached)

    explicit_path = str(tmp_path / "my_own_history.csv")
    d = _dialog(space_weather=SpaceWeatherConfig(source="local_file", local_file_path=explicit_path))
    qtbot.addWidget(d)

    assert d.local_file_edit.text() == explicit_path


def test_local_file_field_stays_empty_with_no_cached_fetch(qtbot, monkeypatch, tmp_path):
    """Without a fetched file, the file field stays empty."""
    from spacemissionstudio.engine import spaceweather as sw

    monkeypatch.setattr(sw, "cached_fetch_path", lambda *a, **k: None)

    d = _dialog()
    qtbot.addWidget(d)

    assert d.local_file_edit.text() == ""


def test_harmonics_checkbox_off_by_default_forces_point_mass(dialog):
    """Spherical harmonics are off by default, giving a point mass (degree
    0)."""
    assert not dialog.enable_harmonics_check.isChecked()
    assert dialog.to_gravity().central_body_degree == 0


def test_harmonics_checkbox_preserves_spinner_value_when_toggled_off(dialog):
    """Regression guard for the actual UX fix this dialog makes: unchecking
    "enable spherical harmonics" must not reset/lose the degree the user
    typed -- only fold it to 0 in the OUTPUT (to_gravity()), leaving the
    spinner itself untouched so re-checking the box brings it right back.
    """
    dialog.enable_harmonics_check.setChecked(True)
    dialog.central_body_degree_spin.setValue(20)
    assert dialog.to_gravity().central_body_degree == 20

    dialog.enable_harmonics_check.setChecked(False)
    assert dialog.to_gravity().central_body_degree == 0
    assert dialog.central_body_degree_spin.value() == 20  # not reset

    dialog.enable_harmonics_check.setChecked(True)
    assert dialog.to_gravity().central_body_degree == 20  # comes right back


def test_checking_harmonics_with_zero_degree_bumps_to_a_sane_default(dialog):
    """Checking spherical harmonics at degree 0 sets a positive degree."""
    dialog.central_body_degree_spin.setValue(0)
    dialog.enable_harmonics_check.setChecked(True)
    assert dialog.central_body_degree_spin.value() > 0
    assert dialog.to_gravity().central_body_degree > 0


def test_a_central_body_without_a_field_disables_and_clears_harmonics(dialog):
    """Choosing the Sun (no gravity field) disables and clears spherical
    harmonics, giving degree 0."""
    dialog.enable_harmonics_check.setChecked(True)
    dialog.central_body_degree_spin.setValue(20)

    dialog.central_body_combo.setCurrentIndex(dialog.central_body_combo.findData("sun"))

    assert not dialog.enable_harmonics_check.isEnabled()
    assert not dialog.enable_harmonics_check.isChecked()
    assert dialog.to_gravity().central_body_degree == 0


def test_mars_offers_harmonics_up_to_the_ggm2b_degree(dialog):
    """Mars keeps spherical harmonics enabled, its degree box stops at
    GGM2B's 80 (a higher Earth degree is clamped to it), and Earth gives
    back GGM03S's 180."""
    dialog.enable_harmonics_check.setChecked(True)
    dialog.central_body_degree_spin.setValue(120)

    dialog.central_body_combo.setCurrentIndex(dialog.central_body_combo.findData("mars barycenter"))

    assert dialog.enable_harmonics_check.isEnabled()
    assert dialog.enable_harmonics_check.isChecked()
    assert dialog.central_body_degree_spin.maximum() == 80
    assert dialog.to_gravity().central_body_degree == 80
    assert "GGM2B" in dialog.enable_harmonics_check.toolTip()

    dialog.central_body_combo.setCurrentIndex(dialog.central_body_combo.findData("earth"))
    assert dialog.central_body_degree_spin.maximum() == 180


@pytest.mark.parametrize("body, field, degree", [("moon", "GRGM900C", 180), ("venus", "MGNP180U", 70),
                                                 ("mercury", "HgMUCLA40x40", 6), ("jupiter barycenter", "JUP365", 10)])
def test_the_moon_and_the_other_planets_offer_harmonics_up_to_their_fields_degree(dialog, body, field, degree):
    """The Moon, Venus, Mercury and Jupiter keep spherical harmonics on: the
    degree box stops at their field's degree and the tooltip names it."""
    dialog.enable_harmonics_check.setChecked(True)
    dialog.central_body_degree_spin.setValue(180)
    dialog.central_body_combo.setCurrentIndex(dialog.central_body_combo.findData(body))
    assert dialog.enable_harmonics_check.isEnabled() and dialog.enable_harmonics_check.isChecked()
    assert dialog.to_gravity().central_body_degree == dialog.central_body_degree_spin.maximum() == degree
    assert field in dialog.enable_harmonics_check.toolTip()


def test_loading_existing_harmonics_degree_checks_the_box(qtbot):
    """A scenario with degree 8 opens with harmonics checked at 8 and gives 8
    back."""
    from spacemissionstudio.schema.scenario import GravityConfig

    d = _dialog(gravity=GravityConfig(central_body="earth", central_body_degree=8))
    qtbot.addWidget(d)
    assert d.enable_harmonics_check.isChecked()
    assert d.central_body_degree_spin.value() == 8
    assert d.to_gravity().central_body_degree == 8


def test_accept_with_valid_state_closes_dialog(dialog, qtbot):
    """OK with valid settings accepts the dialog."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialogButtonBox

    ok_button = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
    qtbot.mouseClick(ok_button, Qt.MouseButton.LeftButton)
    assert dialog.result() == dialog.DialogCode.Accepted


def test_atmosphere_model_defaults_to_nrlmsise00(dialog):
    """The atmosphere model defaults to NRLMSISE-00."""
    assert dialog._selected_atmosphere_model() == "nrlmsise00"
    assert dialog.to_space_weather().atmosphere_model == "nrlmsise00"


def test_selecting_exponential_atmosphere_model_round_trips(dialog):
    """Choosing the exponential atmosphere gives it back."""
    dialog.atmosphere_model_combo.setCurrentIndex(1)
    assert dialog._selected_atmosphere_model() == "exponential"
    assert dialog.to_space_weather().atmosphere_model == "exponential"


def test_exponential_atmosphere_model_disables_space_weather_controls(dialog):
    """Real user question this answers: 'why can't I select the drag
    model' -- once they can, switching to the model that has no F10.7/Ap
    dependence at all should visibly grey out the controls that only
    apply to NRLMSISE-00, not leave them looking live but silently unused.
    """
    dialog.space_weather_source_combo.setCurrentText("Your own file")
    assert dialog.local_file_edit.isEnabled()

    dialog.atmosphere_model_combo.setCurrentIndex(1)  # exponential

    assert not dialog.space_weather_source_combo.isEnabled()
    assert not dialog.local_file_edit.isEnabled()
    assert not dialog.forecast_percentile_combo.isEnabled()

    dialog.atmosphere_model_combo.setCurrentIndex(0)  # back to nrlmsise00
    assert dialog.space_weather_source_combo.isEnabled()
    assert dialog.local_file_edit.isEnabled()  # source is still "local_file" from above
    assert dialog.forecast_percentile_combo.isEnabled()


def test_solar_activity_offers_nominal_conservative_and_low(dialog):
    """One choice: nominal (MSFC 50th), conservative (95th, ESA AD10
    operations) or low (5th); nominal by default."""
    labels = [dialog.forecast_percentile_combo.itemText(i) for i in range(dialog.forecast_percentile_combo.count())]
    assert [label.split(":")[0] for label in labels] == ["Nominal", "Conservative", "Low"]
    assert "95th" in labels[1] and "AD10" in labels[1]
    assert dialog.to_space_weather().forecast_percentile == 50.0
    dialog.forecast_percentile_combo.setCurrentIndex(1)
    assert dialog.to_space_weather().forecast_percentile == 95.0


def test_srp_location_pointer_label_is_present(dialog):
    """Real user report: looked for solar radiation pressure in this
    dialog specifically and didn't find it -- this label is the fix (see
    this module's own docstring); regression guard that it doesn't
    silently disappear in some later refactor.
    """
    from PySide6.QtWidgets import QLabel

    labels = [w.text() for w in dialog.findChildren(QLabel)]
    assert any("solar radiation pressure" in text.lower() and "per spacecraft" in text.lower()
               for text in labels)


def test_record_interval_round_trips_and_zero_reads_every_step(qtbot):
    """A 600 s record interval comes back, and 0 shows as Every step and gives
    0."""
    from spacemissionstudio.schema.scenario import SimSettings

    dialog = _dialog(sim_settings=SimSettings(duration_days=30.0, record_interval_s=600.0))
    qtbot.addWidget(dialog)
    assert dialog.to_sim_settings().record_interval_s == 600.0  # [s]
    dialog.record_interval_spin.setValue(0.0)
    assert dialog.record_interval_spin.text() == "Every step"
    assert dialog.to_sim_settings().record_interval_s == 0.0


def test_forecast_percentile_and_msfc_file_round_trip(qtbot):
    """AD10's 95th-percentile operations setting and a study's own MSFC
    file survive opening and OK-ing the dialog."""
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    d = _dialog(space_weather=SpaceWeatherConfig(forecast_percentile=95.0, msfc_file_path="/study/oct2026f10-prd.txt"))
    qtbot.addWidget(d)
    weather = d.to_space_weather()
    assert weather.forecast_percentile == 95.0 and weather.msfc_file_path == "/study/oct2026f10-prd.txt"
    assert _dialog().to_space_weather().forecast_percentile == 50.0


def test_albedo_is_offered_for_bodies_with_an_albedo_map(qtbot):
    """Earth and Mars have albedo maps: the box is enabled there, round-trips
    into the gravity settings, and is cleared and disabled for the Moon."""
    from spacemissionstudio.schema.scenario import GravityConfig

    d = _dialog(gravity=GravityConfig(central_body="earth", third_body_perturbers=["sun"], albedo=True))
    qtbot.addWidget(d)
    assert d.albedo_check.isEnabled() and d.albedo_check.isChecked()
    assert d.to_gravity().albedo is True
    d.central_body_combo.setCurrentIndex(d.central_body_combo.findData("mars barycenter"))
    assert d.albedo_check.isEnabled()
    d.central_body_combo.setCurrentIndex(d.central_body_combo.findData("moon"))
    assert not d.albedo_check.isEnabled() and not d.albedo_check.isChecked()
    assert d.to_gravity().albedo is False


def test_the_random_seed_round_trips(qtbot):
    """The scenario's random seed comes back from the dialog, and an edit
    is applied."""
    from spacemissionstudio.schema.scenario import SimSettings

    dialog = _dialog(sim_settings=SimSettings(seed=12345))
    qtbot.addWidget(dialog)
    assert dialog.to_sim_settings().seed == 12345
    dialog.seed_spin.setValue(7)
    assert dialog.to_sim_settings().seed == 7


def test_the_tabular_atmosphere_chooses_a_table(qtbot):
    """Transparency plan, Phase 6b: the tabular model lists Basilisk's
    published profiles with their ranges; the table is chosen only with it
    (greyed out otherwise), and the scenario keeps the choice."""
    from spacemissionstudio.schema.scenario import SpaceWeatherConfig

    d = _dialog(space_weather=SpaceWeatherConfig(atmosphere_model="tabular", atmosphere_table="nrlmsise00_nominal"))
    qtbot.addWidget(d)
    assert d.atmosphere_model_combo.currentText() == "Tabular (a published profile, no space weather)"
    assert d.atmosphere_table_combo.currentText() == "NRLMSISE-00, nominal profile (0 to 499.5 km)"
    assert d.atmosphere_table_combo.isEnabled() and not d.space_weather_source_combo.isEnabled()
    d.atmosphere_table_combo.setCurrentIndex(0)
    config = d.to_space_weather()
    assert (config.atmosphere_model, config.atmosphere_table) == ("tabular", "us_standard_1976")
    d.atmosphere_model_combo.setCurrentIndex(0)  # NRLMSISE-00
    assert not d.atmosphere_table_combo.isEnabled()


def test_a_fixed_step_integrator_shows_its_accuracy_under_the_field(qtbot):
    """rk2 at the default 10 s step, or euler at any step: a note under
    Integrator says how far off the orbit was (audit SIM-01), as Problems
    does; rkf78 shows none, and rk2 at 0.03 s neither."""
    from spacemissionstudio.schema.scenario import SimSettings

    d = _dialog(sim_settings=SimSettings(integrator="rk2", dynamics_task_rate_s=10.0))
    qtbot.addWidget(d)
    assert not d.integrator_note.isHidden() and "130 km" in d.integrator_note.text()
    d.integrator_combo.setCurrentText("rkf78")
    assert d.integrator_note.isHidden()
    d.integrator_combo.setCurrentText("euler")
    assert not d.integrator_note.isHidden() and "euler integrator" in d.integrator_note.text()
    d.integrator_combo.setCurrentText("rk2")
    d.task_rate_spin.setValue(0.03)
    assert d.integrator_note.isHidden()


def test_a_recording_interval_that_is_not_whole_steps_shows_the_interval_used(qtbot):
    """'Record every' 45 s at a 30 s step: the note says results are
    recorded every 60 s (audit SIM-10); 60 s shows none."""
    from spacemissionstudio.schema.scenario import SimSettings

    d = _dialog(sim_settings=SimSettings(dynamics_task_rate_s=30.0, record_interval_s=45.0))
    qtbot.addWidget(d)
    assert not d.record_note.isHidden() and "recorded every 60 s" in d.record_note.text()
    d.record_interval_spin.setValue(60.0)
    assert d.record_note.isHidden()
