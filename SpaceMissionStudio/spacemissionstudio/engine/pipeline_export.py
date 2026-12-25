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
"""``pipeline.json`` and the ``pipeline`` command's text and DOT: the
simulation's modules in execution order, with their owners, tasks and
connections (slice TR-R2-12, design section R2 and 9.1, decision TR-97;
ICD section 5.3.3.12).

One JSON object, format 1 (:func:`build`):

- ``pipeline_format``: 1;
- ``scenario``: the scenario's name; ``spacecraft``: its spacecraft's
  names, in the scenario's order;
- ``summary``: the counts of ``modules``, ``tasks``, ``spacecraft``,
  ``flight_software`` modules, ``connections`` and ``unresolved`` inputs;
- ``tasks``: each task that runs a module, in execution order: ``name``,
  ``process``, ``process_priority``, ``priority``, ``period_s``,
  ``rate_hz`` and the count of its ``modules``;
- ``modules``: each module in execution order, with the keys of
  ``engine.pipeline.snapshot`` and of ``engine.pipeline.with_owners``
  (decisions TR-86 and TR-87). A module that runs programs outside the
  app (the wheel firmware of firmware in the loop, FT23-5) also has
  ``external_programs``: per program ``wheel``, ``program_sha256``,
  ``build_key`` and ``interface``;
- ``connections``: each link from an output to an input (``source``,
  ``target``: ``[key, message]``; ``payload``);
- ``unresolved``: the ``[key, message]`` of each linked input whose source
  is not a module (configuration messages that Python writes once);
- ``journal``: the build journal's entries (``engine.build_journal``,
  decision TR-88), or null when the build kept none (a normal run, TR-4);
- ``overrides``: only when the scenario has overrides (schema 19,
  decision OV-25): each one's ``kind``, ``target``, ``by`` (the value as
  text, the file or the plugin) and ``reason``, so that the views mark
  what they replace.

:func:`text` gives a table for people (:func:`owner_text` its spacecraft
column, which Run › Pipeline shows too), :func:`dot` a Graphviz digraph
(text only: Graphviz is not needed), :func:`summary_line` the build
summary that the service logs. Without Basilisk.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from . import pipeline
from .trace_export import _check

FILE_NAME = "pipeline.json"
FORMAT = 1
FORMATS = ("text", "json", "dot")  # the pipeline command's --format

_STRING = {"type": "string"}
_INTEGER = {"type": "integer"}
_NUMBER = {"type": "number"}
_BOOLEAN = {"type": "boolean"}
_STRINGS = {"type": "array", "items": _STRING}
_ENDPOINT = {"type": "array", "items": _STRING}
SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "SpaceMissionStudio pipeline.json, format 1",
    "type": "object",
    "required": ["pipeline_format", "scenario", "spacecraft", "summary", "tasks", "modules", "connections",
                 "unresolved", "journal"],
    "properties": {
        "pipeline_format": {"const": FORMAT},
        "scenario": _STRING,
        "spacecraft": _STRINGS,
        "summary": {
            "type": "object",
            "required": ["modules", "tasks", "spacecraft", "flight_software", "connections", "unresolved"],
            "properties": {key: _INTEGER for key in ("modules", "tasks", "spacecraft", "flight_software",
                                                    "connections", "unresolved")},
        },
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name", "process", "process_priority", "priority", "period_s", "rate_hz", "modules"],
                "properties": {"name": _STRING, "process": _STRING, "process_priority": _INTEGER,
                               "priority": _INTEGER, "period_s": _NUMBER, "rate_hz": _NUMBER, "modules": _INTEGER},
            },
        },
        "modules": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["key", "tag", "class", "class_module", "process", "process_priority", "task",
                             "task_priority", "task_period_s", "rate_hz", "priority", "index", "inputs",
                             "outputs", "payloads", "spacecraft", "device", "shared", "flight_software"],
                "properties": {
                    "key": _STRING, "tag": _STRING, "class": _STRING, "class_module": _STRING, "process": _STRING,
                    "process_priority": _INTEGER, "task": _STRING, "task_priority": _INTEGER,
                    "task_period_s": _NUMBER, "rate_hz": _NUMBER, "priority": _INTEGER, "index": _INTEGER,
                    "inputs": _STRINGS, "outputs": _STRINGS,
                    "payloads": {"type": "object", "additionalProperties": _STRING},
                    "spacecraft": _STRING, "device": _STRING, "shared": _BOOLEAN, "flight_software": _BOOLEAN,
                    "external_programs": {"type": "array", "items": {
                        "type": "object", "required": ["wheel", "program_sha256", "build_key", "interface"],
                        "properties": {key: _STRING for key in ("wheel", "program_sha256", "build_key",
                                                                "interface")}}},
                },
            },
        },
        "connections": {
            "type": "array",
            "items": {"type": "object", "required": ["source", "target", "payload"],
                      "properties": {"source": _ENDPOINT, "target": _ENDPOINT, "payload": _STRING}},
        },
        "unresolved": {"type": "array", "items": _ENDPOINT},
        "overrides": {
            "type": "array",
            "items": {"type": "object", "required": ["kind", "target", "by", "reason"],
                      "properties": {"kind": _STRING, "target": _STRING, "by": _STRING, "reason": _STRING}},
        },
        "journal": {
            "type": ["array", "null"],
            "items": {"type": "object",
                      "required": ["module", "module_class", "attribute", "value", "source", "detail", "unit"],
                      "properties": {"module": _STRING, "module_class": _STRING, "attribute": _STRING,
                                     "source": _STRING, "detail": _STRING, "unit": _STRING}},
        },
    },
}


def build(found: dict, scenario, journal=None) -> dict:
    """The ``pipeline.json`` record (module docstring) of the snapshot
    ``found`` (``engine.pipeline.snapshot``) of ``scenario``'s build.
    ``journal``: the service's ``BuildJournal``; one that keeps nothing
    (``build_journal.OFF``) or None gives ``journal: null``. ``{}`` for an
    empty snapshot (a simulation without a connection graph)."""
    if not found or not found.get("modules"):
        return {}
    names = [sc.name for sc in scenario.spacecraft]
    modules = pipeline.in_order(pipeline.with_owners(found, names))
    tasks: dict[tuple[str, str], dict] = {}
    for module in modules:
        task = tasks.setdefault((module["process"], module["task"]), {
            "name": module["task"], "process": module["process"], "process_priority": module["process_priority"],
            "priority": module["task_priority"], "period_s": module["task_period_s"], "rate_hz": module["rate_hz"],
            "modules": 0})
        task["modules"] += 1
    entries = journal.as_dicts() if journal is not None and journal.enabled else None
    connections = [dict(connection) for connection in found.get("connections", ())]
    unresolved = [list(endpoint) for endpoint in found.get("unresolved", ())]
    record = _finite({
        "pipeline_format": FORMAT, "scenario": scenario.name, "spacecraft": names,
        "summary": {"modules": len(modules), "tasks": len(tasks), "spacecraft": len(names),
                    "flight_software": sum(module["flight_software"] for module in modules),
                    "connections": len(connections), "unresolved": len(unresolved)},
        "tasks": list(tasks.values()),
        "modules": [dict(module, inputs=list(module["inputs"]), outputs=list(module["outputs"]),
                         payloads=dict(module["payloads"])) for module in modules],
        "connections": connections, "unresolved": unresolved, "journal": entries})
    marks = override_marks(getattr(scenario, "overrides", None))
    if marks:  # written only when there is one: a record without overrides is as before (decision OV-25)
        record["overrides"] = marks
    return record


def override_marks(overrides) -> list[dict]:
    """The record's ``overrides`` (decision OV-25): each override's
    ``kind``, ``target``, ``by`` and ``reason``."""
    marks = []
    for override in overrides or ():
        if override.kind == "value":
            values = override.value if isinstance(override.value, list) else [override.value]
            by = ", ".join(f"{value:g}" for value in values)
            by = f"[{by}]" if isinstance(override.value, list) else by
        else:
            by = override.file if override.kind == "message" else override.plugin
        marks.append({"kind": override.kind, "target": override.target, "by": by, "reason": override.reason})
    return marks


def overrides_of(record: dict, tag: str) -> list[dict]:
    """The record's overrides of the module ``tag``: the module itself, one
    of its messages or one of its attributes."""
    return [mark for mark in (record or {}).get("overrides", ())
            if mark["target"] == tag or mark["target"].startswith(tag + ".")]


def json_text(record: dict) -> str:
    """The record as the JSON text of ``pipeline.json`` (ends with a new line)."""
    return json.dumps(record, indent=1, allow_nan=False) + "\n"


def write(out_dir: str | Path, record: dict) -> Path:
    """Write ``pipeline.json`` into ``out_dir`` (created if needed). Raises
    OSError."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / FILE_NAME
    path.write_text(json_text(record), encoding="utf-8")
    return path


