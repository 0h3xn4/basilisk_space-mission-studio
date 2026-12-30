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

"""Every field of the scenario file is editable in the app's forms (the
owner, 2026-11-30; decision FA-25; ``docs/reference/feature-access.md``,
"What the tests check").

Each test opens a template in the form that edits it (the Scenario editor,
the 3D model editor or the Budgets area), changes every field there as a
user does (a spin box's value, a text, a choice, a tick, a table cell
through the editor its delegate gives, Add and Remove), reads the scenario
back as Save does and checks the field took the value, in the unit the
form shows (``tests/field_probe.py``). A field passes when:

- a value: a widget changed it to the value set (and a choice field
  offers each of its allowed values);
- a list of records: Add adds an entry and Remove takes one away;
- an optional record: a widget adds or removes it.

:data:`CLAIMS` says which page proves which fields. A field no page
proves is in :data:`NOT_IN_A_FORM` with its reason: a record the app
writes, a dedicated dialog that another test drives, or a backlog item.
"""

from __future__ import annotations

import copy
import dataclasses
import sys
from pathlib import Path

import pytest

from spacemissionstudio.schema import firmware as firmware_schema
from spacemissionstudio.schema.cfs import CfsConfig, CfsLimitsConfig, CfsMessageConfig, CfsMissionConfig
from spacemissionstudio.schema.designed_controller import DesignedControllerConfig, StateSpaceConfig, TorqueFilterConfig
from spacemissionstudio.schema.flight_software import (FlightSoftwareConfig, FswModeConfig, FswModuleConfig,
                                                      ModeTransitionConfig)
from spacemissionstudio.schema.ground_link import (CommandArgumentConfig, GroundLinkConfig, LinkPacketConfig,
                                                   ProgramCommandConfig)
from spacemissionstudio.schema.payloads import (BroadbandConfig, PAYLOAD_KINDS, AltimeterConfig, InfraredConfig, OccultationConfig, PayloadConfig,
                                                 PayloadsConfig, RadarConfig, ReceiverConfig, SpaceTargetConfig,
                                                 SurveillanceConfig, TrafficRegionConfig, UserPlaceConfig)
from spacemissionstudio.schema.scenario import DispersionConfig, SpaceWeatherConfig
from spacemissionstudio.schema.thermal import ThermalGenerationConfig, ThermalGenerationPartConfig

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_feature_access import _scenario_fields  # noqa: E402

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str) -> str:
    return next(path.name for path in _TEMPLATES.glob(f"{prefix}_*.json"))


# -- the pages -----------------------------------------------------------------------------------

def _answer_dialogs(monkeypatch) -> None:
    """Every modal dialog answered as a user who accepts what it offers: Yes, OK, the first choice, a
    colour; no file (a file chooser's fields are another test's, :data:`NOT_IN_A_FORM`)."""
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog, QDialog, QFileDialog, QInputDialog, QMenu, QMessageBox

    yes = QMessageBox.StandardButton.Yes
    for name in ("question", "information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, **k: yes))
    monkeypatch.setattr(QDialog, "exec", lambda self, *a: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QMessageBox, "exec", lambda self, *a: yes)
    monkeypatch.setattr(QMenu, "exec", lambda *a, **k: None)
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("probe-name", True)))
    monkeypatch.setattr(QInputDialog, "getMultiLineText", staticmethod(lambda *a, **k: ("a probe's reason", True)))
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(
        lambda parent, title, label, items, *a, **k: (items[0] if items else "", True)))
    monkeypatch.setattr(QInputDialog, "getDouble", staticmethod(lambda *a, **k: (1.0, True)))
    monkeypatch.setattr(QInputDialog, "getInt", staticmethod(lambda *a, **k: (1, True)))
    for name in ("getOpenFileName", "getSaveFileName"):
        monkeypatch.setattr(QFileDialog, name, staticmethod(lambda *a, **k: ("", "")))
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *a, **k: ([], "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: ""))
    monkeypatch.setattr(QColorDialog, "getColor", staticmethod(lambda *a, **k: QColor(10, 120, 200)))


def _scenario(template: str, mutate):
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(_TEMPLATES / template)
    if mutate is not None:
        mutate(scenario)
    return scenario


class EditorPage:
    """Pages of the Scenario editor: "general", "environment", "spacecraft" (the list), "spacecraft N"
    (a spacecraft's form), "stations", "station N", "links", "docking", "contact", "payloads",
    "sequence", "monte_carlo", "operations"."""

    def __init__(self, name: str, scenario, pages: tuple) -> None:
        from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

        self.name, self.scenario, self.pages = name, scenario, pages
        self.editor = ScenarioEditorWidget()
        self.editor.resize(1400, 900)  # [px]
        self.editor.show()

    def load(self) -> None:
        editor = self.editor
        editor.spacecraft_list.close_model_editors()
        editor.from_scenario(copy.deepcopy(self.scenario))
        tree = editor.page_tree
        for item, _page in list(tree.items()):  # a page is built when first shown
            tree.tree.setCurrentItem(item)
        for page in self.pages:
            kind, _, number = page.partition(" ")
            if kind == "spacecraft" and number:
                editor.show_spacecraft(int(number))
                editor._spacecraft_nodes[int(number)].form.build_sections()
            elif kind == "station" and number:
                editor.show_station(int(number))
        steps = editor.mission_sequence_editor.tree
        if steps.topLevelItemCount():
            steps.setCurrentItem(steps.topLevelItem(0))
        tree.tree.setCurrentItem(editor.scenario_item)

    def root(self) -> list:
        editor, found = self.editor, []
        for page in self.pages:
            kind, _, number = page.partition(" ")
            if kind == "spacecraft" and number:
                found.append(editor._spacecraft_nodes[int(number)].form)
            elif kind == "station" and number:
                found.append(editor._station_nodes[int(number)].form)
            elif kind == "operations":
                found += [p.widget for p in editor.operations_editor.pages]
            else:
                found.append({"general": editor.scenario_page, "environment": editor.environment_page,
                              "spacecraft": editor.spacecraft_page, "stations": editor.ground_station_page,
                              "sequence": editor.mission_sequence_page, "monte_carlo": editor.monte_carlo_page,
                              "sweep": editor.sweep_page, "solve": editor.solve_page,
                              "assumptions": editor.assumptions_page, "links": editor.links_page,
                              "docking": editor.docking_page, "contact": editor.contact_page, "payloads": editor.payloads_page}[kind])
        return found

    def read(self):
        editor = self.editor
        editor.flush_forms()
        if editor._form_errors:
            raise ValueError(next(iter(editor._form_errors.values())))
        return editor.draft_scenario()

    def skip(self, widget) -> bool:
        return widget is self.editor.json_view or widget is self.editor.page_tree.tree

    def settle_root(self):
        return self.editor

    def extra_probes(self) -> list:
        return []

    def close(self) -> None:
        self.editor.spacecraft_list.close_model_editors()
        self.editor.close()
        self.editor.deleteLater()


class ModelPage(EditorPage):
    """The 3D model editor of spacecraft ``row``, read as its OK applies it (the model and the
    devices' mounts)."""

    volatile = True  # the part form is built again on some edits: its widgets are found again after each

    def __init__(self, name: str, scenario, where) -> None:
        self.name, self.scenario, self.dialog = name, scenario, None
        self.row, self.pick = (where, "") if isinstance(where, int) else where

    def load(self) -> None:
        from PySide6.QtWidgets import QWidget

        from spacemissionstudio.gui import model_editor_dialog
        from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

        class _NoView(QWidget):  # the 3D view draws, it edits nothing: a web page for each reload is spared
            def show_model(self, *_args, **_kwargs) -> None:
                pass

        if self.dialog is not None:
            self.dialog.discard()
            self.dialog.deleteLater()
        self._view = getattr(self, "_view", model_editor_dialog.ModelViewWidget)
        model_editor_dialog.ModelViewWidget = _NoView
        self.config = copy.deepcopy(self.scenario.spacecraft[self.row])
        self.dialog = ModelEditorDialog(self.config.model, spacecraft_name=self.config.name, base_dir=lambda: None,
                                        simulation_mode=self.scenario.simulation_mode, devices=self.config)
        self.dialog.show()
        if self.pick == "mesh":  # the first part from a mesh: its form has the scale
            self.dialog.parts_list.setCurrentRow(next(i for i, part in enumerate(self.config.model.parts)
                                                      if part.shape == "mesh"))
        elif self.pick:  # the Equipment tab's first row of a device of this kind ("sensors", "rf_link")
            tab = self.dialog.equipment_tab
            tab.list.setCurrentRow(next(i for i, row in enumerate(tab._rows) if row[0] == self.pick))

    def root(self):
        return self.dialog

    def read(self):
        from spacemissionstudio.gui.model_editor_dialog import apply_device_mounts

        config = copy.deepcopy(self.config)
        config.model = self.dialog.model()
        apply_device_mounts(config, self.dialog.devices())
        return config

    def skip(self, widget) -> bool:
        return False

    def settle_root(self):
        return self.dialog

    def close(self) -> None:
        from spacemissionstudio.gui import model_editor_dialog

        if self.dialog is not None:
            self.dialog.discard()
            self.dialog.deleteLater()
        model_editor_dialog.ModelViewWidget = getattr(self, "_view", model_editor_dialog.ModelViewWidget)


class BudgetsPage(EditorPage):
    """"equipment": Spacecraft model › Equipment list (the Budgets area's tab 0 until the workspaces
    review's slice M-1), "pointing": Attitude › Pointing budget (its tab 3 until slice A-1), "run_load":
    Power › Power modes (decision B-33) or "link_tables": Comms › Eb/N0 and attenuation (B-37), wired to a
    Scenario editor as the window wires it (``MainWindow._on_budgets_edited``)."""

    def __init__(self, name: str, scenario, tab: str) -> None:
        from spacemissionstudio.gui.attitude_workspace import PointingBudgetPage
        from spacemissionstudio.gui.link_tables_page import LinkTablesPage
        from spacemissionstudio.gui.model_workspace import EquipmentListPage
        from spacemissionstudio.gui.power_workspace import PowerModesPage
        from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

        self.name, self.scenario, self.tab = name, scenario, tab
        self.editor = ScenarioEditorWidget()
        # Spacecraft model › Equipment list (slice M-1) and Attitude › Pointing budget (slice A-1): pages of
        # their own, with the same signals.
        self.views = {"equipment": EquipmentListPage, "pointing": PointingBudgetPage, "run_load": PowerModesPage,
                      "link_tables": LinkTablesPage}[tab]()
        self.views.resize(1400, 900)  # [px]
        self.views.show()
        self.views.budgets_edited.connect(self.editor.set_budgets)
        self.editor.changed.connect(self._show)

    def _show(self) -> None:
        draft = self.editor.draft_scenario()
        if self.tab == "run_load":
            self.views.set_spacecraft(next(iter(draft.spacecraft), None), draft)
        elif self.tab == "link_tables":
            self.views.set_scenario(draft)
        else:
            self.views.set_scenario(None, draft)

    def load(self) -> None:
        self.editor.from_scenario(copy.deepcopy(self.scenario))
        self._show()

    def root(self):
        return {"run_load": lambda: self.views.run_panel, "link_tables": lambda: self.views.editor}.get(
            self.tab, lambda: self.views.page)()

    def read(self):
        return self.editor.draft_scenario()

    def skip(self, widget) -> bool:
        return False

    def settle_root(self):
        return self.views

    def close(self) -> None:
        self.views.close()
        self.views.deleteLater()
        self.editor.deleteLater()


def make_page(case: str):
    """The page of test case ``case`` (:func:`cases`): one part of the page when it is probed in parts."""
    name, part = split_case(case)
    kind, prefix, where, mutate, _claims = PAGES[name]
    scenario = _scenario(_template(prefix), mutate)
    page = (ModelPage(case, scenario, where) if kind == "model" else BudgetsPage(case, scenario, where)
            if kind == "budgets" else EditorPage(case, scenario, where))
    if part:
        chosen = _Chosen(name, part)
        page.keep, page.table_rows = chosen.keep, chosen.table_rows
    return page


def probe_page(name: str, qapp) -> list:
    """The probes' results on page ``name`` (a test case of :func:`cases`)."""
    import field_probe as fp
    from PySide6.QtCore import QCoreApplication, QEvent

    def settle_events() -> None:
        qapp.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    page = make_page(name)
    try:
        return fp.Prober(page, settle_events).run()
    finally:
        page.close()
        settle_events()


def claimed(claims) -> list:
    """The (record, field) keys of ``claims``, without the fields of :data:`NOT_IN_A_FORM`."""
    import field_probe as fp

    keys = []
    for claim in claims:
        record, _, field = claim.partition(".")
        fields = [field] if field else [f.name for f in dataclasses.fields(fp._record_class(record))
                                        if fp.field_shape(record, f.name) != "record"]
        keys += [(record, f) for f in fields if (record, f) not in NOT_IN_A_FORM]
    return keys


def failures(name: str, results: list) -> list:
    """What does not pass of what page ``name`` (a test case of :func:`cases`) claims: (record, field, why)."""
    import field_probe as fp

    keys = case_keys(name)
    verdicts = fp.evaluate(results, keys, set())
    gaps = fp.enum_gaps(verdicts, {})
    found = []
    for key in keys:
        verdict = verdicts[key]
        why = []
        if verdict.shape == "list" and not (verdict.added and verdict.removed):
            why.append(f"list: Add {'works' if verdict.added else 'missing'}, Remove "
                       f"{'works' if verdict.removed else 'missing'}")
        elif verdict.shape == "optional" and not (verdict.added or verdict.removed):
            why.append("optional record: no widget adds or removes it")
        elif verdict.shape == "value" and not verdict.edited:
            why.append("no widget changes it")
        if key in gaps:
            why.append(f"choices not offered: {gaps[key]}")
        why += [p for p in verdict.problems if p.startswith("unit:")]
        if why:
            found.append((*key, "; ".join(why)))
    return found


# -- what each page proves ------------------------------------------------------------------------

# A template gives a page what it needs to show a field: these add what no template holds.

def _without_the_model(scenario) -> None:
    """Template 23's spacecraft without its stock 3D model (decision MDL-1),
    so that the mass, inertia and facets are typed in on the form. Its
    thermal model (template detail wave 3) names the model's parts, so it
    goes too."""
    scenario.spacecraft[0].model = None
    scenario.spacecraft[0].thermal = None


def _gain_design(scenario) -> None:
    """Template 23's spacecraft (without its model, as :func:`_without_the_model`) with its gains worked
    out from a bandwidth and a damping ratio (decision GD-1)."""
    from spacemissionstudio.engine import control_gains
    from spacemissionstudio.schema.scenario import ControlDesignConfig

    _without_the_model(scenario)
    sc = scenario.spacecraft[0]
    sc.control_design = ControlDesignConfig(natural_frequency_hz=0.02, damping_ratio=0.8, inertia_axis="mean")
    sc.control_params = dict(sc.control_params, **control_gains.design_gains(sc.control_design, sc.inertia_kg_m2))


def _attitude_timeline(scenario) -> None:
    """Template 23's spacecraft (without its model, as :func:`_without_the_model`) on an attitude timeline
    of two entries (decision AT-1): first a pass of its station that points at the station and holds a
    fixed direction, then nadir from 0 s. The form shows the first entry, whose start can change; a
    second station gives the pass a station to change to."""
    from spacemissionstudio.schema.scenario import AttitudeEntryConfig, AttitudeTargetConfig

    _without_the_model(scenario)
    second = copy.deepcopy(scenario.ground_stations[0])
    second.name, second.latitude_deg = "second-gs", second.latitude_deg - 10.0  # [deg]
    scenario.ground_stations.append(second)
    sc = scenario.spacecraft[0]
    station = scenario.ground_stations[0].name
    sc.fsw_mode, sc.fsw_params = "attitudeTimeline", {}
    sc.attitude_timeline = [
        AttitudeEntryConfig(name="pass", start="pass_start", ground_station=station, primary_axis_b=[0.0, 0.0, 1.0],
                            primary_target=AttitudeTargetConfig(kind="ground_station", name=station),
                            secondary_axis_b=[1.0, 0.0, 0.0],
                            secondary_target=AttitudeTargetConfig(kind="inertial", vector_n=[0.0, 0.0, 1.0])),
        AttitudeEntryConfig(name="nadir", start="time", time_s=0.0, primary_axis_b=[-1.0, 0.0, 0.0],
                            primary_target=AttitudeTargetConfig(kind="nadir"), secondary_axis_b=[0.0, 0.0, 1.0],
                            secondary_target=AttitudeTargetConfig(kind="orbit_normal"))]


def _third_spacecraft(scenario) -> None:
    """A third spacecraft, so a chief can be picked among two."""
    extra = copy.deepcopy(scenario.spacecraft[-1])
    extra.name = "follower-2"
    extra.phasing_keeping = extra.roe_formation = None
    scenario.spacecraft.append(extra)


def _third_spacecraft_and_a_second_target(scenario) -> None:
    """A chief to pick among two, and an ROE target after the first (whose start is day 0)."""
    _third_spacecraft(scenario)
    roe = scenario.spacecraft[1].roe_formation
    later = copy.deepcopy(roe.targets[0])
    later.start_day = 2.0
    roe.targets.append(later)


def _a_sweep(scenario) -> None:
    """A sweep of two variables, one a list and one evenly spaced."""
    from spacemissionstudio.schema.sweep import SweepConfig, SweepVariableConfig

    scenario.sweep = SweepConfig(variables=[
        SweepVariableConfig(value="orbit.altitude_km", target=scenario.spacecraft[0].name, values=[400.0, 500.0]),
        SweepVariableConfig(value="spacecraft.dry_mass_kg", target=scenario.spacecraft[0].name, start=50.0,
                            stop=150.0, count=3)])


def _a_solve(scenario) -> None:
    """A solve of the burn with every optional limit set, and a goal after
    the coast; a second spacecraft, so the goal can name another."""
    from spacemissionstudio.schema.solve import SolveConfig, SolveGoalConfig, SolveVariableConfig

    _second_spacecraft(scenario)

    scenario.solve = SolveConfig(
        variables=[SolveVariableConfig("maneuver.delta_v_x_m_s", "Prograde raise burn", perturbation=0.01,
                                       minimum=0.0, maximum=100.0, max_step=5.0)],
        goals=[SolveGoalConfig("Coast after burn", scenario.spacecraft[0].name, "radius_km", 6900.0, 0.5)])


def _own_atmosphere_table(scenario) -> None:
    """Template 23 with the tabular model on a table of your own, so the
    file field is on and the "user" table is the one chosen (decision
    AT-1): without a file a scenario that picks it is not valid, so no
    widget can pick it from another table."""
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="sms-probe-table-"))
    (folder / "table.csv").write_text("altitude_km,density_kg_m3\n0,1.2\n100,5.0e-7\n", encoding="utf-8")
    weather = scenario.space_weather
    weather.atmosphere_model, weather.atmosphere_table = "tabular", "user"
    weather.atmosphere_table_file = str(folder / "table.csv")


