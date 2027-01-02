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
"""A Python test API for SIL runs (FSW review slice SW-13).

:func:`run_until` runs a scenario with a flight-software program in the
loop, up to a time, and gives a :class:`SilRun`. Its checks read the
run's signals:

* :meth:`SilRun.assert_signal`: a condition holds at every sample of a
  window (``mode="always"``), at some sample (``"eventually"``) or at
  the last (``"final"``);
* :meth:`SilRun.await_signal`: the first time a condition holds, within
  a time.

A test file is a Python file with functions ``test_<name>(sil)``. ``sil
--tests FILE`` runs the scenario once and calls each with the run;
:func:`run_test_files` gives one :class:`..junit.TestCase` per function.
For pytest, ``spacemissionstudio.sil.pytest_plugin`` gives the fixture
``sil_run``.

* :meth:`SilRun.await_event`: the first time the program reported an
  event (slice SW-19), within a time; :meth:`SilRun.assert_no_event`: it
  reported none.

The signals are those of the scenario's requirement criteria
(``pointing_error_deg``, ``rate_error_deg_s``, ...), every result
series column as ``result:<series>.<column>`` without the spacecraft's
name (``result:rw_speeds.wheel_0``), and every sampled residual as
``residual:<signal>``.
"""
from __future__ import annotations

import copy
import importlib.util
import math
import time
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..schema import firmware as firmware_schema
from .contract import SEVERITIES

COMPARATORS = {"<=": np.less_equal, "<": np.less, ">=": np.greater_equal, ">": np.greater, "==": np.equal}
MODES = ("always", "eventually", "final")


class SignalError(AssertionError):
    """A check on a signal did not hold (an AssertionError, so pytest and
    the test runner count it as a failure)."""


