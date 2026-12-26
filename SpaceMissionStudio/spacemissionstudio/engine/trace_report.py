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

"""The calculation report of a run (slice TR-R1a-25, design section 5.5,
decision TR-39): each headline figure with its trace (the equation, the
catalogue entry, the inputs with their sources, the intermediates and
the notes), then the lineage of each series, as a Markdown file and an
HTML file.

The HTML file is offline: no script, no font, no image and no link to
fetch; its style sheet is in the file. Both files are made from the
``trace.json`` record (``engine.trace_export.build``), so the report and
the record say the same.

``spacemissionstudio run --out-dir DIR --explain`` writes both into
``DIR``; the app writes them from Exports › All exports › **Calculation
report...**.
"""

from __future__ import annotations

import html as _html
from pathlib import Path

from . import trace_export

FILE_STEM = "calculation_report"
_LINEAGE_COLUMNS = ("Series", "Made by", "Module", "Message.field", "Task", "Period [s]", "Units")
_QUANTITY_COLUMNS = ("Name", "Symbol", "Value", "Unit", "Source")
_MADE_BY = {"basilisk_message": "Basilisk message, recorded", "python_post": "computed after the run",
            "sms_module": "SpaceMissionStudio module, logged"}
_STYLE = ("body{font-family:sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;line-height:1.4}"
          "table{border-collapse:collapse;margin:0.5rem 0 1rem}th,td{border:1px solid;padding:0.2rem 0.5rem;"
          "text-align:left;vertical-align:top}td.number{text-align:right;font-variant-numeric:tabular-nums}"
          "code{font-family:monospace}")


def _text(value) -> str:
    if value is None:
        return "-"
    return f"{value:.10g}" if isinstance(value, float) else str(value)


def _unit(unit: str) -> str:
    unit = (unit or "").strip()
    if unit.startswith("[") and unit.endswith("]"):
        unit = unit[1:-1]
    return "" if unit == "-" else unit


def blocks(record: dict, title: str, provenance: dict | None = None) -> list[tuple]:
    """The report as blocks: ``("h1"|"h2"|"h3", text)``, ``("p", text)``,
    ``("code", text)``, ``("table", headers, rows, numeric columns)``."""
    out: list[tuple] = [("h1", f"Calculation report: {title}" if title else "Calculation report")]
    if provenance:
        rows = [(name, _text(provenance.get(key))) for name, key in (
            ("SpaceMissionStudio", "spacemissionstudio_version"), ("Basilisk", "basilisk_version"),
            ("Run started (UTC)", "run_started_utc"), ("Integrator", "integrator"),
            ("Scenario SHA-256", "scenario_sha256")) if provenance.get(key) not in (None, "")]
        if rows:
            out.append(("table", ("Run", "Value"), rows, ()))
    out.append(("p", "Each headline figure of the run, how it was computed, and what made each series. The same "
                     "facts are in trace.json (ICD section 5.3.3.11)."))
    catalogue = record.get("equations", {})
    out.append(("h2", "Figures"))
    if not record.get("figures"):
        out.append(("p", "This run has no headline figure."))
    for figure in record.get("figures", []):
        out.append(("h3", f"{figure['label']}: {_text(figure['value'])} {_unit(figure['unit'])}".rstrip()))
        trace = figure.get("trace")
        if not trace:
            out.append(("p", "No trace recorded for this figure."))
            continue
        out.append(("p", f"{trace['quantity']}: {trace['symbol']} = {_text(trace['value'])} {trace['unit']}".rstrip()))
        out.append(("code", trace.get("equation") or "-"))
        entry = catalogue.get(trace.get("equation_id", ""))
        if entry is not None:
            general = f"; general form: {entry['text']}" if entry.get("text") and entry["text"] != trace.get(
                "equation") else ""
            out.append(("p", f"Equation {entry['id']}: {entry['title']}{general}. Model page: {entry['docs']}."))
        if trace.get("reference"):
            out.append(("p", f"From: {trace['reference']}."))
        if trace.get("model"):
            out.append(("p", f"Model: {trace['model'].get('name', '')} = {trace['model'].get('choice', '')}."))
        for heading, key in (("Inputs", "inputs"), ("Intermediates", "intermediates")):
            quantities = trace.get(key) or []
            if quantities:
                out.append(("p", f"{heading}:"))
                out.append(("table", _QUANTITY_COLUMNS,
                            [(q.get("name", ""), q.get("symbol", ""), _text(q.get("value")), _unit(q.get("unit", "")),
                              _source(q)) for q in quantities], (2,)))
        for note in trace.get("notes") or []:
            out.append(("p", f"Note: {note}"))
    out.append(("h2", "Series lineage"))
    lineage = record.get("lineage", {})
    if lineage:
        out.append(("table", _LINEAGE_COLUMNS, [
            (name, _MADE_BY.get(made.get("producer", ""), made.get("producer", "")), made.get("module_class", ""),
             f"{made['message']}.{made.get('field', '')}" if made.get("message") else "", made.get("task", ""),
             _text(made.get("task_period_s")) if made.get("task_period_s") is not None else "",
             made.get("units", "")) for name, made in sorted(lineage.items())], (5,)))
    else:
        out.append(("p", f"The lineage is {trace_export.NOT_RECORDED}."))
    return out


