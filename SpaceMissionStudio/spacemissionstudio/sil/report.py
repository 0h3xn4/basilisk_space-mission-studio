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

"""What a SIL run measured: per-signal residuals against the simulation's
own flight-software modules, timing and dropped steps. Basilisk-free:
:class:`Comparator` reads payload bytes with the layouts the export
records (:func:`..fsw_export.model.leaves`)."""

from __future__ import annotations

import csv
import json
import math
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from collections.abc import Sequence

import numpy as np

from ..fsw_export.model import leaves
from .commands import report_lines as command_lines
from .contract import PortSpec, SilError

MAX_SAMPLES = 5000  # residual time-series samples kept per signal


@dataclass
class SignalStats:
    """One scalar of one output or telemetry payload."""
    name: str  # "<port>.<field>[<i>]"
    port: str
    kind: str  # "output" or "telemetry"
    max_abs_error: float = 0.0
    rms_error: float = 0.0
    time_of_max_s: float = 0.0  # [s]
    max_abs_reference: float = 0.0
    steps_missing: int = 0  # steps the flight software did not write this port
    unit: str = ""  # as Basilisk's payload header writes it ("Nm", "r/s"); "" when it gives none


def timing_summary(values: Sequence[int]) -> dict[str, float]:
    """Mean, median, 99th percentile, maximum and standard deviation [s]."""
    if not len(values):
        return {"mean_s": 0.0, "p50_s": 0.0, "p99_s": 0.0, "max_s": 0.0, "jitter_s": 0.0}
    data = np.asarray(values, dtype=float) * 1e-9  # [s]
    return {"mean_s": float(data.mean()), "p50_s": float(np.percentile(data, 50)),
            "p99_s": float(np.percentile(data, 99)), "max_s": float(data.max()), "jitter_s": float(data.std())}


HISTOGRAM_BINS = 40


def timing_histogram(values: Sequence[int], bins: int = HISTOGRAM_BINS) -> dict[str, list]:
    """The distribution of ``values`` [ns] for the comparison page's
    Timing tab (review FSW-UX-10): ``{"edges_s": bins + 1 edges [s],
    "counts": bins counts}``, the bins spaced evenly in log(time), as a
    few host stalls lie decades above the median. Empty without values."""
    data = np.asarray(values, dtype=float) * 1e-9  # [s]
    data = data[data > 0.0]
    if not data.size:
        return {"edges_s": [], "counts": []}
    low, high = float(data.min()), float(data.max())
    if high <= low:
        high = low * 1.01
    edges = np.geomspace(low, high, bins + 1)
    counts, _ = np.histogram(data, bins=edges)
    return {"edges_s": [float(e) for e in edges], "counts": [int(c) for c in counts]}


@dataclass
class SilFailure:
    """Where and how a run failed (FSW-UX-08): the step, the program's
    exit, the inputs it was sent last, and where its whole output is."""
    phase: str  # "start" (before the RESET: start, connection, handshake), "reset" or "step"
    step: int | None = None  # the step that failed, counted from 1; None before the first
    time_s: float | None = None  # [s] simulation time of that step (or of the RESET)
    exit_status: int | None = None  # the program's exit status; None while it still ran
    exit_text: str = ""  # "segmentation fault (SIGSEGV, signal 11)", "status 3"; "" while it still ran
    # (name, value, unit) of each scalar of the inputs sent last; value None for a port not written
    last_inputs: list[tuple[str, float | None, str]] = field(default_factory=list)
    log_path: str = ""  # the program's whole output; "" when it went to the terminal (a wrapper)
    message: str = ""  # the reason, as SilRunError says it

    def where(self) -> str:
        """"at t = 100.1 s, step 1001", "at the RESET (t = 0 s)" or ""."""
        if self.phase == "step" and self.step is not None:
            return f"at t = {self.time_s:.9g} s, step {self.step}"
        if self.phase == "reset":
            return f"at the RESET (t = {self.time_s:.9g} s)"
        return ""


