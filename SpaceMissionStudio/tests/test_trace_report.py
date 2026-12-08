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

"""The calculation report (``engine/trace_report.py``, slice TR-R1a-25):
each figure of a run with its trace and equation, and the series'
lineage, as Markdown and as offline HTML."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from spacemissionstudio.engine import trace_export, trace_report

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _assert_complete(record: dict, markdown: str, html: str) -> None:
    """Every figure is in both files with its equation, and every series in
    the lineage table; the HTML fetches nothing and runs nothing."""
    import html as html_module

    assert record["figures"]
    for figure in record["figures"]:
        assert figure["label"] in markdown and html_module.escape(figure["label"]) in html
        equation = figure["trace"]["equation"]
        assert equation in markdown and html_module.escape(equation) in html
    for name in record["lineage"]:
        assert f"| {name} |" in markdown and f"<td>{html_module.escape(name)}</td>" in html
    assert "<script" not in html.lower()
    assert not re.search(r"""(src|href)\s*=\s*["']?(https?:)?//""", html, re.I)
    assert "@import" not in html and "url(" not in html


def test_a_report_holds_each_figure_its_equation_and_the_lineage(tmp_path):
    """A run held in memory: both files, each figure with its equation and
    inputs, the lineage table, the run's versions."""
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_trace_export import _result

    result = _result()
    md_path, html_path = trace_report.write(tmp_path, result, title="demo")
    assert (md_path.name, html_path.name) == ("calculation_report.md", "calculation_report.html")
    markdown, html = md_path.read_text(encoding="utf-8"), html_path.read_text(encoding="utf-8")
    _assert_complete(trace_export.build(result), markdown, html)
    assert markdown.startswith("# Calculation report: demo") and "| Basilisk | 2.12.0 |" in markdown


def test_a_record_without_lineage_says_not_recorded():
    """An older run's record without lineage says so."""
    record = {"trace_format": 1, "figures": [], "lineage": {}, "equations": {}}
    text = trace_report.markdown(record, "old")
    assert "no headline figure" in text and trace_export.NOT_RECORDED in text


@pytest.mark.requires_basilisk
def test_every_figure_of_template_01_is_in_the_report_with_its_equation(tmp_path, capsys):
    """``run --out-dir DIR --explain`` on template 01 writes the report: every
    figure of the run with its equation, in both files."""
    from spacemissionstudio import cli

    out = tmp_path / "out"
    assert cli.main(["run", str(next(_TEMPLATES.glob("01_*.json"))), "--out-dir", str(out), "--explain"]) == 0
    assert "calculation report:" in capsys.readouterr().out
    _assert_complete(trace_export.read(out), (out / "calculation_report.md").read_text(encoding="utf-8"),
                     (out / "calculation_report.html").read_text(encoding="utf-8"))