#: The fields of the space weather that the "general" page shows from its
#: template; the table and its file are proven with a table of your own.
_OWN_TABLE_FIELDS = ("atmosphere_table", "atmosphere_table_file")


def _second_spacecraft(scenario) -> None:
    """A second spacecraft, so a requirement can name another."""
    extra = copy.deepcopy(scenario.spacecraft[0])
    extra.name = "sat-2"
    scenario.spacecraft.append(extra)


def _attribute_dispersion_first(scenario) -> None:
    """A dispersion of a module attribute, first, as the page shows the first
    row's form, so its target can be set (decision MCA-1)."""
    from spacemissionstudio.schema.scenario import DispersionConfig

    scenario.monte_carlo.dispersions.insert(0, DispersionConfig("", "attribute", "uniform", bounds=[0.05, 0.09],
                                                                target="sat-1_mrpFeedback.K"))


def _second_station_and_a_gain_table(scenario) -> None:
    """A second ground station to point at, and an antenna given by its gain table."""
    station = copy.deepcopy(scenario.ground_stations[0])
    station.name = "second-gs"
    scenario.ground_stations.append(station)
    rf = scenario.spacecraft[0].rf_link
    rf.antenna_pattern, rf.antenna_boresight_b = "table", [0.0, 0.0, 1.0]
    rf.antenna_gain_table = [[0.0, 6.0], [30.0, 4.0], [60.0, 0.0], [90.0, -6.0]]


def _sun_heading_bound(scenario) -> None:
    """The Sun heading's navigation error with a bound, so its step can be set."""
    nav = scenario.spacecraft[0].navigation_error
    nav.sun_bound_deg = 1.0


def _radiative_link(scenario) -> None:
    from spacemissionstudio.schema.thermal import ThermalRadiativeLinkConfig

    thermal = scenario.spacecraft[0].thermal
    thermal.radiative_links.append(ThermalRadiativeLinkConfig("rad-1", thermal.nodes[0].name, thermal.nodes[1].name,
                                                              0.05))


def _thermal_wave2(scenario) -> None:
    """A radiative link (:func:`_radiative_link`), and values in the cells template 33 leaves blank: the
    cases' flight fields (thermal review R6), the margins (R5) and the ray-traced radiation (R8)."""
    from spacemissionstudio.schema.thermal import ThermalMarginsConfig, ThermalRadiationConfig

    _radiative_link(scenario)
    thermal = scenario.spacecraft[0].thermal
    thermal.cases[0].epoch_utc = "2030-03-01T00:00:00"
    thermal.cases[0].attitude = "hillPoint"
    thermal.cases[1].beta_extreme = "highest"
    thermal.cases[2].beta_target_deg = 10.0
    thermal.margins = ThermalMarginsConfig(2.0, 5.0, 3.0)
    thermal.radiation = ThermalRadiationConfig(True, True, 32, 1000, arrays=True)  # driven_arrays needs arrays


def _thermal_tables(scenario) -> None:
    """A confidence for the thermal Monte Carlo, a specific heat table and a conductor of a material with
    its conductivity table: blank cells in the template."""
    from spacemissionstudio.schema.thermal import ThermalConductorConfig

    thermal = scenario.spacecraft[0].thermal
    thermal.monte_carlo.confidence = 0.9
    thermal.nodes[0].specific_heat_table = [[0.0, 900.0], [50.0, 950.0]]
    thermal.conductors.append(ThermalConductorConfig(
        name="probe rod", a="bus", b="battery", kind="material", material="aluminium_6061_t6",
        conductivity_table=[[0.0, 150.0], [100.0, 160.0]], length_m=0.1, section_m2=0.0001))