def problems(record) -> list[str]:
    """What in ``record`` does not follow :data:`SCHEMA`; empty when it
    does (the checker of ``engine.trace_export``)."""
    out: list[str] = []
    _check(record, SCHEMA, FILE_NAME, out)
    return out


def summary_line(record: dict) -> str:
    """The build summary that the service logs: the counts, then each task
    with its rate and its count of modules, then the modules of each
    spacecraft and the shared ones."""
    counts = record["summary"]
    tasks = ", ".join(f"{task['name']} {_rate(task['rate_hz'])} Hz ({task['modules']})" for task in record["tasks"])
    owners: dict[str, int] = {}
    for module in record["modules"]:
        owner = module["spacecraft"] or "shared"
        owners[owner] = owners.get(owner, 0) + 1
    per_owner = ", ".join(f"{owner} {count}" for owner, count in owners.items())
    return (f"Built {record['scenario']!r}: {counts['modules']} modules in {counts['tasks']} task(s), "
            f"{counts['spacecraft']} spacecraft, {counts['flight_software']} flight software module(s), "
            f"{counts['connections']} connection(s), {counts['unresolved']} input(s) without a source module; "
            f"tasks: {tasks}; modules: {per_owner}")


def owner_text(module: dict) -> str:
    """The spacecraft column of a module of the record: its spacecraft,
    ``shared`` for a module of no spacecraft (the environment, the
    ephemerides, the ground stations), ``-`` for one without an owner.
    The text table and Run › Pipeline (slice TR-R2-13) both show it."""
    return module["spacecraft"] or ("shared" if module["shared"] else "-")


