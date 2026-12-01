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
"""Calculation traces (transparency plan, Phase 4a; record version 2 of
``docs/developer/transparency-design.md`` section 5.2): how a computed
number was reached, written by the calculation that reached it.

A :class:`Trace` holds:
- the equation, and the id of its entry in the equation catalogue
  (``engine.equations``), which names its reference and its model page;
- the inputs, each with its unit and where it came from (a scenario
  field, a named parameter, a constant, the last run, or another trace);
  a source that names a field, a parameter, a constant, a series or a
  trace also gives a :class:`Ref` that the app can open;
- the intermediate values;
- the result, in its unit;
- the standard and clause the equation comes from;
- the selectable model in effect, if any, and the data files used;
- the code that made it: module, function and the app's version.

A trace is plain data: ``to_dict`` gives JSON for the exports
(``trace_version`` 2; every key of version 1 is kept), ``from_dict`` reads
it back, and ``text`` gives lines for the command line (``--explain``) and
the app. ``text`` is the same as in version 1.

The calculation builds its trace from the same values it computes with, so
the trace cannot describe a different calculation. Tests then recompute
each result from its trace's inputs alone (``tests/test_trace.py``).

No Basilisk, no GUI.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from functools import cache

#: The version of the record ``Trace.to_dict`` writes.
TRACE_VERSION = 2

#: Where an input comes from. The text after the colon names it, e.g.
#: ``"parameter: propellant_budget.cam_count_factor"``. ``option`` is the
#: analysis's own setting, a command-line option or a field of its page.
SOURCE_KINDS = ("scenario", "parameter", "constant", "last run", "computed", "trace", "option")

#: What a :class:`Ref` points at: a scenario field (its path, as
#: ``schema.fields.record_at`` reads it, relative to the spacecraft when it
#: does not start at the scenario), a parameter of the registry, a
#: ``constants`` name, a series of the run (name, column, index), another
#: trace (its id or quantity), a key of the run's ``provenance.data_files``,
#: or a Monte Carlo run's drawn value.
REF_KINDS = ("field", "parameter", "constant", "series", "trace", "data_file", "run_input")

#: What a trace explains: an analysis figure (kind B of the design), an
#: input value (A), a whole series (C, D, E) or one sample of a series.
TRACE_KINDS = ("analysis", "input", "series", "sample")


@dataclass(frozen=True)
class Ref:
    """What a source names, so that the app can open it."""

    kind: str  # one of REF_KINDS
    name: str  # the field path, parameter, constant, series, trace, data-file key or run
    column: int | None = None  # a series' column
    index: int | None = None  # a series' sample

    def to_dict(self) -> dict:
        out = {"kind": self.kind, "name": self.name}
        if self.column is not None:
            out["column"] = self.column
        if self.index is not None:
            out["index"] = self.index
        return out

    @classmethod
    def from_dict(cls, data: dict | None) -> Ref | None:
        if not data:
            return None
        return cls(data["kind"], data["name"], data.get("column"), data.get("index"))


@dataclass(frozen=True)
class Code:
    """The code that made a trace. No line number: it changes with each edit."""

    module: str
    function: str
    version: str

    def to_dict(self) -> dict:
        return {"module": self.module, "function": self.function, "version": self.version}

    @classmethod
    def from_dict(cls, data: dict | None) -> Code | None:
        return cls(data["module"], data["function"], data["version"]) if data else None


#: The code of a trace read from a record that names none.
NO_CODE = Code("", "", "")


@dataclass(frozen=True)
class ModelChoice:
    """The selectable model in effect (``config.models``): the parameter that
    selects it, the model's name, and the plugin that added it ("" for a
    built-in one)."""

    name: str  # the choice, e.g. "power.degradation"
    choice: str  # the model, e.g. "yearly_rate"
    plugin: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "choice": self.choice, "plugin": self.plugin or None}

    @classmethod
    def from_dict(cls, data: dict | None) -> ModelChoice | None:
        return cls(data["name"], data["choice"], data.get("plugin") or "") if data else None


_PATH = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]+\])?(?:\.[A-Za-z_]\w*(?:\[[^\]]+\])?)*")
_SERIES = re.compile(r"[^\s,;()]+\.[^\s,;()]+")


@cache
def field_known(path: str) -> bool:
    """True when ``path`` (``a.b[x].c``) names a field of the scenario, or of
    a spacecraft when it does not start at the scenario."""
    import dataclasses

    from ..schema import fields
    from ..schema import scenario as schema

    names = [re.sub(r"\[[^\]]*\]$", "", part) for part in path.split(".")]
    for cls in (schema.Scenario, schema.SpacecraftConfig):
        for i, name in enumerate(names):
            if cls is None or name not in {f.name for f in dataclasses.fields(cls)}:
                break
            if i == len(names) - 1:
                return True
            cls = fields.field_record(cls, name)
    return False


def _parameter_known(name: str) -> bool:
    from ..config import registry

    try:
        registry.parameter(name)
    except (KeyError, registry.ConfigError):
        return False
    return True


def ref_from_source(source: str) -> Ref | None:
    """The :class:`Ref` a source text names, or None when it names nothing
    the app can open (``computed:``, ``option:``, or a description)."""
    kind, _, rest = source.partition(":")
    rest = rest.strip()
    if not rest:
        return None
    if kind == "scenario":
        found = _PATH.match(rest)
        if found and (found.end() == len(rest) or rest[found.end()] in " ,;(") and field_known(found.group()):
            return Ref("field", found.group())
    elif kind == "parameter":
        name = rest.split()[0]
        if _parameter_known(name):
            return Ref("parameter", name)
    elif kind == "constant":
        from .. import constants

        name = rest.split()[0]
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", name) and hasattr(constants, name):
            return Ref("constant", name)
    elif kind == "last run":
        found = _SERIES.match(rest)
        if found:
            column = re.search(r"column (\d+)", rest)
            return Ref("series", found.group(), int(column.group(1)) if column else None)
    elif kind == "trace":
        return Ref("trace", rest)
    return None


#: Functions that only help to build a trace: the code of a trace names
#: their caller (see :func:`helper`). Kept by ``id`` (a code object hashes
#: its whole body); the list keeps each code object alive, so no id is reused.
_HELPERS: set[int] = set()
_HELPER_CODES: list = []


def helper(function):
    """Mark ``function`` as a helper that builds traces for its caller: a
    trace it makes names the caller's function as its code."""
    if id(function.__code__) not in _HELPERS:
        _HELPERS.add(id(function.__code__))
        _HELPER_CODES.append(function.__code__)
    return function


