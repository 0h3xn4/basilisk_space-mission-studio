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
"""One report of a mission's budgets (System Budget Studio merge phase 5,
decisions B-38 and B-39): for each spacecraft the mass, power, pointing and
link budgets as the app shows them, a summary first and the findings last,
as CSV, Markdown and, through :mod:`gui.report_pdf`, PDF.

:func:`build` collects the figures from the budgets' own modules
(``analyses.mass_budget``, ``analyses.power_budget``,
``engine.pointing_budget``, ``engine.link_budget``) and computes none, so
the three files and the app say the same. The link budget is each
downlink's at its station's minimum elevation, the longest range at which
the station uses it.

A number that is not known (a placeholder of the ``budgets`` section) reads
"unknown", in CSV an empty cell: never 0. The report ends with the
scenario's provenance (``output_provenance.scenario_lines``).
Basilisk-free and Qt-free."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from .. import output_provenance
from ..engine import link_budget, pointing_budget, trace_report
from ..engine.gaseous_attenuation import GaseousAttenuationError
from .common import spacecraft as named_spacecraft
from .mass_budget import mass_budget
from .power_budget import power_budget

FORMATS = (".csv", ".md", ".pdf")
UNKNOWN = "unknown"


@dataclass(frozen=True)
class Column:
    """A column: its heading, its name in CSV and, for a number, the
    decimals the Markdown and PDF show (None: text)."""

    header: str
    key: str
    decimals: int | None = None


@dataclass
class Table:
    title: str
    columns: tuple
    rows: list  # of tuples, a value per column, as computed (None: unknown)


@dataclass
class Section:
    """A budget of one spacecraft: its tables and what to know about them."""

    title: str
    tables: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass
class BudgetReport:
    title: str
    sections: list = field(default_factory=list)
    provenance: list = field(default_factory=list)


_SUMMARY = (Column("Spacecraft", "spacecraft"), Column("Budget", "budget"), Column("Figure", "figure"),
            Column("Value", "value", 3), Column("Limit", "limit", 3), Column("Margin", "margin", 3),
            Column("Unit", "unit"), Column("Status", "status"))
_MASS = (Column("Item", "item"), Column("Kind", "kind"), Column("Subsystem", "subsystem"),
         Column("Maturity", "maturity"), Column("Basic mass [kg]", "basic_mass_kg", 3),
         Column("Growth [%]", "growth_percent", 1), Column("With growth [kg]", "mass_with_growth_kg", 3))
_TOTALS = (Column("Total", "total"), Column("Mass [kg]", "mass_kg", 3))
_MODES = (Column("System mode", "mode"), Column("Duty cycle [-]", "duty_cycle", 3), Column("Load [W]", "load_w", 2),
          Column("With unit margins [W]", "unit_margined_w", 2),
          Column("With system margin [W]", "system_margined_w", 2), Column("Source [W]", "source_w", 2),
          Column("Source with margins [W]", "source_margined_w", 2),
          Column("Peak source with margins [W]", "peak_source_margined_w", 2))
_BUSES = (Column("System mode", "mode"), Column("Bus", "bus"),
          Column("Converter efficiency [-]", "converter_efficiency", 3), Column("Load [W]", "load_w", 2),
          Column("Source [W]", "source_w", 2), Column("Source with margins [W]", "source_margined_w", 2))
_UNITS = (Column("System mode", "mode"), Column("Item", "item"), Column("Power mode", "power_mode"),
          Column("Bus", "bus"), Column("Average [W]", "average_w", 2), Column("Duty cycle [-]", "duty_cycle", 3),
          Column("Margin [%]", "margin_percent", 1), Column("With margin [W]", "margined_w", 2),
          Column("Peak with margin [W]", "margined_peak_w", 2))
_INPUTS = (Column("Input", "input"), Column("Value", "value", 4), Column("Unit", "unit"), Column("Source", "source"))
_REQUIREMENTS = (Column("Requirement", "requirement"), Column("Index", "index"), Column("Axis", "axis"),
                 Column("Probability [-]", "probability", 4), Column("Value [arcsec]", "value_arcsec", 3),
                 Column("Limit [arcsec]", "limit_arcsec", 3), Column("Margin [arcsec]", "margin_arcsec", 3),
                 Column("Status", "status"))
_TERMS = (Column("Requirement", "requirement"), Column("Contributor", "contributor"), Column("Axis", "axis"),
          Column("Share [-]", "share", 3), Column("Mean [arcsec]", "mean_arcsec", 3),
          Column("Standard deviation [arcsec]", "std_arcsec", 3))
_LINK = (Column("Quantity", "quantity"), Column("Symbol", "symbol"), Column("Value", "value", 3),
         Column("Unit", "unit"))


def build(scenario, spacecraft: str | None = None) -> BudgetReport:
    """The report of ``scenario``'s spacecraft, or of ``spacecraft`` alone
    (``analyses.common.AnalysisError`` when there is none of that name)."""
    chosen = [named_spacecraft(scenario, spacecraft)] if spacecraft else list(scenario.spacecraft)
    report = BudgetReport(f"Budget report: {scenario.name}", provenance=output_provenance.scenario_lines(scenario))
    summary: list = []
    findings: list = []
    for sc in chosen:
        report.sections += [_mass_section(sc, summary), _power_section(sc, summary, findings),
                            _pointing_section(sc, summary), _link_section(scenario, sc, summary)]
    report.sections.insert(0, Section("Summary", [Table("", _SUMMARY, summary)]))
    report.sections.append(Section("Findings", notes=findings or ["No finding."]))
    return report


def _pick(rows: list, columns: tuple) -> list:
    return [tuple(row[column.key] for column in columns) for row in rows]


def _mass_section(sc, summary: list) -> Section:
    budget = mass_budget(sc)
    totals = [("Basic dry mass", budget.basic_dry_kg), ("Growth allowance", budget.growth_kg),
              (f"System margin, {budget.system_margin_percent:g} %", budget.system_margin_kg),
              ("Dry mass with margins", budget.dry_with_margins_kg), ("Propellant", budget.propellant_kg),
              ("Launch mass with margins", budget.launch_mass_kg)]
    if budget.mass_limit_kg is not None:
        totals += [("Mass limit", budget.mass_limit_kg), ("Left to the limit", budget.headroom_kg)]
    if budget.unknown:
        status = "incomplete"
    elif budget.mass_limit_kg is None:
        status = "no limit given"
    else:
        status = "met" if budget.headroom_kg >= 0.0 else "not met"
    summary.append((sc.name, "Mass", "Launch mass with margins", budget.launch_mass_kg, budget.mass_limit_kg,
                    budget.headroom_kg, "kg", status))
    return Section(f"{sc.name}: mass budget",
                   [Table("Lines", _MASS, _pick(budget.rows(), _MASS)), Table("Totals", _TOTALS, totals)],
                   [f"Growth allowances: {budget.policy} ({budget.policy_source})."]
                   + [_sentence(note) for note in budget.notes])


def _power_section(sc, summary: list, findings: list) -> Section:
    section = Section(f"{sc.name}: power budget")
    if sc.budgets is None or not sc.budgets.modes:
        section.notes.append("No power budget: the spacecraft has no equipment list with system modes.")
        return section
    budget = power_budget(sc)
    modes = _pick(budget.mode_rows(), _MODES)
    average = budget.duty_cycle_average()
    if average is not None:
        modes.append(("Duty-cycle average", 1.0, average.load_w, average.unit_margined_w, average.system_margined_w,
                      average.source_w, average.source_margined_w, ""))  # no peak of an average
    section.tables = [
        Table("System modes", _MODES, modes), Table("Buses", _BUSES, _pick(budget.bus_rows(), _BUSES)),
        Table("Items", _UNITS, _pick(budget.rows(), _UNITS)),
        Table("Inputs", _INPUTS, [(i.name, i.value, i.unit.strip("[]"), i.source) for i in budget.inputs])]
    for mode in budget.modes:
        value = mode.average.source_margined_w
        summary.append((sc.name, "Power", f"{mode.mode}: average source power with margins", value, None, None, "W",
                        "incomplete" if value is None else "no limit given"))
    findings += [f"{sc.name}: {finding}" if sc.name not in str(finding) else str(finding)
                 for finding in budget.findings]
    return section


def _pointing_section(sc, summary: list) -> Section:
    budget = pointing_budget.pointing_budget(sc)
    section = Section(f"{sc.name}: pointing budget")
    if not budget.results:
        section.notes.append("No pointing budget: the spacecraft has no pointing requirement.")
        return section
    section.tables = [Table("Requirements", _REQUIREMENTS, _pick(budget.rows(), _REQUIREMENTS)),
                      Table("Contributors", _TERMS, _pick(budget.term_rows(), _TERMS))]
    for row in budget.rows():
        summary.append((sc.name, "Pointing", row["requirement"], row["value_arcsec"], row["limit_arcsec"],
                        row["margin_arcsec"], "arcsec", row["status"]))
    return section


def _link_section(scenario, sc, summary: list) -> Section:
    section = Section(f"{sc.name}: link budget")
    if sc.rf_link is None or not scenario.ground_stations:
        section.notes.append("No link budget: " + ("the spacecraft has no downlink." if sc.rf_link is None
                                                   else "the scenario has no ground station."))
        return section
    required_db = float(link_budget.rule("required_margin_db", scenario))  # [dB]
    for station in scenario.ground_stations:
        try:
            found = link_budget.budget_at_geometry(scenario, sc.name, station.name)
        except (link_budget.GeometryError, GaseousAttenuationError) as exc:
            section.notes.append(f"{station.name}: no link budget. {_sentence(str(exc))}")
            continue
        rows = [(t.quantity, t.symbol, t.value, t.unit.strip("[]")) for t in found.traces.values()
                if isinstance(t.value, (int, float)) and not isinstance(t.value, bool)]
        section.tables.append(Table(f"To {station.name} {found.where}", _LINK, rows))
        needed = next(q for q in found.traces["margin"].inputs if q.symbol == "(Eb/N0)_req")
        section.notes.append(f"{station.name}: the required Eb/N0 is {needed.value:g} dB ({needed.source}).")
        margin = found.traces["margin"].value
        summary.append((sc.name, "Link", f"Margin to {station.name} {found.where}", margin, required_db,
                        margin - required_db, "dB", "met" if margin >= required_db else "not met"))
    return section


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:].rstrip(".") + "."


# -- the files ---------------------------------------------------------------------------------------------------

def _shown(value, column: Column) -> str:
    """``value`` as the Markdown and the PDF show it."""
    if value is None:
        return UNKNOWN if column.decimals is not None else ""
    if column.decimals is None or isinstance(value, str):
        return str(value)
    return f"{value:.{column.decimals}f}"


def blocks(report: BudgetReport) -> list[tuple]:
    """The report as the blocks of ``engine.trace_report``."""
    out: list[tuple] = [("h1", report.title)]
    for section in report.sections:
        out.append(("h2", section.title))
        for table in section.tables:
            if table.title:
                out.append(("h3", table.title))
            if not table.rows:
                out.append(("p", "None."))
                continue
            shown = [tuple(_shown(value, column) for value, column in zip(row, table.columns)) for row in table.rows]
            if table.columns is _SUMMARY:  # a budget without a limit has no margin: a dash, not "unknown"
                shown = [tuple("-" if column.key in ("limit", "margin") and row[4] is None else text
                               for text, column in zip(texts, table.columns)) for texts, row in zip(shown, table.rows)]
            numbers = tuple(k for k, column in enumerate(table.columns) if column.decimals is not None)
            out.append(("table", [column.header for column in table.columns], shown, numbers))
        out += [("p", note) for note in section.notes]
    out.append(("h2", "Made from"))
    out += [("p", line) for line in report.provenance]
    return out


def to_markdown(report: BudgetReport) -> str:
    return trace_report.blocks_markdown(blocks(report))


def to_csv(report: BudgetReport) -> str:
    """The report's tables one after another, each under its title and with
    its numbers as computed; a blank row between them."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([report.title])
    for section in report.sections:
        for table in section.tables:
            writer.writerow([])
            writer.writerow([": ".join(part for part in (section.title, table.title) if part)])
            writer.writerow([column.key for column in table.columns])
            writer.writerows(["" if value is None else value for value in row] for row in table.rows)
        if section.notes:
            writer.writerow([])
            writer.writerow([f"{section.title}: notes" if section.tables else section.title])
            writer.writerows([note] for note in section.notes)
    writer.writerow([])
    writer.writerows([line] for line in report.provenance)
    return buffer.getvalue()


def write(report: BudgetReport, path) -> Path:
    """Write ``report`` to ``path``, in the format its ending names
    (:data:`FORMATS`). Raises ``ValueError`` for another ending, ``OSError``
    when the file cannot be written and ``ImportError`` for a PDF without
    PySide6."""
    path = Path(path)
    ending = path.suffix.lower()
    if ending not in FORMATS:
        raise ValueError(f"{path.name}: a budget report is one of {', '.join(FORMATS)}")
    if ending == ".pdf":
        from ..gui import report_pdf

        path.write_bytes(report_pdf.pdf_bytes(blocks(report), report.title))
    else:
        path.write_bytes((to_csv(report) if ending == ".csv" else to_markdown(report)).encode("utf-8"))
    return path
