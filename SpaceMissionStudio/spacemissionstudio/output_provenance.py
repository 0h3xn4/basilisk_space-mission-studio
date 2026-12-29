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
"""Provenance inside output files (UX/UI guidelines, "provenance on every
output": tool and Basilisk versions, the input, the settings and the
reference data that produced a result).

The lines come from :meth:`engine.results.RunProvenance.summary_lines`;
the full record goes as JSON. Formats that can carry it inside the file
do (PNG text chunk, SVG ``<metadata>``, CCSDS ``COMMENT``); the others get
a ``.provenance.json`` file beside them.
"""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from datetime import datetime, UTC
from pathlib import Path
from collections.abc import Sequence
from xml.sax.saxutils import escape

from .engine.results import STALE_LINE

PNG_KEYWORD = "SpaceMissionStudio provenance"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_with_provenance(png: bytes, record: dict) -> bytes:
    """``png`` with a ``tEXt`` chunk holding ``record`` as JSON, placed
    right after the header chunk (no re-encoding of the image)."""
    if not png.startswith(_PNG_SIGNATURE):
        raise ValueError("not a PNG image")
    ihdr_length = struct.unpack(">I", png[8:12])[0]
    insert_at = 8 + 12 + ihdr_length  # signature, then IHDR: length, type, data, CRC
    body = PNG_KEYWORD.encode("latin-1") + b"\0" + json.dumps(record, sort_keys=True).encode("ascii", "replace")
    chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body) & 0xFFFFFFFF)
    return png[:insert_at] + chunk + png[insert_at:]


def png_provenance(png: bytes) -> dict:
    """The record :func:`png_with_provenance` stored, or ``{}``."""
    position = 8
    while position + 8 <= len(png):
        length = struct.unpack(">I", png[position:position + 4])[0]
        kind = png[position + 4:position + 8]
        data = png[position + 8:position + 8 + length]
        if kind == b"tEXt" and data.startswith(PNG_KEYWORD.encode("latin-1") + b"\0"):
            return json.loads(data[len(PNG_KEYWORD) + 1:].decode("ascii"))
        position += 12 + length
    return {}


def svg_with_provenance(svg: str, lines: Sequence[str], record: dict) -> str:
    """``svg`` with a ``<metadata>`` element (the summary lines and the JSON
    record) as the first child of its root element."""
    start = svg.find("<svg")
    end = svg.find(">", start)
    if start < 0 or end < 0:
        raise ValueError("not an SVG image")
    metadata = ("<metadata id=\"spacemissionstudio-provenance\">"
                + escape("\n".join(lines)) + "\n" + escape(json.dumps(record, sort_keys=True)) + "</metadata>")
    return svg[:end + 1] + metadata + svg[end + 1:]


def footer_lines(record: dict, scenario_name: str = "", run_name: str = "") -> list[str]:
    """The visible footer of an exported plot image (audit 2026-12 HF-11):
    the provenance a pasted copy keeps, where the PNG text chunk and the SVG
    ``<metadata>`` are lost. Two short lines from a run's provenance
    ``record`` (``RunProvenance.to_dict``): the scenario and its file, the
    run and when it ran (UTC), the tool and Basilisk versions and the first
    8 characters of the scenario's SHA-256. What the record does not hold
    is left out. A run whose scenario differs from the editor's
    (``"scenario_matches_editor": false``, audit HF-05 (b)) gets a first
    line that says so."""
    stale = [STALE_LINE] if record.get("scenario_matches_editor") is False else []
    first = []
    scenario_file = str(record.get("scenario_file") or "")
    if scenario_name or scenario_file:
        first.append(f"{scenario_name} ({scenario_file})" if scenario_name and scenario_file
                     else scenario_name or scenario_file)
    started = _utc_minutes(str(record.get("run_started_utc") or ""))
    if run_name:
        first.append(f"{run_name} ({started})" if started else run_name)
    elif started:
        first.append(f"run {started}")
    second = []
    if record.get("spacemissionstudio_version"):
        second.append(f"SpaceMissionStudio {record['spacemissionstudio_version']}")
    if record.get("basilisk_version"):
        second.append(f"Basilisk {record['basilisk_version']}")
    if record.get("scenario_sha256"):
        second.append(f"scenario {str(record['scenario_sha256'])[:8]}")
    return stale + [" · ".join(part) for part in (first, second) if part]


