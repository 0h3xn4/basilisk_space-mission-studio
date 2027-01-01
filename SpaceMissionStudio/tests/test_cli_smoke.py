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
"""Smoke tests of the command line (audit CQ-09: ``cli.py`` was the
least-tested large module, 74 %, with ``plan``, ``model-analyses``,
``reentry`` and ``earth-orientation`` never run by a test).

Every subcommand answers ``--help``; every one that reads a scenario file
refuses a missing file with exit status 1 and a one-line reason; and the
commands no other test ran are run once on a template or a small
scenario, checking the exit status and the files they write."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import pytest

from spacemissionstudio import cli

_TEMPLATES = Path(cli.__file__).resolve().parent / "scenarios" / "templates"


def _subcommands(parser: argparse.ArgumentParser) -> dict[str, argparse.ArgumentParser]:
    """The parser's subcommands by name (empty for a parser without)."""
    for action in parser._actions:  # argparse has no public way to list them
        if isinstance(action, argparse._SubParsersAction):
            return dict(action.choices)
    return {}


_PARSER = cli.build_parser()
_COMMANDS = _subcommands(_PARSER)
_NESTED = [(name, sub) for name, parser in _COMMANDS.items() for sub in _subcommands(parser)]


def _positionals(parser: argparse.ArgumentParser) -> list[str]:
    return [action.dest for action in parser._actions
            if not action.option_strings and not isinstance(action, argparse._SubParsersAction)]


# Each command whose first positional is the scenario file and that needs
# nothing else on the command line. ``history`` is left out on purpose: it
# reads the file's change history, and a missing history is "no change
# recorded" (exit 0), whether or not the scenario is there.
_READS_A_SCENARIO = sorted(name for name, parser in _COMMANDS.items()
                           if _positionals(parser) == ["scenario"] and name != "history"
                           and not any(action.required for action in parser._actions if action.option_strings))


def test_there_are_subcommands_to_check():
    """The parser lists its subcommands where the tests below look for
    them (a guard: an empty list would make every check pass)."""
    assert len(_COMMANDS) >= 40 and len(_NESTED) >= 7 and len(_READS_A_SCENARIO) >= 15
    assert {"plan", "reentry", "model-analyses", "earth-orientation"} <= set(_COMMANDS)


@pytest.mark.parametrize("command", sorted(_COMMANDS))
def test_every_subcommand_answers_help(command, capsys):
    """``spacemissionstudio <command> --help`` prints its usage and exits 0."""
    with pytest.raises(SystemExit) as done:
        cli.main([command, "--help"])
    assert done.value.code == 0
    assert f"usage: spacemissionstudio {command}" in capsys.readouterr().out.replace("\n", " ").replace("  ", " ")


@pytest.mark.parametrize("command, sub", _NESTED, ids=[f"{c}-{s}" for c, s in _NESTED])
def test_every_nested_subcommand_answers_help(command, sub, capsys):
    """``plan`` and ``project`` have subcommands of their own; each answers
    ``--help`` with exit 0."""
    with pytest.raises(SystemExit) as done:
        cli.main([command, sub, "--help"])
    assert done.value.code == 0
    assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize("command", _READS_A_SCENARIO)
def test_a_missing_scenario_file_is_refused_with_its_reason(command, tmp_path, capsys):
    """Each command that reads a scenario file exits 1 for a file that is
    not there, with one line naming the file and the reason, and no
    traceback."""
    missing = tmp_path / "not-there.json"
    assert cli.main([command, str(missing)]) == 1
    err = capsys.readouterr().err
    assert str(missing) in err and "could not read file" in err, err
    assert "Traceback" not in err


def test_earth_orientation_without_installed_files_says_what_runs_use(capsys):
    """Without Earth orientation files (the tests hide the user's), the
    status names the frame the runs fall back on, how to install the
    files, and exits 1."""
    from spacemissionstudio.engine import earth_orientation

    assert cli.main(["earth-orientation"]) == 1
    out = capsys.readouterr().out
    assert "No Earth orientation files installed" in out and earth_orientation.FALLBACK_EARTH_FRAME in out
    assert "--fetch" in out and "--import" in out


