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
"""Two runs side by side, without the GUI (the transparency plan, Phase 9:
the run comparison of Results > Compare on the command line and in the
API): what differs between the scenarios they flew, their headline
figures with the difference, and their events.

The figures and the events are the Compare page's
(:func:`.run_summary.summarize`, :func:`.run_summary.event_table`), the
scenario differences :func:`.scenario_diff.diff`'s. The environment
differences (:func:`environment`, audit HF-10) are what else made the two
runs differ: the versions, the reference data files, the project
configuration and the plugins, from each run's provenance.
Basilisk-free.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import PurePath

from . import events as event_model
from . import run_summary, scenario_diff


@dataclass
class Comparison:
    """``a`` against ``b``: the labels, the scenario differences (path, in
    a, in b), the figures (key, label, unit, in a or None, in b or None),
    and the events (label, (count, minutes) in a, the same in b)."""

    a: str
    b: str
    scenario: list = field(default_factory=list)
    figures: list = field(default_factory=list)
    events: list = field(default_factory=list)
    environment: list = field(default_factory=list)  # (item, in a, in b): :func:`environment`
    environment_recorded: bool = True  # False: neither run has a provenance record to compare

    def to_dict(self) -> dict:
        def delta(first, second):
            return None if first is None or second is None else second - first

        return {"a": self.a, "b": self.b,
                "scenario_differences": [{"path": path, "a": first, "b": second}
                                         for path, first, second in self.scenario],
                "figures": [{"key": key, "label": label, "unit": unit, "a": first, "b": second,
                             "b_minus_a": delta(first, second)}
                            for key, label, unit, first, second in self.figures],
                "events": [{"event": label, "a": {"count": first[0], "minutes": first[1]},
                            "b": {"count": second[0], "minutes": second[1]}}
                           for label, first, second in self.events],
                # Added for audit HF-10; an older reader skips it.
                "environment_differences": [{"item": item, "a": first, "b": second}
                                            for item, first, second in self.environment]}


NOT_RECORDED = "(not recorded)"
MISSING = "(none)"


def _file_text(record) -> str:
    """A data file as Compare shows it: its name and the start of its SHA-256."""
    if not isinstance(record, dict):
        return MISSING
    name = PurePath(str(record.get("path", ""))).name or "?"
    digest = record.get("sha256")
    if record.get("missing"):
        return f"{name} (missing)"
    return f"{name}, SHA-256 {str(digest)[:12]}" if digest else f"{name}, {record.get('size_bytes', '?')} bytes"


def _same_file(first, second) -> bool:
    if not isinstance(first, dict) or not isinstance(second, dict):
        return first == second
    if first.get("sha256") and second.get("sha256"):
        return first["sha256"] == second["sha256"]
    return (PurePath(str(first.get("path", ""))).name, first.get("size_bytes")) == (
        PurePath(str(second.get("path", ""))).name, second.get("size_bytes"))


def _text(value) -> str:
    if value is None or value == "" or value == {} or value == []:
        return MISSING
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)


def environment(a_provenance: dict | None, b_provenance: dict | None) -> list[tuple[str, str, str]]:
    """``(item, in a, in b)`` for each difference outside the scenario
    between two runs (audit HF-10), from their provenance records
    (``RunProvenance.to_dict()``): the SpaceMissionStudio and Basilisk
    versions and whether Basilisk is the qualified one, each other
    dependency's version, each reference data file whose SHA-256 differs
    (or that one run did not use), the project configuration file and each
    parameter it sets, the plugins, and the commands that a ground tool sent. A run without a record gives one
    row that says so; two without give none."""
    if a_provenance is None and b_provenance is None:
        return []
    if not isinstance(a_provenance, dict) or not isinstance(b_provenance, dict):
        return [("Provenance", "recorded" if isinstance(a_provenance, dict) else NOT_RECORDED,
                 "recorded" if isinstance(b_provenance, dict) else NOT_RECORDED)]
    out: list[tuple[str, str, str]] = []

    def add(item: str, first, second) -> None:
        if first != second:
            out.append((item, _text(first), _text(second)))

    add("SpaceMissionStudio version", a_provenance.get("spacemissionstudio_version"),
        b_provenance.get("spacemissionstudio_version"))
    add("Basilisk version", a_provenance.get("basilisk_version"), b_provenance.get("basilisk_version"))
    add("Basilisk is the qualified version", "yes" if a_provenance.get("basilisk_qualified") else "no",
        "yes" if b_provenance.get("basilisk_qualified") else "no")
    a_deps, b_deps = a_provenance.get("dependency_versions") or {}, b_provenance.get("dependency_versions") or {}
    for name in sorted(set(a_deps) | set(b_deps)):
        add(f"{name} version", a_deps.get(name), b_deps.get(name))
    a_files, b_files = a_provenance.get("data_files") or {}, b_provenance.get("data_files") or {}
    for key in sorted(set(a_files) | set(b_files)):
        first, second = a_files.get(key), b_files.get(key)
        if not _same_file(first, second):
            out.append((f"Data file {key}", _file_text(first), _file_text(second)))
    a_config, b_config = a_provenance.get("configuration") or {}, b_provenance.get("configuration") or {}
    a_file, b_file = a_config.get("file"), b_config.get("file")
    if not _same_file(a_file, b_file):
        out.append(("Configuration file", _file_text(a_file), _file_text(b_file)))
    a_set, b_set = a_config.get("overrides") or {}, b_config.get("overrides") or {}
    for name in sorted(set(a_set) | set(b_set)):
        def value(entry):
            return None if not isinstance(entry, dict) else entry.get("value")
        add(f"Configuration {name}", value(a_set.get(name)), value(b_set.get(name)))
    add("Plugins", a_provenance.get("plugins") or None, b_provenance.get("plugins") or None)
    a_commands, b_commands = _ground_commands(a_provenance), _ground_commands(b_provenance)
    for way in sorted(set(a_commands) | set(b_commands)):
        add(f"Commands from {way}", a_commands.get(way), b_commands.get(way))
    return out


def _ground_commands(provenance: dict) -> dict[str, str]:
    """The commands of a ground tool or of cFS that took part in a run, by their way: how many, and which record."""
    return {f"{record.get('from', 'the ground')} to {record.get('spacecraft')}": f"{record.get('count')}, record SHA-256 {str(record.get('sha256'))[:12]}"
            for record in provenance.get("ground_commands") or [] if isinstance(record, dict)}


def _provenance_of(result) -> dict | None:
    provenance = getattr(result, "provenance", None)
    return provenance.to_dict() if provenance is not None else None


def compare(a_scenario: dict, a_result, b_scenario: dict, b_result, a_label: str = "a",
            b_label: str = "b") -> Comparison:
    """``a`` against ``b``: each a scenario as it ran (``Scenario.to_dict()``)
    and its :class:`.results.ResultSet`."""
    found = Comparison(a_label, b_label, scenario_diff.diff(a_scenario, b_scenario))
    a_provenance, b_provenance = _provenance_of(a_result), _provenance_of(b_result)
    found.environment = environment(a_provenance, b_provenance)
    found.environment_recorded = a_provenance is not None or b_provenance is not None
    a_events, b_events = event_model.extract_events(a_result), event_model.extract_events(b_result)
    a_figures = run_summary.by_key(run_summary.summarize(a_result, a_events))
    b_figures = run_summary.by_key(run_summary.summarize(b_result, b_events))
    for key in list(a_figures) + [k for k in b_figures if k not in a_figures]:
        shown = a_figures.get(key) or b_figures[key]
        found.figures.append((key, shown.label, shown.unit,
                              a_figures[key].value if key in a_figures else None,
                              b_figures[key].value if key in b_figures else None))
    a_table, b_table = run_summary.event_table(a_events), run_summary.event_table(b_events)
    for label in list(a_table) + [k for k in b_table if k not in a_table]:
        found.events.append((label, a_table.get(label, (0, 0.0)), b_table.get(label, (0, 0.0))))
    return found


def record(found: Comparison, a_provenance: dict | None, b_provenance: dict | None) -> dict:
    """What ``compare --out`` writes (and Results › Compare › Export...):
    :meth:`Comparison.to_dict` with each run's provenance (its
    ``RunProvenance.to_dict()``, as the run store keeps it)."""
    return found.to_dict() | {"provenance": {"a": a_provenance, "b": b_provenance}}


def json_text(found: Comparison, a_provenance: dict | None, b_provenance: dict | None) -> str:
    """:func:`record` as the JSON text of the file, the same bytes from the
    command line and from the app."""
    return json.dumps(record(found, a_provenance, b_provenance), indent=2, default=str)


def lines(found: Comparison) -> list[str]:
    """``found`` as the command line prints it."""
    out = [f"{found.a} against {found.b}"]
    out.append(f"Scenario differences: {len(found.scenario)}" if found.scenario else
               "Scenario differences: none (the same scenario)")
    out += [f"  {path}: {scenario_diff.short(first)} -> {scenario_diff.short(second)}"
            for path, first, second in found.scenario]
    out.append(f"Environment differences: {len(found.environment)}" if found.environment else
               "Environment differences: none (the same versions, data files and configuration)"
               if found.environment_recorded else "Environment differences: not recorded (no provenance)")
    out += [f"  {item}: {scenario_diff.short(first)} -> {scenario_diff.short(second)}"
            for item, first, second in found.environment]
    if found.figures:
        out.append("Figures:")
        width = max(len(label) for _key, label, _unit, _a, _b in found.figures)
        for _key, label, unit, first, second in found.figures:
            def text(value):
                return "-" if value is None else f"{value:.6g}"
            difference = "" if first is None or second is None else f"  (b - a: {second - first:+.6g})"
            out.append(f"  {label:<{width}}  {text(first):>12}  {text(second):>12} {unit}{difference}")
    if found.events:
        out.append("Events (count, minutes):")
        for label, first, second in found.events:
            out.append(f"  {label}: {first[0]}, {first[1]:.1f}  |  {second[0]}, {second[1]:.1f}")
    return out
