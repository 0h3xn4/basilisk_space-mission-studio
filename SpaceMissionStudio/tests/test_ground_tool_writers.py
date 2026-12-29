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

"""The files for one ground tool (``ground_link.writers``): what is written
and what is not, and a writer of a plugin. ``cpp/tests/test_ground_tools.py``
gives the files to the tools themselves."""

import json
import re
import subprocess
import types
from pathlib import Path

import pytest
import yaml

from spacemissionstudio import cli, plugins
from spacemissionstudio.ground_link import writers
from spacemissionstudio.ground_link.files import RECORD_NAME, STEPS_NAME, write_files
from spacemissionstudio.ground_link.model import GroundLinkError
from spacemissionstudio.ground_link.session import LinkSettings
from spacemissionstudio.schema import load_scenario

_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATES = _ROOT / "spacemissionstudio" / "scenarios" / "templates"
_WHEELS = next(_TEMPLATES.glob("07_*.json"))
_TWO = next(_TEMPLATES.glob("05_*.json"))  # two spacecraft in formation


@pytest.fixture
def plugin():
    """Loads a plugin whose ``register`` it is given, and takes it back after the test."""
    def load(register):
        plugins.unload()
        point = types.SimpleNamespace(name="acme", dist=types.SimpleNamespace(name="acme", version="1"), load=lambda: register)
        plugins.load([point])
    yield load
    plugins.unload()


def _names(paths, folder: Path) -> set[str]:
    return {path.relative_to(folder.resolve()).as_posix() for path in paths}


def test_yamcs_gets_one_folder_with_a_template_for_each_spacecraft(tmp_path):
    """Its paths are full ones, its server is for this computer only, and the ports are those of the run."""
    scenario = load_scenario(_TWO)
    paths = write_files(scenario, tmp_path, LinkSettings(12000, "udp", command_port=13000), tool="yamcs")
    crafts = [craft.name for craft in scenario.spacecraft]
    expected = {f"{craft}/ground_link.{end}" for craft in crafts for end in ("xtce.xml", "txt")}
    expected |= {f"yamcs/{name}" for name in ("yamcs.yaml", "processor.yaml", STEPS_NAME)}
    for craft in crafts:
        expected |= {f"yamcs/mdb/{craft}.xtce.xml", *(f"yamcs/instance-templates/sms-{craft}/{name}.yaml"
                                                       for name in ("meta", "template"))}
    assert _names(paths, tmp_path) == expected
    server = yaml.safe_load((tmp_path / "yamcs" / "yamcs.yaml").read_text(encoding="utf-8"))
    assert server["services"][0]["args"]["address"] == "127.0.0.1" and Path(server["dataDir"]).is_absolute()
    for index, craft in enumerate(crafts):
        template = yaml.safe_load((tmp_path / "yamcs" / "instance-templates" / f"sms-{craft}" / "template.yaml").read_text(
            encoding="utf-8"))
        commands, telemetry = template["dataLinks"]
        assert (telemetry["port"], commands["port"], commands["host"]) == (12000 + index, 13000 + index, "127.0.0.1")
        mdb = Path(template["mdb"][0]["args"]["file"])
        assert mdb.is_absolute() and mdb.read_text(encoding="utf-8") == (tmp_path / craft / "ground_link.xtce.xml").read_text(
            encoding="utf-8")
    write_files(scenario, tmp_path / "tcp", tool="yamcs")
    template = yaml.safe_load((tmp_path / "tcp" / "yamcs" / "instance-templates" / f"sms-{crafts[1]}" / "template.yaml").read_text(
        encoding="utf-8"))
    (both,) = template["dataLinks"]
    assert (both["port"], both["tcStream"], both["updateSimulationTime"]) == (10016, "tc_realtime", True)


def test_ait_reads_udp_only_and_so_do_its_files(tmp_path):
    """Without a transport the files are for the tool's own; with another one there are none."""
    scenario = load_scenario(_WHEELS)
    paths = write_files(scenario, tmp_path, tool="ait")
    assert "UDP" in next(path for path in paths if path.name == "ground_link.txt").read_text(encoding="utf-8")
    assert {"ait/sat-1/tlm.yaml", "ait/sat-1/limits.yaml", "ait/sat-1/config.yaml"} <= _names(paths, tmp_path)
    with pytest.raises(GroundLinkError, match="AIT-Core cannot use TCP, only UDP"):
        write_files(scenario, tmp_path / "no", LinkSettings(10015), tool="ait")
    assert not (tmp_path / "no").exists()


