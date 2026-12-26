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

"""``trace.json``: how a run's numbers were computed, next to its
``provenance.json`` (slice TR-R1a-23, design section 5.5, decision TR-37;
ICD section 5.3.3.11).

One JSON object, format 1:

- ``trace_format``: 1;
- ``figures``: the run summary's headline figures
  (``engine.run_summary.summarize``), each with its ``key``, ``label``,
  ``unit``, ``value`` and ``trace`` (a trace record of version 2,
  ``engine.trace.Trace.to_dict``), and the ``related`` traces it opens;
- ``lineage``: what made each series (``engine.lineage.SeriesLineage``),
  by the series' name;
- ``equations``: the catalogue entries that the traces name
  (``engine.equations.used``).

Traces of single samples are made when asked, not stored. A number that
JSON cannot hold (NaN, infinite) is written as null. :data:`SCHEMA`
is the file's JSON schema (draft 2020-12); :func:`problems` checks a
record against it without a third-party validator. :func:`read` gives
None for a run folder without the file (a run of 2.21.0 or earlier): its
lineage is then "not recorded".
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from . import equations, lineage as lineage_module, run_summary
from .lineage import SeriesLineage
from .trace import Trace

FILE_NAME = "trace.json"
FORMAT = 1
NOT_RECORDED = "not recorded"  # the lineage of a run folder without trace.json
MAX_BYTES = 64 * 1024 * 1024  # [byte] a larger file is not read

_STRING = {"type": "string"}
_NUMBER_OR_NULL = {"type": ["number", "null"]}
SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "SpaceMissionStudio trace.json, format 1",
    "type": "object",
    "required": ["trace_format", "figures", "lineage", "equations"],
    "properties": {
        "trace_format": {"const": FORMAT},
        "figures": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["key", "label", "unit", "value", "trace", "related"],
                "properties": {
                    "key": _STRING, "label": _STRING, "unit": _STRING, "value": {"type": "number"},
                    "trace": {"type": ["object", "null"]},
                    "related": {"type": "array", "items": {"type": "object"}},
                },
            },
        },
        "lineage": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["producer"],
                "properties": {"producer": {"enum": sorted(lineage_module.PRODUCERS)}, "module_class": _STRING,
                               "model_tag": _STRING, "message": _STRING, "field": _STRING, "task": _STRING,
                               "priority": {"type": ["integer", "null"]}, "task_period_s": _NUMBER_OR_NULL,
                               "recorder_interval_s": _NUMBER_OR_NULL, "frame": _STRING, "units": _STRING,
                               "configured_by": {"type": "array"}, "derived_from": {"type": "array"},
                               "function": _STRING, "docs": _STRING, "note": _STRING, "program_sha256": _STRING},
            },
        },
        "equations": {"type": "object", "additionalProperties": {"type": "object"}},
    },
}


def _number(value) -> float | None:
    """A JSON number: None for a value JSON cannot hold (NaN, infinite)."""
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else None


def _finite(value):
    """``value`` with each NaN or infinite number as None (JSON has none)."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value


def build(result, events=None, scenario=None) -> dict:
    """The ``trace.json`` record of ``result`` (module docstring). The
    lineage is the result's own, else made from its series' names."""
    figures = run_summary.summarize(result, events)
    traces: list[Trace] = []
    rows = []
    for figure in figures:
        value = _number(figure.value)
        if value is None:
            continue
        own = [figure.trace] if figure.trace is not None else []
        traces += own + list(figure.related)
        rows.append({"key": figure.key, "label": figure.label, "unit": figure.unit, "value": value,
                     "trace": figure.trace.to_dict() if figure.trace is not None else None,
                     "related": [trace.to_dict() for trace in figure.related]})
    lineage = getattr(result, "lineage", None) or lineage_module.for_result(result, scenario)
    return _finite({"trace_format": FORMAT, "figures": rows,
            "lineage": {name: found.to_dict() for name, found in sorted(lineage.items())},
            "equations": equations.used(traces)})


def write(out_dir: str | Path, result, events=None, scenario=None) -> Path:
    """Write ``trace.json`` into ``out_dir`` (created if needed). Raises
    OSError."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / FILE_NAME
    path.write_text(json.dumps(build(result, events, scenario), indent=1, allow_nan=False), encoding="utf-8")
    return path


def read(folder: str | Path) -> dict | None:
    """The ``trace.json`` record of a run folder; None when the folder has
    none (an older run). Raises ValueError for a file that is not one
    (:func:`problems`), OSError for one that cannot be read."""
    path = Path(folder) / FILE_NAME
    if not path.is_file():
        return None
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path}: larger than {MAX_BYTES} bytes")
    record = json.loads(path.read_text(encoding="utf-8"))
    found = problems(record)
    if found:
        raise ValueError(f"{path}: {found[0]}")
    return record


def lineage_of(record: dict | None) -> dict[str, SeriesLineage]:
    """The series' lineage of a record (none for None: "not recorded")."""
    if not record:
        return {}
    return {name: SeriesLineage.from_dict(data) for name, data in record.get("lineage", {}).items()}


def traces_of(record: dict | None) -> dict[str, Trace]:
    """Each figure's trace of a record, by the figure's key."""
    if not record:
        return {}
    return {row["key"]: Trace.from_dict(row["trace"]) for row in record.get("figures", []) if row.get("trace")}


def _check(value, schema: dict, where: str, out: list) -> None:
    kinds = schema.get("type")
    if kinds is not None:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        python = {"object": dict, "array": list, "string": str, "null": type(None), "boolean": bool}
        ok = any((kind == "number" and isinstance(value, (int, float)) and not isinstance(value, bool))
                 or (kind == "integer" and isinstance(value, int) and not isinstance(value, bool))
                 or (kind in python and isinstance(value, python[kind])) for kind in kinds)
        if not ok:
            out.append(f"{where}: not {' or '.join(kinds)}")
            return
    if "const" in schema and value != schema["const"]:
        out.append(f"{where}: must be {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, dict):
        for key in schema.get("required", ()):
            if key not in value:
                out.append(f"{where}: no {key!r}")
        for key, item in value.items():
            if key in schema.get("properties", {}):
                _check(item, schema["properties"][key], f"{where}.{key}", out)
            elif isinstance(schema.get("additionalProperties"), dict):
                _check(item, schema["additionalProperties"], f"{where}.{key}", out)
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            _check(item, schema["items"], f"{where}[{index}]", out)


def problems(record) -> list[str]:
    """What in ``record`` does not follow :data:`SCHEMA` (the keywords it
    uses: type, const, enum, required, properties, additionalProperties,
    items); empty when it does."""
    out: list[str] = []
    _check(record, SCHEMA, "trace.json", out)
    return out
