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
"""The equation catalogue (engine.equations, decision TR-9) and the trace
record version 2 (engine.trace, slices TR-R1a-01 and TR-R1a-02): each
trace producer names a catalogue entry, each entry opens a heading of its
model page, and each trace names the code that made it."""

import ast
import re
from pathlib import Path

import pytest
from test_trace import _all_traces, _every_contributor, _link, _summary_traces

from spacemissionstudio.engine import equations
from spacemissionstudio.engine import propellant_budget as pb
from spacemissionstudio.engine.trace import Trace

_TOOL = Path(__file__).resolve().parent.parent
_PACKAGE = _TOOL / "spacemissionstudio"


def _slug(heading: str) -> str:
    """A heading's anchor, as GitHub and the app's help make it."""
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def _trace_calls():
    """(file, line, call) of each ``Trace(`` call in the package, and of each
    call of a helper that builds one (``_sum_trace``)."""
    for path in sorted(_PACKAGE.rglob("*.py")):
        if path.name == "trace.py" and path.parent.name == "engine":
            continue
        source = path.read_text(encoding="utf-8")
        if "Trace(" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("Trace", "_sum_trace"):
                yield path.relative_to(_TOOL), node.lineno, node


def test_each_trace_producer_names_an_equation_of_the_catalogue():
    """Every ``Trace(`` call of the package passes ``equation_id``: a text of
    the catalogue, or a name whose values the runtime tests check (the
    helper ``_sum_trace`` passes its own argument on)."""
    calls = list(_trace_calls())
    assert len(calls) >= 56
    for path, line, call in calls:
        given = {keyword.arg: keyword.value for keyword in call.keywords}
        assert "equation_id" in given, f"{path}:{line}"
        value = given["equation_id"]
        if isinstance(value, ast.Constant):
            assert value.value in equations.EQUATIONS, f"{path}:{line}: {value.value}"
        else:
            assert isinstance(value, ast.Name), f"{path}:{line}"


def test_each_catalogue_entry_opens_a_heading_of_its_model_page():
    """Each entry's ``docs`` is ``docs/models/<page>.md#<anchor>``, and the
    anchor is a heading of that page; each entry has its text, symbol,
    unit and reference."""
    for entry in equations.EQUATIONS.values():
        page, _, anchor = entry.docs.partition("#")
        assert page.startswith("docs/models/") and anchor, entry.id
        text = (_TOOL / page).read_text(encoding="utf-8")
        anchors = {_slug(line.lstrip("#")) for line in text.splitlines() if line.startswith("#")}
        assert anchor in anchors, (entry.id, anchor)
        assert entry.title and entry.text and entry.symbol and entry.unit.startswith("[") and entry.reference
        assert re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", entry.id), entry.id


def test_every_catalogue_entry_is_used_by_a_producer():
    """No entry is left without a producer: each id is in the package's
    code (a ``Trace(`` call or a variable that one receives)."""
    code = "\n".join(path.read_text(encoding="utf-8") for path in _PACKAGE.rglob("*.py")
                     if path.name != "equations.py")
    unused = [entry_id for entry_id in equations.EQUATIONS if f'"{entry_id}"' not in code]
    assert unused == []


def _check(trace: Trace):
    assert trace.equation_id in equations.EQUATIONS, (trace.quantity, trace.equation_id)
    assert trace.code is not None and trace.code.module.startswith("spacemissionstudio."), trace.quantity
    assert trace.code.function not in ("_sum_trace", "<lambda>", "_entered_trace", "_flown_trace"), trace.code
    assert ".add" not in trace.code.function, trace.code
    data = trace.to_dict()
    assert data["trace_version"] == 2 and data["equation_id"] == trace.equation_id
    again = Trace.from_dict(data)
    assert again == trace and again.to_dict() == data and again.text() == trace.text()


@pytest.mark.parametrize("disposal", ["controlled_reentry", "graveyard", "uncontrolled_reentry"])
def test_the_budget_traces_name_their_equations_and_code(disposal):
    """Each trace of a budget with every contributor names its catalogue
    entry and ``propellant_budget.compute_budget`` (not a helper) as its
    code, and reads back from its JSON."""
    from test_propellant_budget import _no_reentry

    budget = pb.compute_budget(_every_contributor(disposal), "sat-1", reentry_solver=_no_reentry)
    traces = list(_all_traces(budget))
    assert traces
    for trace in traces:
        _check(trace)
        assert trace.code.module == "spacemissionstudio.engine.propellant_budget"
    names = {trace.code.function for trace in traces}
    assert "compute_budget" in names or any(name.startswith("_") for name in names)