def test_only_its_own_unchanged_files_are_replaced(tmp_path):
    """A second call replaces the first one's files. One that a person changed, or that was there before, stops it
    before it writes anything."""
    scenario = load_scenario(_WHEELS)
    write_files(scenario, tmp_path, tool="yamcs")
    write_files(scenario, tmp_path, tool="ait")
    write_files(scenario, tmp_path, LinkSettings(10020), tool="yamcs")
    template = tmp_path / "yamcs" / "instance-templates" / "sms-sat-1" / "template.yaml"
    assert "port: 10020" in template.read_text(encoding="utf-8")
    server = tmp_path / "yamcs" / "yamcs.yaml"
    server.write_text("services: []  # mine\n", encoding="utf-8")
    with pytest.raises(GroundLinkError, match=r"would be lost.*: yamcs/yamcs.yaml\. Move them"):
        write_files(scenario, tmp_path, LinkSettings(10030), tool="yamcs")
    assert "# mine" in server.read_text(encoding="utf-8") and "port: 10020" in template.read_text(encoding="utf-8")
    other = tmp_path / "other"
    (other / "sat-1").mkdir(parents=True)
    (other / "sat-1" / "ground_link.txt").write_text("notes", encoding="utf-8")
    with pytest.raises(GroundLinkError, match="sat-1/ground_link.txt"):
        write_files(scenario, other)
    (other / RECORD_NAME).write_text("{", encoding="utf-8")
    with pytest.raises(GroundLinkError, match="cannot be read"):
        write_files(scenario, other)


@pytest.mark.parametrize("tool", ["yamcs", "ait"])
def test_a_writer_starts_no_program_and_gives_the_same_texts(tool, tmp_path, monkeypatch):
    """A writer gives texts and nothing else (the tests' network guard refuses connections). The same run and folder
    give the same bytes."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("a writer started a program")

    scenario = load_scenario(_WHEELS)
    first = {path: path.read_bytes() for path in write_files(scenario, tmp_path, tool=tool)}
    monkeypatch.setattr(subprocess, "Popen", refuse)
    assert {path: path.read_bytes() for path in write_files(scenario, tmp_path, tool=tool)} == first


def test_the_guides_writer_is_used_like_the_built_in_ones(plugin, tmp_path, capsys):
    """The example of the plugin guide, as it is there."""
    guide = (_ROOT / "docs" / "user-manual" / "plugins.md").read_text(encoding="utf-8")
    (code,) = re.findall(r"```py\n(.*?)```", guide, re.S)
    module = types.ModuleType("acme_tool")
    exec(compile(code, "plugins.md", "exec"), module.__dict__)  # noqa: S102 -- the guide's own code
    plugin(module.register)
    assert plugins.problems() == [] and [w.key for w in writers.writers()] == ["yamcs", "ait", "acme_console"]
    assert cli.main(["ground-link", "files", str(_WHEELS), "--out", str(tmp_path), "--tool", "acme_console"]) == 0
    table = json.loads((tmp_path / "acme_console" / "sat-1.json").read_text(encoding="utf-8"))
    assert table["port"] == 10015 and "WHEELS__speed_0" in table["values"]
    assert "acme_console" in capsys.readouterr().out
    plugins.unload()
    assert "acme_console" not in [w.key for w in writers.writers()]
    assert cli.main(["ground-link", "files", str(_WHEELS), "--out", str(tmp_path), "--tool", "acme_console"]) == 3
    assert "there is no writer for 'acme_console', only for yamcs, ait" in capsys.readouterr().err


def test_a_plugins_writer_that_fails_writes_nothing(plugin, tmp_path):
    """An error in it, or a path out of its folder, is named; a writer with a wrong declaration is not loaded."""
    scenario = load_scenario(_WHEELS)

    def fails(_run):
        raise KeyError("speed")

    def register(api):
        for key, write in (("broken", fails), ("escapes", lambda _run: {"../sat-1/x.txt": ""}),
                           ("rooted", lambda _run: {"/etc/x": ""}), ("drive", lambda _run: {"C:/x": ""})):
            api.add_ground_tool_writer(key, key.capitalize(), ["tcp"], False, write, lambda _run: "")

    plugin(register)
    for key, message in (("broken", "the writer for Broken failed: KeyError: 'speed'"), ("escapes", "not in its folder"),
                         ("rooted", "not in its folder"), ("drive", "not in its folder")):
        with pytest.raises(GroundLinkError, match=message):
            write_files(scenario, tmp_path / key, tool=key)
        assert not (tmp_path / key).exists()
    for wrong, message in ((("yamcs", "Y", ["tcp"], True, fails, fails), "there is a writer 'yamcs' already"),
                           (("tool", "T", ["serial"], True, fails, fails), "transports are 'tcp' and 'udp'"),
                           (("tool", "T", ["udp"], True, "text", fails), "must be functions"),
                           (("My Tool", "T", ["udp"], True, fails, fails), "lower case")):
        plugin(lambda api, wrong=wrong: api.add_ground_tool_writer(*wrong))
        assert message in plugins.problems()[0]
        assert [w.key for w in writers.writers()] == ["yamcs", "ait"]
