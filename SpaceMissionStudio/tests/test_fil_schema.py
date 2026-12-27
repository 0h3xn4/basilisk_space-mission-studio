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
"""The scenario section ``firmware`` (slice FIL-11, decisions FWS-1 to
FWS-9): reading, validation, the saved form, the schema step and the
references."""

import copy
import json
from pathlib import Path

import pytest

from spacemissionstudio.fil import flags
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema import firmware, load_scenario, migrations
from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION, ScenarioValidationError
from spacemissionstudio.schema.references import find_spacecraft_references, rename_spacecraft
from spacemissionstudio.schema.scenario import Scenario, parse_scenario_text, scenario_text

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str) -> Scenario:
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _wheel_scenario() -> tuple[Scenario, str, list[str]]:
    """A template with reaction wheels, its spacecraft and wheel names."""
    scenario = _template("07")
    sc = next(s for s in scenario.spacecraft if any(a.kind == "reaction_wheel" for a in s.actuators))
    return scenario, sc.name, [a.name for a in sc.actuators if a.kind == "reaction_wheel"]


def _section(spacecraft: str, devices: list[str]) -> dict:
    """The example of design section 13.2, on this scenario."""
    return {"version": 1, "projects": [{
        "id": "rw-fw-1", "name": "Wheel controller",
        "interface": {"kind": "reaction_wheel", "version": 1},
        "spacecraft": spacecraft, "devices": devices[:2], "rate_hz": 100.0,
        "source": {"folder": "../wheel_fw", "include": ["src/**/*.c", "include/**/*.h"],
                   "entry": {"step": "my_step"}, "include_dirs": ["include"], "defines": {"SIMULATION": "1"},
                   "c_standard": "c11", "warnings": "embedded", "extra_flags": ["-DEXTRA=2"]},
        "plant": {"kt_Nm_per_A": 0.03, "ke_V_s_per_rad": 0.02},
        "cases": [{"id": "RW-02", "title": "Torque step", "requirement": "WHL-REQ-012", "kind": "bench",
                   "duration_s": 3.0,
                   "profile": [{"signal": "cmd_mode", "kind": "hold", "value": 1},
                               {"signal": "cmd_torque_Nm", "kind": "step", "start_s": 0.5, "value": 0.5,
                                "scale": "torque_max"}],
                   "dispersions": [{"parameter": "kt_Nm_per_A", "kind": "normal", "std_deviation": 0.001},
                                   {"parameter": "initial_speed_rad_s", "kind": "uniform", "bounds": [-1.0, 1.0]}],
                   "runs": 20, "seed": 7,
                   "criteria": [{"metric": "rise_time", "signal": "motor_torque_Nm", "comparator": "<=",
                                 "limit": 0.05, "unit": "s", "window": [0.5, 3.0]}]}],
        "last_build": {"key": "abc123", "program_sha256": "0" * 64, "time": "2026-12-20T15:00:00Z"},
    }]}


def _parse(text: str) -> Scenario:
    scenario = parse_scenario_text(text, "test")
    scenario.validate()
    return scenario


def _with(section: dict) -> Scenario:
    scenario, _, _ = _wheel_scenario()
    data = scenario.to_dict()
    data["firmware"] = section
    return _parse(json.dumps(data))


def test_a_scenario_without_firmware_saves_as_before():
    """No ``firmware`` key unless there is a project (FWS-1)."""
    scenario, _, _ = _wheel_scenario()
    assert scenario.firmware is None and "firmware" not in json.loads(scenario_text(scenario))


def test_the_design_example_reads_validates_and_saves_round_trip():
    """The example of design section 13.2 reads, validates and saves round trip."""
    scenario, name, wheels = _wheel_scenario()
    loaded = _with(_section(name, wheels))
    project = loaded.firmware.projects[0]
    assert isinstance(project, firmware.FirmwareProject)
    assert project.interface.kind == "reaction_wheel" and project.source.entry.step == "my_step"
    assert project.cases[0].criteria[0].metric == "rise_time"
    assert project.cases[0].profile[1].scale == "torque_max"
    assert project.last_build.program_sha256 == "0" * 64
    assert project.drive_parameters().kt_Nm_per_A == 0.03
    again = _parse(scenario_text(loaded))
    assert again.firmware.projects[0].cases == project.cases and again.firmware.projects[0].source == project.source
    assert again.firmware.projects[0].drive_parameters() == project.drive_parameters()
    assert scenario_text(again) == scenario_text(loaded)


