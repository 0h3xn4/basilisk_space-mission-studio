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
"""Tests for gui.monte_carlo_editor."""

import pytest

pytestmark = pytest.mark.requires_gui


def test_group_default_state(qtbot):
    """The Monte Carlo group starts off, with 10 runs, 1 thread and no
    dispersions."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    config = widget.to_dataclass()
    assert config.enabled is False
    assert config.num_runs == 10
    assert config.thread_count == 1
    assert config.dispersions == []


def test_group_round_trip(qtbot):
    """Monte Carlo's settings and an attitude dispersion come back from the
    group."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget
    from spacemissionstudio.schema.scenario import DispersionConfig, MonteCarloConfig

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    mc = MonteCarloConfig(
        enabled=True, num_runs=42, thread_count=3, verbose=True,
        dispersions=[DispersionConfig(spacecraft="sat-1", quantity="attitude_sigma_bn", kind="uniform_euler_mrp",
                                       bounds=[0.0, 6.28])],
    )
    widget.from_dataclass(mc)
    got = widget.to_dataclass()
    assert got.enabled is True
    assert got.num_runs == 42
    assert got.thread_count == 3
    assert got.verbose is True
    assert got.dispersions[0].quantity == "attitude_sigma_bn"
    assert got.dispersions[0].bounds == [0.0, 6.28]


def test_dispersion_dialog_uniform(qtbot):
    """A uniform dispersion gives its spacecraft, quantity and bounds and no
    mean."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1", "sat-2"])
    qtbot.addWidget(dialog)
    dialog.spacecraft_combo.setCurrentText("sat-2")
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.kind_combo.setCurrentText("uniform")
    dialog.bounds_lo_spin.setValue(90.0)
    dialog.bounds_hi_spin.setValue(110.0)

    config = dialog.to_dataclass()
    assert config.spacecraft == "sat-2"
    assert config.quantity == "dry_mass_kg"
    assert config.kind == "uniform"
    assert config.bounds == [90.0, 110.0]
    assert config.mean is None


def test_dispersion_dialog_normal(qtbot):
    """A normal dispersion gives its mean and standard deviation and no
    bounds."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.kind_combo.setCurrentText("normal")
    dialog.mean_spin.setValue(100.0)
    dialog.std_spin.setValue(5.0)

    config = dialog.to_dataclass()
    assert config.kind == "normal"
    assert config.mean == 100.0
    assert config.std_deviation == 5.0
    assert config.bounds is None


def test_dispersion_dialog_hides_fields_not_used_by_the_selected_kind(qtbot):
    """Regression guard for a real bug: Bounds/Mean/Std-deviation used
    to all be visible and editable at once regardless of Kind, even
    though to_dataclass() only ever uses the pair matching the current
    kind -- a value typed into the "wrong" row was silently discarded
    with no indication. Only the relevant row(s) should be visible.
    """
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()  # isVisible() below needs the whole ancestor chain shown, not just setVisible() called
    dialog.quantity_combo.setCurrentText("dry_mass_kg")

    dialog.kind_combo.setCurrentText("uniform")
    assert dialog.bounds_lo_spin.isVisible()
    assert dialog.bounds_hi_spin.isVisible()
    assert not dialog.mean_spin.isVisible()
    assert not dialog.std_spin.isVisible()

    dialog.kind_combo.setCurrentText("normal")
    assert not dialog.bounds_lo_spin.isVisible()
    assert not dialog.bounds_hi_spin.isVisible()
    assert dialog.mean_spin.isVisible()
    assert dialog.std_spin.isVisible()


def test_dispersion_dialog_builds_an_orbit_element_dispersion(qtbot):
    """The orbit is dispersed element by element: only the spreads show, and
    elements left at 0 are not written."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.quantity_combo.setCurrentText("orbit_elements")
    dialog.kind_combo.setCurrentText("normal")
    assert dialog.element_spins["semi_major_axis_km"].isVisible()
    assert not dialog.mean_spin.isVisible() and not dialog.std_spin.isVisible()
    assert not dialog.bounds_lo_spin.isVisible()
    dialog.element_spins["semi_major_axis_km"].setValue(0.5)
    dialog.element_spins["true_anomaly_deg"].setValue(0.01)
    config = dialog.to_dataclass()
    assert config.element_spread == {"semi_major_axis_km": 0.5, "true_anomaly_deg": 0.01}
    assert config.mean is None and config.std_deviation is None and config.bounds is None


def test_dispersion_dialog_round_trips_the_new_quantities(qtbot):
    """Inertia (with its angle), body rate and the coefficients survive
    open-and-OK unchanged."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog
    from spacemissionstudio.schema.scenario import DispersionConfig

    for item in (
        DispersionConfig(spacecraft="sat-1", quantity="inertia_kg_m2", kind="normal", std_deviation=0.4,
                         angle_std_deg=1.5),
        DispersionConfig(spacecraft="sat-1", quantity="angular_rate_bn_b", kind="uniform", bounds=[-0.1, 0.1]),
        DispersionConfig(spacecraft="sat-1", quantity="angular_rate_bn_b", kind="normal", std_deviation=0.05),
        DispersionConfig(spacecraft="sat-1", quantity="drag_coeff", kind="normal", mean=2.5, std_deviation=0.2),
        DispersionConfig(spacecraft="sat-1", quantity="srp_coeff", kind="uniform", bounds=[1.2, 1.5]),
        DispersionConfig(spacecraft="sat-1", quantity="orbit_elements", kind="uniform",
                         element_spread={"inclination_deg": 0.05}),
    ):
        dialog = _DispersionEditorDialog(["sat-1"], item)
        qtbot.addWidget(dialog)
        assert dialog.to_dataclass() == item, item.quantity