@dataclass
class SilReport:
    spacecraft: str
    binary: str
    binary_sha256: str
    fsw_name: str
    fsw_config_digest: str
    scenario_config_digest: str
    contract_version: int
    rate_ns: int
    address_kind: str  # "unix" or "tcp"
    steps: int = 0
    dropped_steps: int = 0
    first_dropped_times_s: list[float] = field(default_factory=list)  # [s], at most 20
    late_replies: int = 0
    round_trip: dict[str, float] = field(default_factory=dict)  # the simulation's STEP-to-OUTPUT time
    execution: dict[str, float] = field(default_factory=dict)  # the flight software's own step time
    signals: list[SignalStats] = field(default_factory=list)
    sample_times_s: list[float] = field(default_factory=list)  # [s]
    # signal -> residual at each sample time; only signals that are not zero on both sides for the whole
    # run (unused array slots such as motorTorque[4..35] keep their statistics, not a series)
    residuals: dict[str, list[float]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    log_tail: str = ""  # the end of what the program wrote to stdout and stderr
    completed: bool = False
    # The tool and Basilisk versions, the scenario's hash and the time
    # (output_provenance.scenario_record), and as "run" the record of the
    # run flown, once it ended (transparency audit, Phase 2g). Empty in a
    # report written by 1.3.1 or earlier.
    provenance: dict = field(default_factory=dict)
    # Where and how a failed run stopped (sil.runner fills it), for the CLI and the comparison page. Not a
    # key of the JSON (no format change, decision SW03-1): to_json writes it as the first warning.
    failure: SilFailure | None = None
    # {"round_trip": ..., "execution": ...} of :func:`timing_histogram`, for the Timing tab (review FSW-UX-10,
    # slice SW-04). In memory only, as ``failure``: the JSON is as before.
    histograms: dict = field(default_factory=dict)
    # The folder the run was recorded in (sil.trace; review FSW-UX-11, slice SW-08); "" when it was not. In
    # memory only: the JSON is as before.
    trace_dir: str = ""
    # The verdict of the scenario's requirement criteria for this spacecraft (FSW review slice SW-11,
    # fil.sil_checks): {"requirement", "verdict", "error", "rows": [one per criterion]}. Written into the JSON
    # only when the scenario has criteria, so every other report is as before.
    criteria: dict = field(default_factory=dict)
    # The faults at the boundary the run was given (sil.faults, slice SW-14): kind, signal, start_s, end_s,
    # value, steps, seed and steps_applied of each. Written into the JSON only when there were some.
    faults: list = field(default_factory=list)
    # The program's debug telemetry (sil.debug, slice SW-12): {"series": {name: {"time_s", "values"}},
    # "left_out", "unreadable"}. Written into the JSON only when the program sent some.
    debug: dict = field(default_factory=dict)
    # The results of the user's test files the app ran on this run (sil.testing.check_rows, slice SW-13):
    # file, name, verdict and message of each. In memory only: the command line writes them as JUnit XML.
    checks: list = field(default_factory=list)
    # Real-time pacing of the run (sil.pacing, idea I42-23): factor, steps, late_steps, max_lag_s [s].
    # Written into the JSON only for a paced run.
    pacing: dict = field(default_factory=dict)
    # The packets sent to ground software (sil.telemetry_link, slice SW-21): address, interval_s [s], packets,
    # not_sent. Written into the JSON only when the run had the link.
    telemetry_link: dict = field(default_factory=dict)
    # The commands sent to the program and what it answered, and the events it reported (sil.commands, slice
    # SW-19): time_s, name, arguments, accepted, text; time_s, severity, name, text. Written into the JSON only
    # when there were some.
    commands: list = field(default_factory=list)
    events: list = field(default_factory=list)
    events_left_out: int = 0  # events beyond the number kept
    # The reports of the other spacecraft whose programs flew in the same run (slice SW-25), in the order given.
    # Written into the JSON only when there were some.
    others: list = field(default_factory=list)  # list[SilReport]
    # The guidance message at each step (sil.guidance; slice SW-11): {"time_s", "sigma_BR", "omega_BR_B",
    # "source"}, arrays. In memory only, for judging the criteria: the JSON is as before.
    guidance: dict = field(default_factory=dict)

    @property
    def criteria_failed(self) -> bool:
        """The scenario's criteria did not all pass (also: no value, or none
        could be judged); False without criteria."""
        return bool(self.criteria) and self.criteria.get("verdict") != "passed"

    def criteria_lines(self) -> list[str]:
        """The verdict table of the criteria as the CLI prints it."""
        if not self.criteria:
            return []
        title = self.criteria.get("requirement") or "the scenario's SIL criteria"
        lines = [f"  requirement criteria ({title}): {self.criteria.get('verdict', '').upper()}"]
        if self.criteria.get("error"):
            lines.append(f"    {self.criteria['error']}")
        for row in self.criteria.get("rows", []):
            value = "no value" if row["value"] is None else f"{row['value']:.6g}"
            unit = f" {row['unit']}" if row["unit"] else ""
            what = f"{row['metric']}({row['signal']}) {row['comparator']} {row['limit']:g}{unit}"
            note = f" ({row['note']})" if row["note"] else ""
            lines.append(f"    {row['verdict'].upper():<9} {what:<52} value {value}{note}")
        return lines

    @property
    def max_abs_error(self) -> float:
        provided = [s.max_abs_error for s in self.signals if s.steps_missing < self.steps - self.dropped_steps]
        return max(provided) if provided else 0.0

    @property
    def worst_signal(self) -> SignalStats | None:
        """The written signal with the largest |residual| (its value is
        :attr:`max_abs_error`), None without one."""
        provided = [s for s in self.signals if s.steps_missing < self.steps - self.dropped_steps]
        return max(provided, key=lambda s: s.max_abs_error) if provided else None

    @property
    def signals_missing(self) -> int:
        """Signals the flight software never wrote."""
        return sum(1 for s in self.signals if self.steps and s.steps_missing >= self.steps - self.dropped_steps)

    def worst_signals(self, count: int = 10) -> list[SignalStats]:
        return sorted(self.signals, key=lambda s: (-(s.steps_missing > 0), -s.max_abs_error))[:count]

    @property
    def nothing_written(self) -> bool:
        """The flight software wrote none of its outputs at any step it
        answered (the adapter template as generated, a broken program)."""
        return bool(self.signals) and self.steps > self.dropped_steps and self.signals_missing == len(self.signals)

    def summary_lines(self) -> list[str]:
        """The summary the CLI prints. Of a run that failed, too: then the
        first line says so and the numbers cover the steps run before the
        failure (FSW-UX-08)."""
        lines = [f"SIL run of {self.spacecraft} against {self.fsw_name or 'the program'} ({self.binary})"
                 + ("" if self.completed else ": did not complete, the numbers cover the steps run before it stopped"),
                 f"  {self.steps} steps, {self.dropped_steps} dropped, contract v{self.contract_version} over "
                 f"{self.address_kind}",
                 f"  round trip: mean {self.round_trip.get('mean_s', 0) * 1e3:.3f} ms, p99 "
                 f"{self.round_trip.get('p99_s', 0) * 1e3:.3f} ms, max {self.round_trip.get('max_s', 0) * 1e3:.3f} ms, "
                 f"jitter {self.round_trip.get('jitter_s', 0) * 1e3:.3f} ms",
                 f"  flight-software step: mean {self.execution.get('mean_s', 0) * 1e6:.1f} us, max "
                 f"{self.execution.get('max_s', 0) * 1e6:.1f} us"]
        if self.nothing_written:
            # Not "largest |residual| 0": a CI log read in a hurry took that for a perfect match (FSW-UX-13).
            lines.append(f"  no output written by the flight software: all {len(self.signals)} never written, so "
                         "nothing was compared")
        elif self.steps <= self.dropped_steps:
            lines.append("  nothing compared: no step was run" if not self.steps else
                         "  nothing compared: every step was dropped (no answer within the deadline)")
        else:
            lines.append(f"  largest |residual| {self.max_abs_error:.6g}{_unit_text(self.worst_signal)} over "
                         f"{len(self.signals)} signals"
                         + (f"; {self.signals_missing} never written by the flight software" if self.signals_missing
                            else ""))
        for s in self.worst_signals(5):
            missing = f", not written at {s.steps_missing} steps" if s.steps_missing else ""
            lines.append(f"    {s.name:<56} max {s.max_abs_error:.6g}{_unit_text(s)} at t = {s.time_of_max_s:.6g} s, "
                         f"rms {s.rms_error:.3g}{_unit_text(s)}{missing}")
        lines += self.criteria_lines()
        lines += command_lines(self.commands, self.events, self.events_left_out)
        lines += self.debug_lines()
        if self.pacing:
            lines.append(f"  paced at {self.pacing['factor']:g}x real time: {self.pacing['late_steps']} of "
                         f"{self.pacing['steps']} steps late, at most {self.pacing['max_lag_s']:.3g} s behind")
        if self.telemetry_link:
            lines.append("  {packets} telemetry packets sent to {address} (UDP), {not_sent} could not be sent".format(
                **self.telemetry_link))
        for fault in self.faults:
            until = "the end" if fault["end_s"] is None else f"{fault['end_s']:g} s"
            lines.append(f"  fault {fault['kind']} {fault['signal']} from {fault['start_s']:g} s to {until}: "
                         f"acted at {fault['steps_applied']} steps")
        lines += [f"  warning: {w}" for w in self.warnings]
        for other in self.others:
            lines += other.summary_lines()
        return lines

    def debug_lines(self) -> list[str]:
        """One summary line on the program's debug telemetry; none without it."""
        names = sorted(self.debug.get("series", {}))
        if not names and not self.debug.get("unreadable"):
            return []
        shown = ", ".join(names[:8]) + (", ..." if len(names) > 8 else "")
        extra = [f"{self.debug[k]} {text}" for k, text in (("left_out", "values left out (too many)"),
                                                            ("unreadable", "unreadable lines")) if self.debug.get(k)]
        return [f"  debug telemetry: {len(names)} series ({shown})" + "".join(f"; {e}" for e in extra)]

    def to_json(self) -> str:
        """Strict JSON (for jq, browsers, CI): NaN as null, infinities as
        "inf"/"-inf"; :meth:`from_json` reads them back."""
        return json.dumps(_json_safe(self._json_data()), indent=1, sort_keys=True, allow_nan=False)

    def _json_data(self) -> dict:
        data = asdict(replace(self, others=[]))
        del data["others"]
        if self.others:
            data["others"] = [report._json_data() for report in self.others]
        del data["failure"]
        del data["histograms"]
        del data["trace_dir"]
        del data["guidance"]
        del data["checks"]
        if not self.faults:
            del data["faults"]
        if not self.criteria:
            del data["criteria"]
        for name in ("commands", "events", "events_left_out"):
            if not getattr(self, name):
                del data[name]
        if not self.debug:
            del data["debug"]
        for name in ("pacing", "telemetry_link"):
            if not getattr(self, name):
                del data[name]
        if self.failure is not None and self.failure.message:
            data["warnings"] = [f"failed: {self.failure.message}"] + data["warnings"]
        for stats in data["signals"]:  # a signal's unit is written only when it has one: a report is as before
            if not stats["unit"]:
                del stats["unit"]
        return data

    @classmethod
    def from_json(cls, text: str) -> SilReport:
        return cls._from_data(json.loads(text))

    @classmethod
    def _from_data(cls, data: dict) -> SilReport:
        data["others"] = [cls._from_data(other) for other in data.get("others", [])]
        data["signals"] = [SignalStats(**{k: _number(v) if k in _STATS_NUMBERS else v for k, v in s.items()})
                           for s in data["signals"]]
        data["residuals"] = {k: [_number(v) for v in values] for k, values in data["residuals"].items()}
        for key in ("round_trip", "execution"):
            data[key] = {k: _number(v) for k, v in data[key].items()}
        for entry in data.get("debug", {}).get("series", {}).values():
            entry["values"] = [_number(v) for v in entry["values"]]
        return cls(**data)

    def to_result_set(self):
        """The sampled residuals as plottable series, one per port:
        ``<spacecraft>.sil_residual.<port>``, a column per signal."""
        from ..engine.results import ResultSet, TimeSeries

        result = ResultSet(scenario_name=f"{self.spacecraft} SIL residuals")
        by_port: dict[str, list[str]] = {}
        for stats in self.signals:
            if stats.name in self.residuals:
                by_port.setdefault(stats.port, []).append(stats.name)
        times = np.asarray(self.sample_times_s, dtype=float)
        for port, names in by_port.items():
            data = np.column_stack([np.asarray(self.residuals[n], dtype=float) for n in names]) if times.size else \
                np.zeros((0, len(names)))
            columns = [n[len(port) + 1:] for n in names]
            result.add(TimeSeries(f"{self.spacecraft}.sil_residual.{port}", times, columns, data))
        for name, entry in self.debug.get("series", {}).items():  # the program's own debug values (SW-12)
            result.add(TimeSeries(f"{self.spacecraft}.sil_debug.{name}", np.asarray(entry["time_s"], dtype=float),
                                  ["value"], np.asarray(entry["values"], dtype=float).reshape(-1, 1)))
        return result

    def write_residuals_csv(self, path) -> None:
        names = sorted(self.residuals)
        with Path(path).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["time_s"] + names)
            for i, t in enumerate(self.sample_times_s):
                writer.writerow([repr(t)] + [repr(self.residuals[n][i]) for n in names])


