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
"""The script export and the import of its values (release R3, slices
TR-R3-01 to TR-R3-03, decisions TR-108 to TR-111)."""

from __future__ import annotations

import ast
import math
import subprocess
import sys
import time
from pathlib import Path

import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import script_export as se
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import cut_to_duration
from spacemissionstudio.schema.flight_software import ModeTransitionConfig

TEMPLATES = sorted((Path(api.__file__).resolve().parent / "scenarios" / "templates").glob("*.json"))
CONTROL_FLOW = "46_mission_sequence_control_flow"


def _script(name: str = "01_two_body_circular_orbit") -> tuple[object, str]:
    path = api.template(name)
    scenario = load_scenario(path)
    return scenario, se.export(scenario, path.parent, path.name)


def _values_block(text: str) -> str:
    start = text.index(se.VALUES_START) + len(se.VALUES_START) + 1
    return text[start:text.index(se.VALUES_END)]


# -- TR-R3-01: the marked values ------------------------------------------------------


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_the_values_block_reads_back_with_literal_eval_to_the_same_scenario(path):
    """Each template's SCENARIO, read with ast.literal_eval alone, is the
    scenario file's content (its script blocks' code as placeholders);
    read back with the script blocks, it is the same scenario, with no
    difference."""
    scenario = load_scenario(path)
    text = se.export(scenario, path.parent, path.name)
    tree = ast.parse(_values_block(text))
    assert [node.targets[0].id for node in tree.body] == ["SCENARIO", "PARAMETERS"]
    literal = ast.literal_eval(tree.body[0].value)
    saved = scenario.to_dict()
    assert literal.keys() == saved.keys()
    assert se.read_values(text).scenario == saved
    assert ast.literal_eval(tree.body[1].value) == {}
    assert se.import_values(text, scenario, path.parent).differences == []


def test_the_footer_holds_the_sha256_of_the_text_outside_the_marked_blocks():
    """The last line is the SHA-256 of the frame; a change inside the
    values block does not change it, a change outside does."""
    _scenario, text = _script()
    footer = text.rstrip("\n").split("\n")[-1]
    assert footer.startswith(se.FOOTER)
    assert footer[len(se.FOOTER):] == se.frame_sha256(text)
    inside = text.replace('"dry_mass_kg": 500.0', '"dry_mass_kg": 450.0', 1)
    assert inside != text and se.frame_sha256(inside) == se.frame_sha256(text)
    outside = text.replace("def main(argv=None):", "def main(argv=None):  # mine", 1)
    assert se.frame_sha256(outside) != se.frame_sha256(text)


def test_the_export_is_the_same_text_each_time():
    """No date or random part: the same scenario gives the same script."""
    assert _script()[1] == _script()[1]


def test_the_literal_writer_gives_exact_python_literals():
    """Numbers come back bit for bit, an infinity as 1e999, text with
    quotes, line breaks and the line separators as one line; NaN and other
    types are refused."""
    value = {"a": [0.1, 1e-300, -2.5e17, 7, True, None], "b": "x \"q\" \\ \n\u2028 \u00fc", "c": {"d": []},
             "inf": [math.inf, -math.inf], "t": (1, 2)}
    text = se.literal(value)
    assert "\u2028" not in text
    assert all(len(line) <= se.WIDTH for line in text.split("\n"))
    back = ast.literal_eval(text)
    assert back == {**value, "t": [1, 2]}
    assert back["a"][0].hex() == (0.1).hex()
    with pytest.raises(ValueError, match="NaN"):
        se.literal(math.nan)
    with pytest.raises(ValueError, match="no Python literal"):
        se.literal({"a": object()})
    with pytest.raises(ValueError, match="key must be text"):
        se.literal({1: 2})


def test_a_long_list_is_one_item_per_line():
    """A long list is one item per line."""
    text = se.literal({"values": [float(i) for i in range(60)]})
    assert text.count("\n") > 60
    assert ast.literal_eval(text)["values"][59] == 59.0


def test_the_script_runs_the_values_and_writes_the_same_series(tmp_path):
    """The exported script, run as a program in a new process, writes the
    same series as the run of the scenario, within 1e-6 of each series'
    scale as ``reproduce`` compares (TR-3)."""
    from spacemissionstudio import reproduction

    scenario, text = _script()
    script = tmp_path / "s01.py"
    script.write_text(text, encoding="utf-8")
    done = subprocess.run([sys.executable, str(script), str(tmp_path / "script")], capture_output=True, text=True,
                          timeout=600, cwd=tmp_path)
    assert done.returncode == 0, done.stderr[-2000:]
    # The run of the app, in a new process too: a run in the test's process
    # can differ in the last bits (a circular orbit's eccentricity is noise).
    done = subprocess.run([sys.executable, "-c", "import sys; from spacemissionstudio.cli import main; sys.exit(main())", "run", str(api.template(
        "01_two_body_circular_orbit")), "--out", str(tmp_path / "app")], capture_output=True, text=True, timeout=600)
    assert done.returncode == 0, done.stderr[-2000:]
    written = sorted(p.name for p in (tmp_path / "script").glob("*.csv"))
    assert written and written == sorted(p.name for p in (tmp_path / "app").glob("*.csv"))
    for name in written:
        for found in reproduction.compare_series(tmp_path / "app" / name, tmp_path / "script" / name, name):
            assert found.relative <= 1e-6, found


# -- TR-R3-02: the import of the values -------------------------------------------------


def test_a_changed_value_comes_back_with_its_difference():
    """A changed value comes back with its difference."""
    scenario, text = _script()
    edited = text.replace('"dry_mass_kg": 500.0', '"dry_mass_kg": 450.0', 1)
    result = se.import_values(edited, scenario)
    assert result.differences == [("spacecraft[sat-1].dry_mass_kg", 500.0, 450.0)]
    assert result.scenario.spacecraft[0].dry_mass_kg == 450.0
    assert result.changes_anything


def test_an_edited_build_line_is_refused():
    """A change outside the marked blocks is refused with the reason
    (TR-5), whatever it is."""
    _scenario, text = _script()
    for edited in (text.replace("def main(argv=None):", "def main(argv=None):  # mine", 1),
                   text.replace("SCRIPT_BLOCKS = {}", "SCRIPT_BLOCKS = {}\nimport os", 1),
                   text.replace("# Custom code goes", "# My code goes", 1)):
        with pytest.raises(se.ScriptError, match="move custom code into a plugin or a script block"):
            se.read_values(edited)
    with pytest.raises(se.ScriptError, match="end without a start"):
        se.read_values(text.replace(se.VALUES_START, "", 1))


def test_windows_line_ends_are_read_as_the_same_text():
    """Windows line ends are read as the same text."""
    scenario, text = _script()
    assert se.import_values(text.replace("\n", "\r\n"), scenario).differences == []