def test_dispersion_dialog_kind_choices_follow_quantity(qtbot):
    """The kinds offered follow the quantity: uniform_euler_mrp for the
    attitude, uniform or normal for the dry mass."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.quantity_combo.setCurrentText("attitude_sigma_bn")
    kinds = [dialog.kind_combo.itemText(i) for i in range(dialog.kind_combo.count())]
    assert kinds == ["uniform_euler_mrp"]

    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    kinds = [dialog.kind_combo.itemText(i) for i in range(dialog.kind_combo.count())]
    assert set(kinds) == {"uniform", "normal"}


def test_dispersion_dialog_stale_spacecraft_is_preserved_not_silently_swapped(qtbot):
    """Regression test: item.spacecraft naming a spacecraft that no longer
    exists in spacecraft_names (e.g. renamed/removed since this dispersion
    was saved) used to be silently dropped -- findText() returned -1,
    nothing set the combo's index, and it stayed on whatever was first,
    re-targeting the dispersion at the WRONG spacecraft with no indication
    anything had changed. It must instead be round-tripped as-is.
    """
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog
    from spacemissionstudio.schema.scenario import DispersionConfig

    stale = DispersionConfig(spacecraft="renamed-sat", quantity="dry_mass_kg", kind="uniform", bounds=[90.0, 110.0])
    # "renamed-sat" is NOT in spacecraft_names -- simulates the referenced
    # spacecraft having been renamed/removed after this dispersion was saved.
    dialog = _DispersionEditorDialog(["some-other-sat"], item=stale)
    qtbot.addWidget(dialog)

    assert dialog.spacecraft_combo.currentData() == "renamed-sat"
    got = dialog.to_dataclass()
    assert got.spacecraft == "renamed-sat"


def test_dispersion_dialog_rejects_when_no_spacecraft(qtbot):
    """A dispersion without a spacecraft to choose is refused when the dialog
    is read."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog([])
    qtbot.addWidget(dialog)
    with pytest.raises(ValueError, match="no spacecraft"):
        dialog.to_dataclass()


def test_dispersion_list_add_edit_remove(qtbot, monkeypatch):
    """Add lists a dispersion as one change; Edit keeps one; Remove deletes
    it."""
    from spacemissionstudio.gui.monte_carlo_editor import DispersionListWidget

    widget = DispersionListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    changed_count = []
    widget.changed.connect(lambda: changed_count.append(1))

    widget.add_button.click()
    assert len(widget.to_list()) == 1
    assert changed_count == [1]

    widget.list_widget.setCurrentRow(0)
    form = widget.inline.form  # the selected dispersion's form, under the list (M4b)
    form.quantity_combo.setCurrentText("dry_mass_kg")
    form.kind_combo.setCurrentText("uniform")
    form.bounds_lo_spin.setValue(1.0)
    form.bounds_hi_spin.setValue(2.0)
    widget.inline.flush()
    assert len(widget.to_list()) == 1
    assert widget.to_list()[0].quantity == "dry_mass_kg" and widget.to_list()[0].bounds == [1.0, 2.0]

    widget.list_widget.setCurrentRow(0)
    widget.remove_button.click()


def test_dispersion_list_add_and_remove_show_a_toast(qtbot, monkeypatch):
    """Adding and removing a dispersion each show a toast; the added one is
    selected."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui.monte_carlo_editor import DispersionListWidget, _DispersionEditorDialog

    widget = DispersionListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])

    def fake_exec(self):
        self.quantity_combo.setCurrentText("dry_mass_kg")
        self.kind_combo.setCurrentText("uniform")
        self.bounds_lo_spin.setValue(1.0)
        self.bounds_hi_spin.setValue(2.0)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(_DispersionEditorDialog, "exec", fake_exec)
    widget.add_button.click()

    assert widget.list_widget.currentRow() == 0
    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("dry_mass_kg" in t.text() and "Added" in t.text() for t in toasts)

    widget.list_widget.setCurrentRow(0)
    widget.remove_button.click()

    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("Removed" in t.text() for t in toasts)
    assert widget.to_list() == []


def test_dispersion_editor_dialog_resizes_to_its_own_sizehint_on_construction(qtbot):
    """See test_constellation_dialog.py's identical test for why."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(spacecraft_names=["sat-1"])
    qtbot.addWidget(dialog)

    assert dialog.size() == dialog.sizeHint()


