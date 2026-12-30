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
"""A control law that the user writes in C (decisions CTL-9 and CTL-10):
the starter flies the spacecraft as its controller did, the flight
software around it stays the app's, a law that gives no number or does not
compile says so, and the command line tests one."""

import json
import re
from pathlib import Path

import pytest

from spacemissionstudio.fil import starter
from spacemissionstudio.fsw_export import own_law
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import CONTROL_LAW
from spacemissionstudio.schema.scenario import ScenarioValidationError

pytestmark = pytest.mark.requires_basilisk

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix: str):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _capture(scenario):
    from spacemissionstudio.fil.attitude import ports

    return ports(scenario, scenario.spacecraft[0].name)


def _choice(scenario):
    return next(c for c in starter.choices(scenario) if c.is_control_law)


@pytest.fixture(scope="module")
def compiler():
    """The C compiler that a build here would use."""
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    return finding.selected


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder."""
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: tmp_path / "fil")
    return tmp_path / "fil"


def _with_law(scenario, folder: Path):
    """The starter files in ``folder`` and the project in ``scenario``: its project."""
    choice = _choice(scenario)
    starter.write_starter(folder, starter.starter_files(choice, _capture(scenario), scenario))
    scenario.firmware, project = starter.new_project(scenario, None, choice, folder)
    return project


# -- the flight software around the law ----------------------------------------------------------------------


@pytest.mark.parametrize("prefix, gone", [("07", {"mrpFeedback"}), ("57", {"mrpSteering", "rateServoFullNonlinear"})])
def test_the_law_stands_for_the_controller_alone(prefix, gone):
    """The guidance before the controller, the wheel mapping after it and
    every port stay; the law reads what the controller read."""
    capture = _capture(_template(prefix))
    changed = own_law.with_own_law(capture)
    kinds = [m.python_name for m in capture.modules]
    kept = [kind for kind in kinds if kind not in gone]
    assert [m.python_name for m in changed.modules if m.python_name != own_law.MODULE] == kept
    assert [p.name for p in changed.outputs + changed.telemetry] == [p.name for p in capture.outputs + capture.telemetry]
    law = changed.module(own_law.MODULE)
    assert {link.field: link.kind for link in law.inputs}["guidInMsg"] == "module"
    assert all(link.kind != "unlinked" for link in law.inputs)  # both read the wheels' speeds
    mapping = changed.module("rwMotorTorque")
    assert f"{own_law.MODULE}.cmdTorqueOutMsg" in [link.ref for link in mapping.inputs]


def test_a_mode_with_a_law_of_its_own_has_no_place_for_one(tmp_path):
    """A momentum-bias spacecraft is not offered a control law, and a
    capture without a controller is refused with the reason."""
    capture = _capture(_template("07"))
    capture.modules = [m for m in capture.modules if m.python_name != "mrpFeedback"]
    with pytest.raises(own_law.OwnLawError, match="has no controller that your own law can stand for"):
        own_law.with_own_law(capture)
    scenario = _template("07")
    scenario.spacecraft[0].fsw_mode = "momentumBias"
    assert not [c for c in starter.choices(scenario) if c.is_control_law]


def test_the_starter_has_the_gains_of_the_controller_and_says_what_to_change():
    """control_law.c has K / 4 and P of template 07 about each axis; the
    header is the app's; the README names the file to change."""
    from spacemissionstudio.engine.designed_controller import like

    scenario = _template("07")
    files = starter.starter_files(_choice(scenario), _capture(scenario), scenario)
    assert sorted(files) == ["README.md", "control_law.c", "control_law.h"]
    gains = like(scenario.spacecraft[0], scenario.spacecraft[0].inertia_kg_m2)
    found = re.search(r"KP\[3\] = \{(.*?)\}", files["control_law.c"]).group(1)
    assert [float(v) for v in found.split(",")] == pytest.approx(gains.kp)
    assert "@" not in files["control_law.c"] and "int control_law_" not in files["control_law.h"]
    assert "Change `control_law.c`" in files["README.md"] and "Controller test" in files["README.md"]


def test_the_scenario_keeps_the_project_and_refuses_what_a_law_does_not_have(tmp_path):
    """The kind control_law comes back from the file; another version, a
    wheel, a bench case and an entry name are refused."""
    from spacemissionstudio.fil.attitude import check_project
    from spacemissionstudio.fil.project import ProjectError

    scenario = _template("07")
    project = _with_law(scenario, tmp_path / "law")
    scenario.save(tmp_path / "s.json")
    kept = load_scenario(tmp_path / "s.json").firmware.projects[0]
    assert kept == project and kept.is_attitude() and kept.is_control_law() and kept.id == "sat-1-control-law"
    data = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    for change in ({"interface": {"kind": CONTROL_LAW, "version": 2}}, {"devices": ["rw-1"]}):
        changed = json.loads(json.dumps(data))
        changed["firmware"]["projects"][0].update(change)
        (tmp_path / "bad.json").write_text(json.dumps(changed), encoding="utf-8")
        with pytest.raises(ScenarioValidationError):
            load_scenario(tmp_path / "bad.json")
    kept.source.entry.step = "my_step"
    with pytest.raises(ProjectError, match="control_law_init and control_law_step"):
        check_project(kept)