def _utc_minutes(timestamp: str) -> str:
    """"2030-01-01T06:31:02+00:00" -> "2030-01-01 06:31 UTC" ("" if it does not parse)."""
    try:
        moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if moment.tzinfo is not None:
        moment = moment.astimezone(UTC)
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def scenario_sha256(scenario) -> str:
    """SHA-256 of the scenario as it is run (its canonical JSON); the same
    hash the run provenance records. The scenario's ID (which file it is,
    audit HF-06) is left out: two copies that fly the same have one hash."""
    data = scenario.to_dict()
    data.pop("scenario_id", None)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def scenario_sha256_except_thermal(scenario) -> str:
    """SHA-256 of the scenario as :func:`scenario_sha256` hashes it, with
    each spacecraft's thermal model replaced by whether it has one. The run
    does not read a thermal model, so two scenarios with the same value
    give the same run, and Run › Thermal can solve the thermal model of
    either on the run of the other (thermal review TH-01). Whether a
    spacecraft has a thermal model stays in the hash: only then does a run
    record the Sun's and the central body's positions that the thermal
    analysis needs (engine.series_names._model_analyses_series)."""
    data = scenario.to_dict()
    data.pop("scenario_id", None)
    for spacecraft in data.get("spacecraft", []):
        if spacecraft.get("thermal") is not None:
            spacecraft["thermal"] = True
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def scenario_sha256_except_payloads(scenario) -> str:
    """SHA-256 of the scenario as :func:`scenario_sha256` hashes it, without
    its payloads (``schema.payloads``). The run does not read them, so
    Scenario › Payloads can show an edited payload along a run made before
    the edit (decision PAY-5)."""
    data = scenario.to_dict()
    data.pop("scenario_id", None)
    data.pop("payloads", None)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


def scenario_record(scenario) -> dict:
    """Provenance of an output made from a scenario without a simulation
    run (an OPM export, a budget, a lifetime, a Monte Carlo archive)."""
    from . import __version__, dependencies

    from .engine.value_consequences import value_mark_records
    from .schema.scenario import preset_records

    record = {"spacemissionstudio_version": __version__, "basilisk_version": dependencies.basilisk_version(),
              "qualified_basilisk_version": dependencies.QUALIFIED_BASILISK_VERSION,
              "dependency_versions": dependencies.dependency_versions(),
              "scenario_name": scenario.name, "scenario_sha256": scenario_sha256(scenario),
              "created_utc": datetime.now(UTC).isoformat(timespec="seconds")}
    marks = value_mark_records(scenario) if getattr(scenario, "value_marks", None) else []
    if marks:  # the computed and overridden values (Phase 5b); recorded only when there are some
        record["value_marks"] = marks
    presets = preset_records(scenario) if getattr(scenario, "presets", None) else []
    if presets:  # the spacecraft made from a preset, the same
        record["presets"] = presets
    return record


def scenario_file_record(path) -> dict:
    """The scenario file at ``path`` as the provenance names it: its name,
    the SHA-256 of its bytes (transparency audit, Phase 2b) and what loading
    it changes (``scenario_file_migrations``, Phase 2c:
    ``schema.migrations.migrate``'s changes, empty for a current file).
    Raises ``OSError`` when it cannot be read."""
    from .schema import migrations

    path = Path(path)
    data = path.read_bytes()
    changes: list = []
    try:
        raw = json.loads(data)
        if isinstance(raw, dict):
            migrations.migrate(raw, changes)
    except Exception:  # noqa: BLE001 -- the load reports a file it cannot read; the record of it is then empty
        changes = []
    return {"scenario_file": path.name, "scenario_file_sha256": hashlib.sha256(data).hexdigest(),
            "scenario_file_migrations": changes}


def scenario_lines(scenario) -> list[str]:
    """Short ASCII lines of :func:`scenario_record`."""
    record = scenario_record(scenario)
    lines = [f"SpaceMissionStudio {record['spacemissionstudio_version']}, Basilisk {record['basilisk_version']}",
             f"Scenario SHA-256 {record['scenario_sha256']}", f"Made {record['created_utc']}"]
    return [line.encode("ascii", "replace").decode("ascii") for line in lines]


def write_sidecar(output: Path, record: dict) -> Path:
    """``<output>.provenance.json`` beside a file whose format has no room for it."""
    sidecar = Path(f"{output}.provenance.json")
    sidecar.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return sidecar