@pytest.mark.parametrize("change, message", [
    ('SCENARIO = {', 'SCENARIO = __import__("os").system("x") or {'),
    ('PARAMETERS = {}', 'PARAMETERS = {}\nimport os'),
    ('PARAMETERS = {}', 'PARAMETERS = {}\nEXTRA = 1'),
    ('PARAMETERS = {}', 'PARAMETERS = []'),
    ('PARAMETERS = {}', 'PARAMETERS = {'),
])
def test_the_values_block_holds_only_the_two_literals(change, message):
    """The file is never run: a call, an import, another name or a value
    that is not a literal is refused."""
    _scenario, text = _script()
    edited = text.replace(change, message, 1)
    assert edited != text
    with pytest.raises(se.ScriptError, match="SCENARIO VALUES|PARAMETERS must"):
        se.read_values(edited)


def test_a_file_that_is_not_such_a_script_is_refused():
    """A file that is not such a script is refused."""
    _scenario, text = _script()
    with pytest.raises(se.ScriptError, match="not a SpaceMissionStudio script"):
        se.read_values("print('hello')\n")
    with pytest.raises(se.ScriptError, match="format 9: this version reads format 1"):
        se.read_values(text.replace(se.FORMAT_LINE, "# SpaceMissionStudio script, format 9", 1))
    with pytest.raises(se.ScriptError, match="SHA-256 .* missing"):
        se.read_values(text[:text.index(se.FOOTER)])
    with pytest.raises(se.ScriptError, match="no end line"):
        se.read_values(text.replace(se.VALUES_END, "", 1))
    with pytest.raises(se.ScriptError, match="two times"):
        block = text[text.index(se.VALUES_START):text.index(se.VALUES_END) + len(se.VALUES_END)]
        se.read_values(text.replace(block, block + "\n" + block, 1))


def test_values_that_are_not_a_valid_scenario_are_refused_naming_the_field():
    """Values that are not a valid scenario are refused naming the field."""
    scenario, text = _script()
    with pytest.raises(se.ScriptError, match="dry_mass_kg"):
        se.import_values(text.replace('"dry_mass_kg": 500.0', '"dry_mass_kg": -5.0', 1), scenario)


def test_the_parameters_come_from_the_configuration_and_go_back(tmp_path):
    """PARAMETERS holds the values the project configuration changes; a
    changed one is a difference named parameters.<name>; an unknown one is
    refused."""
    path = tmp_path / "s.json"
    scenario = load_scenario(api.template("01_two_body_circular_orbit"))
    scenario.config_file = "project.yaml"
    (tmp_path / "project.yaml").write_text("format: 1\nparameters:\n  propellant_budget.cam_count_factor: 3\n",
                                           encoding="utf-8")
    scenario.save(path)
    scenario = load_scenario(path)
    text = se.export(scenario, tmp_path, path.name)
    assert se.read_values(text).parameters == {"propellant_budget.cam_count_factor": 3.0}
    assert se.import_values(text, scenario, tmp_path).differences == []
    edited = text.replace('"propellant_budget.cam_count_factor": 3.0', '"propellant_budget.cam_count_factor": 4.0')
    result = se.import_values(edited, scenario, tmp_path)
    assert result.differences == [("parameters.propellant_budget.cam_count_factor", 3.0, 4.0)]
    assert result.parameter_differences == result.differences
    assert result.parameters == {"propellant_budget.cam_count_factor": 4.0}
    with pytest.raises(se.ScriptError, match="unknown parameter"):
        se.import_values(edited.replace("cam_count_factor", "no_such_thing"), scenario, tmp_path)


def test_the_import_keeps_the_scenario_id_of_the_file_it_goes_into():
    """The import keeps the scenario id of the file it goes into."""
    scenario, text = _script()
    scenario.scenario_id = "study-a"
    text = se.export(scenario)
    other = load_scenario(api.template("01_two_body_circular_orbit"))
    other.scenario_id = "study-b"
    result = se.import_values(text, other)
    assert result.scenario.scenario_id == "study-b"
    assert result.differences == []


# -- TR-R3-03: script blocks in their own marked blocks ------------------------------------


def test_each_script_block_is_in_its_own_marked_block_and_comes_back():
    """Each script block is in its own marked block and comes back."""
    scenario, text = _script(CONTROL_FLOW)
    blocks = se.script_blocks(scenario.to_dict()["mission_sequence"])
    assert blocks
    for block in blocks:
        assert se.BLOCK_START.format(name=block.name) in text
        assert se.BLOCK_END.format(name=block.name) in text
        assert f'"code": "{se.PLACEHOLDER.format(name=block.name)}"' in text
        assert block.code.split("\n")[0] in text  # shown as written, not escaped
    assert se.read_values(text).script_blocks == {block.name: block.code for block in blocks}


def test_an_edited_script_block_comes_back_to_its_script_block():
    """An edited script block comes back to its script block."""
    scenario, text = _script(CONTROL_FLOW)
    block = se.script_blocks(scenario.to_dict()["mission_sequence"])[0]
    first = block.code.split("\n")[0]
    edited = text.replace(first, first + "\n# checked by me", 1)
    result = se.import_values(edited, scenario)
    assert len(result.differences) == 1 and result.differences[0][0].endswith("params.code")
    assert result.differences[0][2] == block.code.replace(first, first + "\n# checked by me", 1)


def test_code_that_a_raw_string_cannot_hold_still_comes_back_exactly():
    """Code with three quotes, a carriage return or a final backslash is
    written as a plain literal; every code comes back exactly."""
    scenario = load_scenario(api.template(CONTROL_FLOW))
    for code in ("x = '''a'''\n", "x = 1\r\ny = 2", "x = 1 \\", "\n\nx = 1\n\n", "x = 1"):
        for _item, command in [(None, c) for c in scenario.mission_sequence if c.kind == "script_block"][:1]:
            command.params["code"] = code
        text = se.export(scenario)
        assert list(se.read_values(text).script_blocks.values())[0] == code


def test_a_placeholder_without_its_block_is_refused():
    """A placeholder without its block is refused."""
    scenario, text = _script(CONTROL_FLOW)
    name = se.script_blocks(scenario.to_dict()["mission_sequence"])[0].name
    edited = text.replace(f'"code": "{se.PLACEHOLDER.format(name=name)}"',
                          f'"code": "{se.PLACEHOLDER.format(name="mission_sequence[99]")}"', 1)
    with pytest.raises(se.ScriptError, match=r"mission_sequence\[99\]"):
        se.read_values(edited)


def test_code_written_into_scenario_itself_is_kept():
    """Code written into scenario itself is kept."""
    scenario, text = _script(CONTROL_FLOW)
    name = se.script_blocks(scenario.to_dict()["mission_sequence"])[0].name
    edited = text.replace(f'"code": "{se.PLACEHOLDER.format(name=name)}"', '"code": "x = 1"', 1)
    assert se.read_values(edited).scenario["mission_sequence"][7]["params"]["code"] == "x = 1"