_COLUMNS = ("#", "Spacecraft", "Device", "Module", "Class", "Task", "Rate [Hz]", "Priority", "In", "Out", "FSW")
_RIGHT = {"#", "Rate [Hz]", "Priority", "In", "Out"}


def text(record: dict) -> str:
    """The record as text: the summary, a table of the modules in execution
    order (the spacecraft column marks the owner, ``shared`` a module of
    no spacecraft, ``FSW`` flight software), the connections and the
    inputs without a source module."""
    counts = record["summary"]
    lines = [f"Pipeline of {record['scenario']!r}: {counts['modules']} modules in {counts['tasks']} task(s), "
             f"{counts['spacecraft']} spacecraft, {counts['flight_software']} flight software module(s), "
             f"{counts['connections']} connection(s), {counts['unresolved']} input(s) without a source module", ""]
    lines.append("Tasks, in execution order:")
    lines += _table(("Task", "Process", "Rate [Hz]", "Period [s]", "Priority", "Modules"),
                    [(task["name"], task["process"], _rate(task["rate_hz"]), f"{task['period_s']:g}",
                      str(task["priority"]), str(task["modules"])) for task in record["tasks"]],
                    {"Rate [Hz]", "Period [s]", "Priority", "Modules"})
    lines += ["", "Modules, in execution order:"]
    rows = [(str(module["index"]), owner_text(module),
             module["device"] or "-", module["key"], module["class"] or "-", module["task"],
             _rate(module["rate_hz"]), str(module["priority"]), str(len(module["inputs"])),
             str(len(module["outputs"])), "yes" if module["flight_software"] else "")
            for module in record["modules"]]
    lines += _table(_COLUMNS, rows, _RIGHT)
    lines += ["", f"Connections ({counts['connections']}):"]
    lines += [f"  {_endpoint(c['source'])} -> {_endpoint(c['target'])} ({c['payload']})"
              for c in record["connections"]] or ["  none"]
    lines += ["", f"Inputs without a source module ({counts['unresolved']}):"]
    lines += [f"  {_endpoint(endpoint)}" for endpoint in record["unresolved"]] or ["  none"]
    external = [(module["key"], item) for module in record["modules"] for item in module.get("external_programs", ())]
    if external:
        lines += ["", f"External programs ({len(external)}):"]
        lines += [f"  {key}: {item['wheel']}, {item['interface']}, SHA-256 {item['program_sha256'] or '-'}, "
                  f"build key {item['build_key'] or '-'}" for key, item in external]
    return "\n".join(lines) + "\n"