def test_a_new_dispersion_starts_at_the_spacecrafts_own_value_with_no_spread(qtbot):
    """Transparency audit 3.7: an untouched Add gave dry mass uniform in
    [0, 1] kg, written absolutely, so every run flew a 0 to 1 kg spacecraft.
    It now starts at the spacecraft's own dry mass with no spread; the toast
    says to widen it. The scenario editor hands the spacecraft's values over."""
    from spacemissionstudio.gui.monte_carlo_editor import DispersionListWidget

    widget = DispersionListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"], {"sat-1": {"dry_mass_kg": 150.0, "drag_coeff": 2.2, "srp_coeff": 1.3}})
    widget.add_button.click()
    item = widget.to_list()[0]
    assert item.quantity == "dry_mass_kg"
    if item.kind == "uniform":
        assert item.bounds == [150.0, 150.0]
    else:
        assert (item.mean, item.std_deviation) == (150.0, 0.0)
    toasts = getattr(widget.window(), "_spacemissionstudio_active_toasts", [])
    assert any("own 150 with no spread" in t.text() for t in toasts)


def test_the_scenario_editor_gives_the_dispersions_each_spacecrafts_own_values(qtbot):
    """The values a new dispersion starts at come from the scenario's spacecraft."""
    from pathlib import Path

    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario

    template = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
                / "25_monte_carlo_orbit_and_drag_dispersions.json")
    scenario = load_scenario(template)
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    nominals = editor.monte_carlo_group.dispersion_list._nominals
    sc = scenario.spacecraft[0]
    assert nominals[sc.name] == {"dry_mass_kg": sc.dry_mass_kg, "drag_coeff": sc.drag_coeff, "srp_coeff": sc.srp_coeff}


# -- Requirements (Monte Carlo plan A2) ----------------------------------------


def test_the_requirements_list_shows_its_empty_state_with_add(qtbot):
    """No requirement: the empty state with its own Add, and the list's Add
    and Remove hidden (one Add on the page, UI-05); its Add adds one."""
    from spacemissionstudio.gui.monte_carlo_editor import RequirementListWidget

    widget = RequirementListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    assert widget.list_stack.currentWidget() is widget.empty_state
    assert widget.add_button.isHidden() and widget.remove_button.isHidden()
    assert widget.empty_state.button.text() == "Add requirement"
    widget.empty_state.button.click()
    assert len(widget.to_list()) == 1 and widget.list_stack.currentWidget() is widget.list_widget
    assert not widget.add_button.isHidden()


def test_a_new_requirement_has_no_limit_or_confidence_until_given(qtbot):
    """Decision MC-5 (owner's answer Q4): the confidence is the user's, with
    no default; nor has the limit one. A new requirement shows both "Not
    set", the scenario's check names what is missing, and once given in its
    form it round-trips."""
    from spacemissionstudio.gui.monte_carlo_editor import RequirementListWidget

    widget = RequirementListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1", "sat-2"])
    widget.add_button.click()
    item = widget.to_list()[0]
    assert (item.name, item.spacecraft, item.outcome) == ("R-1", "sat-1", "lowest_altitude")
    assert item.at_least is None and item.at_most is None and item.confidence is None
    assert widget.list_widget.item(0).text() == "R-1: sat-1 lowest altitude (limit and confidence not set)"
    form = widget.inline.form
    assert form.limit_spin.text() == "Not set" and form.confidence_spin.text() == "Not set"
    assert form.limit_spin.suffix() == " km"

    form.spacecraft_combo.setCurrentIndex(form.spacecraft_combo.findData("sat-2"))
    form.outcome_combo.setCurrentIndex(form.outcome_combo.findData("lowest_battery_charge"))
    form.limit_kind_combo.setCurrentIndex(form.limit_kind_combo.findData("at_least"))
    form.limit_spin.setValue(20.0)
    form.confidence_spin.setValue(0.95)
    form.allowed_check.setChecked(True)
    form.allowed_spin.setValue(0.01)
    widget.inline.flush()
    item = widget.to_list()[0]
    assert (item.spacecraft, item.outcome, item.at_least, item.at_most) == ("sat-2", "lowest_battery_charge", 20.0,
                                                                            None)
    assert (item.confidence, item.max_probability) == (0.95, 0.01)
    assert widget.list_widget.item(0).text() == "R-1: sat-2 lowest battery charge ≥ 20 W*h, confidence 0.95"