def test_a_script_block_holds_only_its_code():
    """A script block holds only its code."""
    scenario, text = _script(CONTROL_FLOW)
    name = se.script_blocks(scenario.to_dict()["mission_sequence"])[0].name
    line = f'SCRIPT_BLOCKS["{name}"] = '
    with pytest.raises(se.ScriptError, match="must set SCRIPT_BLOCKS"):
        se.read_values(text.replace(line, f'SCRIPT_BLOCKS["other"] = 1\n{line}', 1))


# -- TR-R3-06: the Basilisk calls: process, task, integrator ------------------------


def _namespace(text: str) -> dict:
    """The script's names, its main part not run."""
    namespace: dict = {}
    exec(compile(text.replace('if __name__ == "__main__":', "if False:"), "script.py", "exec"), namespace)
    return namespace


def _check(text: str, base_dir=None):
    from spacemissionstudio.engine import script_calls

    namespace = _namespace(text)
    return script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), base_dir)


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_the_basilisk_calls_compile_and_match_the_app_build(path, eros_files_if_installed):
    """Each template's script holds build_basilisk(), which compiles, and
    what it builds matches the app's build: the processes, the tasks with
    their periods, the spacecraft in their tasks, the integrators and their
    tolerances. (The Eros template builds only with the Eros files.)"""
    if path.stem.startswith("31_") and not eros_files_if_installed:
        pytest.skip("the Eros ephemeris and shape are not installed")
    scenario = load_scenario(path)
    text = se.export(scenario, path.parent, path.name)
    compile(text, "script.py", "exec")
    assert "def build_basilisk():" in text
    assert "sim.CreateNewProcess(\"dynProcess\", 100)" in text
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.checked >= 1 + 3 * len(scenario.spacecraft)
    assert "match the app's build" in report.summary


def test_the_task_period_and_tolerances_are_read_from_the_values():
    """The task's period is macros.sec2nano of the scenario field and the
    tolerances are parameter() calls: a changed value goes into the calls."""
    scenario, text = _script()
    assert 'macros.sec2nano(SCENARIO["sim_settings"]["dynamics_task_rate_s"])' in text
    assert 'setRelativeTolerance(parameter("dynamics.integrator_relative_tolerance"))' in text
    rate = scenario.sim_settings.dynamics_task_rate_s
    changed = text.replace(f'"dynamics_task_rate_s": {rate!r}', '"dynamics_task_rate_s": 7.5', 1)
    changed = changed.replace("PARAMETERS = {}", 'PARAMETERS = {"dynamics.integrator_relative_tolerance": 1e-09}', 1)
    namespace = _namespace(changed)
    built = namespace["build_basilisk"]()
    assert [task.TaskData.TaskPeriod for task in built.sim.TaskList] == [7_500_000_000]
    assert built.integrators["sat-1"].getRelativeTolerance() == 1e-09
    report = _check(changed)
    assert report.ok, report.differences


def test_a_call_that_is_no_longer_the_app_build_is_reported():
    """A value changed so that a literal call no longer matches (here the
    integrator) is a difference, and main() stops before it runs."""
    _scenario, text = _script()
    changed = text.replace('"integrator": "rkf78"', '"integrator": "rkf45"', 1)
    report = _check(changed)
    assert not report.ok
    assert any("integrator" in line and "svIntegratorRKF45" in line for line in report.differences)
    assert "differ from the app's build" in report.summary
    namespace = _namespace(changed)
    assert namespace["main"](["unused-folder"]) == 4


def test_the_dp87_integrator_is_made_by_the_app_helper():
    """The Prince-Dormand 8(7) integrator is integrators.prince_dormand_87
    in the calls, and the check knows it."""
    scenario, text = _script()
    data = scenario.to_dict()
    data["sim_settings"]["integrator"] = "dp87"
    from spacemissionstudio.schema.scenario import Scenario

    changed = Scenario.from_dict(data)
    text = se.export(changed)
    assert "integrators.prince_dormand_87(sat_1)" in text
    report = _check(text)
    assert report.ok, report.differences


def test_a_value_is_live_where_the_journal_names_its_source_else_a_literal_with_a_comment():
    """A value is live where the journal names its source else a literal with a comment."""
    from spacemissionstudio.engine import build_journal as bj
    from spacemissionstudio.engine import script_calls as sc

    data = {"sim_settings": {"dynamics_task_rate_s": 30.0}, "spacecraft": [{"dry_mass_kg": 12.5}]}
    field = sc.value_of(bj.Entry("sat", "Spacecraft", "hub.mHub", 12.5, bj.FIELD, "spacecraft[0].dry_mass_kg", "kg"),
                        data, {})
    assert (field.code, field.comment, field.live) == ('SCENARIO["spacecraft"][0]["dry_mass_kg"]', "[kg]", True)
    nanos = sc.value_of(bj.Entry("dynTask", "", "TaskData.TaskPeriod", 30_000_000_000, bj.FIELD,
                                 "sim_settings.dynamics_task_rate_s (s to ns)", "ns"), data, {})
    assert (nanos.code, nanos.comment) == ('macros.sec2nano(SCENARIO["sim_settings"]["dynamics_task_rate_s"])',
                                           "[ns] s to ns")
    parameter = sc.value_of(bj.Entry("sat", "Spacecraft", "integrator.relTol", 1e-10, bj.PARAMETER,
                                     "dynamics.integrator_relative_tolerance"), data, {})
    assert parameter.code == 'parameter("dynamics.integrator_relative_tolerance")'
    changed = sc.value_of(bj.Entry("sat", "Spacecraft", "hub.mHub", 10.0, bj.FIELD,
                                   "spacecraft[0].dry_mass_kg (less the arrays)", "kg"), data, {})
    assert (changed.code, changed.live) == ("10.0", False)
    assert changed.comment == "field: [kg] spacecraft[0].dry_mass_kg (less the arrays)"
    default = sc.value_of(bj.Entry("m", "X", "a", [1, 2], bj.BASILISK_DEFAULT, "x: its default"), data, {})
    assert (default.code, default.comment) == ("[1, 2]", "basilisk_default: x: its default")


def test_module_names_are_python_names():
    """Module names are python names."""
    from spacemissionstudio.engine import script_calls as sc

    taken: set[str] = set()
    assert sc.identifier("sat-1", taken) == "sat_1"
    assert sc.identifier("sat 1", taken) == "sat_1_2"
    assert sc.identifier("dynProcess", taken) == "dyn_process"
    assert sc.identifier("1st", taken) == "m_1st"
    assert sc.identifier("sim", taken) == "sim_2"
    assert sc.identifier("", taken) == "module"