def test_earth_orientation_refuses_a_file_that_is_not_a_kernel(tmp_path, capsys):
    """``--import`` of a file that is not a binary PCK exits 1 with an
    error and installs nothing."""
    from spacemissionstudio.engine import earth_orientation

    fake = tmp_path / "earth_latest_high_prec.bpc"
    fake.write_text("not a kernel", encoding="utf-8")
    assert cli.main(["earth-orientation", "--import", str(fake)]) == 1
    assert "ERROR:" in capsys.readouterr().err
    assert earth_orientation.installed() == []


@pytest.mark.requires_basilisk
def test_reentry_reports_each_part_and_the_casualty_area(tmp_path, capsys):
    """``reentry`` on the octagonal bus template prints each part's fate
    and the casualty area, and writes its record with ``--out``; with a
    population density it adds the casualty risk and the limit."""
    template = _TEMPLATES / "28_octagonal_bus_3d_model.json"
    record = tmp_path / "reentry.json"
    assert cli.main(["reentry", str(template), "--out", str(record)]) == 0
    out = capsys.readouterr().out
    assert "break-up at" in out and "casualty area" in out
    assert "casualty risk" not in out
    assert json.loads(record.read_text(encoding="utf-8"))
    assert cli.main(["reentry", str(template), "--population-density", "25"]) == 0
    assert "casualty risk" in capsys.readouterr().out


@pytest.mark.requires_basilisk
def test_reentry_names_an_unknown_spacecraft(capsys):
    """``reentry --spacecraft`` with a name the scenario does not have
    exits 1 with an error."""
    assert cli.main(["reentry", str(_TEMPLATES / "28_octagonal_bus_3d_model.json"), "--spacecraft", "nobody"]) == 1
    assert "ERROR:" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_model_analyses_runs_and_writes_its_record_and_tables(tmp_path, capsys):
    """``model-analyses`` on the design-checks template runs the scenario,
    prints the analyses, writes the record (``--out``) and each table as
    CSV with its provenance (``--tables``)."""
    record, tables = tmp_path / "analyses.json", tmp_path / "tables"
    assert cli.main(["model-analyses", str(_TEMPLATES / "32_smallsat_design_checks.json"), "--out", str(record),
                     "--tables", str(tables)]) == 0
    assert "wrote" in capsys.readouterr().out
    assert json.loads(record.read_text(encoding="utf-8"))
    written = sorted(path.name for path in tables.iterdir())
    assert written and all(f"{name}.provenance.json" in written for name in written if name.endswith(".csv"))


def test_model_analyses_needs_a_spacecraft_with_model_analyses(capsys):
    """``model-analyses`` on a template without a ``model_analyses``
    section exits 1 and says so."""
    assert cli.main(["model-analyses", str(_TEMPLATES / "01_two_body_circular_orbit.json")]) == 1
    assert "with model_analyses set" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_generate_phasing_formation_writes_a_scenario_that_validates(tmp_path, capsys):
    """``generate-phasing-formation`` adds a follower to the chief's
    scenario and writes a file that validates; an unknown chief is refused
    with exit 1 and no file."""
    out = tmp_path / "formation.json"
    template = _TEMPLATES / "02_elliptical_orbit_with_perturbations.json"
    assert cli.main(["generate-phasing-formation", str(template), "--out", str(out), "--chief", "sat-1",
                     "--follower-name", "follower", "--along-track-km", "10"]) == 0
    assert [sc["name"] for sc in json.loads(out.read_text(encoding="utf-8"))["spacecraft"]] == ["sat-1", "follower"]
    assert cli.main(["validate", str(out)]) == 0
    refused = tmp_path / "refused.json"
    capsys.readouterr()
    assert cli.main(["generate-phasing-formation", str(template), "--out", str(refused), "--chief", "nobody",
                     "--follower-name", "follower", "--along-track-km", "10"]) == 1
    assert "no spacecraft named 'nobody'" in capsys.readouterr().err
    assert not refused.exists()