@pytest.mark.parametrize("pattern, extra, angle", [("fixed", {}, 0.0), ("fixed", {"antenna_beamwidth_deg": 20.0}, 7.0),
                                                   ("cosine", {}, 35.0)])
def test_the_link_traces_name_their_equations(pattern, extra, angle):
    """Each link-budget trace names its entry; each pointing-loss case its own."""
    from spacemissionstudio.engine import link_budget

    rf_link, station = _link(pattern, **extra)
    traces = link_budget.link_budget_traces(2.1e6, rf_link, station, angle)
    for trace in traces.values():
        _check(trace)
    expected = {"fixed": "link.pointing_loss_none" if not extra else "link.pointing_loss_main_lobe",
                "cosine": "link.pointing_loss_pattern"}[pattern]
    assert traces["pointing_loss"].equation_id == expected


def test_the_headline_figures_name_their_equations_and_the_summary():
    """The run summary's traces name their entries, and the summary's
    function, not the helper that builds them."""
    from test_run_summary import _run

    for figure in _summary_traces(_run()).values():
        _check(figure.trace)
        assert figure.trace.code.function in ("summarize", "_summarize_spacecraft"), figure.trace.code


@pytest.mark.parametrize("model, entry", [("yearly_rate", "power.degradation_yearly_rate"),
                                          ("radiation_dose", "power.degradation_dose")])
def test_the_solar_degradation_trace_names_its_model(model, entry):
    """The efficiency trace names the model in effect and its entry."""
    from spacemissionstudio.engine import solar_degradation as sd

    found = sd.Degradation(model=model, per_year=0.0275, uv_factor=0.98, thermal_factor=0.99,
                           dose_per_year_mev_g=1e9, dose_fit_c=0.1, dose_fit_dx_mev_g=1e9,
                           years_at_start=0.0)
    trace = sd.trace(found, 3.0, 0.3, "scenario: x", "scenario: y")
    _check(trace)
    assert trace.equation_id == entry
    assert (trace.model.name, trace.model.choice, trace.model.plugin) == ("power.degradation", model, "")
    assert trace.to_dict()["model"] == {"name": "power.degradation", "choice": model, "plugin": None}


def test_used_lists_the_entries_of_the_traces():
    """``equations.used`` gives the entries that traces name, as JSON."""
    rf_link, station = _link()
    from spacemissionstudio.engine import link_budget

    used = equations.used(link_budget.link_budget_traces(2.1e6, rf_link, station, 0.0).values())
    assert "link.margin" in used and used["link.margin"]["docs"].startswith("docs/models/link-data-and-power.md#")
    assert list(used) == sorted(used)


def test_the_sources_of_the_budget_link_and_summary_traces_open_what_they_name():
    """Each input whose source names a scenario field, a parameter, a
    constant, a series of the last run or another trace has a ``ref`` the
    app can open, of the matching kind (TR-R1a-01). The one exception is the
    link budget's rounded Boltzmann constant, which is a value, not a name."""
    from test_propellant_budget import _no_reentry
    from test_run_summary import _run

    from spacemissionstudio.engine import link_budget

    traces = []
    for disposal in ("controlled_reentry", "graveyard", "uncontrolled_reentry"):
        budget = pb.compute_budget(_every_contributor(disposal), "sat-1", reentry_solver=_no_reentry)
        traces += list(_all_traces(budget))
    traces += list(link_budget.link_budget_traces(2.1e6, *_link(), 0.0).values())
    traces += [figure.trace for figure in _summary_traces(_run()).values()]
    kinds = {"scenario": "field", "parameter": "parameter", "constant": "constant", "last run": "series",
             "trace": "trace"}
    seen = set()
    for trace in traces:
        for quantity in trace.inputs + trace.intermediates:
            prefix = quantity.source.split(":", 1)[0]
            if prefix not in kinds or quantity.source.startswith("constant: 10 log10(1.380649e-23"):
                continue
            assert quantity.link is not None, quantity.source
            assert quantity.link.kind == kinds[prefix], quantity.source
            assert quantity.to_dict()["ref"] == quantity.link.to_dict()
            seen.add(quantity.link.kind)
    assert seen == set(kinds.values())