def test_a_build_that_fails_still_gives_the_values_and_says_why(monkeypatch, tmp_path):
    """Without a build there are no calls: the script still has its values
    (they come back), the warning gives the reason, and main() stops with
    it unless --skip-check is given."""
    from spacemissionstudio.engine import script_calls

    def fail(*_args, **_kwargs):
        raise RuntimeError("no such mesh")

    monkeypatch.setattr(script_calls, "app_build", fail)
    scenario = load_scenario(api.template("01_two_body_circular_orbit"))
    warnings: list[str] = []
    text = se.export(scenario, warnings=warnings)
    assert warnings == ["the script has no Basilisk calls (the build failed when the script was written: "
                        "no such mesh)"]
    assert not se.import_values(text, scenario).changes_anything
    namespace = _namespace(text)
    with pytest.raises(script_calls.CallsUnavailable, match="no such mesh"):
        namespace["build_basilisk"]()
    assert namespace["main"]([str(tmp_path / "out")]) == 4
    assert not (tmp_path / "out").exists()


# -- TR-R3-07: the Basilisk calls: spacecraft, gravity, SPICE -----------------------


def test_the_hub_gravity_and_spice_calls_read_the_values():
    """The hub's mass properties and attitude are read from SCENARIO, the
    initial state from the orbit through the app's conversion, the
    gravity bodies come from Basilisk's gravBodyFactory and the SPICE
    interface from the factory with the scenario's epoch."""
    _scenario, text = _script()
    for call in ('sat_1.hub.mHub = SCENARIO["spacecraft"][0]["dry_mass_kg"]',
                 'simHelpers.np2EigenMatrix3d(SCENARIO["spacecraft"][0]["inertia_kg_m2"])',
                 'r_N, v_N = script_calls.initial_state(scenario, 0, earth_body.mu)',
                 'grav_bodies = grav_factory.createBodies(["earth"])',
                 "earth_body.isCentralBody = True",
                 "grav_factory.addBodiesTo(sat_1)",
                 'time_system.utc_iso_to_spice_string(SCENARIO["epoch_utc"])',
                 'spice.zeroBase = SCENARIO["gravity"]["central_body"]',
                 'sim.AddModelToTask("dynTask", spice, 500)'):
        assert call in text, call


def test_a_changed_orbit_mass_and_epoch_go_into_the_calls_and_still_match():
    """The values that users change most (the orbit, the mass, the epoch)
    are live in the calls: changed in SCENARIO, the calls still match the
    app's build of the changed values."""
    scenario, text = _script()
    orbit = scenario.to_dict()["spacecraft"][0]["orbit"]
    sma = orbit["semi_major_axis_km"]
    changed = text.replace(f'"semi_major_axis_km": {sma!r}', f'"semi_major_axis_km": {sma + 100.0!r}', 1)
    changed = changed.replace('"dry_mass_kg": 500.0', '"dry_mass_kg": 420.0', 1)
    changed = changed.replace(f'"epoch_utc": "{scenario.epoch_utc}"', '"epoch_utc": "2031-03-01T00:00:00Z"', 1)
    assert changed.count("420.0") >= 1 and "2031-03-01" in changed
    built = _namespace(changed)["build_basilisk"]()
    assert built.modules["sat-1"].hub.mHub == 420.0
    report = _check(changed)
    assert report.ok, report.differences


@pytest.mark.parametrize("name, calls", [
    ("02_elliptical_orbit_with_perturbations", ["gravity_field.attach(earth_body, \"earth\", "]),
    ("31_eros_landmark_navigation", ["grav_factory.createCustomGravObject(",
                                     "usePolyhedralGravityModel(str(small_bodies.shape_path(small_body)))",
                                     "loadSpiceKernel(small_body_spk.name"]),
])
def test_a_gravity_field_and_a_small_body_have_their_calls(name, calls, eros_files_if_installed):
    """A spherical-harmonics field is attached with the app's helper; a
    small body is a custom gravity body with its polyhedron and its SPK
    kernel. The check counts the calls it cannot read back."""
    if name.startswith("31_") and not eros_files_if_installed:
        pytest.skip("the Eros ephemeris and shape are not installed")
    path = api.template(name)
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.unread >= 2
    assert "cannot be read back" in report.summary