def test_the_saved_form_leaves_out_defaults_and_default_plant_values():
    """Plant values equal to their default are not written, so a later
    change of a default shows (design section 13.2, FWS-3)."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    section["projects"][0]["plant"]["winding_resistance_ohm"] = DriveParameters().winding_resistance_ohm
    saved = json.loads(scenario_text(_with(section)))["firmware"]["projects"][0]
    assert saved["plant"] == {"kt_Nm_per_A": 0.03}
    assert saved["source"]["entry"] == {"step": "my_step"}
    assert "exclude" not in saved["source"] and "warnings_as_errors" not in saved["source"]
    assert "between_runs" not in saved["cases"][0]
    assert saved["cases"][0]["profile"][0] == {"signal": "cmd_mode", "kind": "hold", "value": 1}


def test_a_minimal_project_saves_only_what_it_needs():
    """A project with default values saves only the fields that differ."""
    _, name, _ = _wheel_scenario()
    section = {"version": 1, "projects": [{"id": "p", "name": "P", "interface": {"kind": "reaction_wheel"},
                                           "spacecraft": name, "source": {"folder": "fw"}}]}
    saved = json.loads(scenario_text(_with(section)))["firmware"]
    assert saved == {"version": 1, "projects": [{"id": "p", "name": "P",
                                                 "interface": {"kind": "reaction_wheel", "version": 1},
                                                 "spacecraft": name, "source": {"folder": "fw"}}]}


def _refused(section: dict, words: str) -> None:
    with pytest.raises(ScenarioValidationError, match=words):
        _with(section)


@pytest.mark.parametrize(("path", "value", "words"), [
    (("id",), "bad id!", "id 'bad id!'"),
    (("interface", "kind"), "gps_receiver", "no interface gps_receiver"),
    (("spacecraft",), "nobody", "not a spacecraft of this scenario"),
    (("devices",), ["nowheel"], "not a reaction wheel"),
    (("rate_hz",), 1.0, "rate_hz must be 10 to 10000 Hz"),
    (("source", "folder"), "", "source.folder must not be empty"),
    (("source", "include"), ["/etc/*.c"], "must stay inside the source folder"),
    (("source", "include_dirs"), ["../other"], "must stay inside the source folder"),
    (("source", "entry", "init"), "1init", "must be a C function name"),
    (("source", "defines"), {"BAD NAME": "1"}, "is not a C name"),
    (("source", "c_standard"), "c89", "c_standard 'c89'"),
    (("source", "warnings"), "pedantic", "warnings 'pedantic'"),
    (("source", "extra_flags"), ["-fplugin=evil.so"], "refused"),
    (("plant",), {"kt_Nm_per_A": -1.0}, "kt_Nm_per_A must be more than 0"),
    (("plant",), {"flux_capacitor": 1.0}, "not a plant parameter"),
    (("last_build",), {"key": "k", "program_sha256": "xyz", "time": "t"}, "64 lower-case hex"),
])
def test_a_project_value_that_cannot_run_is_refused(path, value, words):
    """A project value that cannot run is refused with its place."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    target = section["projects"][0]
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    _refused(section, words)


@pytest.mark.parametrize(("change", "words"), [
    (lambda c: c.update(criteria=[]), "at least one criterion"),
    (lambda c: c.update(kind="hil"), "kind 'hil'"),
    (lambda c: c.update(duration_s=0.0), "duration_s must be above 0"),
    (lambda c: c["profile"][1].update(signal="drive_mode"), "not an input of the interface"),
    (lambda c: c["profile"][1].update(start_s=5.0), r"start_s must be in \[0"),
    (lambda c: c["profile"][1].update(kind="ramp"), "a ramp needs end_s"),
    (lambda c: c["profile"][1].update(kind="sine"), "a sine needs frequency_hz"),
    (lambda c: c["profile"][1].update(scale="speed_of_light"), "scale 'speed_of_light'"),
    (lambda c: c["criteria"][0].update(metric="vibes"), "metric 'vibes'"),
    (lambda c: c["criteria"][0].update(comparator="=="), "comparator '=='"),
    (lambda c: c["criteria"][0].update(scale="u_max"), "scale 'u_max'"),
    (lambda c: c["criteria"][0].update(window=[2.0, 9.0]), "window must be"),
    (lambda c: c["criteria"][0].update(options={"band": "wide"}), "options must map"),
    (lambda c: c["dispersions"][0].update(std_deviation=None), "std_deviation above 0"),
    (lambda c: c["dispersions"][1].update(bounds=[1.0, -1.0]), "lo < hi"),
    (lambda c: c["dispersions"][1].update(parameter="kt_Nm_per_A"), "spread more than once"),
    (lambda c: c["dispersions"][0].update(parameter="mass_kg"), "parameter 'mass_kg'"),
    (lambda c: c.update(dispersions=[]), "more than one run needs a dispersion"),
    (lambda c: c.update(seed=-1), "seed must be"),
    (lambda c: c.update(between_runs="fork"), "between_runs 'fork'"),
    (lambda c: c.update(initial_speed_scale="torque_max"), "initial_speed_scale 'torque_max'"),
])
def test_a_case_that_cannot_run_is_refused(change, words):
    """A case value that cannot run is refused with its place."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    change(section["projects"][0]["cases"][0])
    _refused(section, words)


def test_ids_are_unique():
    """Two projects or two cases with the same id are refused."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    section["projects"].append(copy.deepcopy(section["projects"][0]))
    _refused(section, "a project id is used more than once")
    section = _section(name, wheels)
    cases = section["projects"][0]["cases"]
    cases.append(copy.deepcopy(cases[0]))
    _refused(section, "a case id is used more than once")


