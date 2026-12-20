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
