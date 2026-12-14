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
"""A child process that has sent its result ends by itself (audit CQ-13).

The pipeline build and the reference-data read ended their child right
after its result arrived. The child was then stopped before its exit
handlers ran, so coverage never saved what the child ran
(``gui/pipeline_process.py`` measured 53 %, the child's whole body
unmeasured). Each fake child here sends its result, then writes a file a
moment later, as an exit handler would: the file is there only when the
child was let end by itself."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from spacemissionstudio.gui import pipeline_process, reference_data_process

_LATE_S = 0.3  # [s] how long after its result the fake child writes its file


def _pipeline_child(scenario_dict: dict, marker: str, results) -> None:
    """``pipeline_process._child`` stand-in: the result, then the file."""
    results.put(("ok", {"modules": []}))
    time.sleep(_LATE_S)
    Path(marker).write_text("ended by itself", encoding="utf-8")


def _inventory_child(result_queue, marker: str) -> None:
    """``reference_data_process._child`` stand-in: the result, then the
    file."""
    result_queue.put(([], "test"))
    time.sleep(_LATE_S)
    Path(marker).write_text("ended by itself", encoding="utf-8")


class _Scenario:
    def to_dict(self) -> dict:
        return {}


def test_the_pipeline_child_ends_by_itself_after_its_result(tmp_path, monkeypatch):
    """``build_record`` returns the child's record and lets the child end
    by itself; it is not ended at once."""
    marker = tmp_path / "ended.txt"
    monkeypatch.setattr(pipeline_process, "_child", _pipeline_child)
    assert pipeline_process.build_record(_Scenario(), model_base_dir=str(marker)) == {"modules": []}
    assert marker.read_text(encoding="utf-8") == "ended by itself"


def test_a_cancelled_pipeline_build_still_ends_its_child_at_once(tmp_path, monkeypatch):
    """Cancel does not wait for the child: it is ended at once, before it
    writes its file."""
    marker = tmp_path / "ended.txt"

    monkeypatch.setattr(pipeline_process, "_child", _sleeping_child)
    start = time.monotonic()
    with pytest.raises(pipeline_process.PipelineBuildCancelled):
        pipeline_process.build_record(_Scenario(), model_base_dir=str(marker), should_cancel=lambda: True)
    assert time.monotonic() - start < 5.0  # [s] the 30 s child was not waited for
    assert not marker.exists()


def _sleeping_child(scenario_dict: dict, marker: str, results) -> None:
    """A child that never sends a result."""
    time.sleep(30.0)
    Path(marker).write_text("ended by itself", encoding="utf-8")


def test_the_reference_data_child_ends_by_itself_after_its_result(tmp_path, monkeypatch):
    """``InventoryReader.read`` returns the child's result and lets the
    child end by itself."""
    marker = tmp_path / "ended.txt"
    reader = reference_data_process.InventoryReader()
    real_process = reader._context.Process

    def process(target, name, args, daemon):  # the fake child, given the file to write
        return real_process(target=_inventory_child, name=name, args=(*args, str(marker)), daemon=daemon)

    monkeypatch.setattr(reader._context, "Process", process)
    assert reader.read() == ([], "test")
    assert marker.read_text(encoding="utf-8") == "ended by itself"