def _observer(scenario) -> None:
    from spacemissionstudio.schema.scenario import ObserverSiteConfig

    scenario.spacecraft[0].model_analyses.observers.append(ObserverSiteConfig("obs-1", 48.0, 11.0, 500.0, 15.0))


def _model_extras(scenario) -> None:
    """A material of the model's own, a face property, and typed mass properties."""
    from spacemissionstudio.schema.scenario import FacePropertyConfig, MaterialConfig, ModelMassPropertiesConfig

    model = scenario.spacecraft[0].model
    model.materials.append(MaterialConfig("probe-alloy", density_kg_m3=2700.0, melting_temperature_k=850.0,
                                          heat_of_fusion_j_kg=390000.0, specific_heat_j_kg_k=900.0, emissivity=0.1,
                                          solar_absorptance=0.2, ao_erosion_yield_cm3_atom=1e-24, source="probe"))
    model.face_properties.append(FacePropertyConfig(model.parts[0].name, "+x", "probe-alloy", 0.2, 0.1))
    model.mass_properties_source = "typed"
    model.mass_properties = ModelMassPropertiesConfig(50.0, [0.0, 0.0, 0.1], [2.0, 0, 0, 0, 2.0, 0, 0, 0, 2.0])


def _model_groups(scenario) -> None:
    """Two groups of the model, so the Groups tab's form (one group in the other) has a choice."""
    from spacemissionstudio.schema.scenario import ModelGroupConfig

    model = scenario.spacecraft[0].model
    model.groups += [ModelGroupConfig("probe wing", [0.0, 1.0, 0.0]), ModelGroupConfig("probe frame", [0.0, 0.0, 0.5])]


def _model_groups_and_joint(scenario) -> None:
    """The two groups of :func:`_model_groups` and a joint on the first part, so the Joints tab has a form;
    the first sensor and wheel unmounted, so the Equipment tab can mount them."""
    from spacemissionstudio.schema.scenario import ModelJointConfig

    _model_groups(scenario)
    model = scenario.spacecraft[0].model
    model.joints.append(ModelJointConfig("probe hinge", parts=[model.parts[0].name]))
    sc = scenario.spacecraft[0]  # template 28 mounts its units: the Equipment tab's first sensor and first wheel
    sc.sensors[0].mount = sc.actuators[0].mount = None  # unmounted, as the tab's Mount button needs


def _locks_and_what_ifs(scenario) -> None:
    """A locked activity, a what-if event and a detector, which the template does not hold."""
    from spacemissionstudio.schema.operations import DetectorConfig, LockedActivityConfig, WhatIfConfig

    ops = scenario.operations
    ops.locked.append(LockedActivityConfig("lock-1", ops.spacecraft[0].spacecraft, ops.activity_types[0].name,
                                           "2030-06-04T10:00:00Z", "2030-06-04T10:05:00Z",
                                           target=ops.targets[0].name))
    ops.what_if.append(WhatIfConfig("station_outage", at_utc="2030-06-05T00:00:00Z",
                                    until_utc="2030-06-05T06:00:00Z", station=ops.stations[0].station))
    ops.spacecraft[0].detector = DetectorConfig(5.5, 580.0, 2.0)
    day = ("2030-06-04T00:00:00Z", "2030-06-05T00:00:00Z")
    ops.targets[0].valid_utc = list(day)
    ops.requests[0].window_utc = list(day)
    for station in ops.stations:
        station.unavailable_utc = [list(day)]
    ops.spacecraft[0].exclusions_utc = [list(day)]
    area = copy.deepcopy(ops.targets[1])
    area.name, area.kind = "probe-area", "polygon"
    area.latitude_deg = area.longitude_deg = None
    area.cell_km, area.min_coverage, area.valid_utc = 10.0, 0.5, list(day)
    area.vertices_deg = [[51.0, 4.0], [51.0, 5.0], [52.0, 5.0], [52.0, 4.0]]
    ops.targets.insert(0, area)
    other = copy.deepcopy(next(a for a in ops.activity_types if a.name == ops.requests[0].activity))
    other.name = "star cal 2"  # a second activity the request can take
    ops.activity_types.append(other)


def _no_thermal(scenario) -> None:
    """Template 26's spacecraft without its thermal model (template detail
    wave 3), which takes its camera's heat: removing the camera would be
    refused as a broken reference."""
    scenario.spacecraft[0].thermal = None


def _tracking_arrays(scenario) -> None:
    """Template 27's arrays on drives: the first Sun tracking between end
    stops and drawing power, the second on two axes, so the stops, the
    elevation fields and the drive power (decisions SAD-8 to SAD-10) are
    values a cell can change."""
    first, second = scenario.spacecraft[0].solar_arrays[:2]
    first.drive, first.drive_min_angle_deg, first.drive_max_angle_deg = "sun_tracking", -170.0, 170.0
    first.drive_power_w = 5.0
    second.drive, second.drive_elevation_limit_deg, second.drive_initial_elevation_deg = \
        "sun_tracking_two_axis", 45.0, 5.0


def _slosh(scenario) -> None:
    """Template 27's spacecraft with a propellant slosh mode (schema 20, decisions SL-1 to SL-6)."""
    from spacemissionstudio.schema.scenario import SloshConfig

    scenario.spacecraft[0].slosh = [SloshConfig("tank", mass_kg=2.0, position_b_m=[0.0, 0.0, 0.1],
                                                axis_b=[1.0, 0.0, 0.0], frequency_hz=0.2, damping_ratio=0.01)]


def _arm_and_boom(scenario) -> None:
    """Template 27's spacecraft with an arm of two segments and a boom (schema 39, decisions MB-1 to MB-8)."""
    from spacemissionstudio.schema.scenario import HingedSegmentConfig, SlidingSegmentConfig

    scenario.spacecraft[0].hinged_segments = [
        HingedSegmentConfig("upper", moves=[[10.0, 30.0]]),
        HingedSegmentConfig("fore", attached_to="upper", center_of_mass_b_m=[0.5, 0.0, 0.0])]
    scenario.spacecraft[0].sliding_segments = [SlidingSegmentConfig("mast")]


def _tracking_arrays_slosh_and_arms(scenario) -> None:
    """Template 27's spacecraft with all that moves on it: arrays on drives, a slosh mode, an arm and a boom."""
    _tracking_arrays(scenario)
    _slosh(scenario)
    _arm_and_boom(scenario)


def _a_docking(scenario) -> None:
    """The first two spacecraft joined during the run (schema 41, decisions MB-13 to MB-18), the first with an arm that could
    have the port: each field counts."""
    from spacemissionstudio.schema.arms import HingedSegmentConfig
    from spacemissionstudio.schema.docking import ApproachConfig, DockingConfig

    names = [spacecraft.name for spacecraft in scenario.spacecraft]
    scenario.spacecraft[0].hinged_segments = [HingedSegmentConfig("arm")]
    scenario.dockings = [DockingConfig("port", *names[:2], starts_docked=False, release_at_s=600.0,
                                       separation_speed_m_s=0.1, approach=ApproachConfig())]


def _contact_studies(scenario) -> None:
    """A study at the ports of a docking; its spacecraft, the ground and the gravity count in one over ground (schema
    42, decision MB-19), which the page shows when its study is selected."""
    from spacemissionstudio.schema.contact import ContactStudyConfig

    _a_docking(scenario)
    scenario.contact_studies = [ContactStudyConfig("touch", docking="port")]


def _a_landing(scenario) -> None:
    """A study of the first spacecraft over ground."""
    from spacemissionstudio.schema.contact import ContactStudyConfig

    scenario.contact_studies = [ContactStudyConfig("drop", spacecraft=scenario.spacecraft[0].name, gravity_m_s2=1.62)]


def _a_camera(scenario) -> None:
    """A payload of the first spacecraft that takes frames, so the pixels along count too (schema 45, decision PAY-1),
    and a second one, which can be removed."""
    from spacemissionstudio.schema.payloads import OpticalConfig

    camera = OpticalConfig(scan="frame", integration_ms=0.1)
    camera.bands = camera.bands[:2]
    scenario.payloads = PayloadsConfig(items=[
        PayloadConfig("camera", spacecraft=[scenario.spacecraft[0].name], optical=camera),
        PayloadConfig("other", optical=OpticalConfig())])


def _a_radar(mode: str):
    """A payload with the values of a radar in ``mode``: each mode has rows of its own (decision PAY-11)."""
    def change(scenario) -> None:
        scenario.payloads = PayloadsConfig(items=[PayloadConfig("radar", "radar", radar=RadarConfig(mode=mode))])
    return change


def _an_infrared(detector: str, scan: str = "line"):
    """A payload with the values of an infrared camera with this detector: each one has rows of its own (PAY-13)."""
    def change(scenario) -> None:
        scenario.payloads = PayloadsConfig(items=[PayloadConfig(
            "infrared", "infrared", infrared=InfraredConfig(detector=detector, scan=scan))])
    return change


def _an_altimeter(sensor: str):
    """An altimeter with these pulses: each kind of them has rows of its own (PAY-21)."""
    def change(scenario) -> None:
        scenario.payloads = PayloadsConfig(items=[PayloadConfig("altimeter", "altimeter", altimeter=AltimeterConfig(sensor=sensor))])
    return change


#: The rows of a radar altimeter only.
_RADAR_PULSES = ("frequency_ghz", "bandwidth_mhz", "pulse_us", "peak_power_w", "antenna_diameter_m", "antenna_efficiency",
                 "noise_figure_db", "losses_db", "backscatter_db", "wave_height_m")


def _an_occultation(scenario) -> None:
    """A receiver of weather profiles: with one system, its tick could not be taken away."""
    scenario.payloads = PayloadsConfig(items=[PayloadConfig("profiler", "occultation", occultation=OccultationConfig())])


def _a_watcher(scenario) -> None:
    """A camera for debris with two targets, so Remove leaves one."""
    scenario.payloads = PayloadsConfig(items=[PayloadConfig("watcher", "surveillance", surveillance=SurveillanceConfig(
        targets=[SpaceTargetConfig("stage", 4.0), SpaceTargetConfig("fragment", 0.1)]))])


def _a_broadband(scenario) -> None:
    """A broadband antenna with two places, so Remove leaves one."""
    scenario.payloads = PayloadsConfig(items=[PayloadConfig("beams", "broadband", power_w=250.0, broadband=BroadbandConfig(
        places=[UserPlaceConfig("north", 50.0, 10.0), UserPlaceConfig("south", -50.0, 10.0)]))])


def _a_receiver(scenario) -> None:
    """A receiver with two regions, so Remove leaves one."""
    scenario.payloads = PayloadsConfig(items=[PayloadConfig("receiver", "receiver", receiver=ReceiverConfig(
        regions=[TrafficRegionConfig("north", 50.0), TrafficRegionConfig("south", -30.0)]))])


def _no_pointing_budget(scenario) -> None:
    """The budgets section without its pointing budget, so Add pointing budget makes one."""
    scenario.spacecraft[0].budgets.pointing = None


def _run_load(scenario) -> None:
    """A run that draws the system modes, with a hold power on the first of two buses."""
    from spacemissionstudio.schema.budgets import PointingLoadConfig, RunPowerConfig, SourcedValue

    spacecraft = scenario.spacecraft[0]
    section = spacecraft.budgets
    if len(section.buses) == 1:
        section.buses.append(dataclasses.replace(section.buses[0], name="second bus"))
    section.run = RunPowerConfig(section.modes[0].name, False, [
        PointingLoadConfig(spacecraft.fsw_mode, SourcedValue(3.0, "a data sheet"), section.buses[0].name)])