def payload_values(ports: Sequence[PortSpec], layouts: dict[str, dict], payloads: Sequence[bytes | None],
                   units: dict[str, dict[str, str]] | None = None) -> list[tuple[str, float | None, str]]:
    """Each scalar of ``payloads`` (one per port of ``ports``) as ``(name,
    value, unit)``, named as the residuals are (``<port>.<field>[<i>]``); a
    port not written is one row ``(port, None, "")``. For the inputs of the
    step a run failed at (FSW-UX-08)."""
    rows: list[tuple[str, float | None, str]] = []
    for port, payload in zip(ports, payloads):
        if payload is None:
            rows.append((port.name, None, ""))
            continue
        reader = _PortReader(port, layouts[port.message_type], (units or {}).get(port.message_type))
        rows += [(name, float(value), unit) for name, value, unit in zip(reader.names, reader.values(payload),
                                                                        reader.units)]
    return rows


def fold_repeats(rows: Sequence[tuple[str, float | None, str]]) -> list[tuple[str, float | None, str]]:
    """``rows`` of :func:`payload_values` with each run of three or more
    equal elements of one array field as one row, ``"f[3..35]"``: an
    input such as ``wheelSpeeds`` has 36 slots, most of them 0."""
    def split(name: str) -> tuple[str, int | None]:
        if name.endswith("]") and "[" in name:
            base, index = name[:-1].rsplit("[", 1)
            if index.isdigit():
                return base, int(index)
        return name, None

    folded: list[tuple[str, float | None, str]] = []
    i = 0
    while i < len(rows):
        base, first = split(rows[i][0])
        j = i + 1
        if first is not None:
            while j < len(rows) and split(rows[j][0]) == (base, first + j - i) and rows[j][1] == rows[i][1]:
                j += 1
        if j - i >= 3:
            folded.append((f"{base}[{first}..{first + j - i - 1}]", rows[i][1], rows[i][2]))
        else:
            folded.extend(rows[i:j])
        i = j
    return folded