def test_an_incomplete_requirement_is_a_problem_of_the_scenario_not_of_the_form(qtbot):
    """The group's settings read back while a requirement is incomplete
    (the draft and undo need them); the scenario's check refuses it, naming
    the field."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget
    from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, ScenarioValidationError, SpacecraftConfig

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    widget.requirement_list.add_button.click()
    config = widget.to_dataclass()
    assert config.requirements[0].confidence is None
    scenario = Scenario(name="s", epoch_utc="2030-01-01T00:00:00", gravity=GravityConfig(central_body="earth"),
                        spacecraft=[SpacecraftConfig(name="sat-1", orbit=OrbitIC(
                            type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0]))],
                        monte_carlo=config)
    with pytest.raises(ScenarioValidationError, match="monte_carlo.requirements 'R-1': give exactly one of"):
        scenario.validate()


def test_the_group_round_trips_its_requirements(qtbot):
    """A requirement "at most", with an allowed probability, and one
    without, come back from the group as they went in."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget
    from spacemissionstudio.schema.scenario import MonteCarloConfig, MonteCarloRequirementConfig

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    requirements = [
        MonteCarloRequirementConfig("R-DV", "sat-1", "delta_v", at_most=2.5, confidence=0.9, max_probability=0.05),
        MonteCarloRequirementConfig("R-LEN", "sat-1", "run_length", at_least=72.0, confidence=0.99)]
    widget.from_dataclass(MonteCarloConfig(enabled=True, requirements=requirements))
    assert widget.to_dataclass().requirements == requirements
    widget.requirement_list.list_widget.setCurrentRow(0)
    form = widget.requirement_list.inline.form
    assert form.limit_kind_combo.currentData() == "at_most" and form.limit_spin.value() == 2.5
    assert form.allowed_check.isChecked() and not form.allowed_spin.isHidden()
    assert form.limit_spin.suffix() == " m/s"
    widget.requirement_list.inline.flush()
    assert widget.to_dataclass().requirements == requirements  # reading the form changes nothing


# -- Monte Carlo plan B8 and B1: the labels, the batch seed, the attitude in degrees ----