def _link_tables(scenario) -> None:
    """Two entries of each link table, the first of each used by the downlink."""
    from spacemissionstudio.engine.link_tables import reference_rows
    from spacemissionstudio.schema.budgets import AttenuationTableConfig, LinkTablesConfig

    ebn0 = reference_rows()[:2]
    tables = [AttenuationTableConfig(name, "a study", rows=[[10.0, 3.0], [90.0, 1.0]], frequency_hz=8.2e9)
              for name in ("clear", "rain")]
    scenario.spacecraft[0].budgets.link_tables = LinkTablesConfig(ebn0, tables, ebn0[0].name, "clear")


# name: (kind, template, where, mutate, claims). The kind is "editor" (the Scenario editor: "where" lists
# its pages), "model" (the 3D model editor of spacecraft "where") or "budgets" ("where": "equipment",
# Spacecraft model › Equipment list, slice M-1; "pointing", Attitude › Pointing budget, slice A-1; "run_load",
# Power › Power modes; "link_tables", Comms › Eb/N0 and attenuation). A claim is "Record" (each field of it) or "Record.field".
PAGES: dict[str, tuple] = {
    "general": ("editor", "23", ("general", "environment", "spacecraft", "stations", "station 0"), None,
         ("Scenario.name", "Scenario.epoch_utc", "Scenario.simulation_mode", "Scenario.spacecraft",
          "Scenario.ground_stations", "Scenario.description", "GravityConfig", "GroundStationConfig",
          *(f"SpaceWeatherConfig.{f.name}" for f in dataclasses.fields(SpaceWeatherConfig)
            if f.name not in _OWN_TABLE_FIELDS), "SimSettings")),
    "general_own_table": ("editor", "23", ("environment",), _own_atmosphere_table,
         tuple(f"SpaceWeatherConfig.{name}" for name in _OWN_TABLE_FIELDS)),
    "links": ("editor", "49", ("links",), None,
         ("Scenario.links", "LinkConfig")),
    "docking": ("editor", "21", ("docking",), _a_docking,
         ("Scenario.dockings", "DockingConfig", "ApproachConfig")),
    "contact": ("editor", "21", ("contact",), _contact_studies,
         ("Scenario.contact_studies", "ContactStudyConfig")),
    "contact over ground": ("editor", "21", ("contact",), _a_landing,
         ("ContactStudyConfig.spacecraft", "ContactStudyConfig.down_b", "ContactStudyConfig.gravity_m_s2",
          "ContactStudyConfig.slope_deg")),
    "payloads": ("editor", "32", ("payloads",), _a_camera,
         ("PayloadsConfig.items", *(
             f"PayloadConfig.{f.name}" for f in dataclasses.fields(PayloadConfig)
             if f.name not in ("kind", *PAYLOAD_KINDS)),
          "OpticalConfig", "OpticalBandConfig")),
    "payloads, cooled infrared": ("editor", "32", ("payloads",), _an_infrared("photon"),
         ("InfraredBandConfig", *(f"InfraredConfig.{f.name}" for f in dataclasses.fields(InfraredConfig)
                                  if f.name not in ("netd_mk", "netd_f_number", "time_constant_ms", "pixels_along")))),
    "payloads, uncooled infrared": ("editor", "32", ("payloads",), _an_infrared("bolometer", "frame"),
         tuple(f"InfraredConfig.{name}" for name in ("netd_mk", "netd_f_number", "time_constant_ms", "pixels_along"))),
    "payloads, radar altimeter": ("editor", "32", ("payloads",), _an_altimeter("radar"),
         tuple(f"AltimeterConfig.{name}" for name in _RADAR_PULSES)),
    "payloads, laser altimeter": ("editor", "32", ("payloads",), _an_altimeter("laser"),
         tuple(f"AltimeterConfig.{f.name}" for f in dataclasses.fields(AltimeterConfig) if f.name not in _RADAR_PULSES)),
    "payloads, occultation": ("editor", "32", ("payloads",), _an_occultation, ("OccultationConfig",)),
    "payloads, surveillance": ("editor", "32", ("payloads",), _a_watcher, ("SurveillanceConfig", "SpaceTargetConfig")),
    "payloads, broadband": ("editor", "32", ("payloads",), _a_broadband, ("BroadbandConfig", "UserPlaceConfig")),
    "payloads, receiver": ("editor", "32", ("payloads",), _a_receiver, ("ReceiverConfig", "TrafficRegionConfig")),
    "payloads, strip radar": ("editor", "32", ("payloads",), _a_radar("strip"),
         ("Scenario.payloads", *(f"RadarConfig.{f.name}" for f in dataclasses.fields(RadarConfig)
                                 if f.name not in ("steering_deg", "scene_length_km")))),
    "payloads, spotlight radar": ("editor", "32", ("payloads",), _a_radar("spotlight"),
         ("RadarConfig.steering_deg", "RadarConfig.scene_length_km")),
    "sequence": ("editor", "46", ("sequence",), None,
         ("Scenario.mission_sequence", "Command")),
    "sweep": ("editor", "01", ("sweep",), _a_sweep,
         ("Scenario.sweep", "SweepConfig", "SweepVariableConfig")),
    "solve": ("editor", "08", ("solve",), _a_solve,
         ("Scenario.solve", "SolveConfig", "SolveVariableConfig", "SolveGoalConfig")),
    "monte_carlo": ("editor", "37", ("monte_carlo",), _second_spacecraft,
         ("MonteCarloConfig", *(f"DispersionConfig.{f.name}" for f in dataclasses.fields(DispersionConfig)
                                if f.name != "target"), "MonteCarloRequirementConfig", "MonteCarloOutcomeConfig")),
    "monte_carlo_attribute": ("editor", "37", ("monte_carlo",), _attribute_dispersion_first,
         ("DispersionConfig.target",)),
    "operations": ("editor", "35", ("operations",), _locks_and_what_ifs,
         ("Scenario.operations", "HorizonConfig", "GeometryConfig", "OperationsConfig.targets",
          "OperationsConfig.activity_types", "OperationsConfig.requests", "OperationsConfig.stations",
          "OperationsConfig.what_if", "TargetConfig", "ActivityTypeConfig", "RequestConfig.name",
          "RequestConfig.activity", "RequestConfig.priority", "RequestConfig.count", "RequestConfig.per",
          "RequestConfig.window_utc", "RequestConfig.at_utc", "RequestConfig.enabled", "StationPlanningConfig",
          "SpacecraftPlanningConfig.default_pointing", "SpacecraftPlanningConfig.contact_activity",
          "SpacecraftPlanningConfig.contact_priority", "SpacecraftPlanningConfig.min_soc",
          "SpacecraftPlanningConfig.max_activities_per_orbit", "SpacecraftPlanningConfig.max_activities_per_day",
          "SpacecraftPlanningConfig.max_contact_s_per_day", "SpacecraftPlanningConfig.exclusions_utc",
          "SpacecraftPlanningConfig.star_tracker_exclusion", "AgilityConfig", "DetectorConfig",
          "ContingencyConfig", "SchedulerConfig", "WhatIfConfig", "VerificationConfig")),
    "operations_36": ("editor", "36", ("operations",), None,
         ("RequestConfig.spacecraft", "OperationsConfig.spacecraft", "SpacecraftPlanningConfig.spacecraft",
          "SpacecraftPlanningConfig.detector")),
    "spacecraft_23": ("editor", "23", ("spacecraft 0",), _without_the_model,
         ("SpacecraftConfig.name", "SpacecraftConfig.dry_mass_kg", "SpacecraftConfig.inertia_kg_m2",
          "SpacecraftConfig.center_of_mass_b_m", "SpacecraftConfig.sigma_bn_init",
          "SpacecraftConfig.omega_bn_b_init_rad_s", "SpacecraftConfig.enable_drag",
          "SpacecraftConfig.drag_coeff", "SpacecraftConfig.drag_area_m2", "SpacecraftConfig.enable_srp",
          "SpacecraftConfig.srp_coeff", "SpacecraftConfig.srp_area_m2", "SpacecraftConfig.facets",
          "SpacecraftConfig.enable_gravity_gradient", "SpacecraftConfig.sensors", "SpacecraftConfig.actuators",
          "SpacecraftConfig.fsw_mode", "SpacecraftConfig.fsw_params", "SpacecraftConfig.control_params",
          "SpacecraftConfig.power", "SpacecraftConfig.rf_link", "SpacecraftConfig.data_handling",
          "SpacecraftConfig.station_keeping", "SpacecraftConfig.geo_station_keeping",
          "SpacecraftConfig.optical_navigation", "SpacecraftConfig.landmark_navigation",
          "SpacecraftConfig.constant_thrust", "SpacecraftConfig.navigation_error",
          "SpacecraftConfig.propellant_budget", "SpacecraftConfig.model_analyses", "OrbitIC.type",
          "OrbitIC.semi_major_axis_km", "OrbitIC.eccentricity", "OrbitIC.inclination_deg", "OrbitIC.raan_deg",
          "OrbitIC.arg_periapsis_deg", "OrbitIC.anomaly_type", "OrbitIC.true_anomaly_deg",
          "OrbitIC.mean_anomaly_deg", "OrbitIC.position_km", "OrbitIC.velocity_km_s", "FacetConfig",
          "SensorConfig.kind", "SensorConfig.name", "SensorConfig.params", "ActuatorConfig.kind",
          "ActuatorConfig.name", "ActuatorConfig.params", "PowerConfig", "RFLinkConfig.tx_power_w",
          "RFLinkConfig.frequency_hz", "RFLinkConfig.data_rate_bps", "RFLinkConfig.tx_antenna_gain_dbi",
          "RFLinkConfig.implementation_loss_db", "RFLinkConfig.required_ebno_db",
          "RFLinkConfig.antenna_beamwidth_deg", "RFLinkConfig.antenna_front_to_back_db",
          "RFLinkConfig.antenna_boresight_b", "DataHandlingConfig.storage_capacity_gbit",
          "DataHandlingConfig.transmitter_power_w", "InstrumentConfig", "StationKeepingConfig",
          "GeoStationKeepingConfig", "OpticalNavigationConfig", "LandmarkNavigationConfig",
          "ConstantThrustConfig", "MagneticMomentumManagementConfig", "NavigationErrorConfig.attitude_bound_deg",
          "NavigationErrorConfig.rate_bound_deg_s", "NavigationErrorConfig.sun_bound_deg",
          "NavigationErrorConfig.position_bound_m", "NavigationErrorConfig.velocity_bound_m_s",
          "NavigationErrorConfig.seed", "NavigationErrorConfig.blinded_drift_deg_h", "PropellantBudgetConfig", "ModelAnalysesConfig.sensor_blinding",
          "ModelAnalysesConfig.disturbance_torques", "ModelAnalysesConfig.residual_dipole_a_m2",
          "ModelAnalysesConfig.samples")),
    "spacecraft_timeline": ("editor", "23", ("spacecraft 0",), _attitude_timeline,
         ("SpacecraftConfig.attitude_timeline", "AttitudeEntryConfig", "AttitudeTargetConfig")),
    "spacecraft_gain_design": ("editor", "23", ("spacecraft 0",), _gain_design,
         ("SpacecraftConfig.control_design", "ControlDesignConfig")),
    "spacecraft_05": ("editor", "05", ("spacecraft 1",), _third_spacecraft,
         ("SpacecraftConfig.phasing_keeping", "PhasingKeepingConfig")),
    "spacecraft_29": ("editor", "29", ("spacecraft 1",), _third_spacecraft_and_a_second_target,
         ("SpacecraftConfig.roe_formation", "RoeFormationConfig", "RoeTargetConfig")),
    "spacecraft_12": ("editor", "12", ("spacecraft 0",), None,
         ("MomentumDumpingConfig", "SpacecraftConfig.fuel_tank", "FuelTankConfig")),
    "spacecraft_19": ("editor", "19", ("spacecraft 0",), _second_station_and_a_gain_table,
         ("RFLinkConfig.antenna_pattern", "RFLinkConfig.antenna_gain_table", "SpacecraftConfig.comms_pointing",
          "CommsPointingConfig")),
    "spacecraft_26": ("editor", "26", ("spacecraft 0",), _no_thermal,
         ("DataHandlingConfig.instruments", "SpacecraftConfig.facet_shadowing",
          "SpacecraftConfig.earth_radiation_pressure")),
    "spacecraft_27": ("editor", "27", ("spacecraft 0",), _tracking_arrays_slosh_and_arms,
         ("SpacecraftConfig.solar_arrays", "SolarArrayConfig", "SpacecraftConfig.slosh", "SloshConfig",
          "SpacecraftConfig.hinged_segments", "HingedSegmentConfig", "SpacecraftConfig.sliding_segments",
          "SlidingSegmentConfig")),
    "spacecraft_32": ("editor", "32", ("spacecraft 0",), _observer,
         ("ModelAnalysesConfig.antenna_obstruction", "ModelAnalysesConfig.array_shading",
          "ModelAnalysesConfig.surface_exposure", "ModelAnalysesConfig.brightness",
          "ModelAnalysesConfig.observers", "ObserverSiteConfig")),
    "spacecraft_33": ("editor", "33", ("spacecraft 0",), _thermal_wave2,
         ("SpacecraftConfig.thermal", "ThermalNodeConfig.name", "ThermalNodeConfig.capacitance_j_k",
          "ThermalNodeConfig.mass_kg", "ThermalNodeConfig.specific_heat_j_kg_k", "ThermalNodeConfig.material",
          "ThermalNodeConfig.operating_c", "ThermalNodeConfig.survival_c", "ThermalNodeConfig.initial_c",
          "ThermalFaceConfig", "ThermalConductorConfig.name", "ThermalConductorConfig.a",
          "ThermalConductorConfig.b", "ThermalConductorConfig.conductance_w_k",
          "ThermalConductorConfig.material", "ThermalConductorConfig.conductivity_w_m_k",
          "ThermalConductorConfig.length_m", "ThermalConductorConfig.section_m2",
          "ThermalConductorConfig.contact_area_m2", "ThermalConductorConfig.contact_coefficient_w_m2_k",
          "ThermalHeatPipeConfig", "ThermalRadiativeLinkConfig", "ThermalDissipationConfig",
          "ThermalHeaterConfig", "ThermalEnvironmentConfig", "ThermalSolverConfig", "ThermalCaseConfig",
          "ThermalConfig.nodes", "ThermalConfig.faces", "ThermalConfig.conductors", "ThermalConfig.heat_pipes",
          "ThermalConfig.radiative_links", "ThermalConfig.dissipations", "ThermalConfig.heaters",
          "ThermalConfig.cases", "ThermalConfig.monte_carlo", "ThermalMarginsConfig", "ThermalRadiationConfig",
          "ThermalNodeConfig.mesh", "ThermalMeshConfig")),
    "spacecraft_34": ("editor", "34", ("spacecraft 0",), _thermal_tables,
         ("ThermalNodeConfig.specific_heat_table", "ThermalConductorConfig.conductivity_table",
          "ThermalMonteCarloConfig", "ThermalDispersionConfig")),
    "spacecraft_38": ("editor", "38", ("spacecraft 0",), None,
         ("SpacecraftConfig.model",)),
    "spacecraft_39": ("editor", "39", ("spacecraft 0",), None,
         ("OrbitIC.tle_line1", "OrbitIC.tle_line2")),
    "spacecraft_50": ("editor", "50", ("spacecraft 0",), None,
         ("OrbitIC.libration_system", "OrbitIC.libration_point", "OrbitIC.libration_family",
          "OrbitIC.libration_branch", "OrbitIC.libration_amplitude_km", "OrbitIC.libration_phase_deg",
          "OrbitIC.libration_y_amplitude_km", "OrbitIC.libration_z_phase_deg",
          "SpacecraftConfig.libration_station_keeping", "LibrationStationKeepingConfig")),
    "spacecraft_52": ("editor", "52", ("spacecraft 0",), None,
         ("DetumbleConfig",)),
    "spacecraft_41": ("editor", "41", ("spacecraft 0",), _sun_heading_bound,
         ("NavigationErrorConfig.attitude_step_deg", "NavigationErrorConfig.rate_step_deg_s",
          "NavigationErrorConfig.sun_step_deg", "NavigationErrorConfig.position_step_m",
          "NavigationErrorConfig.velocity_step_m_s")),
    "model_28": ("model", "28", 0, _model_groups_and_joint,
         ("SensorConfig.mount", "MountConfig", "ActuatorConfig.mount", "SpacecraftModelConfig.parts",
          "SpacecraftModelConfig.mass_properties_source", "SpacecraftModelConfig.mass_properties",
          "SpacecraftModelConfig.apply_mass_properties", "SpacecraftModelConfig.apply_facets",
          "SpacecraftModelConfig.equipment", "SpacecraftModelConfig.stowed", "SpacecraftModelConfig.materials",
          "SpacecraftModelConfig.mass_budget", "SpacecraftModelConfig.launcher", "ModelPartConfig.name",
          "ModelPartConfig.dimensions_m", "ModelPartConfig.sides", "ModelPartConfig.position_b_m",
          "ModelPartConfig.rotation_deg", "ModelPartConfig.visible", "ModelPartConfig.mass_kg",
          "ModelPartConfig.distribution", "ModelPartConfig.counts_toward_mass",
          "ModelPartConfig.in_surface_model", "ModelPartConfig.excluded_faces", "ModelPartConfig.drag_coeff",
          "ModelPartConfig.specular_coeff", "ModelPartConfig.diffuse_coeff", "ModelPartConfig.material",
          "ModelPartConfig.maturity", "ModelPartConfig.subsystem", "ModelMassPropertiesConfig",
          "MountedEquipmentConfig", "PartPoseConfig", "MaterialConfig.name", "MaterialConfig.density_kg_m3",
          "MaterialConfig.melting_temperature_k", "MaterialConfig.heat_of_fusion_j_kg",
          "MaterialConfig.specific_heat_j_kg_k", "MaterialConfig.emissivity", "MaterialConfig.solar_absorptance",
          "MaterialConfig.ao_erosion_yield_cm3_atom", "MaterialConfig.source", "MaterialConfig.conductivity_w_m_k",
          "MaterialConfig.solar_absorptance_eol", "MaterialConfig.emissivity_eol", "MaterialConfig.eol_years",
          "MassBudgetConfig.limit_source",
          "LauncherConfig.shape", "LauncherConfig.diameter_m", "LauncherConfig.height_m",
          "LauncherConfig.origin_b_m", "LauncherConfig.axis_b", "LauncherConfig.mass_limit_kg",
          "LauncherConfig.com_height_limit_m", "LauncherConfig.com_lateral_limit_m", "LauncherConfig.source",
          "SpacecraftModelConfig.groups", "ModelPartConfig.group", "ModelGroupConfig",
          "SpacecraftModelConfig.joints", "ModelJointConfig")),
    "model_32": ("model", "32", 0, _model_extras,
         ("SpacecraftModelConfig.face_properties", "FacePropertyConfig",
          "MassBudgetConfig.system_margin_percent", "MassBudgetConfig.mass_limit_kg", "LauncherConfig.width_m",
          "LauncherConfig.depth_m", "LauncherConfig.profile", "LauncherConfig.width_axis_b")),
    "model_43": ("model", "43", 0, None,
         ("ModelPartConfig.segments",)),
    "model_mesh": ("model", "43", (0, "mesh"), None,
         ("ModelPartConfig.scale",)),
    "model_antenna": ("model", "23", (0, "rf_link"), None,
         ("RFLinkConfig.antenna_mount",)),
    "budgets_equipment": ("budgets", "38", "equipment", None,
         ("BudgetBusConfig", "SourcedValue", "BudgetsConfig.equipment", "BudgetsConfig.modes",
          "BudgetEquipmentConfig", "BudgetPowerModeConfig", "BudgetModeConfig",
          "PointingRequirementConfig.modes", "PointingContributorConfig.equipment")),
    "budgets_pointing": ("budgets", "38", "pointing", None,
         ("PointingConfig", "PointingRequirementConfig.name", "PointingRequirementConfig.index",
          "PointingRequirementConfig.kind", "PointingRequirementConfig.axis",
          "PointingRequirementConfig.interpretation", "PointingContributorConfig.name",
          "PointingContributorConfig.kind", "PointingContributorConfig.behaviour",
          "PointingContributorConfig.distribution", "PointingContributorConfig.mean_arcsec",
          "PointingContributorConfig.spread_arcsec", "PointingContributorConfig.group")),
    "budgets_add": ("budgets", "22", "equipment", None,
         ("SpacecraftConfig.budgets",)),
    "budgets_add_pointing": ("budgets", "38", "pointing", _no_pointing_budget,
         ("BudgetsConfig.pointing",)),
    "budgets_run_load": ("budgets", "23", "run_load", _run_load,
         ("BudgetsConfig.run", "RunPowerConfig", "PointingLoadConfig")),
    "budgets_link_tables": ("budgets", "26", "link_tables", _link_tables,
         ("LinkTablesConfig", "EbnoRequirementConfig", "AttenuationTableConfig")),
}