def test_an_unknown_field_is_refused_with_its_place():
    """An unknown field in the section is refused with its place."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    section["projects"][0]["cases"][0]["criteria"][0]["tolerance"] = 1
    with pytest.raises(ScenarioValidationError, match=r"firmware.projects\[0\].cases\[0\].criteria\[0\]"):
        _with(section)


def test_the_attitude_flight_software_project_has_closed_loop_cases_only():
    """An attitude flight-software project has no devices, no plant and closed-loop cases only."""
    _, name, wheels = _wheel_scenario()
    section = {"version": 1, "projects": [{
        "id": "fsw", "name": "Attitude FSW", "interface": {"kind": "attitude_fsw", "version": 1},
        "spacecraft": name, "rate_hz": 10.0, "source": {"folder": "fsw"},
        "cases": [{"id": "RW-12", "kind": "closed_loop", "duration_s": 600.0,
                   "criteria": [{"metric": "ratio_to_reference", "signal": "pointing_error_deg", "comparator": "<=",
                                 "limit": 1.1}]}]}]}
    project = _with(section).firmware.projects[0]
    assert project.is_attitude() and project.interface_facts() is None and project.rate() == 10.0
    bad = copy.deepcopy(section)
    bad["projects"][0]["cases"][0]["kind"] = "bench"
    _refused(bad, "closed-loop cases only")
    bad = copy.deepcopy(section)
    bad["projects"][0]["cases"][0]["initial_speed"] = 50.0
    _refused(bad, "starts from the scenario's wheel speeds")
    bad = copy.deepcopy(section)
    bad["projects"][0]["plant"] = {"kt_Nm_per_A": 0.03}
    _refused(bad, "has no plant")
    bad = copy.deepcopy(section)
    bad["projects"][0]["devices"] = wheels[:1]
    _refused(bad, "no devices")
    bad = copy.deepcopy(section)
    bad["projects"].append({**copy.deepcopy(section["projects"][0]), "id": "fsw-2"})
    _refused(bad, "more than one attitude flight-software project")


def test_an_empty_device_list_means_each_wheel():
    """A project without devices runs on each wheel of its spacecraft."""
    scenario, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    section["projects"][0]["devices"] = []
    loaded = _with(section)
    sc = next(s for s in loaded.spacecraft if s.name == name)
    assert loaded.firmware.projects[0].devices_on(sc) == wheels


def test_a_spacecraft_without_wheels_cannot_host_wheel_firmware():
    """A wheel project on a spacecraft without reaction wheels is refused."""
    scenario = _template("01")
    data = scenario.to_dict()
    data["firmware"] = {"version": 1, "projects": [{"id": "p", "name": "P", "interface": {"kind": "reaction_wheel"},
                                                    "spacecraft": scenario.spacecraft[0].name,
                                                    "source": {"folder": "fw"}}]}
    with pytest.raises(ScenarioValidationError, match="has no reaction wheel"):
        _parse(json.dumps(data))


def test_a_spacecraft_rename_follows_into_the_projects():
    """Renaming a spacecraft renames it in the firmware projects too."""
    _, name, wheels = _wheel_scenario()
    loaded = _with(_section(name, wheels))
    assert any(r.path == "firmware.projects[0].spacecraft" for r in find_spacecraft_references(loaded, name))
    rename_spacecraft(loaded, name, "renamed-sat")
    assert loaded.firmware.projects[0].spacecraft == "renamed-sat"
    loaded.validate()


def test_the_source_folder_is_relative_to_the_scenario_file(tmp_path):
    """Inside the scenario's folder or a sibling of it: relative; else
    absolute (design section 13.2, FWS-4)."""
    home = tmp_path / "missions" / "study"
    home.mkdir(parents=True)
    scenario_path = home / "s.json"
    assert firmware.folder_text(home / "fw", scenario_path) == "fw"
    assert firmware.folder_text(tmp_path / "missions" / "wheel_fw", scenario_path) == "../wheel_fw"
    elsewhere = tmp_path.parent / "elsewhere"
    assert firmware.folder_text(elsewhere, scenario_path) == elsewhere.resolve().as_posix()
    project = firmware.FirmwareProject(id="p", name="P", interface=firmware.InterfaceRef("reaction_wheel"),
                                       spacecraft="s", source=firmware.SourceConfig(folder="../wheel_fw"))
    assert firmware.source_folder(project, scenario_path) == (tmp_path / "missions" / "wheel_fw").resolve()
    project.source.folder = str(elsewhere)
    assert firmware.source_folder(project, scenario_path) == elsewhere


def test_the_copied_build_choices_match_the_build_code():
    """The schema reads without the build code; its lists stay equal."""
    assert firmware.C_STANDARDS == flags.STANDARDS and firmware.WARNING_PROFILES == flags.PROFILES


def test_the_copied_interface_facts_match_the_interfaces():
    """Each device interface's rates and inputs are in the schema's copy
    (decision FWS-10), and the copy names no other interface."""
    from spacemissionstudio.fil.interfaces import all_interfaces

    known = {i.key: i for i in all_interfaces()}
    assert set(firmware.INTERFACE_FACTS) == set(known)
    for key, interface in known.items():
        facts = firmware.INTERFACE_FACTS[key]
        assert (facts.min_rate_hz, facts.max_rate_hz, facts.default_rate_hz) == (
            interface.min_rate_hz, interface.max_rate_hz, interface.default_rate_hz)
        assert facts.inputs == tuple(f"{s.name}[{i}]" if s.count > 1 else s.name
                                     for s in interface.signals("inputs") for i in range(s.count))


def test_the_drive_parameters_are_the_motor_drives_own():
    """The plant values the schema checks are the motor drive's class."""
    from spacemissionstudio.fil.plants import wheel_drive

    assert wheel_drive.DriveParameters is firmware.DriveParameters