@pytest.mark.parametrize("body, order, calls", [
    ("moon", 3, ['gravity_field.attach(moon_body, "moon", SCENARIO["gravity"]["central_body_degree"], '
                 'SCENARIO["gravity"]["central_body_order"])', "gravity_field.frame_turns("]),
    ("mercury", None, ["magnetic_field_centered_dipole.g10 = -2e-07",
                       'gravity_field.attach(mercury_body, "mercury", SCENARIO["gravity"]["central_body_degree"])',
                       "gravity_field.frame_turns("]),
])
def test_the_calls_of_a_field_beyond_the_earth_match_the_app_build(body, order, calls):
    """Template 13 around the Moon (its gravity field in the principal axes,
    with an order below the degree) and Mercury (its gravity field turned to its long axis, and the dipole field): the
    calls name the order, the rotation and the dipole, and what they build
    matches the app's build."""
    path = api.template("13_magnetic_torque_rod_momentum_management")
    scenario = load_scenario(path)
    gravity, sc = scenario.gravity, scenario.spacecraft[0]
    gravity.central_body, gravity.central_body_degree, gravity.central_body_order = body, 4, order
    gravity.third_body_perturbers = ["sun"]
    scenario.ground_stations, sc.enable_drag, sc.orbit.semi_major_axis_km = [], False, 2900.0
    if body == "moon":
        sc.magnetic_momentum_management = None
        sc.actuators = [a for a in sc.actuators if a.kind != "magnetic_torque_rod"]
    scenario.validate()
    text = se.export(scenario, path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences


def test_unit_conversions_and_columns_are_compared_as_the_app_sets_them():
    """A field in km set in m, in degrees set in radians, a 9-number
    inertia set as a matrix are live in the calls; a vector that Basilisk
    gives back as a column compares equal to the journal's flat list."""
    from spacemissionstudio.engine import build_journal as bj
    from spacemissionstudio.engine import script_calls as sc

    data = {"a": {"km": [1.5, 2.0], "deg": 30.0, "inertia": [1, 0, 0, 0, 2, 0, 0, 0, 3]}}
    metres = sc.value_of(bj.Entry("m", "X", "r", [1500.0, 2000.0], bj.FIELD, "a.km (km to m)", "m"), data, {})
    assert metres.code == '[x * 1000.0 for x in SCENARIO["a"]["km"]]'
    radians = sc.value_of(bj.Entry("m", "X", "i", math.radians(30.0), bj.FIELD, "a.deg (deg to rad)"), data, {})
    assert radians.code == 'math.radians(SCENARIO["a"]["deg"])'
    matrix = sc.value_of(bj.Entry("m", "X", "I", [[1, 0, 0], [0, 2, 0], [0, 0, 3]], bj.FIELD, "a.inertia"), data, {})
    assert matrix.code == 'simHelpers.np2EigenMatrix3d(SCENARIO["a"]["inertia"])'
    assert sc._flat([[1.0], [2.0], [3.0]], [1.0, 2.0, 3.0]) == [1.0, 2.0, 3.0]
    assert sc._flat([[1.0, 0.0], [0.0, 1.0]], [[1.0, 0.0], [0.0, 1.0]]) == [[1.0, 0.0], [0.0, 1.0]]


# -- TR-R3-08: the Basilisk calls: environment and forces ---------------------------


@pytest.mark.parametrize("name, calls", [
    ("04_walker_constellation", ["leo_01_01.addDynamicEffector(leo_01_01_drag)", "mid_step.attach(sim",
                                 "geodesy.use_wgs84(msis_atmosphere)", "for k in range(23):",
                                 "msis_atmosphere.addSpacecraftToModel(mid_step_state_leo_01_01.scStateOutMsg)",
                                 "space_weather_data.loadSpaceWeatherFile("]),
    ("42_tabular_atmosphere_and_lifetime", ["atmosphere_tables.load(", "tabular_atmosphere.altList = "]),
    ("07_attitude_pointing_with_adcs_hardware", ["for facet in scenario.spacecraft[0].facets:",
                                                 "sat_1_srp.setNumArticulatedFacets(0)"]),
    ("01_two_body_circular_orbit", ["eop_kernels = script_calls.earth_orientation_kernels(scenario)",
                                    "spice.planetFrames = [earth_orientation.EARTH_FIXED_FRAME"]),
])
def test_the_environment_calls_are_shown_and_their_messages_match(name, calls):
    """Drag, SRP, eclipse, atmosphere, wind, space weather and Earth
    orientation have their calls; the check compares the message
    connections between the script's modules with the app's."""
    path = api.template(name)
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.connections >= (0 if name.startswith("01_") else 1)
    assert "message connections checked" in report.summary


def test_a_wrong_message_connection_is_a_difference():
    """The Earth's state given to the eclipse model as the Sun is not the
    app's build: the check names the connection."""
    path = api.template("04_walker_constellation")
    text = se.export(load_scenario(path), path.parent, path.name)
    right = "eclipse.sunInMsg.subscribeTo(spice.planetStateOutMsgs[1])"
    assert right in text
    report = _check(text.replace(right, "eclipse.sunInMsg.subscribeTo(spice.planetStateOutMsgs[0])", 1), path.parent)
    assert ("message SpiceInterfaceData.planetStateOutMsgs[1] -> eclipse.sunInMsg: the app connects it, "
            "the script not") in report.differences, report.differences
    assert ("message SpiceInterfaceData.planetStateOutMsgs[0] -> eclipse.sunInMsg: the script connects it, "
            "the app not") in report.differences


# -- TR-R3-09 to TR-R3-12: the other compiled Basilisk modules ----------------------


def test_the_power_data_and_comms_calls_are_shown_and_match():
    """The battery of an observation template has its create call, its
    values and the add methods that connect it; the storage unit and the
    transmitter come from the app's data handling builder, which gets the
    battery; the check finds no difference."""
    path = api.template("26_earth_observation_data_downlink")
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in ("eo_sat_battery.addPowerNodeToModel(eo_sat_solar_panel.nodePowerOutMsg)",
                 "eo_sat_data_handling = data_handling.build_data_handling(",
                 "        eo_sat_battery,"):
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.connections >= 1


def test_a_changed_battery_value_in_the_calls_is_a_difference():
    """A value that the generic writer sets is compared: a battery
    capacity changed in the calls only is named by the check."""
    path = api.template("26_earth_observation_data_downlink")
    text = se.export(load_scenario(path), path.parent, path.name)
    line = next(line for line in text.splitlines() if line.strip().startswith("eo_sat_battery.storageCapacity = "))
    changed = text.replace(line, line.split("=", 1)[0] + "= 1.0", 1)
    report = _check(changed, path.parent)
    assert not report.ok
    assert any("storageCapacity" in difference for difference in report.differences), report.differences


def test_the_wheel_and_thruster_factories_and_configuration_messages_match():
    """Basilisk's wheel and thruster factories create each device from
    the scenario's parameters, the flight software reads the factories'
    and the stand-alone configuration messages; every value matches and
    nothing of this template is left to the app."""
    path = api.template("12_reaction_wheel_momentum_dumping")
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in ("sat_1_rw_factory = simIncludeRW.rwFactory()",
                 'sat_1_rw_factory.create(params["rw_type"], [float(v) for v in params["gsHat_B"]]',
                 "sat_1_rw_factory.addToSpacecraft(sat_1_reaction_wheels.ModelTag, sat_1_reaction_wheels, sat_1)",
                 "sat_1_thruster_factory = simIncludeThruster.thrusterFactory()",
                 "sat_1_rw_config = sat_1_rw_factory.getConfigMessage()",
                 "sat_1_vehicle_config_payload = messaging.VehicleConfigMsgPayload()",
                 "sat_1_mrp_feedback.rwParamsInMsg.subscribeTo(sat_1_rw_config)"):
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.not_shown == 0


def test_a_changed_wheel_or_configuration_message_is_a_difference():
    """A wheel created on another axis differs in its axis and in the
    wheel message of the flight software; a vehicle configuration with
    another inertia differs in the payload that mrpFeedback reads."""
    path = api.template("12_reaction_wheel_momentum_dumping")
    text = se.export(load_scenario(path), path.parent, path.name)
    axis = '[float(v) for v in params["gsHat_B"]]'
    report = _check(text.replace(axis, "[0.0, 0.0, 1.0]", 1), path.parent)
    assert any(d.startswith("sat-1_reactionWheels ReactionWheelData[0].gsHat_B:") for d in report.differences), \
        report.differences
    assert any(d.startswith("sat-1_mrpFeedback rwParamsInMsg.GsMatrix_B:") for d in report.differences)
    inertia = 'sat_1_vehicle_config_payload.ISCPntB_B = SCENARIO["spacecraft"][0]["inertia_kg_m2"]'
    assert inertia in text
    report = _check(text.replace(inertia, "sat_1_vehicle_config_payload.ISCPntB_B = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]",
                                 1), path.parent)
    assert any(d.startswith("sat-1_mrpFeedback vehConfigInMsg.ISCPntB_B:") for d in report.differences), \
        report.differences


@pytest.mark.parametrize("name, calls", [
    ("14_css_sun_heading_estimation", ["sat_1_css_constellation_est.sensorList = coarseSunSensor.CSSVector([",
                                       "messaging.CSSConfigMsg().write(messaging.CSSConfigMsgPayload(",
                                       "messaging.CSSUnitConfigMsgPayload(CBias=1.0, nHat_B=[float(v) for v in "
                                       'SCENARIO["spacecraft"][0]["sensors"][0]["params"]["nHat_B"]]),']),
    ("26_earth_observation_data_downlink", ["eo_sat_albedo.addPlanetandAlbedoDataModel(spice.planetStateOutMsgs[0], "
                                            "str(albedo_map.parent), albedo_map.name)",
                                            "eo_sat_albedo.addInstrumentConfig(config)"]),
    ("17_fuel_tank_depletion", ["sat_1_fuel_tank.setTankModel(sat_1_fuel_tank_model)",
                                "sat_1_fuel_tank.addThrusterSet(sat_1_thrusters)",
                                "sat_1.addStateEffector(sat_1_fuel_tank)"]),
    ("27_flexible_solar_arrays", ["flex_sat_array_wing_1.k, flex_sat_array_wing_1.c = "
                                  "solar_arrays.hinge_stiffness_damping(array)",
                                  "flex_sat.addStateEffector(flex_sat_array_wing_1)"]),
    ("47_sensor_faults", ["faulty_sat_mag_1.setFaultState(2, magnetometer.MAG_FAULT_SPIKING)"]),
])
def test_the_sensor_tank_and_array_calls_are_shown_and_match(name, calls):
    """The sun sensors' constellation and the configuration that the
    estimator reads, albedo, the fuel tank, the flexible arrays and a
    magnetometer's fault have their calls, and the check finds no
    difference."""
    path = api.template(name)
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences


def test_a_changed_sun_sensor_configuration_or_tank_is_a_difference():
    """The configuration that cssWlsEst reads is compared as a payload,
    and the tank's propellant through the thrusters' propellant mass."""
    path = api.template("14_css_sun_heading_estimation")
    text = se.export(load_scenario(path), path.parent, path.name)
    report = _check(text.replace("CSSUnitConfigMsgPayload(CBias=1.0,", "CSSUnitConfigMsgPayload(CBias=0.5,", 1),
                    path.parent)
    assert any(d.startswith("sat-1_cssWlsEst cssConfigInMsg.cssVals:") for d in report.differences), \
        report.differences
    path = api.template("17_fuel_tank_depletion")
    text = se.export(load_scenario(path), path.parent, path.name)
    line = 'sat_1_fuel_tank_model.propMassInit = float(SCENARIO["spacecraft"][0]["fuel_tank"]["propellant_mass_kg"])'
    assert line in text
    report = _check(text.replace(line, "sat_1_fuel_tank_model.propMassInit = 1.0", 1), path.parent)
    assert any(d.startswith("sat-1_thrusters fuelMass:") for d in report.differences), report.differences


# -- TR-R3-13: SpaceMissionStudio's own modules ------------------------------------


@pytest.mark.parametrize("name, calls", [
    ("18_leo_station_keeping", ["orbit_maintenance.build_station_keeping(", "eclipse_out_msg=eclipse.eclipseOutMsgs[0],"]),
    ("05_formation_flying_phasing", ["orbit_maintenance.build_phasing_keeping(",
                                     "chief_station_keeping_controller=chief_1_station_keeping,"]),
    ("24_formation_mean_element_control", ["formation_control.build_formation_control(", "j2=orbitalMotion.J2_EARTH,"]),
    ("29_roe_formation_helix", ["roe_formation.build_roe_formation("]),
    ("03_geo_station_keeping", ["geo_station_keeping.build_geo_station_keeping("]),
    ("40_continuous_low_thrust", ["orbit_maintenance.build_constant_thrust("]),
    ("19_sun_pointing_comms_link", ["fsw.build_comms_pointing(", "geodetic_access.build("]),
    ("32_smallsat_design_checks", ["disturbance_recorder.DisturbanceRecorder("]),
    ("36_constellation_operations", ["data_handling.build_link_gate(",
                                     "script_calls.station_latitudes(scenario, earth_body.radEquator),"]),
])
def test_spacemissionstudio_modules_are_built_by_the_apps_builders_and_match(name, calls):
    """SpaceMissionStudio's own modules come from the app's builders with
    the scenario's objects and the script's modules, where the app calls
    them; their values and the modules they make match the app's build."""
    path = next(api.template(name).parent.glob(name[:3] + "*.json"))
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences


def test_a_module_the_calls_do_not_make_is_named_in_the_check(monkeypatch):
    """A module in a task that the calls do not make is named in the
    check's summary, with or without journal entries (here the data ledger,
    with its builder taken out of the calls)."""
    from spacemissionstudio.engine import script_calls

    monkeypatch.delitem(script_calls._SMS_BUILDERS, "_DataLedger")
    path = api.template("26_earth_observation_data_downlink")
    report = _check(se.export(load_scenario(path), path.parent, path.name), path.parent)
    assert "eo-satDataLedger" in report.modules_not_shown
    assert "Not shown: " in report.summary and "eo-satDataLedger" in report.summary


def test_the_calls_make_the_switch_between_the_pointing_modes():
    """Each signal of a mode change needs a message or a value of its own: the calls give the switch all of them, and
    the check finds the same values and connections as in the app's build."""
    path = api.template("56_flight_software_modes_with_cfs")
    scenario = load_scenario(path)
    scenario.spacecraft[0].flight_software.transitions += [
        ModeTransitionConfig("nominal", "charge", "sunlight_fraction", "below", 0.5, 5.0),
        ModeTransitionConfig("nominal", "charge", "wheel_speed_fraction", "above", 0.9, 5.0)]
    report = _check(se.export(scenario, path.parent, path.name), path.parent)
    assert report.ok and report.modules_not_shown == [] and report.differences == []


def test_every_template_has_every_module_in_its_calls(eros_files_if_installed):
    """The calls of each template make every module of the app's build,
    the recorders too: the check names none as not shown. (The Eros
    template builds only with the Eros files.)"""
    missing = {}
    for path in TEMPLATES:
        if path.stem.startswith("31_") and not eros_files_if_installed:
            continue
        report = _check(se.export(load_scenario(path), path.parent, path.name), path.parent)
        if report.modules_not_shown or not report.ok:
            missing[path.stem] = report.modules_not_shown + report.differences
    assert missing == {}


def test_a_sun_tracking_array_drive_is_made_from_its_array_and_wired_to_its_effector():
    """Template 51's drives (decisions SAD-1 to SAD-10) are made by
    ``array_drive.SolarArrayDrive`` from their arrays, read the spacecraft,
    the Sun and their effector, and command it; the two-axis drive also
    sets the tip. The check finds every module and no difference."""
    path = api.template("51_sun_tracking_solar_arrays")
    text = se.export(load_scenario(path), path.parent, path.name)
    assert ('track_sat_array_drive_wing_1 = array_drive.SolarArrayDrive("track-satArrayDrive_wing-1", '
            "scenario.spacecraft[0].solar_arrays[0],") in text
    assert "track_sat_array_drive_wing_1.angleInMsg.subscribeTo(track_sat_array_wing_1.spinningBodyOutMsgs[0])" in text
    assert "track_sat_array_wing_1.spinningBodyRefInMsgs[0].subscribeTo(track_sat_array_drive_wing_1.refOutMsg)" in text
    assert ("track_sat_array_wing_2.spinningBodyRefInMsgs[1].subscribeTo("
            "track_sat_array_drive_wing_2.elevationRefOutMsg)") in text
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_the_recorders_are_made_by_the_apps_record_function_where_the_app_adds_them():
    """Each recorder of the app's build is in the calls: the app's record
    function at sim_settings.record_interval_s, on the message it records,
    added to its task in the app's order; none is left out."""
    path = api.template("26_earth_observation_data_downlink")
    text = se.export(load_scenario(path), path.parent, path.name)
    assert "record = script_calls.recorder(scenario)" in text
    assert "rec_eo_sat_scstates = record(eo_sat.scStateOutMsg)" in text
    assert "rec_eclipse_eclipse = record(eclipse.eclipseOutMsgs[0])" in text
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_recorder_left_out_of_its_task_is_a_difference():
    """A recorder that the calls make but do not add to its task is a
    difference of the task's modules."""
    path = api.template("01_two_body_circular_orbit")
    text = se.export(load_scenario(path), path.parent, path.name)
    line = next(line for line in text.splitlines() if "sim.AddModelToTask" in line and "rec_" in line)
    report = _check(text.replace(line + "\n", ""), path.parent)
    assert not report.ok
    assert any(difference.startswith("task dynTask: the script adds") for difference in report.differences)


def test_the_record_function_samples_as_the_app_records():
    """script_calls.recorder samples every record_interval_s, and every
    step when it is 0, as engine.service makes its recorders."""
    from types import SimpleNamespace

    from Basilisk.architecture import messaging
    from Basilisk.utilities import SimulationBaseClass, macros

    from spacemissionstudio.engine import script_calls

    for interval_s, samples in ((5.0, 3), (0.0, 11)):
        sim = SimulationBaseClass.SimBaseClass()
        sim.CreateNewProcess("process").addTask(sim.CreateNewTask("task", macros.sec2nano(1.0)))
        message = messaging.SCStatesMsg().write(messaging.SCStatesMsgPayload())
        scenario = SimpleNamespace(sim_settings=SimpleNamespace(record_interval_s=interval_s))
        recorder = script_calls.recorder(scenario)(message)
        sim.AddModelToTask("task", recorder)
        sim.InitializeSimulation()
        sim.ConfigureStopTime(macros.sec2nano(10.0))
        sim.ExecuteSimulation()
        assert len(recorder.times()) == samples, interval_s


def test_the_optical_navigation_recorders_match_whatever_their_tags(monkeypatch):
    """A recorder's tag comes from the compiler's type name ("Rec:NavTransMsg"
    with GCC, another name with MSVC): with other tags on the optical
    navigation's recorders, the calls still name and match all three (the
    Windows failure of template 30)."""
    from spacemissionstudio.engine import optical_navigation

    build = optical_navigation.build_optical_navigation

    def renamed(*args, **kwargs):
        chain = build(*args, **kwargs)
        for recorder in (chain.navRecorder, chain.filterRecorder, chain.opNavRecorder):
            recorder.ModelTag = "Rec:struct " + type(recorder).__name__.removesuffix("Recorder") + "Payload"
        return chain

    monkeypatch.setattr(optical_navigation, "build_optical_navigation", renamed)
    path = api.template("30_mars_optical_navigation")
    text = se.export(load_scenario(path), path.parent, path.name)
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


@pytest.mark.parametrize("name, calls", [
    ("26_earth_observation_data_downlink", ["data_handling.build_data_handling(", "        record,"]),
    ("30_mars_optical_navigation", ["optical_navigation.build_optical_navigation(",
                                    "    probe_1_opnav = optical_navigation"]),
    ("31_eros_landmark_navigation", ["landmark_navigation.build_landmark_navigation(",
                                     "shape = polyhedron.load(small_bodies.shape_path(small_body))",
                                     'planet_rotation.RenamedPlanetState("shadow_eros", "custom")']),
])
def test_data_handling_and_navigation_are_built_by_the_apps_builders_and_match(name, calls,
                                                                               eros_files_if_installed):
    """The data handling, optical navigation and landmark navigation come
    from the app's builders, which make their own tasks and recorders;
    every module of the app's build is in the calls and matches. (The Eros
    template builds only with the Eros files.)"""
    if name.startswith("31_") and not eros_files_if_installed:
        pytest.skip("the Eros ephemeris and shape are not installed")
    path = next(api.template(name).parent.glob(name[:3] + "*.json"))
    text = se.export(load_scenario(path), path.parent, path.name)
    for call in calls:
        assert call in text, call
    report = _check(text, path.parent)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


# -- TR-R3-15 and TR-R3-16: the run loop and the mission sequence -------------------


@pytest.mark.parametrize("name, words", [
    ("22_starter_first_leo_satellite", ["One run of 1 days: ConfigureStopTime(86400 s)", "to check for re-entry",
                                        "below 100 km"]),
    ("45_solar_activity_past_104_days", ["in 2 segments of at most 90 days", "Segment lengths [s]: 7.776e+06, "
                                         "1.728e+06."]),
    ("08_mission_sequence_orbit_raise", ["The mission sequence runs its 5 commands in order",
                                         "sim_settings.duration_days is not used"]),
])
def test_the_run_plan_says_how_the_app_runs_the_values(name, words):
    """The run plan names what the app's runner does with the values: one
    run to the stop time, a long run in segments, or the mission sequence;
    the re-entry checks with drag; the recording and the output folder."""
    from spacemissionstudio.engine import script_run

    text = "\n".join(script_run.run_plan(load_scenario(api.template(name))))
    for word in words:
        assert word in text, word
    assert "sim_settings.record_interval_s" in text and "Live probes are left out" in text


def test_the_mission_sequence_outline_is_python_control_flow():
    """The mission sequence is shown as Python: a call per command, while
    and if with their conditions and indented bodies, a script block's
    code; the outline compiles."""
    from spacemissionstudio.engine import script_run

    outline = script_run.sequence_outline(load_scenario(api.template("46_mission_sequence_control_flow"))
                                          .mission_sequence)
    assert "while spacecraft['raise-sat']['altitude_m'] < 420000.0:  # Fire until 420 km" in outline
    assert "    propagate(stop_condition='duration', duration_days=0.05)  # Fire for 0.05 day" in outline
    assert "assignment(target='raise-sat.constant_thrust.thrust_n', value=0.02)  # Thruster on" in outline
    assert any(line.startswith("summary.reports.append(") for line in outline)
    compile("\n".join(outline), "outline.py", "exec")


def test_a_disabled_command_is_a_comment_in_the_outline():
    """A disabled command does not run, so the outline shows it as a
    comment, and an empty body as pass."""
    from spacemissionstudio.engine import script_run
    from spacemissionstudio.schema.command import Command

    outline = script_run.sequence_outline([Command("propagate", "Skip", {"duration_days": 1.0}, enabled=False),
                                           Command("if", None, {"condition": "t_s > 0.0"})])
    assert outline == ["# propagate (disabled)  # Skip", "if t_s > 0.0:", "    pass"]


def test_the_script_prints_its_plan_and_stops(tmp_path):
    """The script run with --plan prints the run plan and the mission
    sequence, builds and runs nothing, and ends with 0; without a folder
    for the results it stops with a usage error."""
    path = api.template("46_mission_sequence_control_flow")
    script = tmp_path / "s46.py"
    script.write_text(se.export(load_scenario(path), path.parent, path.name), encoding="utf-8")
    done = subprocess.run([sys.executable, str(script), "--plan"], capture_output=True, text=True, timeout=600,
                          cwd=tmp_path)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "The mission sequence runs its 10 commands" in done.stdout
    assert "    while spacecraft['raise-sat']['altitude_m'] < 420000.0:" in done.stdout
    assert list(tmp_path.iterdir()) == [script]
    done = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=600, cwd=tmp_path)
    assert done.returncode == 2 and "the folder for the results is missing" in done.stderr