def test_the_processes_and_the_batch_seed_fields(qtbot):
    """"Processes" (it was "Thread count": each run goes in its own
    process); the batch seed is "Not set" by default (None in the file) and
    round-trips a number; the field titles name them for the Problems panel."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget
    from spacemissionstudio.schema.scenario import MonteCarloConfig

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    form_labels = [label.text() for label in widget.findChildren(type(widget.off_label))]
    assert "Processes" in form_labels and "Thread count" not in form_labels and "Batch seed" in form_labels
    assert widget.field_title("monte_carlo.thread_count").endswith("Processes")
    assert widget.field_title("monte_carlo.seed").endswith("Batch seed")
    assert widget.seed_spin.text() == "Not set" and widget.to_dataclass().seed is None
    widget.from_dataclass(MonteCarloConfig(enabled=True, seed=2026))
    assert widget.to_dataclass().seed == 2026 and widget.seed_spin.text() == "2026"
    widget.from_dataclass(MonteCarloConfig(enabled=True))
    assert widget.to_dataclass().seed is None
    widget.seed_spin.setValue(0)  # 0 is a seed, not "Not set"
    assert widget.to_dataclass().seed == 0


def test_the_starting_attitude_is_shown_in_degrees_and_saved_in_radians(qtbot):
    """The form shows the starting attitude's bounds in degrees with a deg
    suffix (the rest of the app's angles); the file keeps radians. A bound
    not edited is saved exactly as read; one typed in degrees is converted."""
    import math

    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog
    from spacemissionstudio.schema.scenario import DispersionConfig

    item = DispersionConfig(spacecraft="sat-1", quantity="attitude_sigma_bn", kind="uniform_euler_mrp",
                            bounds=[-0.1, 0.3])
    dialog = _DispersionEditorDialog(["sat-1"], item=item)
    qtbot.addWidget(dialog)
    assert dialog.bounds_lo_spin.value() == pytest.approx(math.degrees(-0.1))
    assert dialog.bounds_hi_spin.value() == pytest.approx(math.degrees(0.3))
    assert dialog.bounds_lo_spin.suffix() == "°" and dialog.units_label.text().startswith("°")
    assert dialog.to_dataclass().bounds == [-0.1, 0.3]  # exactly as read
    dialog.bounds_hi_spin.setValue(10.0)  # [deg]
    assert dialog.to_dataclass().bounds == [-0.1, pytest.approx(math.radians(10.0), rel=1e-15)]
    new = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(new)
    new.quantity_combo.setCurrentText("attitude_sigma_bn")
    new.bounds_lo_spin.setValue(-5.0)
    new.bounds_hi_spin.setValue(5.0)
    assert new.to_dataclass().bounds == [pytest.approx(math.radians(-5.0)), pytest.approx(math.radians(5.0))]
    mass = DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform", bounds=[90.0, 110.0])
    other = _DispersionEditorDialog(["sat-1"], item=mass)  # any other quantity: as typed
    qtbot.addWidget(other)
    assert other.bounds_lo_spin.value() == 90.0 and other.to_dataclass().bounds == [90.0, 110.0]


# -- The atmospheric density scale (Monte Carlo plan C1, decision MC-37) -----------------------


def test_the_density_scale_has_no_spacecraft_and_starts_at_the_models_own_density(qtbot):
    """The density scale is the atmosphere's: the form hides the spacecraft
    row, the dispersion keeps an empty spacecraft, and a scale the user picks
    starts at 1 (the model's own density) with no spread, not at the fields
    of the quantity shown before (a dry mass of 150 kg)."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1", "sat-2"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.start_at(150.0)
    assert dialog.spacecraft_combo.isVisible()
    dialog.quantity_combo.setCurrentText("density_scale")
    assert not dialog.spacecraft_combo.isVisible()
    assert not dialog._form.labelForField(dialog.spacecraft_combo).isVisible()
    assert "atmospheric density" in dialog.units_label.text()
    assert dialog.bounds_lo_spin.suffix() == dialog.std_spin.suffix() == ""  # a scale has no unit
    dialog.kind_combo.setCurrentText("uniform")
    config = dialog.to_dataclass()
    assert (config.spacecraft, config.quantity, config.bounds, config.mean) == ("", "density_scale", [1.0, 1.0], None)
    dialog.bounds_lo_spin.setValue(0.6)
    dialog.bounds_hi_spin.setValue(1.6)
    assert dialog.to_dataclass().bounds == [0.6, 1.6]
    dialog.kind_combo.setCurrentText("normal")
    dialog.std_spin.setValue(0.2)
    config = dialog.to_dataclass()
    assert (config.kind, config.mean, config.std_deviation, config.bounds) == ("normal", 1.0, 0.2, None)
    dialog.quantity_combo.setCurrentText("drag_coeff")
    assert dialog.spacecraft_combo.isVisible() and dialog.to_dataclass().spacecraft == "sat-1"


def test_a_saved_density_scale_shows_as_saved_and_a_negative_bound_is_refused(qtbot):
    """A saved density scale opens with its numbers and no "(not found in
    this scenario)" spacecraft entry; it round-trips through the list as
    "atmosphere: density_scale"; a bound below 0 is refused by the form."""
    from spacemissionstudio.gui.monte_carlo_editor import DispersionListWidget, _DispersionEditorDialog
    from spacemissionstudio.schema.scenario import DispersionConfig

    saved = DispersionConfig(spacecraft="", quantity="density_scale", kind="normal", mean=1.1, std_deviation=0.15)
    dialog = _DispersionEditorDialog(["sat-1"], item=saved)
    qtbot.addWidget(dialog)
    assert dialog.spacecraft_combo.count() == 1  # no stale entry for the empty spacecraft
    assert dialog.to_dataclass() == saved
    dialog.mean_spin.setValue(-0.5)
    with pytest.raises(ValueError, match="mean must be above 0"):
        dialog.to_dataclass()

    widget = DispersionListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    widget.from_list([saved])
    assert widget.list_widget.item(0).text() == "atmosphere: density_scale (normal)"
    assert widget.to_list() == [saved]


# -- Maneuver execution errors (Monte Carlo plan C1, decision MC-42) -------------------------------


def test_a_burn_error_names_its_spacecraft_starts_at_no_error_and_shows_its_unit(qtbot):
    """A burn error is a spacecraft's: the form shows the spacecraft row. A
    burn error the user picks starts at no error, not at the fields of the
    quantity shown before (a dry mass of 150 kg). The magnitude takes a mean
    in %; the direction takes a spread in degrees only; a magnitude error
    below -100 % is refused by the form."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1", "sat-2"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.start_at(150.0)
    dialog.spacecraft_combo.setCurrentIndex(1)
    dialog.quantity_combo.setCurrentText("burn_magnitude_error")
    assert dialog.spacecraft_combo.isVisible() and "commanded delta-V" in dialog.units_label.text()
    assert "%" in dialog.mean_spin.suffix()
    dialog.kind_combo.setCurrentText("normal")
    config = dialog.to_dataclass()
    assert (config.spacecraft, config.quantity, config.mean, config.std_deviation) == \
        ("sat-2", "burn_magnitude_error", 0.0, 0.0)
    dialog.std_spin.setValue(1.5)
    assert dialog.to_dataclass().std_deviation == 1.5
    dialog.mean_spin.setValue(-120.0)
    with pytest.raises(ValueError, match="mean must be above -100 %"):
        dialog.to_dataclass()

    dialog.quantity_combo.setCurrentText("burn_direction_error")
    assert [dialog.kind_combo.itemText(i) for i in range(dialog.kind_combo.count())] == ["normal"]
    assert dialog.std_spin.isVisible() and not dialog.mean_spin.isVisible() and not dialog.bounds_lo_spin.isVisible()
    assert "deg" in dialog.std_spin.suffix() or "°" in dialog.std_spin.suffix()
    dialog.std_spin.setValue(0.5)
    config = dialog.to_dataclass()
    assert (config.spacecraft, config.quantity, config.kind, config.mean, config.std_deviation) == \
        ("sat-2", "burn_direction_error", "normal", None, 0.5)


def test_a_thruster_error_starts_at_no_error_and_shows_its_unit(qtbot):
    """The thruster errors (decision MC-45) start at no error when picked;
    the force error is in %, the misalignment a spread in degrees only."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.start_at(150.0)
    dialog.quantity_combo.setCurrentText("thruster_force_error")
    dialog.kind_combo.setCurrentText("uniform")
    assert "maximum thrust" in dialog.units_label.text() and "%" in dialog.bounds_lo_spin.suffix()
    assert dialog.to_dataclass().bounds == [0.0, 0.0]
    dialog.quantity_combo.setCurrentText("thruster_misalignment")
    assert not dialog.mean_spin.isVisible() and dialog.std_spin.isVisible()
    dialog.std_spin.setValue(0.3)
    config = dialog.to_dataclass()
    assert (config.quantity, config.kind, config.mean, config.std_deviation) == \
        ("thruster_misalignment", "normal", None, 0.3)


def test_a_wheel_error_starts_at_no_error_and_shows_its_unit(qtbot):
    """The wheel errors (decision MC-46) start at zero when picked, in N*m;
    a negative friction is refused by the form, a negative bias is not."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.quantity_combo.setCurrentText("dry_mass_kg")
    dialog.start_at(150.0)
    dialog.quantity_combo.setCurrentText("wheel_coulomb_friction")
    dialog.kind_combo.setCurrentText("normal")
    assert "Coulomb friction" in dialog.units_label.text() and "N" in dialog.mean_spin.suffix()
    assert (dialog.to_dataclass().mean, dialog.to_dataclass().std_deviation) == (0.0, 0.0)
    dialog.mean_spin.setValue(-0.001)
    with pytest.raises(ValueError, match="mean must not be below 0"):
        dialog.to_dataclass()
    dialog.quantity_combo.setCurrentText("wheel_torque_bias")
    dialog.mean_spin.setValue(-0.001)
    assert dialog.to_dataclass().mean == -0.001


def test_a_propellant_load_starts_at_the_tanks_own_load(qtbot):
    """A propellant load picked in the form starts at that spacecraft's
    configured load with no spread (decision MC-47), not at 0 kg, which
    would empty the tank in every run; the centre of mass starts at no
    offset, in metres."""
    from spacemissionstudio.gui.monte_carlo_editor import _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1", "sat-2"], nominals={"sat-2": {"propellant_mass_kg": 0.5}})
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.spacecraft_combo.setCurrentIndex(1)
    dialog.quantity_combo.setCurrentText("propellant_mass_kg")
    dialog.kind_combo.setCurrentText("uniform")
    assert dialog.to_dataclass().bounds == [0.5, 0.5] and "kg" in dialog.bounds_lo_spin.suffix()
    dialog.quantity_combo.setCurrentText("center_of_mass_b_m")
    dialog.kind_combo.setCurrentText("normal")
    assert not dialog.mean_spin.isVisible() and dialog.to_dataclass().std_deviation == 0.0
    assert "m" in dialog.std_spin.suffix()


def test_a_requirement_on_a_custom_outcome_keeps_it(qtbot):
    """A requirement on a custom outcome (decision MC-48) opens with that
    outcome shown as custom and saves it unchanged, not as the first
    built-in outcome."""
    from spacemissionstudio.gui.monte_carlo_editor import _RequirementEditorDialog
    from spacemissionstudio.schema.scenario import MonteCarloRequirementConfig

    saved = MonteCarloRequirementConfig("R-1", "sat-1", "peak_wheel_speed", at_most=50.0, confidence=0.9)
    dialog = _RequirementEditorDialog(["sat-1"], saved)
    qtbot.addWidget(dialog)
    assert dialog.outcome_combo.currentText() == "peak_wheel_speed (custom outcome)"
    assert dialog.to_dataclass() == saved


def test_the_group_keeps_the_custom_outcomes_and_offers_them_to_a_requirement(qtbot):
    """The Monte Carlo page saves the scenario's custom outcomes unchanged
    (it dropped them before), and a requirement's Outcome list offers
    each of them beside the built-in outcomes."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget, _RequirementEditorDialog
    from spacemissionstudio.schema.scenario import (MonteCarloConfig, MonteCarloOutcomeConfig,
                                                    MonteCarloRequirementConfig)

    outcome = MonteCarloOutcomeConfig("peak_wheel_speed", "sat-1", "rw_speeds", "maximum_magnitude")
    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    widget.from_dataclass(MonteCarloConfig(enabled=True, outcomes=[outcome]))
    assert widget.to_dataclass().outcomes == [outcome]
    requirement = MonteCarloRequirementConfig("R-1", "sat-1", "lowest_altitude")
    dialog = _RequirementEditorDialog(["sat-1"], requirement, custom_outcomes=tuple(widget.outcome_list.names()))
    qtbot.addWidget(dialog)
    assert dialog.outcome_combo.findData("peak_wheel_speed") >= 0


def test_a_custom_outcome_is_added_edited_and_removed_through_its_form(qtbot):
    """Add makes a valid outcome of the first spacecraft; its form sets the
    series, the reduction and a column; Remove takes it away again."""
    from spacemissionstudio.gui.monte_carlo_editor import OutcomeListWidget, _OutcomeEditorDialog
    from spacemissionstudio.schema.scenario import MonteCarloOutcomeConfig

    widget = OutcomeListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1", "sat-2"])
    widget.add_button.click()
    added = widget.to_list()
    assert [item.name for item in added] == ["outcome_1"]
    added[0].validate()

    saved = MonteCarloOutcomeConfig("final_x", "sat-2", "attitude_sigma_BN", "final", column="x")
    dialog = _OutcomeEditorDialog(["sat-1", "sat-2"], saved)
    qtbot.addWidget(dialog)
    assert dialog.to_dataclass() == saved
    dialog.reduction_combo.setCurrentIndex(dialog.reduction_combo.findData("minimum"))
    dialog.column_edit.setText("")
    assert dialog.to_dataclass() == MonteCarloOutcomeConfig("final_x", "sat-2", "attitude_sigma_BN", "minimum")

    widget.list_widget.setCurrentRow(0)
    widget.remove_button.click()
    assert widget.to_list() == []


def test_a_custom_outcome_picks_its_series_from_what_the_spacecraft_records(qtbot):
    """Backlog item MC-L3 (decision MC-57): the Series field lists the
    series that a run records for the spacecraft picked (by their names
    after "<spacecraft>."), follows a change of spacecraft, and still keeps
    a typed name, with a note when the scenario does not record it. A name
    the list does not offer is its first entry, so picking another series
    and back restores it."""
    from spacemissionstudio.gui.monte_carlo_editor import _OutcomeEditorDialog
    from spacemissionstudio.schema.scenario import MonteCarloOutcomeConfig

    recorded = ["gs.access_to_sat-1.elevation", "sat-1.body_rate_omega_BN_B", "sat-1.rw_speeds",
                "sat-2.attitude_sigma_BN", "sat-2.battery_charge"]
    saved = MonteCarloOutcomeConfig("peak", "sat-1", "rw_speeds", "maximum_magnitude")
    dialog = _OutcomeEditorDialog(["sat-1", "sat-2"], saved, series_names=recorded)
    qtbot.addWidget(dialog)
    combo = dialog.series_combo
    assert [combo.itemText(k) for k in range(combo.count())] == ["body_rate_omega_BN_B", "rw_speeds"]
    assert combo.currentText() == "rw_speeds" and dialog.series_note.isHidden()
    assert dialog.to_dataclass() == saved

    dialog.spacecraft_combo.setCurrentIndex(dialog.spacecraft_combo.findData("sat-2"))
    assert [combo.itemText(k) for k in range(combo.count())] == ["rw_speeds", "attitude_sigma_BN", "battery_charge"]
    assert combo.currentText() == "rw_speeds" and not dialog.series_note.isHidden()  # kept, flagged
    assert "sat-2 does not record \"rw_speeds\"" in dialog.series_note.text()
    combo.setCurrentIndex(combo.findText("battery_charge"))
    assert dialog.series_note.isHidden()
    combo.setEditText("my_series")
    assert dialog.to_dataclass().series == "my_series" and not dialog.series_note.isHidden()

    unknown = _OutcomeEditorDialog(["sat-1"], saved)  # no prediction: no list, no note
    qtbot.addWidget(unknown)
    assert unknown.series_combo.count() == 1 and unknown.series_text() == "rw_speeds"
    assert unknown.series_note.isHidden()


def test_the_scenario_editor_offers_the_series_of_its_spacecraft_to_a_custom_outcome(qtbot):
    """The Monte Carlo page's outcome form lists what the scenario's runs
    record (engine.series_names), not a list of its own."""
    from pathlib import Path

    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import MonteCarloConfig, MonteCarloOutcomeConfig

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    scenario = load_scenario(Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
                             / "25_monte_carlo_orbit_and_drag_dispersions.json")
    name = scenario.spacecraft[0].name
    scenario.monte_carlo = MonteCarloConfig(enabled=True, outcomes=[
        MonteCarloOutcomeConfig("final_sma", name, "orbit_elements.semi_major_axis", "final")])
    editor.from_scenario(scenario)
    outcomes = editor.monte_carlo_group.outcome_list
    outcomes.list_widget.setCurrentRow(0)
    form = outcomes.inline.form
    expected = [series.removeprefix(f"{name}.") for series in expected_series_names(editor.to_scenario())
                if series.startswith(f"{name}.")]
    assert form.series_offered() == expected and "orbit_elements.semi_major_axis" in expected
    assert form.series_combo.currentText() == "orbit_elements.semi_major_axis"


def test_the_sampling_is_chosen_on_the_page_and_kept(qtbot):
    """The Monte Carlo page's Sampling (decision MC-52) offers Random and
    Latin hypercube; it starts at the scenario's and saves what is chosen."""
    from spacemissionstudio.gui.monte_carlo_editor import MonteCarloGroupWidget
    from spacemissionstudio.schema.scenario import MonteCarloConfig

    widget = MonteCarloGroupWidget()
    qtbot.addWidget(widget)
    assert [widget.sampling_combo.itemText(i) for i in range(widget.sampling_combo.count())] == [
        "Random", "Latin hypercube"]
    assert widget.to_dataclass().sampling == "random"
    widget.from_dataclass(MonteCarloConfig(enabled=True, sampling="latin_hypercube"))
    assert widget.sampling_combo.currentText() == "Latin hypercube"
    with qtbot.waitSignal(widget.changed):
        widget.sampling_combo.setCurrentIndex(0)
    assert widget.to_dataclass().sampling == "random"


# -- A module attribute (transparency R6-19, decision MCA-1) -----------------------------------------


def test_an_attribute_dispersion_names_its_target_and_has_no_spacecraft(qtbot):
    """The attribute quantity hides the spacecraft row and shows the
    Attribute field; the dispersion keeps the target and an empty
    spacecraft, and the list names it by its target."""
    from spacemissionstudio.gui.monte_carlo_editor import DispersionListWidget, _DispersionEditorDialog

    dialog = _DispersionEditorDialog(["sat-1"])
    qtbot.addWidget(dialog)
    dialog.show()
    assert not dialog.target_edit.isVisible()
    dialog.quantity_combo.setCurrentText("attribute")
    assert dialog.target_edit.isVisible() and not dialog.spacecraft_combo.isVisible()
    assert "Basilisk" in dialog.units_label.text()
    dialog.kind_combo.setCurrentText("uniform")
    with pytest.raises(ValueError, match="<module tag>.<attribute>"):
        dialog.to_dataclass()
    dialog.target_edit.setText(" sat-1_mrpFeedback.K ")
    dialog.bounds_lo_spin.setValue(0.05)
    dialog.bounds_hi_spin.setValue(0.09)
    config = dialog.to_dataclass()
    assert (config.spacecraft, config.quantity, config.target, config.bounds) == (
        "", "attribute", "sat-1_mrpFeedback.K", [0.05, 0.09])
    dialog.quantity_combo.setCurrentText("drag_coeff")
    assert dialog.to_dataclass().target == ""

    again = _DispersionEditorDialog(["sat-1"], item=config)
    qtbot.addWidget(again)
    assert again.spacecraft_combo.count() == 1 and again.to_dataclass() == config
    widget = DispersionListWidget()
    qtbot.addWidget(widget)
    widget.set_spacecraft_names(["sat-1"])
    widget.from_list([config])
    assert widget.list_widget.item(0).text() == "sat-1_mrpFeedback.K: attribute (uniform)"


# -- The paths each dispersion writes (transparency R6-20, decisions MCP-1 and MCP-2) -----------------


def test_the_form_shows_the_basilisk_paths_a_dispersion_writes(qtbot):
    """The Monte Carlo page shows the Controller paths the selected
    dispersion writes, as the batch builds them, with what each accessor
    gives in the tooltip; an edit shows its new paths, and a dispersion the
    batch cannot draw shows the reason."""
    from pathlib import Path

    from spacemissionstudio.engine.monte_carlo import written_paths
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import DispersionConfig

    templates = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
    scenario = load_scenario(next(templates.glob("37_*.json")))
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    editor.show()
    dispersions = editor.monte_carlo_group.dispersion_list
    quantities = [d.quantity for d in scenario.monte_carlo.dispersions]
    dispersions.list_widget.setCurrentRow(quantities.index("orbit_elements"))
    form = dispersions.inline.form
    assert not form.writes_label.isHidden()  # the page itself may not be the one shown
    assert form.writes_label.text().splitlines() == ["get_spacecraft_sat_1().hub.r_CN_NInit",
                                                     "get_spacecraft_sat_1().hub.v_CN_NInit"]
    assert "the Basilisk Spacecraft of sat-1" in form.writes_label.toolTip()

    dispersions.list_widget.setCurrentRow(quantities.index("drag_coeff"))
    form = dispersions.inline.form
    expected = written_paths(scenario.monte_carlo.dispersions[quantities.index("drag_coeff")], scenario)
    assert form.writes_label.text() == "\n".join(expected) == "get_drag_sat_1().coreParams.dragCoeff"
    assert "the drag effector of sat-1" in form.writes_label.toolTip()
    form.quantity_combo.setCurrentText("srp_coeff")
    dispersions.inline.flush()
    assert dispersions.inline.form.writes_label.text() == "get_srp_sat_1().coefficientReflection"

    editor.monte_carlo_group.dispersion_list.from_list(
        [DispersionConfig("sat-1", "wheel_coulomb_friction", "uniform", bounds=[0.0, 1.0e-4])])
    dispersions.list_widget.setCurrentRow(0)
    assert dispersions.inline.form.writes_label.text().startswith("Not drawn: ")


def test_the_paths_text_lists_at_most_six_and_names_each_accessor_once():
    """A spacecraft with many thrusters lists six paths and how many more;
    the tooltip names each accessor once."""
    from spacemissionstudio.gui.monte_carlo_editor import writes_text

    paths = [(f"get_thrusters_sat_1().thrusterData[{i}].MaxThrust", "the thruster effector of sat-1")
             for i in range(8)]
    text, tooltip = writes_text(paths)
    assert text.splitlines()[-1] == "and 2 more" and len(text.splitlines()) == 7
    assert tooltip.count("the thruster effector of sat-1") == 1
    assert writes_text([], "no wheels") == ("Not drawn: no wheels", "")
