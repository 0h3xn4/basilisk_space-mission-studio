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

"""``trace.json`` in a run folder (``engine/trace_export.py``, slice
TR-R1a-23, ICD section 5.3.3.11): written by ``run --out-dir``, the
reproduction bundle and the run store, valid against its schema, and read
back; an older folder without it reads as "not recorded"."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import trace_export
from spacemissionstudio.engine.results import ResultSet, RunProvenance, TimeSeries

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_T = np.arange(0.0, 600.0, 60.0)  # [s]


def _result() -> ResultSet:
    result = ResultSet("demo", provenance=RunProvenance("test", "2.12.0", "2026-10-13T12:00:00+00:00", "rk4", 1.0))
    radius = 6778.0e3  # [m]
    angle = _T / 5553.6 * 2.0 * np.pi  # [rad] about one orbit in 5554 s
    result.add(TimeSeries("sat-1.position_N", _T, ("x", "y", "z"),
                          np.column_stack([radius * np.cos(angle), radius * np.sin(angle), 0.0 * _T]), "m"))
    result.add(TimeSeries("sat-1.eclipse.illumination_factor", _T, ("illumination_factor",), np.ones(_T.size)))
    return result


def test_a_record_follows_its_schema_and_holds_the_lineage():
    """A record built from a result follows :data:`trace_export.SCHEMA`:
    format 1, the figures with their traces, every series' lineage by its
    name, and the catalogue entries that the traces name."""
    record = trace_export.build(_result())
    assert trace_export.problems(record) == []
    assert record["trace_format"] == 1
    assert set(record["lineage"]) == {"sat-1.position_N", "sat-1.eclipse.illumination_factor"}
    named = {row["trace"]["equation_id"] for row in record["figures"] if row["trace"]} - {""}
    assert named <= set(record["equations"])
    json.dumps(record, allow_nan=False)  # JSON as written: no NaN


def test_problems_name_what_does_not_follow_the_schema():
    """A wrong format, a missing key and a wrong type are each named."""
    record = trace_export.build(_result())
    assert trace_export.problems(dict(record, trace_format=2)) == ["trace.json.trace_format: must be 1"]
    assert trace_export.problems({k: v for k, v in record.items() if k != "lineage"}) == ["trace.json: no 'lineage'"]
    assert trace_export.problems(dict(record, figures={})) == ["trace.json.figures: not array"]


def test_written_and_read_back_and_an_older_folder_has_none(tmp_path):
    """:func:`write` then :func:`read` give the same record, the lineage and
    the figures' traces back as objects; a folder without the file gives
    None, and its lineage is empty ("not recorded")."""
    result = _result()
    path = trace_export.write(tmp_path / "run", result)
    record = trace_export.read(path.parent)
    assert record == json.loads(json.dumps(trace_export.build(result)))
    lineage = trace_export.lineage_of(record)
    assert lineage["sat-1.position_N"].producer == "basilisk_message"
    traces = trace_export.traces_of(record)
    assert all(trace.to_dict() == row["trace"] for row in record["figures"] if row["trace"]
               for trace in [traces[row["key"]]])
    assert trace_export.read(tmp_path) is None and trace_export.lineage_of(None) == {}
    path.write_text(json.dumps({"trace_format": 9}), encoding="utf-8")
    with pytest.raises(ValueError, match="no .figures."):
        trace_export.read(path.parent)


def test_the_run_store_keeps_the_lineage_and_reads_an_older_run(tmp_path):
    """A saved run's folder holds trace.json and its lineage reads back; a
    run saved before trace.json loads with no recorded lineage."""
    from spacemissionstudio.engine import run_store

    when = datetime(2026, 12, 7, 12, 0, 0)
    saved = run_store.save(tmp_path, 1, {"name": "demo"}, _result(), "2030-01-01T00:00:00", when)
    folder = tmp_path / saved.run_id
    assert (folder / trace_export.FILE_NAME).is_file()
    back = run_store.load_result(tmp_path, saved)
    assert set(back.lineage) == {"sat-1.position_N", "sat-1.eclipse.illumination_factor"}
    (folder / trace_export.FILE_NAME).unlink()
    assert run_store.load_result(tmp_path, saved).lineage == {}


def test_the_reproduction_bundle_holds_trace_json(tmp_path):
    """A bundle exported from a run in memory (the app's) has trace.json, as
    ``run --out-dir`` does."""
    from spacemissionstudio import reproduction
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("01_*.json")))
    reproduction.export_bundle(tmp_path / "bundle", scenario, _result())
    assert trace_export.problems(trace_export.read(tmp_path / "bundle")) == []


@pytest.mark.requires_basilisk
def test_run_out_dir_writes_trace_json_for_template_01(tmp_path, capsys):
    """``spacemissionstudio run --out-dir`` writes trace.json beside
    provenance.json: valid against its schema, with the headline figures'
    traces, the lineage of every series it wrote a CSV for, and read back."""
    from spacemissionstudio import cli

    out = tmp_path / "out"
    assert cli.main(["run", str(next(_TEMPLATES.glob("01_*.json"))), "--out-dir", str(out)]) == 0
    assert "traces and lineage:" in capsys.readouterr().out
    record = trace_export.read(out)
    assert record is not None and trace_export.problems(record) == []
    assert record["figures"] and all(row["trace"] for row in record["figures"])
    written = {path.stem for path in out.glob("*.csv")} - {"events", "command_summary"}
    assert written and written <= set(record["lineage"])
    assert set(trace_export.traces_of(record)) == {row["key"] for row in record["figures"]}
