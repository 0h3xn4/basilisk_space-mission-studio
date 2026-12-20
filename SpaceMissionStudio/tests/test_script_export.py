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
from pathlib import Path

import pytest

from spacemissionstudio import api
from spacemissionstudio.engine import script_export as se
from spacemissionstudio.schema import load_scenario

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