_STATS_NUMBERS = ("max_abs_error", "rms_error", "time_of_max_s", "max_abs_reference")


def _unit_text(stats: SignalStats | None) -> str:
    """" [Nm]" after a value of ``stats``'s signal; "" without a unit."""
    return f" [{stats.unit}]" if stats is not None and stats.unit else ""


def _json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None if math.isnan(value) else ("inf" if value > 0 else "-inf")
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _number(value) -> float:
    if value is None:
        return math.nan
    if isinstance(value, str):
        return float(value)  # "inf" or "-inf"
    return value


class _PortReader:
    """A payload's scalars as one float vector, with their names."""

    def __init__(self, port: PortSpec, layout: dict, field_units: dict[str, str] | None = None):
        self.port = port
        self.runs = [(offset, count, np.dtype(kind)) for offset, count, kind, _ in leaves(layout)]
        self.names = []
        self.units = []  # each scalar's unit: its top-level field's (a nested struct's fields have none here)
        for _, count, _, name in leaves(layout):
            self.names += [f"{port.name}.{name}[{i}]" for i in range(count)] if count > 1 else [f"{port.name}.{name}"]
            self.units += [(field_units or {}).get(name, "")] * count

    def values(self, payload: bytes) -> np.ndarray:
        parts = [np.frombuffer(payload, dtype=kind, count=count, offset=offset).astype(np.float64)
                 for offset, count, kind in self.runs]
        return np.concatenate(parts) if parts else np.zeros(0)


