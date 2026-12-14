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

"""One writer of a run folder (audit 2026-12 CQ-05).

``spacemissionstudio run --out-dir`` and the app's Results › Export ›
Reproduction bundle wrote a run folder with two functions, and the two had
drifted: the app's bundle lacked ``command_summary.csv`` and
``pipeline.json``. Both now call :func:`write_run_folder`, which writes the
files every run folder holds:

- one CSV per series and ``provenance.json`` (``ResultSet.export_csv``);
- the scenario as run (``scenario_as_run.json``);
- ``events.csv``, when the run has events;
- ``trace.json`` (how each headline number was computed, TR-R1a-23);
- ``pipeline.json``, when the run has a connection graph (TR-R2-12);
- ``command_summary.csv``, when a Mission Sequence reported values.

What only the command line writes (CCSDS OEMs, the calculation report)
stays in ``cli.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

SCENARIO_AS_RUN = "scenario_as_run.json"


@dataclass
class RunFolder:
    """The files :func:`write_run_folder` wrote."""

    series: dict[str, Path]  # ResultSet.export_csv's {series name: path}, "provenance" included
    scenario_as_run: Path
    trace: Path
    events: list = field(default_factory=list)  # engine.events.extract_events of the run
    events_csv: Path | None = None
    pipeline: Path | None = None
    command_summary: Path | None = None

    @property
    def written(self) -> set[str]:
        """The names of every file written."""
        paths = [*self.series.values(), self.scenario_as_run, self.trace, self.events_csv, self.pipeline,
                 self.command_summary]
        return {Path(path).name for path in paths if path is not None}


def write_run_folder(out_dir, scenario, result, command_summary=None, *, epoch_utc: str | None = None,
                     progress=None) -> RunFolder:
    """Write the files of a run folder (see the module docstring) into
    ``out_dir``. ``epoch_utc`` is the epoch of ``events.csv`` (default: the
    scenario's); ``progress`` goes to ``ResultSet.export_csv``. Raises
    OSError, or ValueError for a path that ``results.output_path`` refuses."""
    from ..schema.scenario import scenario_text
    from . import events, pipeline_export, trace_export
    from .results import output_path

    out_dir = Path(out_dir)
    series = result.export_csv(out_dir, progress=progress)
    as_run = output_path(out_dir, SCENARIO_AS_RUN)
    as_run.write_text(scenario_text(scenario), encoding="utf-8")
    found = events.extract_events(result)
    events_csv = None
    if found:
        events_csv = Path(events.write_csv(found, out_dir / "events.csv", epoch_utc or scenario.epoch_utc))
    trace = trace_export.write(out_dir, result, found, scenario)
    pipeline = pipeline_export.write(out_dir, result.pipeline) if getattr(result, "pipeline", None) else None
    summary = None
    if command_summary is not None and command_summary.reports:
        summary = Path(command_summary.export_csv(out_dir / "command_summary.csv"))
    return RunFolder(series=series, scenario_as_run=as_run, trace=trace, events=found, events_csv=events_csv,
                     pipeline=pipeline, command_summary=summary)