_SKIPPED_NAMES = frozenset(("<lambda>", "<genexpr>", "<listcomp>", "<dictcomp>"))
_CODES: dict = {}  # (module, function) -> Code, so that each trace shares one


def _caller_code(depth: int) -> Code | None:
    """The module and function ``depth`` frames up, past helpers and lambdas."""
    frame = sys._getframe(depth + 1)
    while frame is not None and (id(frame.f_code) in _HELPERS or frame.f_code.co_name in _SKIPPED_NAMES):
        frame = frame.f_back
    if frame is None:
        return None
    key = (frame.f_globals.get("__name__", "?"), frame.f_code.co_qualname)
    code = _CODES.get(key)
    if code is None:
        from .. import __version__

        code = _CODES[key] = Code(key[0], key[1], __version__)
    return code


@dataclass(frozen=True)
class Quantity:
    """One named value of a trace."""

    name: str  # what it is, e.g. "mass before the burn"
    symbol: str  # as the equation writes it, e.g. "m"
    value: float | int | str | None
    unit: str  # e.g. "[kg]", "[-]"
    source: str = ""  # e.g. "scenario: spacecraft.dry_mass_kg", "parameter: propellant_budget.cam_count_factor"
    ref: Ref | None = field(default=None, compare=False)  # what the source names; None: read from the source text

    @property
    def link(self) -> Ref | None:
        """What the source names: the given ``ref``, else the one its text names."""
        return self.ref if self.ref is not None else ref_from_source(self.source)

    def to_dict(self) -> dict:
        link = self.link
        return {"name": self.name, "symbol": self.symbol, "value": self.value, "unit": self.unit,
                "source": self.source, "ref": None if link is None else link.to_dict()}

    @classmethod
    def from_dict(cls, data: dict) -> Quantity:
        return cls(data["name"], data["symbol"], data.get("value"), data.get("unit", ""), data.get("source", ""),
                   Ref.from_dict(data.get("ref")))

    def text(self) -> str:
        value = f"{self.value:.10g}" if isinstance(self.value, float) else str(self.value)
        source = f"  ({self.source})" if self.source else ""
        return f"{self.symbol} = {value} {self.unit}  {self.name}{source}"


