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
"""The budget report (``analyses.budget_report``, System Budget Studio
merge phase 5, decisions B-38 and B-39): it says what the budgets' own
modules compute, unknown is never 0, and each format holds all of it."""

from __future__ import annotations

import csv
import io
import subprocess
import sys

import pytest

from spacemissionstudio import api, cli
from spacemissionstudio.analyses import budget_report
from spacemissionstudio.analyses.mass_budget import mass_budget
from spacemissionstudio.engine import link_budget
from spacemissionstudio.schema.scenario import Scenario

TEMPLATE = "26_earth_observation_data_downlink"


@pytest.fixture(scope="module")
def scenario():
    return api.load(api.template(TEMPLATE))


def _tables(report) -> dict:
    return {(section.title, table.title): table for section in report.sections for table in section.tables}


def test_the_summary_says_what_each_budget_computes(scenario):
    """The summary's mass, power and link figures are the ones the budgets'
    own modules give, and the link margin is set against its limit."""
    report = budget_report.build(scenario)
    rows = {(row[1], row[2]): row for row in _tables(report)[("Summary", "")].rows}
    assert rows[("Mass", "Launch mass with margins")][3] == mass_budget(scenario.spacecraft[0]).launch_mass_kg
    for mode in api.power_budget(scenario).modes:
        assert rows[("Power", f"{mode.mode}: average source power with margins")][3] == mode.average.source_margined_w
    margin = link_budget.budget_at_geometry(scenario).traces["margin"].value
    found = next(row for key, row in rows.items() if key[0] == "Link")
    assert found[3] == margin and found[5] == margin - found[4] and found[7] == "met"


def test_a_pointing_budget_is_in_the_report_with_its_contributors():
    """The pointing section has the result of each requirement, as the
    pointing budget computes it, and the list of contributors."""
    pointing = api.load(api.template("38_budgets_equipment_power_mass_propellant"))
    report = budget_report.build(pointing)
    budget = api.pointing_budget(pointing)
    table = next(t for key, t in _tables(report).items() if key[1] == "Requirements")
    assert [row[0] for row in table.rows] == [result.requirement for result in budget.results]
    assert [row[4] for row in table.rows] == [row["value_arcsec"] for row in budget.rows()]
    assert next(t for key, t in _tables(report).items() if key[1] == "Contributors").rows


def test_an_unknown_number_reads_unknown_and_its_csv_cell_is_empty(scenario):
    """A placeholder converter efficiency leaves the source power unknown."""
    data = scenario.to_dict()
    data["spacecraft"][0]["budgets"]["buses"][0]["converter_efficiency"] = {"value": None, "source": "TBD"}
    report = budget_report.build(Scenario.from_dict(data))
    summary = _tables(report)[("Summary", "")].rows
    powers = [row for row in summary if row[1] == "Power"]
    assert powers and all(row[3] is None and row[7] == "incomplete" for row in powers)
    line = next(ln for ln in budget_report.to_markdown(report).splitlines() if "| Power |" in ln)
    assert "| unknown | - | - | W | incomplete |" in line
    row = next(r for r in csv.reader(io.StringIO(budget_report.to_csv(report))) if len(r) > 1 and r[1] == "Power")
    assert row[3] == ""
    assert any("converter" in note for note in report.sections[-1].notes)  # the finding that says why


def test_every_table_is_in_the_markdown_and_the_csv(scenario):
    """Markdown and CSV hold every table of the report under its heading;
    the CSV has the numbers as computed, and both name the scenario's hash."""
    report = budget_report.build(scenario)
    markdown, rows = budget_report.to_markdown(report), list(csv.reader(io.StringIO(budget_report.to_csv(report))))
    for (section, title), table in _tables(report).items():
        assert f"## {section}" in markdown and (not title or f"### {title}" in markdown)
        header = [column.key for column in table.columns]
        start = rows.index([f"{section}: {title}" if title else section]) + 1
        assert rows[start] == header
        assert rows[start + 1] == ["" if value is None else str(value) for value in table.rows[0]]
    assert "Scenario SHA-256" in markdown and any("Scenario SHA-256" in "".join(row) for row in rows)


def test_a_spacecraft_without_budgets_says_what_it_has_none_of():
    """A spacecraft without a budgets section still has its mass, and the
    report says which budgets it does not have."""
    plain = api.load(api.template("01_two_body_circular_orbit"))
    text = budget_report.to_markdown(budget_report.build(plain))
    assert "No power budget" in text and "No pointing budget" in text and "No link budget" in text
    assert "Launch mass with margins" in text


def test_the_command_writes_each_format_and_refuses_another(tmp_path, capsys):
    """``budgets --report`` writes a CSV, a Markdown and a PDF file in one
    call; another ending or an unknown spacecraft is an error."""
    pytest.importorskip("PySide6")
    files = [tmp_path / f"report{ending}" for ending in budget_report.FORMATS]
    options = [word for file in files for word in ("--report", str(file))]
    assert cli.main(["budgets", str(api.template(TEMPLATE)), *options]) == 0
    printed = capsys.readouterr().out
    assert all(f"wrote {file}" in printed for file in files)
    assert files[2].read_bytes().startswith(b"%PDF-") and files[2].read_bytes().rstrip().endswith(b"%%EOF")
    assert files[1].read_text(encoding="utf-8").startswith("# Budget report: ")
    assert cli.main(["budgets", str(api.template(TEMPLATE)), "--report", str(tmp_path / "report.docx")]) == 1
    assert "one of .csv, .md, .pdf" in capsys.readouterr().err
    assert cli.main(["budgets", str(api.template(TEMPLATE)), "--spacecraft", "nobody", "--report",
                     str(files[1])]) == 1


def test_a_long_report_has_numbered_pages_with_its_text(tmp_path, scenario):
    """The PDF's pages, read back by Qt: the last page has its number and
    the provenance, so nothing is cut off."""
    pytest.importorskip("PySide6")
    pdf = pytest.importorskip("PySide6.QtPdf")
    path = api.budget_report(scenario, tmp_path / "report.pdf")
    document = pdf.QPdfDocument()
    document.load(str(path))
    count = document.pageCount()
    assert count > 1
    last = document.getAllText(count - 1).text()
    assert f"{count} / {count}" in last and "Scenario SHA-256" in last
    assert "Budget report" in document.getAllText(0).text()


def test_the_pdf_leaves_a_process_that_can_open_windows(tmp_path):
    """A PDF written before any window makes the application that widgets
    need: with a ``QGuiApplication``, a window opened later in the same
    process (a script, a notebook) crashed."""
    pytest.importorskip("PySide6")
    code = ("import sys\nfrom spacemissionstudio import api\n"
            f"api.budget_report(api.load(api.template({TEMPLATE!r})), sys.argv[1])\n"
            "from PySide6.QtWidgets import QApplication\n"
            "assert isinstance(QApplication.instance(), QApplication), type(QApplication.instance())\n")
    done = subprocess.run([sys.executable, "-c", code, str(tmp_path / "report.pdf")], capture_output=True, text=True,
                          timeout=120)  # [s]
    assert done.returncode == 0, done.stderr