def dot(record: dict) -> str:
    """The record as a Graphviz digraph (DOT text). Each module is a box,
    in a cluster per spacecraft; flight software is rounded; each
    connection is an edge labelled with its source message; a module
    that runs external programs is a component; an input
    without a source module is a dashed edge from the node ``(no
    module)``."""
    lines = ["digraph pipeline {",
             f"  graph [rankdir=LR, label={_quote('Pipeline of ' + record['scenario'])}, labelloc=t];",
             "  node [shape=box, fontname=Helvetica];",
             "  edge [fontname=Helvetica, fontsize=10];"]
    owners: dict[str, list[dict]] = {}
    for module in record["modules"]:
        owners.setdefault(module["spacecraft"], []).append(module)
    for number, (owner, modules) in enumerate(owners.items()):
        indent = "  "
        if owner:
            lines += [f"  subgraph {_quote(f'cluster_{number}')} {{", f"    label={_quote(owner)};"]
            indent = "    "
        for module in modules:
            label = "\\n".join(_escape(part) for part in (
                module["key"], module["class"] or "?", f"{module['task']} {_rate(module['rate_hz'])} Hz, "
                f"priority {module['priority']}, #{module['index']}"))
            style = ", style=rounded" if module["flight_software"] else ""
            if module.get("external_programs"):  # programs outside the app (FT23-5)
                label += "\\nexternal program: " + _escape(", ".join(p["wheel"] for p in module["external_programs"]))
                style += ", shape=component"
            lines.append(f'{indent}{_quote(module["key"])} [label="{label}"{style}];')
        if owner:
            lines.append("  }")
    for connection in record["connections"]:
        (source, out_message), (target, in_message) = connection["source"], connection["target"]
        tooltip = f"{out_message} -> {in_message} ({connection['payload']})"
        lines.append(f"  {_quote(source)} -> {_quote(target)} [label={_quote(out_message)}, "
                     f"tooltip={_quote(tooltip)}];")
    if record["unresolved"]:
        lines.append('  "(no module)" [shape=plaintext];')
        for key, message in record["unresolved"]:
            lines.append(f'  "(no module)" -> {_quote(key)} [label={_quote(message)}, style=dashed];')
    lines.append("}")
    return "\n".join(lines) + "\n"


def render(record: dict, kind: str) -> str:
    """The record as ``kind``, one of :data:`FORMATS`."""
    if kind == "json":
        return json_text(record)
    if kind == "dot":
        return dot(record)
    if kind == "text":
        return text(record)
    raise ValueError(f"unknown pipeline format {kind!r} (known: {', '.join(FORMATS)})")


def _table(header: tuple, rows: list, right: set) -> list[str]:
    widths = [max([len(name)] + [len(row[i]) for row in rows]) for i, name in enumerate(header)]

    def line(cells) -> str:
        return "  " + "  ".join(cell.rjust(width) if name in right else cell.ljust(width)
                                for name, cell, width in zip(header, cells, widths, strict=True)).rstrip()

    return [line(header)] + [line(row) for row in rows]


def _rate(rate_hz: float) -> str:
    return f"{rate_hz:g}"


def _endpoint(endpoint) -> str:
    return f"{endpoint[0]}.{endpoint[1]}"


def _escape(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def _quote(value: str) -> str:
    return f'"{_escape(value)}"'


def _finite(value):
    """``value`` with each NaN or infinite number as None (JSON has none)."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value