@dataclass
class SilRun:
    """One SIL run and its signals by name (each ``(time_s, values)``)."""

    scenario: object
    spacecraft: str
    result: object  # engine ResultSet
    report: object  # sil.report.SilReport
    signals: dict[str, tuple[np.ndarray, np.ndarray]] = field(default_factory=dict)

    def names(self) -> list[str]:
        return sorted(self.signals)

    def signal(self, name: str) -> tuple[np.ndarray, np.ndarray]:
        """``(time_s, values)`` of the signal ``name``."""
        if name not in self.signals:
            close = [n for n in self.signals if name.split(":")[-1] in n][:5]
            raise SignalError(f"no signal {name!r}" + (f"; did you mean {', '.join(close)}?" if close else
                                                       f"; there are {len(self.signals)}, see SilRun.names()"))
        return self.signals[name]

    def _window(self, name: str, after_s: float | None, before_s: float | None):
        t, y = self.signal(name)
        keep = np.ones(t.size, dtype=bool)
        if after_s is not None:
            keep &= t >= after_s
        if before_s is not None:
            keep &= t <= before_s
        if not keep.any():
            raise SignalError(f"{name} has no sample in the window ({after_s} to {before_s} s)")
        return t[keep], y[keep]

    def assert_signal(self, name: str, comparator: str, limit: float, *, after_s: float | None = None,
                      before_s: float | None = None, mode: str = "always") -> None:
        """Checks ``name comparator limit`` over the window, in ``mode``;
        raises :class:`SignalError` with the worst sample when it does not
        hold."""
        if comparator not in COMPARATORS or mode not in MODES:
            raise ValueError(f"comparator must be one of {', '.join(COMPARATORS)} and mode one of "
                             f"{', '.join(MODES)}")
        t, y = self._window(name, after_s, before_s)
        holds = COMPARATORS[comparator](y, limit)
        ok = {"always": holds.all(), "eventually": holds.any(), "final": bool(holds[-1])}[mode]
        if ok:
            return
        if mode == "final":
            raise SignalError(f"{name} {comparator} {limit:g} at the end: {y[-1]:.6g} at t = {t[-1]:.6g} s")
        k = int(np.argmax(np.abs(y - limit))) if mode == "eventually" else int(np.flatnonzero(~holds)[0])
        what = "never held; farthest" if mode == "eventually" else "first broken"
        raise SignalError(f"{name} {comparator} {limit:g} ({mode}) {what} at t = {t[k]:.6g} s: {y[k]:.6g}")

    def await_signal(self, name: str, comparator: str, limit: float, *, after_s: float | None = None,
                     within_s: float | None = None) -> float:
        """The first time [s] at which ``name comparator limit`` holds, from
        ``after_s`` on; :class:`SignalError` when it does not within
        ``within_s`` seconds of that (or of the run's start)."""
        if comparator not in COMPARATORS:
            raise ValueError(f"comparator must be one of {', '.join(COMPARATORS)}")
        t, y = self.signal(name)
        start = after_s if after_s is not None else float(t[0])
        end = start + within_s if within_s is not None else None
        t, y = self._window(name, start, end)
        hit = np.flatnonzero(COMPARATORS[comparator](y, limit))
        if not hit.size:
            span = f"within {within_s:g} s" if within_s is not None else "by the end of the run"
            raise SignalError(f"{name} did not reach {comparator} {limit:g} {span} (from t = {start:g} s; last "
                              f"{y[-1]:.6g})")
        return float(t[hit[0]])

    def other(self, spacecraft: str) -> SilRun:
        """The same run seen from another spacecraft whose program flew in
        it (slice SW-25)."""
        report = next((r for r in self.report.others if r.spacecraft == spacecraft), None)
        if report is None:
            raise ValueError(f"no program flew {spacecraft} in this run")
        return sil_run(self.scenario, spacecraft, self.result, report)

    def _events(self, name: str | None, severity: str | None, after_s: float | None, before_s: float | None) -> list:
        levels = {s: k for k, s in enumerate(SEVERITIES)}
        if severity is not None and severity not in levels:
            raise ValueError(f"severity must be one of {', '.join(SEVERITIES)}")
        return [e for e in self.report.events if (name is None or e["name"] == name)
                and (severity is None or levels[e["severity"]] >= levels[severity])
                and (after_s is None or e["time_s"] >= after_s) and (before_s is None or e["time_s"] <= before_s)]

    def await_event(self, name: str, *, after_s: float | None = None, within_s: float | None = None) -> float:
        """The first time [s] at which the program reported the event
        ``name``, from ``after_s`` on; :class:`SignalError` when it did not
        within ``within_s`` seconds of that (or of the run's start)."""
        start = after_s if after_s is not None else 0.0
        found = self._events(name, None, start, start + within_s if within_s is not None else None)
        if not found:
            span = f"within {within_s:g} s" if within_s is not None else "by the end of the run"
            there = sorted({e["name"] for e in self.report.events})
            raise SignalError(f"no event {name} {span} (from t = {start:g} s); the program reported "
                              f"{', '.join(there[:8]) or 'none'}")
        return float(found[0]["time_s"])

    def assert_no_event(self, name: str | None = None, *, severity: str | None = None, after_s: float | None = None,
                        before_s: float | None = None) -> None:
        """No event ``name`` (None: any), of ``severity`` or worse, in the
        window; :class:`SignalError` names the first one."""
        found = self._events(name, severity, after_s, before_s)
        if found:
            first = found[0]
            raise SignalError(f"event {first['severity']} {first['name']} at t = {first['time_s']:.6g} s"
                              + (f": {first['text']}" if first["text"] else "")
                              + (f" (and {len(found) - 1} more)" if len(found) > 1 else ""))


def _signals(scenario, spacecraft: str, result, report) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    from ..fil.sil_checks import series

    signals = {}
    judged = series(result, report, scenario, spacecraft) or {}
    for name, values in judged.items():
        if name != "time_s":
            signals[name] = (judged["time_s"], np.asarray(values, dtype=float))
    prefix = f"{spacecraft}."
    for name, ts in (result.series.items() if result is not None else ()):
        if not name.startswith(prefix):
            continue
        data = np.asarray(ts.data, dtype=float)
        for k, column in enumerate(ts.columns):
            signals[f"result:{name[len(prefix):]}.{column}"] = (np.asarray(ts.time_s, dtype=float), data[:, k])
    times = np.asarray(report.sample_times_s, dtype=float)
    for name, values in report.residuals.items():
        signals[f"residual:{name}"] = (times, np.asarray(values, dtype=float))
    return signals


