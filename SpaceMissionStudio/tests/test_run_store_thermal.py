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
"""Thermal solves stored with their run (thermal coherence review S6,
decisions KS-01 to KS-07): the run store's ``thermal/`` folder, written
and read per spacecraft, kept when a run is saved again, and absent from
a run without one. No Basilisk."""

from datetime import datetime

import numpy as np
import pytest

from spacemissionstudio.engine import run_store
from spacemissionstudio.engine.results import ResultSet, RunProvenance, TimeSeries
from spacemissionstudio.thermal import saved_solves

_T = np.arange(0.0, 600.0, 60.0)  # [s]
_WHEN = datetime(2026, 12, 25, 6, 0, 0)


def _run(root):
    result = ResultSet("demo", provenance=RunProvenance("test", "2.12.0", "2026-12-25T06:00:00+00:00", "rk4", 1.0))
    result.add(TimeSeries("sat.position_N", _T, ("x", "y", "z"), np.column_stack([_T, _T, -_T]), "m"))
    return run_store.save(root, 3, {"name": "demo"}, result, "2030-01-01T00:00:00", _WHEN)


_ARRAYS = {"c0_time_s": _T, "c0_temperature_k": np.full((_T.size, 2), 290.0), "c0_heater_on": np.zeros((_T.size, 1), bool),
           "c0_pipe_on": np.zeros((_T.size, 0), bool)}


def test_a_stored_solve_reads_back_per_spacecraft(tmp_path):
    """A solve stored for "sat/1" (any name) reads back with its arrays;
    another spacecraft has none, and the run lists which have one."""
    saved = _run(tmp_path)
    assert run_store.load_thermal(tmp_path, saved.run_id, "sat/1") is None
    run_store.save_thermal(tmp_path, saved.run_id, "sat/1", {"format": 1, "cases": [{"name": "hot"}]}, _ARRAYS)
    record, arrays = run_store.load_thermal(tmp_path, saved.run_id, "sat/1")
    assert record == {"format": 1, "cases": [{"name": "hot"}], "spacecraft": "sat/1"}
    assert set(arrays) == set(_ARRAYS) and np.array_equal(arrays["c0_temperature_k"], _ARRAYS["c0_temperature_k"])
    assert arrays["c0_heater_on"].dtype == bool
    assert run_store.load_thermal(tmp_path, saved.run_id, "other") is None
    assert run_store.thermal_spacecraft(tmp_path, saved.run_id) == ["sat/1"]
    assert not list((tmp_path / saved.run_id / "thermal").glob(".*partial"))


def test_a_run_saved_again_keeps_its_stored_solve_and_an_index_ignores_it(tmp_path):
    """Saving the run again (the same number and time) keeps the stored
    solve; the store's index reads the run as before."""
    saved = _run(tmp_path)
    run_store.save_thermal(tmp_path, saved.run_id, "sat", {"format": 1}, _ARRAYS)
    _run(tmp_path)
    assert run_store.load_thermal(tmp_path, saved.run_id, "sat") is not None
    (index,) = run_store.load_index(tmp_path)
    assert index.run_id == saved.run_id


def test_a_stored_solve_held_for_a_moment_by_another_process_still_reads(tmp_path, monkeypatch):
    """On Windows a virus scanner can hold a file just renamed into place,
    and opening it fails for a moment. The solve then reads once the file
    is free; a file that stays refused raises as before (STORE-1)."""
    from pathlib import Path

    saved = _run(tmp_path)
    run_store.save_thermal(tmp_path, saved.run_id, "sat", {"format": 1}, _ARRAYS)
    monkeypatch.setattr(run_store, "_SHARING_RETRY", True)  # as on Windows
    monkeypatch.setattr(run_store, "_SHARING_PAUSE_S", 0.0)
    read_text, refusals = Path.read_text, []

    def held(self, *args, **kwargs):
        if self.suffix == ".json" and self.parent.name == "thermal" and len(refusals) < 2:
            refusals.append(self)
            raise PermissionError(13, "Permission denied", str(self))
        return read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", held)
    record, arrays = run_store.load_thermal(tmp_path, saved.run_id, "sat")
    assert len(refusals) == 2 and record["format"] == 1 and set(arrays) == set(_ARRAYS)
    monkeypatch.setattr(run_store, "_SHARING_TRIES", 2)  # refused every time: as before
    refusals.clear()
    with pytest.raises(run_store.RunStoreError, match="does not read: .*Permission denied"):
        run_store.load_thermal(tmp_path, saved.run_id, "sat")


def test_storing_with_a_run_that_is_not_there_is_refused(tmp_path):
    """A run id this store did not write, or a run deleted, is refused."""
    with pytest.raises(run_store.RunStoreError, match="not a run of this store"):
        run_store.save_thermal(tmp_path, "../elsewhere", "sat", {}, {})
    with pytest.raises(run_store.RunStoreError, match="no such saved run"):
        run_store.save_thermal(tmp_path, "run-0009-20261225T060000", "sat", {}, {})


def test_a_stored_solve_that_does_not_read_is_refused_whole(tmp_path):
    """A truncated array file raises; it is never read in part."""
    saved = _run(tmp_path)
    run_store.save_thermal(tmp_path, saved.run_id, "sat", {"format": 1}, _ARRAYS)
    (data,) = (tmp_path / saved.run_id / "thermal").glob("*.npz")
    data.write_bytes(data.read_bytes()[:40])
    with pytest.raises(run_store.RunStoreError, match="does not read"):
        run_store.load_thermal(tmp_path, saved.run_id, "sat")


def test_a_stored_solve_says_why_it_is_out_of_date():
    """Another version, a scenario changed since, or a solve on another
    scenario than the run's are named; a matching solve has no reason."""
    record = {"app_version": saved_solves.__version__, "solved_sha256": "a" * 64, "solved_edited": False}
    assert saved_solves.out_of_date(record, "a" * 64, "a" * 64) == []
    assert saved_solves.out_of_date(record, "a" * 64, "b" * 64) == ["the scenario changed after this solve"]
    assert saved_solves.out_of_date(record, "c" * 64, None) == ["it was solved on another scenario than the run's"]
    edited = dict(record, solved_edited=True)
    assert saved_solves.out_of_date(edited, "c" * 64, None) == []
    older = dict(record, app_version="2.29.0")
    assert saved_solves.out_of_date(older, None, None)[0].startswith("it was solved by SpaceMissionStudio 2.29.0")


def test_a_stored_solve_of_another_format_is_refused():
    """A record of a format this version does not read is refused before
    anything is prepared."""
    with pytest.raises(saved_solves.StoredSolveError, match="format 2"):
        saved_solves.replay({"format": 2}, {}, None, "sat")