# Fields no page proves, each with its reason (the page's table "Scenario fields without a form" says the
# same). A reason names the test that drives the field's own dialog or action, or the backlog item.
#: The firmware section's records (schema.firmware), by their names.
#: Every record of the section the scenario file holds; the plants' parameter records are not (``plant`` is a dict).
_FIRMWARE_RECORDS = [(name, cls) for name, cls in vars(firmware_schema).items()
                     if isinstance(cls, type) and dataclasses.is_dataclass(cls)
                     and any(record == name for record, _ in _scenario_fields())]
_RECORD = "a record the app writes, not an input"
_FIRMWARE_SETUP = ("Software › Firmware › Setup (tests/gui/test_firmware_editor.py::"
                   "test_setup_edits_the_build_bus_plant_and_a_case_with_its_lists)")
_FIRMWARE_SIL = ("Software › SIL criteria (tests/gui/test_firmware_editor.py::"
                 "test_the_sil_criteria_page_edits_criteria_and_faults)")
_FIRMWARE_WIZARD = ("New Firmware Test... sets it when it adds the project (tests/gui/test_firmware_wizard.py::"
                    "test_the_steps_go_in_order_and_create_adds_a_wheel_project)")


def _firmware_reason(record: str, name: str) -> str:
    """Where a field of the firmware section is edited, and the test that drives it."""
    if record == "LastBuild" or name == "last_build":
        return (f"{_RECORD}: Build writes it (tests/gui/test_firmware_page.py::"
                "test_build_then_run_tests_fill_the_tabs_and_the_evidence_reads_back)")
    if record in ("SilSetup", "SilFault") or (record, name) == ("FirmwareConfig", "sil"):
        return _FIRMWARE_SIL
    if record == "InterfaceRef" or (record, name) in (("FirmwareProject", "id"), ("FirmwareProject", "spacecraft"),
                                                      ("FirmwareProject", "devices"), ("FirmwareConfig", "projects")):
        return _FIRMWARE_WIZARD
    if (record, name) == ("FirmwareConfig", "version"):
        return "the section's format version, written on save"
    return _FIRMWARE_SETUP