def sil_run(scenario, spacecraft: str, result, report) -> SilRun:
    """A :class:`SilRun` of a run already made (``run_sil``'s answer)."""
    return SilRun(scenario, spacecraft, result, report, _signals(scenario, spacecraft, result, report))


def run_until(scenario, spacecraft: str, binary: str | Path, until_s: float | None = None, options=None,
              model_base_dir: str | None = None) -> SilRun:
    """Runs ``scenario`` (a Scenario, or a scenario file's path) with the
    program ``binary`` in the loop up to ``until_s`` seconds (None: its
    whole duration), and returns the :class:`SilRun`. ``options`` are
    :class:`.runner.SilOptions` (their binary is replaced)."""
    from dataclasses import replace

    from ..schema import load_scenario
    from .runner import SilOptions, run_sil

    if isinstance(scenario, (str, Path)):
        model_base_dir = model_base_dir or str(Path(scenario).resolve().parent)
        scenario = load_scenario(scenario)
    if until_s is not None:
        if not (math.isfinite(until_s) and until_s > 0.0):
            raise ValueError("until_s must be a time above 0 s")
        scenario = copy.deepcopy(scenario)
        scenario.sim_settings.duration_days = min(scenario.sim_settings.duration_days, until_s / 86400.0)
        firmware_schema.cut_to_duration(scenario)
    options = replace(options, binary=str(binary)) if options is not None else SilOptions(str(binary))
    result, report = run_sil(scenario, spacecraft, options, model_base_dir)
    return sil_run(scenario, spacecraft, result, report)


def collect(path: str | Path) -> list[tuple[str, Callable]]:
    """The test functions of the file ``path``: ``test_<name>(sil)``, in
    the order of the file. Importing the file runs its code."""
    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"sms_sil_tests_{abs(hash(str(path.resolve())))}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"{path} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tests = [(name, item) for name, item in vars(module).items() if name.startswith("test") and callable(item)]
    return sorted(tests, key=lambda pair: getattr(getattr(pair[1], "__code__", None), "co_firstlineno", 0))


def run_test_files(files: Sequence[str | Path], run: SilRun) -> list:
    """Each test function of ``files`` called with ``run``: one
    :class:`..junit.TestCase` each. A file that cannot load is one error."""
    from ..junit import TestCase

    cases = []
    for path in files:
        group = Path(path).stem
        try:
            tests = collect(path)
        except Exception as exc:  # noqa: BLE001 -- the user's file: its error is the case's
            cases.append(TestCase("(loading the file)", group, error=f"{type(exc).__name__}: {exc}\n"
                                  + traceback.format_exc(limit=-3)))
            continue
        for name, test in tests:
            started = time.perf_counter()
            case = TestCase(name, group)
            try:
                test(run)
            except AssertionError as exc:
                case.failure = str(exc) or "assertion failed"
                case.output = traceback.format_exc(limit=-3)
            except Exception as exc:  # noqa: BLE001 -- as above
                case.error = f"{type(exc).__name__}: {exc}"
                case.output = traceback.format_exc(limit=-3)
            case.time_s = time.perf_counter() - started
            cases.append(case)
    return cases


def check_rows(cases) -> list[dict]:
    """The test cases of :func:`run_test_files` as the rows of
    ``SilReport.checks``: ``file``, ``name``, ``verdict`` (``passed``,
    ``failed`` or ``error``) and ``message``."""
    rows = []
    for case in cases:
        verdict = "error" if case.error is not None else "failed" if case.failure is not None else "passed"
        message = case.error if case.error is not None else case.failure or ""
        rows.append({"file": case.classname, "name": case.name, "verdict": verdict, "message": message})
    return rows


def criteria_cases(report) -> list:
    """The report's requirement criteria (slice SW-11) as test cases."""
    from ..junit import TestCase

    criteria = report.criteria or {}
    group = f"criteria.{criteria.get('requirement') or report.spacecraft}"
    cases = [TestCase(f"{r['metric']}({r['signal']}) {r['comparator']} {r['limit']:g}", group,
                      failure=None if r["verdict"] == "passed" else
                      f"{r['verdict']}: value {r['value']}" + (f" ({r['note']})" if r["note"] else ""))
             for r in criteria.get("rows", [])]
    if criteria.get("error"):
        cases.append(TestCase("criteria", group, error=criteria["error"]))
    return cases