# -- building and flying it ----------------------------------------------------------------------------------


@pytest.mark.requires_c_toolchain
def test_the_starter_flies_the_turn_as_the_controller_that_it_took_its_gains_from(compiler, home, tmp_path):
    """Template 07 (wheels) with an Earth-pointing mode: the starter's turn
    is the spacecraft's own to 0.05 deg, with the same torque and wheel
    speed, and the scenario does not change."""
    import copy

    import numpy as np

    from spacemissionstudio.analyses.controller_test import controller_test

    scenario = _template("07")
    scenario.spacecraft[0].fsw_mode, scenario.spacecraft[0].fsw_params = "hillPoint", {}
    project = _with_law(scenario, tmp_path / "law")
    before = copy.deepcopy(scenario)
    result = controller_test(scenario, "sat-1", turn_deg=5.0, duration_s=120.0, codes=[], programs=[project.id])
    own, law = result.runs
    assert not own.program and law.program and not law.failure and law.label == project.name
    assert law.time_s == pytest.approx(own.time_s)
    assert np.abs(law.error_deg - own.error_deg).max() < 0.05  # [deg] MRP and rotation vector differ by the turn's cube
    assert law.peak_torque_n_m == pytest.approx(own.peak_torque_n_m, rel=0.02)
    assert law.peak_wheel_rpm == pytest.approx(own.peak_wheel_rpm, rel=0.02)
    assert law.predicted_delay_margin_s is None and any("no calculated delay margin" in n for n in result.notes)
    assert scenario == before
    record = result.to_record()["runs"][1]
    assert record["program"] is True and record["controller"] == project.id


@pytest.mark.requires_c_toolchain
def test_a_change_in_the_file_changes_the_flight_and_a_bad_law_says_what_is_wrong(compiler, home, tmp_path):
    """Template 06: with more damping the turn is slower. A law
    that gives no number ends its run with that reason, one that does not
    compile names its file and line; the other runs are kept."""
    from spacemissionstudio.analyses.controller_test import controller_test

    scenario = _template("06")
    project = _with_law(scenario, tmp_path / "law")
    source = tmp_path / "law" / "control_law.c"
    text = source.read_text(encoding="utf-8")

    def flown():
        return controller_test(scenario, "sat-1", turn_deg=5.0, duration_s=60.0, codes=[], programs=[project.id]).runs

    source.write_text(text.replace("-(KP[i]", "-(2.0 * KD[i] * input->rate_error_rad_s[i] + KP[i]"), encoding="utf-8")
    own, law = flown()
    assert not law.failure and law.error_deg[-1] > 2.0 * own.error_deg[-1]
    source.write_text(text.replace("torque_n_m[i] += gyroscopic[i];", "torque_n_m[i] /= 0.0 * KP[i];"), encoding="utf-8")
    own, law = flown()
    assert "control_law_step gave a torque that is not a number" in law.failure and not own.failure
    source.write_text(text.replace("integral[i] = 0.0;", "integral[i] = nothing;"), encoding="utf-8")
    own, law = flown()
    assert "it did not build" in law.failure and "control_law.c" in law.failure and law.outcome == "Failed"


@pytest.mark.requires_c_toolchain
def test_the_users_warnings_are_for_the_users_file(compiler, home, tmp_path):
    """The starter builds with every warning as an error; the app's files
    beside it are compiled as in an export and give no finding."""
    from spacemissionstudio.fil.attitude import LAW_PROGRAM, build_attitude

    scenario = _template("57")
    project = _with_law(scenario, tmp_path / "law")
    project.source.warnings_as_errors = True
    result = build_attitude(scenario, project, None, compiler)
    assert result.succeeded, result.error
    assert result.findings == [] and list(result.programs) == [LAW_PROGRAM]
    assert result.record["interface"]["kind"] == CONTROL_LAW


@pytest.mark.requires_c_toolchain
def test_the_command_line_tests_a_program_and_refuses_an_unknown_one(compiler, home, tmp_path, capsys):
    """controller-test --programs builds and flies the project; an id that
    is not one of the spacecraft's ends it with the ones there are."""
    from spacemissionstudio import cli

    scenario = _template("06")
    _with_law(scenario, tmp_path / "law")
    path = tmp_path / "s.json"
    scenario.save(path)
    common = ["controller-test", str(path), "--turn", "5", "--duration", "30", "--controllers", "none"]
    assert cli.main([*common, "--programs", "sat-1-control-law"]) == 0
    out = capsys.readouterr().out
    assert "sat-1: control law in C: " in out and "Failed" not in out
    assert cli.main([*common, "--programs", "other"]) == 1
    assert "no firmware project 'other' flies the attitude of sat-1: it has sat-1-control-law" in capsys.readouterr().err