NOT_IN_A_FORM: dict[tuple, str] = {
    ("Scenario", "schema_version"): "the file format's version, written on save",
    ("Scenario", "scenario_id"): "which study the file is (audit HF-06): the app gives it, a save writes it",
    ("Scenario", "configuration"): "not in the file: read from the configuration file config_file names",
    ("Scenario", "config_file"): "Scenario › Assumptions picks the file in a file dialog "
                                 "(tests/gui/test_assumptions_page.py::test_the_editor_takes_the_pages_file_and_its_values)",
    **{(record, f): ("Run › Pipeline's module inspector writes each kind of override (decisions OV-18, OV-22, "
                     "OV-23; tests/gui/test_pipeline_view.py::test_override_puts_the_value_in_the_scenario_and_undo_"
                     "takes_it_back and ::test_message_and_module_overrides_go_into_the_scenario); the build, "
                     "Explain and the provenance show each override (tests/test_overrides.py)")
       for record, f in [("Scenario", "overrides")] + [("OverrideConfig", f) for f in (
           "kind", "target", "reason", "value", "file", "plugin")]},
    **{("Scenario", f): f"{_RECORD}: Software › Projects › Export... (tests/gui/test_fsw_workbench_widget.py::"
                        "test_export_from_the_tab_records_it)" for f in ("fsw_exports",)},
    **{("FswExportRecord", f): f"{_RECORD}: Export... writes it (tests/gui/test_fsw_workbench_widget.py::"
                               "test_export_from_the_tab_records_it)"
       for f in ("spacecraft", "path", "config_digest", "exported_utc", "basilisk_revision", "parts")},
    **{(record, f): f"{_RECORD}: a computed value and its reason (tests/gui/test_value_mark_views.py::"
                    "test_an_edited_value_can_be_given_a_reason)"
       for record, f in [("Scenario", "value_marks")] + [("ValueMark", f) for f in (
           "path", "state", "value", "source", "reason", "author", "time_utc")]},
    **{(record, f): f"{_RECORD}: Choose a satellite... (tests/gui/test_value_mark_views.py::"
                    "test_a_satellite_of_the_gallery_is_recorded_as_a_preset)"
       for record, f in [("Scenario", "presets")] + [("PresetRecord", f) for f in (
           "spacecraft", "preset", "values", "time_utc")]},
    **{(record, f): f"{_RECORD}: an import from a CCSDS or IDM-CIC file (tests/gui/test_ccsds_gui.py::"
                    "test_a_spacecraft_dialog_hands_on_the_orbit_import_record)"
       for record, f in [("Scenario", "imports")] + [("ImportRecord", f) for f in (
           "spacecraft", "target", "format", "source", "sha256", "values", "time_utc", "author", "details")]},
    **{("ThermalConfig", f): ("written by Spacecraft › Thermal model › Solver when a value differs from the "
                              "defaults, left out when not (the section keeps its version): its fields are "
                              f"on that page ({test})")
       for f, test in (("margins", "tests/gui/test_thermal_margins_page.py::test_the_editor_edits_the_margins"),
                       ("radiation", "tests/gui/test_thermal_radiation_page.py::"
                                     "test_the_editor_turns_on_ray_traced_radiation"))},
    **{(record, f): ("the Generate dialog's choices, kept with the model by its Keep these choices "
                     "(tests/gui/test_thermal_mesh_tab.py::test_generate_keeps_its_choices_and_opens_with_them)")
       for record, f in [("ThermalConfig", "generation")] + [
           ("ThermalGenerationConfig", f.name) for f in dataclasses.fields(ThermalGenerationConfig)] + [
           ("ThermalGenerationPartConfig", f.name) for f in dataclasses.fields(ThermalGenerationPartConfig)]},
    **{(record, "version"): "the section's format version: there is one" for record in (
        "PayloadsConfig", "ThermalConfig", "BudgetsConfig", "OperationsConfig")},
    **{(record, f): "Import .obj... sets it from the file and its options dialog (tests/gui/test_model_editor.py::"
                    "test_importing_an_obj_adds_one_part_per_group); a mesh goes with its last part"
       for record, f in [("SpacecraftModelConfig", "meshes"), ("ModelPartConfig", "mesh_index"),
                         ("ModelPartConfig", "mesh_group")] + [("ModelMeshConfig", f) for f in (
                             "path", "sha256", "units", "up_axis")]},
    **{(record, "source_id"): f"{_RECORD}: the item's ID in an IDM-CIC model (tests/gui/test_idm_import_dialog.py::"
                              "test_the_model_editor_imports_and_reimports_and_hands_the_record_on)"
       for record in ("ModelPartConfig", "MountedEquipmentConfig", "BudgetEquipmentConfig")},
    **{("ModelMassPropertiesConfig", f): "Import mass properties... reads the file (tests/gui/test_model_editor.py::"
                                         "test_mass_properties_typed_and_imported)"
       for f in ("source_file", "source_sha256", "source_path")},
    ("ModelPartConfig", "shape"): "chosen in Add's menu, which offers every shape; a part keeps its shape "
                                  "(tests/gui/test_model_editor.py::test_adding_shapes_builds_the_model_and_the_view)",
    ("ModelPartConfig", "color"): "the colour button opens the colour dialog (tests/gui/test_field_editability.py::"
                                  "test_a_parts_colour_is_chosen_in_the_colour_dialog)",
    ("PayloadConfig", "kind"): "chosen in Add's menu, which offers every kind; a payload keeps its kind "
                               "(tests/gui/test_payload_editor.py::"
                               "test_a_radar_is_added_from_the_menu_and_its_rows_follow_the_mode)",
    **{("PayloadConfig", kind): "the record of the payload's kind: it is there when the kind is, and the form has its "
                                "fields" for kind in PAYLOAD_KINDS},
    ("Command", "kind"): "chosen in Add step's menu, which offers every kind; a step keeps its kind "
                         "(tests/gui/test_mission_sequence_editor.py::test_kind_combo_disabled_when_editing_existing_command)",
    ("Command", "children"): "Add inside and Remove on the step picked (tests/gui/test_field_editability.py::"
                             "test_a_step_inside_another_is_added_and_removed)",
    ("OrbitIC", "element_frame"): "Element plane converts the elements as it switches, so the orbit stays and the "
                                  "other fields change with it; offered only around another body "
                                  "(tests/gui/test_orbit_ic_widget.py::"
                                  "test_switching_the_element_plane_converts_the_elements_and_keeps_the_orbit)",
    ("PartPoseConfig", "part"): "the part picked: a pose is given to the part selected in the list",
    ("ModelJointConfig", "groups"): "ticked in the joint's Groups menu (tests/gui/test_model_editor_joints.py::"
                                    "test_the_groups_menu_adds_and_takes_away_a_carried_group)",
    ("ModelJointConfig", "solar_array"): "chosen in the Solar array menu, which also sets the hinge line "
                                         "(tests/gui/test_model_editor_joints.py::"
                                         "test_a_solar_arrays_hinge_or_drive_axis_sets_the_line)",
    ("FacePropertyConfig", "face"): "the face of the row: the table has a row per face of the part picked",
    ("PowerMarginConfig", "maturity"): "the category of the row: the table has a row per maturity category",
    ("BudgetsConfig", "power_margins"): "a category's row: a value adds its margin, and clearing the value and the "
                                        "source takes it away (two cells; tests/gui/test_field_editability.py::"
                                        "test_a_power_margin_is_added_and_removed_in_its_row)",
    ("RunPowerConfig", "pointing_loads"): "a row per attitude mode: a power adds its entry, and clearing it takes the "
                                          "entry away (tests/gui/test_power_workspace.py::"
                                          "test_power_modes_puts_the_system_modes_into_the_run)",
    ("PointingLoadConfig", "attitude_mode"): "the attitude mode of the row: the table has a row per mode the run holds",
    ("BudgetsConfig", "link_tables"): "the first entry of a table adds the section, and removing the last takes it away "
                                      "(tests/gui/test_comms_workspace.py::"
                                      "test_the_downlink_takes_a_published_eb_n0_and_an_attenuation_table)",
    ("BudgetsConfig", "buses"): "Add Bus adds one; Remove Bus removes the bus row picked (tests/gui/"
                                "test_budgets_area.py::test_add_and_remove_items_modes_and_buses)",
    ("MassBudgetConfig", "policy"): "the library has one policy (aiaa_s120_2006): the choice offers it",
    ("MaterialConfig", "library"): "set when the material library window copies its materials into the model",
    **{(record, f): ("written by the material library window's Link (tests/gui/test_material_library_window.py::"
                     "test_a_typed_library_is_saved_and_linked_to_the_model)")
       for record, f in (("SpacecraftModelConfig", "material_library"), ("MaterialLibraryConfig", "path"),
                         ("MaterialLibraryConfig", "sha256"))},
    **{(record, f): ("cells of the Heat loads tables, typed as text (tests/gui/test_thermal_heater_control_editor.py::"
                     "test_profile_and_control_cells_round_trip)")
       for record, f in [("ThermalDissipationConfig", "profile")] + [
           ("ThermalProfileConfig", f) for f in ("kind", "factors", "table", "repeat_s")] + [
           ("ThermalHeaterControlConfig", f) for f in ("sensor_node", "backup_c", "failure", "duty", "mode_c")]},
    **{(record, f): ("the Sensors table's Add and cells (tests/gui/test_thermal_tie_ins_editor.py::"
                     "test_a_dissipation_offers_the_wheel_motor_and_a_sensor_reads_a_node)")
       for record, f in (("ThermalConfig", "sensors"), ("ThermalSensorConfig", "name"),
                         ("ThermalSensorConfig", "node"))},
    **{(record, f): ("the Mesh tab's Element moves table: Add splits a node, the cells and Take the current cut "
                     "(tests/gui/test_thermal_mesh_tab.py::"
                     "test_a_split_moves_typed_elements_to_a_new_node_and_the_view_numbers_them)")
       for record, f in [("ThermalConfig", "element_moves")] + [
           ("ThermalElementMoveConfig", f) for f in ("name", "from_node", "node", "elements", "cut")]},
    **{(record, f): ("the Parameters table's Add, cells and Remove (tests/gui/test_thermal_parameters_editor.py::"
                     "test_a_parameter_is_added_typed_and_removed)")
       for record, f in [("ThermalConfig", "parameters")] + [
           ("ThermalParameterConfig", f) for f in ("name", "value", "unit", "targets")]},
    ("LauncherConfig", "envelope"): "no launcher's envelope is sourced yet (decision D-11 of the model analyses): "
                                    "the choice offers Custom only",
    ("SpaceWeatherConfig", "source"): "\"local_file\" needs a file chosen in a file dialog "
                                      "(tests/gui/test_propagation_setup_dialog.py::"
                                      "test_space_weather_local_file_field_enabled_only_for_local_file_source)",
    ("PointingContributorConfig", "sensor"): "names a sensor of the spacecraft: Add Scenario Sensors sets it "
                                             "(tests/gui/test_budgets_pointing.py::"
                                             "test_add_scenario_sensors_adds_each_sensor_s_noise_with_its_source)",
    ("SpacecraftConfig", "momentum_dumping"): "its tick works, but the validation ties it to the actuators (wheels and "
                                              "thrusters): no template lets the tick alone validate",
    ("SpacecraftConfig", "magnetic_momentum_management"): "its tick works, but the validation ties it to the "
                                                          "actuators (wheels and torque rods)",
    ("SpacecraftConfig", "detumble"): "its tick works, but the validation ties it to the actuators: torque rods "
                                      "without magnetic momentum management need it, so template 52 cannot drop it",
    ("ThermalConductorConfig", "kind"): "the cell offers the three kinds (tests/gui/test_field_editability.py::"
                                        "test_a_thermal_cell_offers_its_choices); each kind needs its own cells first",
    ("ThermalDissipationConfig", "source"): "the cell offers the loads; a load replaces the power only after the "
                                            "power cell is cleared (one or the other)",
    ("ThermalNodeConfig", "parts"): "typed as names 'a, b'; a part belongs to one node, so moving one needs two edits",
    ("OperationsConfig", "locked"): "a plan product: Run › Plan locks and unlocks (decision FA-19; "
                                    "tests/gui/test_plan_page.py::test_lock_unlock_delete_and_move)",
    **{("LockedActivityConfig", f): "Run › Plan's Lock writes it from the plan (decision FA-19; "
                                    "tests/gui/test_plan_page.py::test_lock_unlock_delete_and_move)"
       for f in ("id", "spacecraft", "activity", "start_utc", "end_utc", "target", "station", "request")},
    # The firmware section (schema 23): New Firmware Test... adds a project, Software › Firmware › Setup
    # edits it and Software › SIL criteria the SIL entries (decisions FE-1 to FE-6); each has its own test.
    **{(record, f.name): _firmware_reason(record, f.name)
       for record, cls in _FIRMWARE_RECORDS for f in dataclasses.fields(cls)},
    ("Scenario", "firmware"): _FIRMWARE_SETUP,
    # Cells of the arms and booms tables that take a format of their own (schema 39): the name of another
    # segment, "Ixx, Iyy, Izz" and "time: target; time: target".
    **{(record, f): ("typed in its cell in a format of its own (tests/gui/test_arms_editor.py::"
                     "test_a_typed_cell_and_a_new_row_go_into_the_spacecraft)")
       for record in ("HingedSegmentConfig", "SlidingSegmentConfig") for f in ("attached_to", "inertia_kg_m2", "moves")},
    # A spacecraft's own flight software modules and modes (slice SW-22): a page of the Software area.
    **{(record, f): ("Software › Modules and modes (tests/gui/test_flight_software_editor.py::"
                     "test_modules_modes_and_changes_are_edited_and_applied)")
       for record, f in [("SpacecraftConfig", "flight_software")] + [
           (cls.__name__, f.name) for cls in (FlightSoftwareConfig, FswModuleConfig, FswModeConfig,
                                              ModeTransitionConfig) for f in dataclasses.fields(cls)]},
    # A controller of the user's own (schema 48): the group "Controller" of the spacecraft form.
    **{(cls.__name__, f.name): ("Attitude › Controller › Your own design (tests/gui/test_field_paths.py::"
                                "test_every_field_of_the_controller_has_its_path)")
       for cls in (DesignedControllerConfig, StateSpaceConfig, TorqueFilterConfig) for f in dataclasses.fields(cls)},
    # A spacecraft's ground link (schema 46): a page of the Scenario area, with tables and Apply.
    **{(record, f): ("Scenario › Ground link (tests/gui/test_ground_link_editor.py::"
                     "test_intervals_packets_and_commands_are_edited_and_applied)")
       for record, f in [("SpacecraftConfig", "ground_link")] + [
           (cls.__name__, f.name) for cls in (GroundLinkConfig, LinkPacketConfig, ProgramCommandConfig,
                                              CommandArgumentConfig) for f in dataclasses.fields(cls)]},
    # A spacecraft's settings for NASA cFS (schema 47): a page of the Scenario area, with a table and Apply.
    **{(record, f): ("Scenario › NASA cFS (tests/gui/test_cfs_editor.py::test_each_value_is_edited_and_applied)")
       for record, f in [("SpacecraftConfig", "cfs")] + [
           (cls.__name__, f.name) for cls in (CfsConfig, CfsLimitsConfig, CfsMissionConfig, CfsMessageConfig)
           for f in dataclasses.fields(cls)]},
}


