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
"""The spacecraft form cut by subject (workspaces review W0-1, finding
WK-01): ten sections, each holding one subject's groups, where "Power /
propulsion / link budget" held 13 unrelated ones. Only the section a field
is shown in changes: the fields, their paths and the spacecraft read back
stay the same."""

import pytest

pytestmark = pytest.mark.requires_gui

# The review's table (§5.0): each section and the groups it holds, by attribute.
_SECTIONS = {
    "Orbit": ("name_edit", "orbit_widget"),
    "Orbit control and propulsion": ("station_keeping_group", "geo_station_keeping_group", "constant_thrust_group",
                                     "phasing_keeping_group", "roe_formation_group", "fuel_tank_group",
                                     "budget_group"),
    "Mass and drag": ("dry_mass_kg", "ixx", "gravity_gradient_check", "enable_drag_check", "srp_area_m2",
                      "facet_group"),
    "Attitude": ("fsw_mode_combo", "fsw_params_group", "timeline_editor", "control_group", "sigma1", "omega1",
                 "momentum_dumping_group", "magnetic_momentum_management_group"),
    "Sensors and actuators": ("sensor_list", "actuator_list"),
    "Navigation": ("navigation_error_group", "optical_navigation_group", "landmark_navigation_group"),
    "Power": ("power_group", "solar_array_group", "budgets_group"),
    "Communications": ("rf_link_group", "data_handling_group", "comms_pointing_group"),
    "3D model": ("open_model_button", "model_analyses_group"),
    "Thermal model": ("thermal_group",),
}


def _template(name):
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema import load_scenario

    return load_scenario(TEMPLATES_DIR / name)


def test_the_form_has_ten_sections_one_subject_each():
    """The form's sections are the ten subject sections, in the order of
    the work (workspaces review W0-1)."""
    from spacemissionstudio.gui.spacecraft_editor import TAB_TITLES

    assert TAB_TITLES == tuple(_SECTIONS)


def test_each_group_is_in_the_section_of_its_subject(qtbot):
    """Every group sits in its subject's section (the momentum management
    in Attitude, the RF link in Communications, the arrays in Power)."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    form = SpacecraftEditorDialog(embedded=True)
    qtbot.addWidget(form)
    form.build_sections()
    found = {title: tuple(name for name in names if form.tab_of(getattr(form, name)) == title)
             for title, names in _SECTIONS.items()}
    assert found == _SECTIONS


@pytest.mark.parametrize("mode", ["full_attitude", "orbit_only"])
def test_any_section_shown_first_builds_with_the_ones_it_needs(qtbot, mode):
    """A page shown first (from the tree, the palette or a problem) builds
    the sections it reads before it: none fails on a field not built yet."""
    from spacemissionstudio.gui.spacecraft_editor import TAB_TITLES, SpacecraftEditorDialog

    for title in TAB_TITLES:
        form = SpacecraftEditorDialog(embedded=True, simulation_mode=mode)
        qtbot.addWidget(form)
        form.build_sections(title)
        assert form.tab_page(title).widget().layout() is not None, title
        form.to_dataclass()


@pytest.mark.parametrize("template", [
    "19_sun_pointing_comms_link.json",  # comms pointing, RF link, power
    "26_earth_observation_data_downlink.json",  # data handling
    "12_reaction_wheel_momentum_dumping.json",
    "13_magnetic_torque_rod_momentum_management.json",
    "29_roe_formation_helix.json",
    "31_eros_landmark_navigation.json",
    "38_budgets_equipment_power_mass_propellant.json",  # equipment summary, AD10 inputs
    "27_flexible_solar_arrays.json",
])
def test_a_template_spacecraft_reads_back_unchanged(qtbot, template):
    """The fields moved, their values did not: each spacecraft of the
    template reads back as it was loaded."""
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    scenario = _template(template)
    for config in scenario.spacecraft:
        form = SpacecraftEditorDialog(
            config=config, embedded=True, simulation_mode=scenario.simulation_mode,
            other_spacecraft_names=[sc.name for sc in scenario.spacecraft if sc.name != config.name],
            ground_station_names=[gs.name for gs in scenario.ground_stations])
        qtbot.addWidget(form)
        assert form.to_dataclass() == config, config.name


def test_orbit_only_power_says_why_and_offers_the_switch(qtbot):
    """Orbit only: Power holds no power system or arrays (they need the
    attitude), so it says why and offers Full attitude, as Thermal model
    does; Communications and Navigation hide comms pointing and the
    navigation errors, which steer or perturb the attitude."""
    from spacemissionstudio.gui.spacecraft_editor import SWITCH_TO_ATTITUDE, SpacecraftEditorDialog

    form = SpacecraftEditorDialog(embedded=True, simulation_mode="orbit_only")
    qtbot.addWidget(form)
    form.build_sections()
    assert not form.power_needs_attitude.isHidden()
    assert form.power_needs_attitude.button.text() == SWITCH_TO_ATTITUDE
    assert form.power_group.isHidden() and form.solar_array_group.isHidden()
    assert form.comms_pointing_group.isHidden() and not form.comms_pointing_group.isChecked()
    assert form.navigation_error_group.isHidden()
    assert not form.rf_link_group.isHidden() and not form.optical_navigation_group.isHidden()
    with qtbot.waitSignal(form.attitude_mode_requested, timeout=1000):
        form.power_needs_attitude.button.click()

    full = SpacecraftEditorDialog(embedded=True)
    qtbot.addWidget(full)
    full.build_sections("Power")
    assert full.power_needs_attitude.isHidden() and not full.power_group.isHidden()


def test_the_attitude_hint_names_comms_pointing_in_communications(qtbot):
    """Comms pointing now sits in Communications: with no flight software
    mode, the Attitude section's hint says where the attitude comes from."""
    scenario = _template("19_sun_pointing_comms_link.json")
    config = next(sc for sc in scenario.spacecraft if sc.comms_pointing is not None)
    from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog

    form = SpacecraftEditorDialog(config=config, embedded=True,
                                  ground_station_names=[gs.name for gs in scenario.ground_stations])
    qtbot.addWidget(form)
    form.build_sections("Attitude")
    assert "comms_pointing_group" not in form.__dict__  # built with Communications, later
    form.build_sections()
    assert form.fsw_hint_label.text().startswith("Attitude is controlled by Comms pointing (Communications section)")
    form.comms_pointing_group.setChecked(False)
    assert "Comms pointing" not in form.fsw_hint_label.text()