def test_the_step_from_22_to_23_only_sets_the_version():
    """A version 22 file opens as it was (design section 13.3)."""
    scenario, _, _ = _wheel_scenario()
    data = json.loads(scenario_text(scenario))
    data["schema_version"] = 22
    assert migrations.MIGRATIONS[22](json.loads(json.dumps(data))) == {**data, "schema_version": 23}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION >= 23
    assert _parse(json.dumps(data)).firmware is None


def test_a_wrong_section_version_is_refused():
    """A firmware section of another version is refused."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    section["version"] = 2
    _refused(section, "this version reads version 1")


def _sil_section(spacecraft: str, **change) -> dict:
    """A section with SIL criteria only (FSW review slice SW-11)."""
    criterion = {"metric": "settling_time", "signal": "pointing_error_deg", "comparator": "<=", "limit": 300.0,
                 "unit": "s", "options": {"band_abs": 0.1}}
    criterion.update(change)
    return {"version": 1, "sil": [{"spacecraft": spacecraft, "requirement": "ATT-REQ-3",
                                   "criteria": [criterion, {"metric": "max", "signal": "wheel_speed_fraction",
                                                            "comparator": "<", "limit": 0.9}]}]}


def test_sil_criteria_read_save_round_trip_and_follow_a_rename():
    """A section can hold SIL criteria without a project; they save in their
    compact form, read back the same, and follow a spacecraft rename."""
    _, name, _ = _wheel_scenario()
    loaded = _with(_sil_section(name))
    checks = loaded.firmware.sil_setup(name)
    assert checks.requirement == "ATT-REQ-3" and [c.metric for c in checks.criteria] == ["settling_time", "max"]
    saved = json.loads(scenario_text(loaded))["firmware"]
    assert saved == {"projects": [], **_sil_section(name)}
    assert _parse(scenario_text(loaded)).firmware == loaded.firmware
    assert any(r.path == "firmware.sil[0].spacecraft" for r in find_spacecraft_references(loaded, name))
    rename_spacecraft(loaded, name, "renamed-sat")
    assert loaded.firmware.sil_setup("renamed-sat") is not None
    loaded.validate()


def test_a_project_section_without_sil_criteria_saves_no_sil_key():
    """The ``sil`` key is written only when there are criteria."""
    _, name, wheels = _wheel_scenario()
    assert "sil" not in json.loads(scenario_text(_with(_section(name, wheels))))["firmware"]


@pytest.mark.parametrize(("change", "words"), [
    ({"signal": "motor_torque_Nm"}, "must be one of pointing_error_deg"),
    ({"metric": "ratio_to_reference"}, "needs a bench"),
    ({"scale": "speed_max"}, "has no scale"),
    ({"window": [0.0, 1.0e9]}, "window must be"),
])
def test_a_sil_criterion_a_sil_run_cannot_give_is_refused(change, words):
    """Signals, metrics and scales that only the bench has are refused, and
    a window must lie inside the scenario."""
    _, name, _ = _wheel_scenario()
    _refused(_sil_section(name, **change), words)


def test_sil_criteria_need_a_known_spacecraft_and_one_entry_each():
    """An unknown spacecraft, an empty list and a second entry are refused."""
    _, name, _ = _wheel_scenario()
    _refused(_sil_section("nobody"), "no spacecraft 'nobody'")
    section = _sil_section(name)
    section["sil"][0]["criteria"] = []
    _refused(section, "at least one criterion, fault or command")
    section = _sil_section(name)
    section["sil"].append(copy.deepcopy(section["sil"][0]))
    _refused(section, "more than one entry")


def _fault_section(spacecraft: str, **fault) -> dict:
    """A section with one SIL boundary fault only (slice SW-14)."""
    return {"version": 1, "sil": [{"spacecraft": spacecraft, "faults": [fault]}]}


def test_sil_faults_read_and_save_without_their_defaults():
    """A fault needs no criterion beside it and saves only what differs
    from its defaults."""
    _, name, _ = _wheel_scenario()
    section = _fault_section(name, kind="delay", signal="simpleNav_attOutMsg", steps=3, start_s=10.0)
    loaded = _with(section)
    assert loaded.firmware.sil_setup(name).faults[0].steps == 3
    assert json.loads(scenario_text(loaded))["firmware"] == {"projects": [], **section}


@pytest.mark.parametrize(("fault", "words"), [
    ({"kind": "melted", "signal": "a.b"}, "kind 'melted' must be one of"),
    ({"kind": "frozen", "signal": "a b"}, "must name a port"),
    ({"kind": "dropped", "signal": "port.field"}, "a dropped input is a whole port"),
    ({"kind": "bias", "signal": "port", "value": 1.0}, "a bias acts on a field"),
    ({"kind": "noise", "signal": "port.field"}, "noise needs a 1-sigma value above 0"),
    ({"kind": "dropped_step", "signal": "port"}, "a dropped step names no signal"),
    ({"kind": "delay", "signal": "port", "steps": 0}, "steps must be a whole number from 1"),
    ({"kind": "frozen", "signal": "port", "start_s": 5.0, "end_s": 5.0}, "end_s must be after start_s"),
    ({"kind": "frozen", "signal": "port", "start_s": 1.0e9}, "start_s must be inside the scenario"),
])
def test_a_sil_fault_that_cannot_act_is_refused(fault, words):
    """Unknown kinds, bad signal names and values a fault cannot use are
    refused with the reason."""
    _, name, _ = _wheel_scenario()
    _refused(_fault_section(name, **fault), words)


@pytest.mark.parametrize("fault", [{"kind": "coil_open"}, {"kind": "magnetometer_off"},
                                   {"kind": "bit_flip", "signal": "dipole_cmd_Am2[0]", "bit": 1}])
def test_a_wheel_case_refuses_the_rods_faults(fault):
    """The torque rods' faults (slice FIL-30) and their inputs are not the
    wheel's: a wheel project's case with one is refused."""
    _, name, wheels = _wheel_scenario()
    section = _section(name, wheels)
    case = section["projects"][0]["cases"][0]
    case.update(runs=1, dispersions=[], faults=[fault])
    with pytest.raises(ScenarioValidationError, match="is not a fault of reaction_wheel|is not an input of reaction_wheel"):
        _with(section)