# -- TR-R3-17 and TR-R3-18: exactness ------------------------------------------------

# Runs each exported script in this process (a new one per call): main() with the folder.
_RUN_SCRIPTS = """
import runpy, sys
from pathlib import Path
for script in sys.argv[2:]:
    code = runpy.run_path(script)["main"]([str(Path(sys.argv[1]) / Path(script).stem)])
    if code != 0:
        raise SystemExit(f"{script}: exit code {code}")
"""

# Runs each template with the app, as 'spacemissionstudio run' does, with the duration given.
_RUN_APP = """
import sys
import time
from pathlib import Path
from spacemissionstudio import api
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.firmware import cut_to_duration
days = float(sys.argv[2])
for name in sys.argv[3:]:
    scenario = load_scenario(api.template(name))
    if days > 0.0:
        scenario.sim_settings.duration_days = min(scenario.sim_settings.duration_days, days)
        cut_to_duration(scenario)
    api.run(scenario, Path(sys.argv[1]) / name, allow_scripts=True)
"""


def _side_by_side(tmp_path, commands: dict[str, list[str]], timeout: float = 3600.0) -> None:
    """Run the commands at the same time, each writing its output to a file
    of its own (so that no full pipe holds one back), and fail with the end
    of the output of each one that ended with an error or ran past
    ``timeout`` seconds. Run one after the other, template 05's two runs of
    90 days took 18 to 33 min on a Windows runner (2026-12-29)."""
    started = {}
    for name, command in commands.items():
        output = open(tmp_path / f"{name}.out", "w+", encoding="utf-8")
        started[name] = (subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, text=True,
                                          cwd=tmp_path), output)
    end = time.monotonic() + timeout
    failed = []
    try:
        for name, (process, output) in started.items():
            try:
                code = process.wait(timeout=max(1.0, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                code = f"still running after {timeout:.0f} s"
            if code != 0:
                output.flush()
                output.seek(0)
                failed.append(f"{name}: {code}\n{output.read()[-3000:]}")
    finally:
        for process, output in started.values():
            if process.poll() is None:
                process.kill()
                process.wait(timeout=60)
            output.close()
    assert not failed, "\n".join(failed)


def test_side_by_side_runs_the_commands_at_once_and_names_the_one_that_failed(tmp_path):
    """The two runs overlap, a run that fails is named with the end of its
    output, and one past the time limit is stopped and named."""
    sleep = [sys.executable, "-c", "import time; time.sleep(2)"]
    started = time.monotonic()
    _side_by_side(tmp_path, {"one": sleep, "two": sleep})
    assert time.monotonic() - started < 3.9  # one after the other: over 4 s
    with pytest.raises(AssertionError, match=r"(?s)two: 3\n.*broken"):
        _side_by_side(tmp_path, {"one": sleep, "two": [sys.executable, "-c",
                                                       "import sys; print('broken'); sys.exit(3)"]})
    with pytest.raises(AssertionError, match="one: still running after 1 s"):
        _side_by_side(tmp_path, {"one": [sys.executable, "-c", "import time; time.sleep(60)"]}, timeout=1.0)


def _same_series_as_the_app(tmp_path, names: list[str], days: float = 0.0) -> None:
    """Export each template (with its duration cut to ``days`` when it is
    above 0), run the scripts in one new process and the app in another,
    side by side, and compare each series within 1e-6 of its scale (TR-3)."""
    from spacemissionstudio import reproduction

    scripts = []
    for name in names:
        path = api.template(name)
        scenario = load_scenario(path)
        if days > 0.0:
            scenario.sim_settings.duration_days = min(scenario.sim_settings.duration_days, days)
            cut_to_duration(scenario)
        script = tmp_path / f"{name}.py"
        script.write_text(se.export(scenario, path.parent, path.name), encoding="utf-8")
        scripts.append(str(script))
    _side_by_side(tmp_path, {
        "script": [sys.executable, "-c", _RUN_SCRIPTS, str(tmp_path / "script"), *scripts],
        "app": [sys.executable, "-c", _RUN_APP, str(tmp_path / "app"), str(days), *names],
    })
    differences = []
    for name in names:
        written = sorted(p.name for p in (tmp_path / "script" / name).glob("*.csv"))
        assert written and written == sorted(p.name for p in (tmp_path / "app" / name).glob("*.csv")), name
        for csv in written:
            differences += [f"{name} {found}" for found in reproduction.compare_series(
                tmp_path / "app" / name / csv, tmp_path / "script" / name / csv, csv) if not found.relative <= 1e-6]
    assert differences == []


#: [days] Where the modules of each step run in Python (a source install, CI's main test job), template 05 is cut
#: to this many days: its 90 days took up to 29 min there (2026-12-30). With the C++ step modules, as the
#: installers have them (CI's C++ job), it runs its whole 90 days, in about a quarter of the time.
PYTHON_STEPS_DAYS = {"05_formation_flying_phasing": 10.0}


@pytest.mark.slow
@pytest.mark.parametrize("name", ["01_two_body_circular_orbit", "05_formation_flying_phasing",
                                  "14_css_sun_heading_estimation"])
def test_the_scripts_of_the_first_templates_give_the_apps_series(tmp_path, name):
    """The scripts of templates 01, 05 and 14, run as programs, check
    their calls and write the same series as the app's run of the same
    values, within 1e-6 of each series' scale. With the C++ step modules
    over the whole run; without them, template 05 over its first
    :data:`PYTHON_STEPS_DAYS` days."""
    from spacemissionstudio.engine import step_modules

    days = 0.0 if step_modules.extension() is not None else PYTHON_STEPS_DAYS.get(name, 0.0)
    _same_series_as_the_app(tmp_path, [name], days)


_GROUPS = 5  # the templates in this many tests, so that the test workers share them


@pytest.mark.slow
@pytest.mark.parametrize("group", range(_GROUPS))
def test_the_script_of_every_template_gives_the_apps_series(tmp_path, eros_files_if_installed, group):
    """The script of every template, run as a program on a short run
    (0.02 day; a mission sequence runs as it is), checks its calls and
    writes the same series as the app's run of the same values, within
    1e-6 of each series' scale. (The Eros template only with its files.)
    Every fifth template from ``group`` on."""
    names = [path.stem for path in TEMPLATES[group::_GROUPS]
             if eros_files_if_installed or not path.stem.startswith("31_")]
    _same_series_as_the_app(tmp_path, names, days=0.02)
