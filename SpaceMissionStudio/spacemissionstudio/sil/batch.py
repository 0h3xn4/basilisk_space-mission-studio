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

"""External flight software in the loop of a Monte Carlo batch (FSW review
slice SW-24).

``engine.monte_carlo`` builds a case, sets its drawn values and flies it,
in one of its worker processes. With a :class:`BatchFlightSoftware`, the
case's simulation has the bridges of a SIL run (:class:`.runner.SilLoop`),
and the programs start for that case and end with it. The programs keep
the nominal configuration they were built with, as on a real spacecraft:
only the simulated world is drawn.

A case's outcomes gain those of the loop, per spacecraft: the largest
residual, the dropped steps, the value of each requirement criterion of
``firmware.sil`` and how many of them failed. A case whose program fails
is a failed case; ``run<N>.flight-software.txt`` says why.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

from ..hashing import file_sha256
from .contract import SilError
from .process import check_binary
from .runner import SilLoop, SilOptions, SilRunError

FAILED_CRITERIA = "sil_failed_criteria"  # an outcome's name, after "<spacecraft>."


def failure_file(archive_dir: str | Path, case: int) -> Path:
    return Path(archive_dir) / f"run{case}.flight-software.txt"


@dataclass(frozen=True)
class BatchFlightSoftware:
    """The programs every case of a batch flies: ``options`` as
    ``run_sil``'s, the first program for ``spacecraft``. Made by
    :func:`for_batch`; it goes to the batch's worker processes."""

    spacecraft: str
    options: SilOptions
    archive_dir: str

    def record(self) -> list[dict]:
        """For the batch's provenance (``monte_carlo_case.FLIGHT_SOFTWARE_KEY``)."""
        first = {"spacecraft": self.spacecraft, "binary": self.options.binary,
                 "binary_sha256": self.options.expected_sha256}
        return [first, *({"spacecraft": o.spacecraft, "binary": o.binary, "binary_sha256": o.expected_sha256}
                         for o in self.options.others)]

    def case(self, scenario, index: int) -> CaseFlight:
        return CaseFlight(SilLoop(scenario, self.spacecraft, self.options), scenario,
                          failure_file(self.archive_dir, index))


def for_batch(spacecraft: str, options: SilOptions, archive_dir: str | Path) -> BatchFlightSoftware:
    """``options`` for a batch: each program's SHA-256 is fixed now, so a
    program replaced during the batch fails the cases after it rather than
    mixing two programs in one batch. :class:`.contract.SilError` for what
    a batch cannot do."""
    if options.debugging or options.pace:
        raise SilError("a Monte Carlo batch flies the program as fast as it answers: turn off debug mode, the "
                       "wrapper and the pace")
    others = tuple(replace(o, binary=str(check_binary(o.binary)),
                           expected_sha256=o.expected_sha256 or file_sha256(check_binary(o.binary)))
                   for o in options.others)
    binary = check_binary(options.binary)
    fixed = replace(options, binary=str(binary), expected_sha256=options.expected_sha256 or file_sha256(binary),
                    others=others, trace_dir=None, log_path=None, test_files=(), telemetry=None)
    return BatchFlightSoftware(spacecraft, fixed, str(archive_dir))


class CaseFlight:
    """One case of the batch, in the steps of ``engine.monte_carlo``."""

    def __init__(self, loop: SilLoop, scenario, failure_path: Path):
        self.loop, self.scenario, self.failure_path = loop, scenario, failure_path
        self.service, self.built = loop.service, loop.built

    def fly(self, service) -> tuple:
        """(the ``ResultSet``, the loop's outcomes, their units)."""
        from ..fil.sil_checks import apply

        try:
            result, report = self.loop.fly(service)
        except SilRunError as exc:
            self._keep_failure(exc)
            raise
        values, units = {}, {}
        for flown in (report, *report.others):
            apply(flown, self.scenario, result)
            for name, value, unit in outcomes(flown):
                values[f"{flown.spacecraft}.{name}"] = value
                units[f"{flown.spacecraft}.{name}"] = unit
        return result, values, units

    def _keep_failure(self, exc: SilRunError) -> None:
        reports = [exc.report, *exc.report.others] if exc.report is not None else []
        text = [str(exc), ""]
        for report in reports:
            text += [f"--- the last output of {report.spacecraft}'s program ---", report.log_tail.rstrip(), ""]
        try:
            self.failure_path.write_text("\n".join(text), encoding="utf-8")
        except OSError:  # the case fails with its own reason, which the batch logs
            pass
        if exc.failure is not None and exc.failure.log_path:
            _remove_kept_log(exc.failure.log_path)


def _remove_kept_log(path: str) -> None:
    """A failed run keeps its program's whole output in a temporary folder.
    A batch could leave one per case, so only the end of it is kept."""
    import shutil

    folder = Path(path).parent
    if folder.name.startswith("sms-sil-log-"):
        shutil.rmtree(folder, ignore_errors=True)


def outcomes(report) -> list[tuple[str, float, str]]:
    """``(name, value, unit)`` of what a case's report gives the batch; a
    criterion without a value has none, and counts as failed."""
    found = [("sil_largest_residual", float(report.max_abs_error), "-"),
             ("sil_dropped_steps", float(report.dropped_steps), "-")]
    if not report.criteria:
        return found
    rows = report.criteria.get("rows", [])
    names: dict[str, int] = {}
    for row in rows:
        name = f"sil_{row['metric']}_{row['signal']}"
        names[name] = names.get(name, 0) + 1
        if names[name] > 1:
            name = f"{name}_{names[name]}"
        if row["value"] is not None and math.isfinite(row["value"]):
            found.append((name, float(row["value"]), row["unit"] or "-"))
    failed = sum(1 for row in rows if row["verdict"] != "passed") or int(report.criteria.get("verdict") != "passed")
    found.append((FAILED_CRITERIA, float(failed), "-"))
    return found


def criteria_line(batch) -> tuple[str, int]:
    """(in how many cases every flight-software criterion passed, as a
    line; the number of cases where one failed); ("", 0) for a batch
    without criteria."""
    judged = [[value for key, value in row.items() if key.endswith(f".{FAILED_CRITERIA}")] for row in batch.outcomes]
    judged = [values for values in judged if values]
    if not judged:
        return "", 0
    failed = sum(1 for values in judged if any(values))
    return f"flight-software criteria: all passed in {len(judged) - failed} of {len(judged)} finished run(s)", failed