# -- pages probed in parts ------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Part:
    """A part of a page that is probed in parts (:data:`PARTS`): the tables of the records ``tables``
    (``RecordTable``), only their rows ``rows`` when given; else the widgets of the spacecraft form's
    sections ``sections`` (tab titles). It proves the claims ``claims``."""

    name: str
    claims: tuple = ()
    tables: tuple = ()
    rows: range | None = None
    sections: tuple = ()


# Pages whose probe makes too many edits for one test are probed in parts, which the test workers share
# out (decision CI-16). A table goes to each part that names it, each probing its own rows; another widget
# goes to the first part whose sections hold it. The part "rest" probes each widget no part takes and
# proves each claim of the page no part names. So the parts change each widget of the page once between
# them and prove each of its claims.
# Template 33's node tables: only a row from 3 on takes a new name (measured), so the name is part nodes_b's.
_NODE_CLAIMS_33 = ("ThermalNodeConfig.capacitance_j_k", "ThermalNodeConfig.mass_kg", "ThermalNodeConfig.specific_heat_j_kg_k",
                   "ThermalNodeConfig.material", "ThermalNodeConfig.operating_c", "ThermalNodeConfig.survival_c",
                   "ThermalNodeConfig.initial_c", "ThermalNodeConfig.mesh", "ThermalMeshConfig.element_size_m",
                   "ThermalMeshConfig.thickness_m", "ThermalMeshConfig.conductivity_w_m_k", "ThermalMeshConfig.element_type")


def _claims_left(name: str, *taken: str) -> tuple:
    """Page ``name``'s claims, field by field, without those of the claims ``taken``."""
    gone = set(claimed(taken))
    return tuple(f"{record}.{field}" for record, field in claimed(PAGES[name][4]) if (record, field) not in gone)


PARTS: dict[str, tuple] = {
    "spacecraft_33": (Part("faces", ("ThermalFaceConfig",), tables=("ThermalFaceConfig",)),
                      Part("nodes_a", _NODE_CLAIMS_33, tables=("ThermalNodeConfig",), rows=range(0, 3)),
                      Part("nodes_b", ("ThermalNodeConfig.name",), tables=("ThermalNodeConfig",), rows=range(3, 12)),
                      Part("thermal", _claims_left("spacecraft_33", "ThermalFaceConfig", "ThermalNodeConfig.name",
                                                   *_NODE_CLAIMS_33), sections=("Thermal model",))),
    "spacecraft_34": (Part("faces_a", tables=("ThermalFaceConfig",), rows=range(0, 3)),
                      Part("faces_b", tables=("ThermalFaceConfig",), rows=range(3, 12)),
                      Part("conductors", ("ThermalConductorConfig.conductivity_table",),
                           tables=("ThermalConductorConfig",)),
                      Part("thermal", ("ThermalNodeConfig.specific_heat_table", "ThermalMonteCarloConfig",
                                       "ThermalDispersionConfig"), sections=("Thermal model",))),
}
REST = "rest"


def cases(every_part: bool = False) -> list:
    """The test cases of the pages that claim fields: a page's name, or "name-part" for each of its
    :data:`PARTS`. A part that proves none of the page's claims only with ``every_part``: the
    editability test has nothing to check there, ``test_field_paths.py`` checks each widget's path."""
    found = []
    for name, page in PAGES.items():
        if page[4] and name in PARTS:
            found += [f"{name}-{part}" for part in part_names(name) if every_part or case_keys(f"{name}-{part}")]
        elif page[4]:
            found.append(name)
    return sorted(found)


def part_names(name: str) -> list:
    """The parts page ``name`` is probed in: its :data:`PARTS` and the rest."""
    return [part.name for part in PARTS[name]] + [REST]


def split_case(case: str) -> tuple:
    """(page, part) of test case ``case``; the part is "" for a page probed whole."""
    name, _, part = case.partition("-")
    return name, part


def _section_of(widget) -> str:
    """The title of the spacecraft form's section that holds ``widget``, or ""."""
    node = widget
    while node is not None:
        for title, page in getattr(node, "_section_pages", {}).items():
            if page is widget or page.isAncestorOf(widget):
                return title
        node = node.parentWidget()
    return ""


def owners(parts: tuple, widget) -> list:
    """The names of the parts of :data:`PARTS` that probe ``widget``: each that names its table, else the
    first whose sections hold it, else the rest."""
    from spacemissionstudio.gui.record_table import RecordTable

    record = widget.cls.__name__ if isinstance(widget, RecordTable) else ""
    found = [part.name for part in parts if record and record in part.tables]
    if not found:
        section = _section_of(widget)
        found = [part.name for part in parts if not part.tables and section and section in part.sections][:1]
    return found or [REST]


class _Chosen:
    """Which widgets, and which rows of a table, part ``part`` of page ``name`` probes."""

    def __init__(self, name: str, part: str) -> None:
        self.parts, self.part = PARTS[name], part
        self.rows = next((p.rows for p in self.parts if p.name == part), None)

    def keep(self, _kind: str, widget) -> bool:
        return self.part in owners(self.parts, widget)

    def table_rows(self, _view) -> range | None:
        return self.rows


def case_keys(case: str) -> list:
    """The (record, field) keys test case ``case`` proves: its page's, or its part's (:data:`PARTS`)."""
    name, part = split_case(case)
    keys = claimed(PAGES[name][4])
    if not part:
        return keys
    parts = {p.name: claimed(p.claims) for p in PARTS[name]}
    if part == REST:
        taken = {key for other in parts.values() for key in other}
        return [key for key in keys if key not in taken]
    return parts[part]


# -- the tests -------------------------------------------------------------------------------------

def _named_tests() -> list:
    """The tests the reasons of :data:`NOT_IN_A_FORM` name (``file::function``)."""
    import re

    return sorted({name for reason in NOT_IN_A_FORM.values() for name in re.findall(r"tests/[\w/]+\.py::\w+", reason)})


@pytest.mark.requires_gui
@pytest.mark.parametrize("name", cases())
def test_each_field_a_page_claims_is_changed_through_its_widget(name, qapp, monkeypatch):
    """Every field page ``name`` claims takes a new value through its widget
    as a user sets it (Add and Remove for a list, a tick for an optional
    record), every choice field offers each allowed value, and a number is
    in the unit the form shows (module docstring)."""
    _answer_dialogs(monkeypatch)
    assert failures(name, probe_page(name, qapp)) == []