class Comparator:
    """Accumulates residual = external - reference for every scalar of the
    output and telemetry ports, step by step."""

    def __init__(self, outputs: list[PortSpec], telemetry: list[PortSpec], layouts: dict[str, dict],
                 expected_steps: int, units: dict[str, dict[str, str]] | None = None):
        """``units``: ``{message type: {field: unit}}``; by default each
        payload's Basilisk header's (``fsw_export.documents.payload_units``)."""
        if units is None:
            from ..fsw_export.documents import payload_units

            units = {p.message_type: payload_units(p.message_type) for p in outputs + telemetry}
        self.readers = [(_PortReader(p, layouts[p.message_type], units.get(p.message_type)), "output")
                        for p in outputs]
        self.readers += [(_PortReader(p, layouts[p.message_type], units.get(p.message_type)), "telemetry")
                         for p in telemetry]
        self.stats = [[SignalStats(n, r.port.name, kind, unit=u) for n, u in zip(r.names, r.units)]
                      for r, kind in self.readers]
        self._sum_sq = [np.zeros(len(r.names)) for r, _ in self.readers]
        self._count = [0 for _ in self.readers]
        self._max = [np.zeros(len(r.names)) for r, _ in self.readers]
        self._time_of_max = [np.zeros(len(r.names)) for r, _ in self.readers]
        self._max_ref = [np.zeros(len(r.names)) for r, _ in self.readers]
        self.sample_every = max(1, math.ceil(expected_steps / MAX_SAMPLES))
        self.sample_times: list[float] = []
        self._samples: list[list[np.ndarray]] = [[] for _ in self.readers]
        # The program's commands (output ports only) at the sample times, for the live panel (review FSW-UX-15,
        # slice SW-15); NaN where it did not write the port. Not in the report.
        self._commands: list[list[np.ndarray]] = [[] for r, kind in self.readers if kind == "output"]
        self.sampling = (self.sample_every, MAX_SAMPLES)
        self.steps = 0
        # The largest |residual| of the last step added: (value, signal name); (0.0, "") without one.
        self.step_worst: tuple[float, str] = (0.0, "")
        self.last_time_s = 0.0  # [s] the time of the last step added
        # The largest |residual| so far: (value, signal name, time [s], unit).
        self.worst: tuple[float, str, float, str] = (0.0, "", 0.0, "")

    def add(self, time_s: float, external: Sequence[bytes | None], reference: Sequence[bytes]) -> None:
        """One step: ``external`` (None where the flight software did not
        write the port) against ``reference``, port by port."""
        sample = self.steps % self.sample_every == 0 and len(self.sample_times) < MAX_SAMPLES
        if sample:
            self.sample_times.append(time_s)
        step_worst = (0.0, "")
        for i, ((reader, kind), ext, ref) in enumerate(zip(self.readers, external, reference)):
            ref_values = reader.values(ref)
            np.maximum(self._max_ref[i], np.abs(ref_values), out=self._max_ref[i])
            if ext is None:
                for s in self.stats[i]:
                    s.steps_missing += 1
                if sample:
                    self._samples[i].append(np.full(len(reader.names), np.nan))
                    if kind == "output":
                        self._commands[i].append(np.full(len(reader.names), np.nan))
                continue
            ext_values = reader.values(ext)
            if sample and kind == "output":
                self._commands[i].append(ext_values)
            with np.errstate(invalid="ignore"):  # inf - inf
                residual = ext_values - ref_values
            residual[ext_values == ref_values] = 0.0  # equal infinities are no error either
            magnitude = np.abs(residual)
            magnitude[np.isnan(magnitude)] = np.inf  # a NaN on one side only is the worst error there is
            magnitude[np.isnan(ref_values) & np.isnan(ext_values)] = 0.0
            if magnitude.size:
                j = int(np.argmax(magnitude))
                if magnitude[j] > step_worst[0]:
                    step_worst = (float(magnitude[j]), reader.names[j])
                if magnitude[j] > self.worst[0]:
                    self.worst = (float(magnitude[j]), reader.names[j], time_s, reader.units[j])
            worse = magnitude > self._max[i]
            self._max[i][worse] = magnitude[worse]
            self._time_of_max[i][worse] = time_s
            self._sum_sq[i] += np.where(np.isfinite(magnitude), magnitude, np.inf) ** 2
            self._count[i] += 1
            if sample:
                self._samples[i].append(residual)
        self.step_worst = step_worst
        self.last_time_s = time_s
        self.steps += 1

    def load(self, exchange) -> None:
        """What the bridge in C++ (``sil.native``) has compared so far: it does the work of :meth:`add` in a run. Samples
        that are here already are not read again."""
        self.steps = exchange.counter(exchange.StepsCompared)
        value, port, number, time_s, self.last_time_s, last, last_port, last_number = exchange.series(exchange.Worst, 0)
        self.worst = (value, *self._name(port, number), time_s, self._unit(port, number)) if value > 0.0 else (0.0, "", 0.0, "")
        self.step_worst = (last, *self._name(last_port, last_number)) if last > 0.0 else (0.0, "")
        known = len(self.sample_times)
        self.sample_times += exchange.series(exchange.SampleTimes, known)
        for i, (reader, kind) in enumerate(self.readers):
            if (size := len(reader.names)) == 0:
                continue
            for to, which in ((self._max, exchange.Largest), (self._time_of_max, exchange.TimeOfLargest),
                              (self._max_ref, exchange.LargestReference), (self._sum_sq, exchange.SumOfSquares)):
                to[i] = np.array(exchange.compared(i, which, 0))
            self._count[i] = int(exchange.compared(i, exchange.Steps, 0)[0])
            missing = int(exchange.compared(i, exchange.Missing, 0)[0])
            for stats in self.stats[i]:
                stats.steps_missing = missing
            self._samples[i] += list(np.reshape(exchange.compared(i, exchange.Samples, known * size), (-1, size)))
            if kind == "output":
                self._commands[i] += list(np.reshape(exchange.compared(i, exchange.Values, known * size), (-1, size)))

    def _name(self, port: float, number: float) -> tuple[str]:
        return (self.readers[int(port)][0].names[int(number)],)

    def _unit(self, port: float, number: float) -> str:
        return self.readers[int(port)][0].units[int(number)]

    def live_result(self, spacecraft: str):
        """The residuals and the program's commands sampled so far, as
        plottable series (review FSW-UX-15, slice SW-15):
        ``<spacecraft>.sil_residual.<port>`` as :meth:`SilReport.to_result_set`
        names them, and ``<spacecraft>.sil_command.<port>`` for each output
        port. Only signals that were not zero on both sides so far."""
        from ..engine.results import ResultSet, TimeSeries

        result = ResultSet(scenario_name=f"{spacecraft} SIL, live")
        count = len(self.sample_times)
        if not count:
            return result
        times = np.asarray(self.sample_times, dtype=float)
        for i, (reader, kind) in enumerate(self.readers):
            rows = self._samples[i][:count]
            if len(rows) != count:
                continue
            used = [j for j in range(len(reader.names)) if self._max_ref[i][j] > 0.0 or self._max[i][j] > 0.0]
            if not used:
                continue
            columns = [reader.names[j][len(reader.port.name) + 1:] for j in used]
            data = np.vstack(rows)[:, used]
            result.add(TimeSeries(f"{spacecraft}.sil_residual.{reader.port.name}", times, columns, data))
            if kind == "output" and len(self._commands[i]) >= count:
                commands = np.vstack(self._commands[i][:count])[:, used]
                result.add(TimeSeries(f"{spacecraft}.sil_command.{reader.port.name}", times, columns, commands))
        return result

    def finish(self, report: SilReport) -> None:
        report.signals = []
        report.sample_times_s = list(self.sample_times)
        report.residuals = {}
        for i, (reader, _) in enumerate(self.readers):
            rms = np.sqrt(self._sum_sq[i] / self._count[i]) if self._count[i] else np.zeros(len(reader.names))
            samples = np.vstack(self._samples[i]) if self._samples[i] else np.zeros((0, len(reader.names)))
            for j, stats in enumerate(self.stats[i]):
                stats.max_abs_error = float(self._max[i][j])
                stats.rms_error = float(rms[j])
                stats.time_of_max_s = float(self._time_of_max[i][j])
                stats.max_abs_reference = float(self._max_ref[i][j])
                report.signals.append(stats)
                if stats.max_abs_reference > 0.0 or stats.max_abs_error > 0.0 or stats.steps_missing:
                    report.residuals[stats.name] = [float(v) for v in samples[:, j]]


def over_the_limit(limit: float, step_worst: tuple[float, str]) -> SilError:
    """Why a run ends at the "stop above" ``limit``; ``step_worst``: the residual of the step and its signal."""
    value, name = step_worst
    return SilError(f"stopped at the first residual over {limit:g}: {name} differs by {value:.6g}")