@dataclass(frozen=True)
class Trace:
    """How one result was computed."""

    quantity: str  # what the result is, e.g. "Collision avoidance delta-V"
    symbol: str
    value: float | int | str | None  # a number, or a verdict such as "met"
    unit: str
    equation: str  # e.g. "dV = N f v dA / a"
    reference: str  # the standard and clause, e.g. "ESA AD10 Sec. 6.2.4", or "SpaceMissionStudio's own"
    inputs: tuple[Quantity, ...] = ()
    intermediates: tuple[Quantity, ...] = ()
    notes: tuple[str, ...] = field(default=())
    equation_id: str = ""  # the entry of engine.equations
    id: str = ""  # where the trace sits, e.g. "budget/total_propellant"; "" until a container names it
    kind: str = "analysis"  # one of TRACE_KINDS
    model: ModelChoice | None = None
    data_files: tuple[str, ...] = ()  # keys of the run's provenance.data_files
    code: Code | None = field(default=None, compare=False)  # None: the caller's, filled in on creation

    def __post_init__(self):
        if self.code is None:
            object.__setattr__(self, "code", _caller_code(2))

    def to_dict(self) -> dict:
        return {"trace_version": TRACE_VERSION, "id": self.id, "kind": self.kind,
                "quantity": self.quantity, "symbol": self.symbol, "value": self.value, "unit": self.unit,
                "equation_id": self.equation_id, "equation": self.equation, "reference": self.reference,
                "model": None if self.model is None else self.model.to_dict(),
                "inputs": [q.to_dict() for q in self.inputs],
                "intermediates": [q.to_dict() for q in self.intermediates],
                "data_files": list(self.data_files),
                "code": None if self.code in (None, NO_CODE) else self.code.to_dict(),
                "notes": list(self.notes)}

    @classmethod
    def from_dict(cls, data: dict) -> Trace:
        """A trace from ``to_dict``'s JSON, version 1 or 2."""
        return cls(data["quantity"], data["symbol"], data.get("value"), data.get("unit", ""),
                   data.get("equation", ""), data.get("reference", ""),
                   tuple(Quantity.from_dict(q) for q in data.get("inputs", ())),
                   tuple(Quantity.from_dict(q) for q in data.get("intermediates", ())),
                   tuple(data.get("notes", ())), data.get("equation_id", ""), data.get("id", ""),
                   data.get("kind", "analysis"), ModelChoice.from_dict(data.get("model")),
                   tuple(data.get("data_files", ())),
                   Code.from_dict(data.get("code")) or NO_CODE)

    def text(self) -> list[str]:
        """The trace as lines: the result, the equation and its reference,
        then the inputs, the intermediates and the notes."""
        value = "-" if self.value is None else f"{self.value:.10g}" if isinstance(self.value, float) else str(self.value)
        lines = [f"{self.quantity}: {self.symbol} = {value} {self.unit}",
                 f"  {self.equation}   [{self.reference}]"]
        if self.inputs:
            lines.append("  inputs:")
            lines += [f"    {q.text()}" for q in self.inputs]
        if self.intermediates:
            lines.append("  intermediates:")
            lines += [f"    {q.text()}" for q in self.intermediates]
        lines += [f"  note: {note}" for note in self.notes]
        return lines

    def input(self, symbol: str):
        """The value of the input (or intermediate) written ``symbol``."""
        for quantity in self.inputs + self.intermediates:
            if quantity.symbol == symbol:
                return quantity.value
        raise KeyError(f"{self.quantity}: no input {symbol!r}")