def _source(quantity: dict) -> str:
    """Where an input comes from: its source text, else what its ref names."""
    ref = quantity.get("ref")
    named = f"{ref.get('kind', '')} {ref['name']}".strip() if isinstance(ref, dict) and ref.get("name") else ""
    return quantity.get("source") or named or "not recorded"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def markdown(record: dict, title: str = "", provenance: dict | None = None) -> str:
    """The report as Markdown."""
    return blocks_markdown(blocks(record, title, provenance))


def blocks_markdown(report: list[tuple]) -> str:
    """The blocks of a report (:func:`blocks`) as Markdown."""
    lines: list[str] = []
    for block in report:
        kind = block[0]
        if kind in ("h1", "h2", "h3"):
            lines += ["#" * int(kind[1]) + " " + block[1], ""]
        elif kind == "p":
            lines += [block[1], ""]
        elif kind == "code":
            lines += ["```text", block[1], "```", ""]
        else:
            _, headers, rows, numeric = block
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("|" + "|".join("---:" if i in numeric else "---" for i in range(len(headers))) + "|")
            lines += ["| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def html(record: dict, title: str = "", provenance: dict | None = None) -> str:
    """The report as one offline HTML page (no script, nothing fetched)."""
    return blocks_html(blocks(record, title, provenance),
                       f"Calculation report: {title}" if title else "Calculation report")


def blocks_html(report: list[tuple], title: str, style: str = _STYLE) -> str:
    """The blocks of a report (:func:`blocks`) as one offline HTML page
    named ``title``, with the style sheet ``style``."""
    escape = _html.escape
    parts = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
             f"<title>{escape(title)}</title>",
             f"<style>{style}</style>", "</head>", "<body>"]
    for block in report:
        kind = block[0]
        if kind in ("h1", "h2", "h3", "p"):
            parts.append(f"<{kind}>{escape(block[1])}</{kind}>")
        elif kind == "code":
            parts.append(f"<pre><code>{escape(block[1])}</code></pre>")
        else:
            _, headers, rows, numeric = block
            parts.append("<table><thead><tr>" + "".join(f"<th>{escape(h)}</th>" for h in headers) + "</tr></thead>"
                         "<tbody>")
            for row in rows:
                parts.append("<tr>" + "".join(
                    f'<td class="number">{escape(str(cell))}</td>' if i in numeric else f"<td>{escape(str(cell))}</td>"
                    for i, cell in enumerate(row)) + "</tr>")
            parts.append("</tbody></table>")
    parts += ["</body>", "</html>"]
    return "\n".join(parts) + "\n"


def write(out_dir: str | Path, result, events=None, scenario=None, title: str = "") -> tuple[Path, Path]:
    """Write ``calculation_report.md`` and ``calculation_report.html`` of
    ``result`` into ``out_dir`` (created if needed). Raises OSError."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    record = trace_export.build(result, events, scenario)
    provenance = result.provenance.to_dict() if getattr(result, "provenance", None) is not None else None
    title = title or getattr(result, "scenario_name", "") or ""
    md_path, html_path = out_dir / f"{FILE_STEM}.md", out_dir / f"{FILE_STEM}.html"
    md_path.write_text(markdown(record, title, provenance), encoding="utf-8")
    html_path.write_text(html(record, title, provenance), encoding="utf-8")
    return md_path, html_path