@pytest.fixture(scope="module")
def operations_scenario(tmp_path_factory) -> Path:
    """The operations planner's small test scenario (one day, analytic
    geometry, ``tests/operations_fixtures.py``) as a file."""
    sys.path.insert(0, str(Path(__file__).parent))
    import operations_fixtures

    path = tmp_path_factory.mktemp("plan") / "operations.json"
    path.write_text(json.dumps(copy.deepcopy(operations_fixtures.scenario_dict())), encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def scheduled_plan(operations_scenario) -> Path:
    """A plan of :func:`operations_scenario`, made once by ``plan
    schedule`` (no improvement iterations, to keep it short)."""
    plan = operations_scenario.parent / "plan.json"
    assert cli.main(["plan", "schedule", str(operations_scenario), "--iterations", "0", "--plan-out", str(plan),
                     "--out", str(operations_scenario.parent / "products")]) == 0
    return plan


@pytest.mark.requires_basilisk
def test_plan_opportunities_lists_the_passes(operations_scenario, tmp_path, capsys):
    """``plan opportunities`` prints the station passes and writes them as
    CSV with ``--csv``."""
    assert cli.main(["plan", "opportunities", str(operations_scenario), "--csv", str(tmp_path)]) == 0
    assert "pass berlin-gs eo-sat: AOS" in capsys.readouterr().out
    assert list(tmp_path.glob("*.csv"))


@pytest.mark.requires_basilisk
def test_plan_schedule_writes_the_plan_and_its_products(scheduled_plan):
    """``plan schedule`` writes the plan (JSON) and its operations
    products: activities, commands, passes, pointing and the report."""
    assert json.loads(scheduled_plan.read_text(encoding="utf-8"))
    products = {path.name for path in (scheduled_plan.parent / "products").iterdir()}
    assert {"activities.csv", "commands.csv", "passes.csv", "pointing.csv", "report.md"} <= products


@pytest.mark.requires_basilisk
def test_plan_export_compare_replan_and_robustness_run_on_a_plan(operations_scenario, scheduled_plan, tmp_path,
                                                                  capsys):
    """The plan subcommands that take a plan: ``export`` writes the
    products again, ``compare`` of a plan with itself finds the same
    numbers, ``replan`` writes a new plan from a time inside the horizon,
    ``robustness`` reports a seeded batch."""
    scenario, plan = str(operations_scenario), str(scheduled_plan)
    assert cli.main(["plan", "export", scenario, plan, "--out", str(tmp_path / "export")]) == 0
    assert (tmp_path / "export" / "activities.csv").is_file()
    assert cli.main(["plan", "compare", scenario, plan, plan, "--out", str(tmp_path / "compare.json")]) == 0
    assert "activities 6 / 6" in capsys.readouterr().out
    assert cli.main(["plan", "replan", scenario, plan, "--from", "2030-01-01T20:00:00Z",
                     "--plan-out", str(tmp_path / "replan.json")]) == 0
    assert json.loads((tmp_path / "replan.json").read_text(encoding="utf-8"))
    capsys.readouterr()
    assert cli.main(["plan", "robustness", scenario, plan, "--runs", "2", "--seed", "1"]) == 0
    assert "acquisitions per draw" in capsys.readouterr().out


@pytest.mark.slow
@pytest.mark.requires_basilisk
def test_plan_verify_flies_the_plan_and_writes_its_report(operations_scenario, scheduled_plan, tmp_path, capsys):
    """``plan verify`` flies the plan in the simulation (about a minute)
    and writes the comparison with the planner."""
    assert cli.main(["plan", "verify", str(operations_scenario), str(scheduled_plan), "--out",
                     str(tmp_path / "verify")]) == 0
    assert list((tmp_path / "verify").iterdir())


def test_plan_without_a_subcommand_is_a_usage_error(capsys):
    """``plan`` alone is a usage error (exit 2 from argparse), not a
    traceback."""
    with pytest.raises(SystemExit) as done:
        cli.main(["plan"])
    assert done.value.code == 2


@pytest.mark.parametrize("name, what", [("a-folder", "is a folder"), ("scenario.json", "is not a run")])
def test_compare_with_something_that_is_no_run_says_what_to_give(tmp_path, capsys, name, what):
    """E2E-14: a folder gave "[Errno 21] Is a directory" and a scenario
    file a message about CCSDS keywords."""
    given = tmp_path / name
    if given.suffix:
        given.write_text("{}", encoding="utf-8")
    else:
        given.mkdir()
    assert cli.main(["compare", str(given), str(given)]) != 0
    message = "".join(capsys.readouterr())
    assert what in message and "number of a saved run" in message