@pytest.mark.requires_gui
def test_a_part_of_a_page_probes_only_its_widgets_and_its_rows(qapp):
    """A surface's ``keep`` says which widgets the probe changes and its
    ``table_rows`` which rows of a table (decision CI-16); without them it
    changes every widget and each row it reaches."""
    import field_probe as fp
    from PySide6.QtWidgets import QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

    @dataclasses.dataclass
    class Record:
        first: int
        second: int
        cells: list

    class Form(fp.Surface):
        name = "form"

        def __init__(self) -> None:
            self.widget = QWidget()
            layout = QVBoxLayout(self.widget)
            self.first, self.second, self.table = QSpinBox(), QSpinBox(), QTableWidget(2, 1)
            for widget, name in ((self.first, "first"), (self.second, "second"), (self.table, "cells")):
                widget.setObjectName(name)
                layout.addWidget(widget)

        def load(self) -> None:
            self.first.setValue(1)
            self.second.setValue(2)
            for row, text in enumerate(("a", "b")):
                self.table.setItem(row, 0, QTableWidgetItem(text))

        def root(self):
            return self.widget

        def read(self):
            return Record(self.first.value(), self.second.value(),
                          [self.table.item(row, 0).text() for row in range(self.table.rowCount())])

    def probed(form) -> set:
        results = fp.Prober(form, qapp.processEvents).run()
        return {(r.label.split(":")[2], r.label.partition("|")[2].split(" col")[0]) for r in results if r.changes}

    whole = Form()
    assert probed(whole) == {("first", ""), ("second", ""), ("cells", "row 0"), ("cells", "row 1")}
    part = Form()
    part.keep = lambda _kind, widget: widget is not part.second
    part.table_rows = lambda _view: range(1, 2)
    assert probed(part) == {("first", ""), ("cells", "row 1")}
    for form in (whole, part):
        form.widget.deleteLater()


def test_the_parts_of_a_page_prove_each_of_its_claims_once():
    """A page probed in parts (:data:`PARTS`) is a page that claims fields;
    each part's claims are its page's, no claim is in two parts and the rest
    proves the claims no part names, so the parts prove what the page
    claims. Parts that probe the same table take rows that do not overlap
    and together hold each row the probe reaches, and the cases name each
    part that proves a claim."""
    import field_probe as fp

    from spacemissionstudio.gui.spacecraft_editor import TAB_TITLES

    for name, parts in PARTS.items():
        assert PAGES[name][4] and "-" not in name, name
        page = claimed(PAGES[name][4])
        proved = [key for part in part_names(name) for key in case_keys(f"{name}-{part}")]
        assert sorted(proved) == sorted(page), name
        names = [part.name for part in parts]
        assert REST not in names and len(set(names)) == len(names), name
        for i, part in enumerate(parts):
            assert bool(part.tables) != bool(part.sections) and set(part.sections) <= set(TAB_TITLES), (name, part.name)
            shared = [other.rows for other in parts if set(other.tables) & set(part.tables)]
            assert part.rows is None or set().union(*shared) >= set(range(fp.TABLE_ROWS)), (name, part.name)
            for other in parts[i + 1:]:
                if set(part.tables) & set(other.tables):
                    assert part.rows is not None and other.rows is not None and not set(part.rows) & set(other.rows), \
                        (name, part.name, other.name)
        assert {f"{name}-{part}" for part in part_names(name) if case_keys(f"{name}-{part}")} \
            == {case for case in cases() if split_case(case)[0] == name}
        assert {f"{name}-{part}" for part in part_names(name)} \
            == {case for case in cases(every_part=True) if split_case(case)[0] == name}


def test_every_field_has_a_page_or_a_reason():
    """Each field of the scenario file is claimed by a page of
    :data:`PAGES`, or is on :data:`NOT_IN_A_FORM` with its reason, never
    both. A reason that names a backlog item names one that is in
    ``BACKLOG.md``, and a test it names exists."""
    import re

    import field_probe as fp

    # A field that always holds a record (Scenario.gravity) is shown by that record's own fields.
    keys = {key for key in _scenario_fields() if fp.field_shape(*key) != "record"}
    claims = {key for _kind, _template, _where, _mutate, page in PAGES.values() for key in claimed(page)}
    assert sorted(keys - claims - set(NOT_IN_A_FORM)) == []
    assert sorted(claims & set(NOT_IN_A_FORM)) == []
    assert sorted(set(NOT_IN_A_FORM) - set(_scenario_fields())) == []
    root = Path(__file__).resolve().parents[2]
    backlog = (root / "BACKLOG.md").read_text(encoding="utf-8")
    for key, reason in NOT_IN_A_FORM.items():
        assert reason.strip(), key
        for item in re.findall(r"backlog item \"([^\"]+)\"", reason):
            assert item in backlog, (key, item)
    for name in _named_tests():
        file, _, function = name.partition("::")
        text = (root / file).read_text(encoding="utf-8")
        assert re.search(rf"^def {function}\(", text, re.MULTILINE), name


# -- the fixes the strict test found ---------------------------------------------------------------

@pytest.mark.requires_gui
def test_an_optional_groups_tick_is_applied(qtbot):
    """Unticking a spacecraft's Power budget removes it from the scenario:
    a checkable group's tick was no edit to the page, so it applied only
    with the next other edit."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    scenario = _scenario(_template("23"), None)
    # 23's thermal model takes the avionics' heat from the power budget's bus load (template detail wave 3),
    # so without the budget it is refused; this test is about the tick, not that reference.
    scenario.spacecraft[0].thermal = None
    editor.from_scenario(scenario)
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    assert editor.to_scenario().spacecraft[0].power is not None
    form.power_group.setChecked(False)
    assert editor.to_scenario().spacecraft[0].power is None


@pytest.mark.requires_gui
def test_a_removed_table_row_and_a_thermal_cell_are_applied(qtbot):
    """A facet row removed, and a thermal model's cell set, reach the
    scenario: neither was an edit the spacecraft page saw."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    def page(template: str):
        editor = ScenarioEditorWidget()
        qtbot.addWidget(editor)
        editor.from_scenario(_scenario(_template(template), None))
        editor.show_spacecraft(0)
        editor._spacecraft_nodes[0].form.build_sections()
        return editor, editor._spacecraft_nodes[0].form

    editor, form = page("23")
    facets = len(editor.to_scenario().spacecraft[0].facets)
    form.facet_table.table.removeRow(0)
    assert len(editor.to_scenario().spacecraft[0].facets) == facets - 1
    editor, form = page("33")
    heater = form.thermal_group.tables["heaters"]
    heater.set_cell(0, 2, "7.5")
    assert editor.to_scenario().spacecraft[0].thermal.heaters[0].power_w == 7.5


@pytest.mark.requires_gui
def test_a_thermal_cell_offers_its_choices(qtbot):
    """A conductor's kind and its nodes, a face's part and coating offer
    the values there are, in an editable choice."""
    from PySide6.QtWidgets import QComboBox, QStyleOptionViewItem

    from spacemissionstudio.gui.thermal_editor import ThermalGroup
    from spacemissionstudio.schema import thermal as thermal_schema

    spacecraft = _scenario(_template("33"), None).spacecraft[0]
    group = ThermalGroup(spacecraft.thermal, spacecraft_provider=lambda: spacecraft)
    qtbot.addWidget(group)

    def choices(table, column):
        index = table.model().index(0, column)
        editor = table.itemDelegateForIndex(index).createEditor(table.viewport(), QStyleOptionViewItem(), index)
        assert isinstance(editor, QComboBox) and editor.isEditable()
        return [editor.itemText(i) for i in range(editor.count())]

    conductors = group.tables["conductors"]
    assert choices(conductors, 3) == list(thermal_schema.CONDUCTOR_KINDS)
    assert choices(conductors, 1) == [node.name for node in spacecraft.thermal.nodes]
    faces = group.tables["faces"]
    assert choices(faces, 0) == sorted(part.name for part in spacecraft.model.parts)
    assert "silvered_teflon_5mil" in choices(faces, 3)
    assert choices(faces, faces.column("radiator")) == ["yes", "no"]


@pytest.mark.requires_gui
def test_unticking_shown_hides_the_part_and_keeps_the_editor(qtbot):
    """Shown, unticked: the part is hidden and its row says so. The parts
    list was built again inside the box's own click, which deleted the box
    and crashed the app."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    spacecraft = _scenario(_template("32"), None).spacecraft[0]
    dialog = ModelEditorDialog(spacecraft.model, spacecraft_name=spacecraft.name, base_dir=lambda: None)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.mouseClick(dialog.part_widgets["visible"], Qt.MouseButton.LeftButton)
    assert dialog.model().parts[0].visible is False
    assert dialog.parts_list.currentItem().text().endswith("hidden")


@pytest.mark.requires_gui
def test_a_parts_colour_is_chosen_in_the_colour_dialog(qtbot, monkeypatch):
    """The part form's colour button opens the colour dialog, and the
    colour chosen is the part's (ModelPartConfig.color)."""
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QColorDialog

    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    monkeypatch.setattr(QColorDialog, "getColor", staticmethod(lambda *a, **k: QColor.fromRgbF(0.25, 0.5, 0.75)))
    spacecraft = _scenario(_template("32"), None).spacecraft[0]
    dialog = ModelEditorDialog(spacecraft.model, spacecraft_name=spacecraft.name, base_dir=lambda: None)
    qtbot.addWidget(dialog)
    dialog.part_widgets["color"].click()
    assert dialog.model().parts[0].color == [0.25, 0.5, 0.75]


@pytest.mark.requires_gui
def test_a_reaction_wheel_added_with_add_validates(qtbot):
    """Add on the actuators gives a reaction wheel the spacecraft accepts:
    it had no u_max, Js or Omega_max, so the page could not be applied
    until they were typed."""
    from spacemissionstudio.gui.sensor_actuator_editor import SensorActuatorListWidget
    from spacemissionstudio.schema.scenario import SUPPORTED_ACTUATOR_KINDS, ActuatorConfig

    scenario = _scenario(_template("12"), None)
    actuators = SensorActuatorListWidget(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
    qtbot.addWidget(actuators)
    actuators.from_list(scenario.spacecraft[0].actuators)
    actuators.add_button.click()
    scenario.spacecraft[0].actuators = actuators.to_list()
    assert scenario.spacecraft[0].actuators[-1].kind == "reaction_wheel"
    scenario.validate()


@pytest.mark.requires_gui
def test_a_step_inside_another_is_added_and_removed(qtbot):
    """Add inside puts a step in the while picked, and Remove on that step
    takes it out again (Command.children)."""
    from spacemissionstudio.gui.mission_sequence_editor import MissionSequenceEditorWidget

    widget = MissionSequenceEditorWidget()
    qtbot.addWidget(widget)
    parent = widget.add_step("while")
    widget.form.condition_edit.setText("t_s < 10")
    child = widget.add_step("report", inside=True)
    assert [c.kind for c in widget.to_command_list()[0].children] == ["report"]
    widget.tree.setCurrentItem(child)
    widget.remove_button.click()
    assert parent.childCount() == 0 and widget.to_command_list()[0].children == []


@pytest.mark.requires_gui
def test_a_power_margin_is_added_and_removed_in_its_row(qapp, monkeypatch):
    """Spacecraft model › Equipment list: a maturity category's row adds its power margin
    with a value, and clearing its value and its source takes it away."""
    _answer_dialogs(monkeypatch)
    page = make_page("budgets_equipment")
    try:
        page.load()
        table = page.views.page.settings_table
        row = [table.cell(r, 0) for r in range(table.model.rowCount())].index("Power margin, estimated")

        def margins():
            return [m.maturity for m in page.read().spacecraft[0].budgets.power_margins]

        assert "estimated" in margins()
        table.edit_cell(row, 1, "")
        table.edit_cell(row, 3, "")
        assert "estimated" not in margins()
        table.edit_cell(row, 1, "12")
        assert "estimated" in margins()
    finally:
        page.close()
