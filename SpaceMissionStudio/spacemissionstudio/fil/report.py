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
"""The report of a firmware test and its evidence (slice FIL-18, design
sections 9.4 and 9.5, decisions FR-1 to FR-7).

:func:`build` turns the case results of :mod:`.cases` into the report:
a dictionary with the format ``fil_report`` version 1, described in
``compliance/docs/ICD.md``. It holds the summary, one verdict row per
criterion with the trace of its metric, each case with its counts and
the program's last output, and the findings: build warnings, the limits
the plant applied and the plant values the project sets.

:func:`write_evidence` writes the evidence folder: ``fil_report.json``,
the same report as one offline HTML page (no script, nothing fetched;
the plots are inline SVG), ``cases/<id>.csv`` with each case's series at
the device step, ``build.json``, ``interface/`` with the generated
header and the interface ICD, ``provenance.json`` and
``scenario_as_run.json``.
"""

from __future__ import annotations

import csv
import html as _html
import io
import json
import math
import platform
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .bench import DRIVE_LIMIT_CODES
from .cases import ERROR, FAILED, PASSED, CaseResult

REPORT_FORMAT = "fil_report"
REPORT_VERSION = 1
REPORT_NAME = "fil_report.json"
HTML_NAME = "fil_report.html"
OUTPUT_TAIL = 4000  # [characters] of the program's output kept per case (design section 9.4)
#: What the report cannot hold constant (design section 9.7).
NOT_CONSTANT = ("The host's processor and the compiler's version: the step time depends on both.",)


class ReportError(ValueError):
    """A report file that cannot be read; the text says why."""


@dataclass
class ReportContext:
    """What a report says beyond the case results."""

    project: object  # schema.firmware.FirmwareProject
    device: str  # the wheel the cases ran on
    interface: object  # fil.interfaces.Interface
    program_sha256: str = ""
    build_record: dict | None = None  # the build's build.json
    scenario_name: str = ""
    created_utc: str = field(default_factory=lambda: datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))


# ---- the report ---------------------------------------------------------------------------------------------

def _number(value):
    """A JSON number, or None for a value that is not finite."""
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _counts(results: Sequence[CaseResult]) -> dict:
    verdicts = [r.verdict for r in results]
    return {"passed": verdicts.count(PASSED), "failed": verdicts.count(FAILED), "error": verdicts.count(ERROR)}


def _compiler(record: dict | None) -> dict:
    compiler = (record or {}).get("compiler") or {}
    return {key: compiler.get(key, "") for key in ("name", "kind", "version", "target")}


def _summary(context: ReportContext, results: Sequence[CaseResult]) -> dict:
    project, interface, record = context.project, context.interface, context.build_record or {}
    return {"project_id": project.id, "project_name": project.name, "scenario": context.scenario_name,
            "interface": {"kind": interface.kind, "version": interface.version, "title": interface.title},
            "spacecraft": project.spacecraft, "device": context.device, "rate_hz": project.rate(),
            "build_key": record.get("build_key", ""), "program_sha256": context.program_sha256,
            "compiler": _compiler(record), "created_utc": context.created_utc, "counts": _counts(results),
            "host": {"system": platform.system(), "machine": platform.machine(),
                     "processor": platform.processor()},
            "not_constant": list(NOT_CONSTANT)}


def _verdict_row(result: CaseResult, judged) -> dict:
    criterion = judged.criterion
    metric = judged.metric
    return {"case": result.case.id, "requirement": result.case.requirement, "metric": criterion.metric,
            "signal": criterion.signal, "comparator": criterion.comparator, "value": _number(judged.value),
            "limit": _number(judged.limit), "margin": _number(judged.margin), "unit": criterion.unit,
            "verdict": judged.verdict, "note": judged.note,
            "time_s": None if metric is None else _number(metric.time_s),
            "trace": None if metric is None else metric.trace.to_dict()}


def _rod_limit_steps(series: dict, count: int) -> dict:
    """How many steps each limit of each rod's coil acted (slice FIL-30)."""
    from .plants.mtb_drive import LIMIT_CODES

    out = {}
    for rod in range(count):
        codes = np.asarray(series.get(f"drive_limits[{rod}]", []), dtype=np.int64)
        for name, bit in LIMIT_CODES.items():
            out[f"rod {rod} {name}"] = int(np.count_nonzero(codes & bit))
    return out


def _thruster_limit_steps(series: dict, count: int) -> dict:
    """How many steps each thruster's valve was open the whole step, and
    its valve's cycles (slice FIL-31)."""
    t = np.asarray(series.get("time_s", []), dtype=float)
    period = float(t[1] - t[0]) if len(t) > 1 else math.inf
    out = {}
    for unit in range(count):
        open_s = np.asarray(series.get(f"valve_open_s[{unit}]", []), dtype=float)
        cycles = np.asarray(series.get(f"valve_cycles[{unit}]", []), dtype=float)
        out[f"thruster {unit} open all step"] = int(np.count_nonzero(open_s >= 0.999 * period))
        out[f"thruster {unit} valve cycles"] = int(cycles[-1]) if len(cycles) else 0
    return out


def _limit_steps(series: dict, wheel) -> dict:
    """How many steps each limit of the plant acted (design section 9.4)."""
    out = {}
    codes = np.asarray(series.get("drive_limits", []), dtype=np.int64)
    for name, bit in DRIVE_LIMIT_CODES.items():
        out[f"drive {name}"] = int(np.count_nonzero(codes & bit))
    torque = np.abs(np.asarray(series.get("motor_torque_Nm", []), dtype=float))
    speed = np.abs(np.asarray(series.get("wheel_speed_rad_s", []), dtype=float))
    if math.isfinite(wheel.torque_max_Nm):
        out["wheel u_max"] = int(np.count_nonzero(torque > wheel.torque_max_Nm))
    if math.isfinite(wheel.speed_max_rad_s):
        out["wheel Omega_max"] = int(np.count_nonzero(speed >= 0.999 * wheel.speed_max_rad_s))
    return out


def _has_series(result: CaseResult) -> bool:
    """The case ran at least one step (a program that never started has none)."""
    bench = result.bench
    return bench is not None and len(bench.series.get("time_s", ())) > 0


def _case(result: CaseResult) -> dict:
    case, bench = result.case, result.bench
    entry = {"id": case.id, "title": case.title, "kind": case.kind, "requirement": case.requirement,
             "duration_s": case.duration_s, "verdict": result.verdict, "error": result.error,
             "criteria": len(case.criteria), "series_file": None, "steps": 0, "dropped_steps": 0,
             "unwritten_steps": 0, "limits_applied": {}, "isolation": [], "program_output": ""}
    if bench is not None:
        entry.update({"steps": bench.steps, "dropped_steps": bench.dropped_steps,
                      "unwritten_steps": bench.unwritten_steps, "isolation": list(bench.measures),
                      "program_output": bench.program_output[-OUTPUT_TAIL:]})
        rods = getattr(bench, "rods", None)
        thrusters = getattr(bench, "thrusters", None)
        sensors = getattr(bench, "sensors", None)
        if sensors is not None:  # a sensor kind (slice FIL-32)
            names = [getattr(s, "name", sensors.kind) for s in sensors.sensors]  # a power section has no name
            entry["sensors"] = {"kind": sensors.kind, "names": names}
        elif rods is not None:  # the magnetorquer's rods (slice FIL-30) in place of the wheel
            entry["rods"] = {"axes": [list(a) for a in rods.axes], "dipole_max_Am2": list(rods.dipole_max_Am2)}
        elif thrusters is not None:  # the thrusters (slice FIL-31)
            entry["thrusters"] = {"names": list(thrusters.names), "places_m": [list(p) for p in thrusters.places_m],
                                  "directions": [list(d) for d in thrusters.directions],
                                  "thrust_max_N": list(thrusters.thrust_max_N)}
        else:
            entry["wheel"] = {"inertia_kg_m2": bench.wheel.inertia_kg_m2,
                              "speed_max_rad_s": _number(bench.wheel.speed_max_rad_s),
                              "torque_max_Nm": _number(bench.wheel.torque_max_Nm)}
        if getattr(bench, "faults", None):  # the case's faults and the steps each acted (slice FIL-42)
            entry["faults"] = [dict(row) for row in bench.faults]
        if _has_series(result):
            entry["series_file"] = f"cases/{case.id}.csv"
            entry["limits_applied"] = ({} if sensors is not None
                                       else _rod_limit_steps(bench.series, rods.count) if rods is not None
                                       else _thruster_limit_steps(bench.series, thrusters.count)
                                       if thrusters is not None else _limit_steps(bench.series, bench.wheel))
    if getattr(result, "monte_carlo", None) is not None:
        entry["monte_carlo"] = _monte_carlo(result.monte_carlo)
    return entry


def _monte_carlo(mc) -> dict:
    """A dispersed case's runs, draws, findings and statistics (slice FIL-20)."""
    return {"runs": len(mc.runs), "seed": mc.seed, "between_runs": mc.case.between_runs,
            "passed_runs": mc.passed_runs, "findings": list(mc.findings), "draws": [dict(d) for d in mc.draws],
            "criteria": [{"metric": s.criterion.metric, "signal": s.criterion.signal, "pass_rate": s.pass_rate,
                          "worst_run": s.worst_run, "worst_value": _number(s.worst_value), "percentiles": {f"p{p:g}": _number(v) for p, v in s.percentiles.items()}}
                         for s in mc.stats]}


def _findings(context: ReportContext, cases: list[dict]) -> list[dict]:
    findings = []
    for item in (context.build_record or {}).get("findings", []):
        if item.get("severity") in ("warning", "error"):
            place = f"{item.get('file', '')}:{item.get('line', 0)}" if item.get("file") else ""
            findings.append({"kind": "build", "case": "", "text": f"{place} {item.get('text', '')}".strip()})
    for case in cases:
        for name, steps in case["limits_applied"].items():
            if steps:
                findings.append({"kind": "plant limit", "case": case["id"],
                                 "text": f"{name} acted on {steps} of {case['steps']} steps"})
    for name, value in sorted(context.project.plant.items()):
        findings.append({"kind": "configuration", "case": "", "text": f"plant.{name} = {value:g} (not the default)"})
    return findings


def build(context: ReportContext, results: Sequence[CaseResult]) -> dict:
    """The report of ``results`` (design section 9.4), as JSON data."""
    cases = [_case(r) for r in results]
    for entry, result in zip(cases, results):
        if _has_series(result):
            entry["series_lineage"] = _lineage(context, result)
    verdicts = [_verdict_row(r, judged) for r in results for judged in r.criteria]
    return {"format": REPORT_FORMAT, "version": REPORT_VERSION, "summary": _summary(context, results),
            "verdicts": verdicts, "cases": cases, "findings": _findings(context, cases)}


def add_word_size(report: dict, bits: int, results: Sequence[CaseResult], build_record: dict | None,
                  program_sha256: str, error: str = "") -> None:
    """The same cases run with a build of another word size beside the
    report's own (slice FIL-40): ``report["word_size"]`` holds its build,
    each case's verdict and each criterion's value and verdict.
    ``error``: why that build or run could not be made."""
    record = build_record or {}
    report["word_size"] = {
        "bits": bits, "build_key": record.get("build_key", ""), "program_sha256": program_sha256,
        "compiler": _compiler(record), "error": error,
        "cases": [{"id": r.case.id, "verdict": r.verdict, "error": r.error} for r in results],
        "verdicts": [{"case": r.case.id, "metric": j.criterion.metric, "signal": j.criterion.signal,
                      "value": _number(j.value), "verdict": j.verdict} for r in results for j in r.criteria]}


def word_size_differences(report: dict) -> list[str]:
    """The cases and criteria whose verdict differs between the report's
    build and the other word size, in words; [] when they agree."""
    other = report.get("word_size")
    if not other:
        return []
    bits = other["bits"]
    own_cases = {c["id"]: c["verdict"] for c in report["cases"]}
    lines = [f"case {c['id']}: {own_cases[c['id']]} here, {c['verdict']} with the {bits}-bit build"
             + (f" ({c['error']})" if c["error"] else "")
             for c in other["cases"] if c["id"] in own_cases and own_cases[c["id"]] != c["verdict"]]
    own = {(v["case"], v["metric"], v["signal"]): v for v in report["verdicts"]}
    for row in other["verdicts"]:
        mine = own.get((row["case"], row["metric"], row["signal"]))
        if mine is not None and mine["verdict"] != row["verdict"]:
            lines.append(f"  {row['case']} {row['metric']}({row['signal']}): {_value_text(mine['value'])} "
                         f"{mine['verdict']} here, {_value_text(row['value'])} {row['verdict']} with {bits} bits")
    return lines


def _value_text(value) -> str:
    return "-" if value is None or (isinstance(value, float) and not math.isfinite(value)) else f"{value:.6g}"


def _lineage(context: ReportContext, result: CaseResult) -> dict:
    """What made each series of the case (design section 14, slice FIL-23)."""
    from .lineage import series_lineage

    return series_lineage(result.bench.series, context.interface, context.program_sha256, context.device,
                          closed_loop=result.case.kind == "closed_loop")


def read(path: str | Path) -> dict:
    """A report written by :func:`write_evidence`; :class:`ReportError`
    when the file is not one or comes from a newer app."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReportError(f"{path}: cannot read the report: {exc}") from None
    if not isinstance(data, dict) or data.get("format") != REPORT_FORMAT:
        raise ReportError(f"{path}: not a firmware test report (no \"format\": \"{REPORT_FORMAT}\")")
    if not isinstance(data.get("version"), int) or data["version"] > REPORT_VERSION:
        raise ReportError(f"{path}: report version {data.get('version')!r}; this app reads up to {REPORT_VERSION}")
    return data


# ---- the CSV files -------------------------------------------------------------------------------------------

def csv_text(series: dict) -> str:
    """A case's series as CSV: a header row of the series names, then one
    row per device step; a value that is not finite is left empty."""
    names = list(series)
    columns = [np.asarray(series[n], dtype=float) for n in names]
    rows = len(columns[0]) if columns else 0
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(names)
    for k in range(rows):
        writer.writerow([f"{c[k]:.17g}" if math.isfinite(c[k]) else "" for c in columns])
    return out.getvalue()


# ---- the HTML page -------------------------------------------------------------------------------------------

_STYLE = ("body{font-family:sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;line-height:1.4}"
          "table{border-collapse:collapse;margin:0.5rem 0 1rem}th,td{border:1px solid;padding:0.2rem 0.5rem;"
          "text-align:left;vertical-align:top}td.number{text-align:right;font-variant-numeric:tabular-nums}"
          "pre{white-space:pre-wrap;border:1px solid;padding:0.5rem}.passed{color:#1b6e2a}"
          ".failed,.error,.no-value{color:#a3221b;font-weight:bold}svg{display:block;margin:0.25rem 0 1rem}")
#: The plots of each case (design section 9.4): title, unit, the series, and the limits drawn dashed.
_PLOTS = (("Torque command and motor torque", "N*m", ("cmd_torque_Nm", "motor_torque_Nm"), ("torque_max_Nm",)),
          ("Speed command and wheel speed", "rad/s", ("cmd_speed_rad_s", "wheel_speed_rad_s"), ("speed_max_rad_s",)),
          ("Motor current and its limit", "A", ("motor_current_A",), ("current_max_A",)),
          ("Motor voltage and the bus", "V", ("motor_voltage_V", "bus_voltage_V"), ()),
          ("Status bits", "-", ("status_flags",), ()),
          ("The program's step time", "us", ("step_time_us",), ()))
#: The magnetorquer's plots (slice FIL-30), the first three per rod: ``{i}`` is the rod.
_ROD_PLOTS = (("Rod {i}: dipole command and dipole", "A*m^2", ("dipole_cmd_Am2[{i}]", "dipole_Am2[{i}]"),
               ("dipole_max_Am2[{i}]",)),
              ("Rod {i}: coil current and its limit", "A", ("coil_current_A[{i}]",), ("current_max_A",)),
              ("Rod {i}: coil voltage and the bus", "V", ("coil_voltage_V[{i}]", "bus_voltage_V"), ()))
#: The thrusters' plots (slice FIL-31), per thruster that was asked to fire or fired: ``{i}`` is the thruster.
_THRUSTER_PLOTS = (("Thruster {i}: impulse asked and given", "N*s",
                    ("impulse_cmd_total_Ns[{i}]", "impulse_total_Ns[{i}]"), ()),
                   ("Thruster {i}: valve open time in each step", "s", ("valve_open_s[{i}]",), ()))
_HUB_FORCE_PLOTS = (("Force on the hub, x and y", "N", ("force_N[0]", "force_N[1]"), ()),
                    ("Force on the hub, z", "N", ("force_N[2]",), ()))
#: Each sensor kind's plots (slice FIL-32), by the scenario's sensor kind.
_SENSOR_PLOTS = {
    "coarse_sun_sensor": (("Sun direction: error of the firmware and of cssWlsEst", "deg",
                           ("sun_error_deg", "wls_error_deg"), ()),
                          ("Sun direction from the firmware, x and y", "-", ("sun_vector_B[0]", "sun_vector_B[1]"), ()),
                          ("Cells used and validity", "-", ("cells_used", "valid"), ())),
    "magnetometer": (("Field: error of the firmware and of the exact calibration", "nT",
                      ("field_error_nT", "ref_error_nT"), ()),
                     ("Field from the firmware, body frame", "T", ("field_B_T[0]", "field_B_T[1]", "field_B_T[2]"), ()),
                     ("Validity", "-", ("valid",), ())),
    "imu": (("Rate: error of the firmware and of the exact calibration", "urad/s",
             ("rate_error_urad_s", "ref_rate_error_urad_s"), ()),
            ("Acceleration: error of the firmware and of the exact calibration", "mm/s^2",
             ("accel_error_mm_s2", "ref_accel_error_mm_s2"), ()),
            ("Body rate from the firmware", "rad/s", ("rate_B_rad_s[0]", "rate_B_rad_s[1]", "rate_B_rad_s[2]"), ()),
            ("Validity", "-", ("valid",), ())),
    "star_tracker": (("Attitude: error of the firmware and of stComm", "arcsec",
                      ("attitude_error_arcsec", "ref_error_arcsec"), ()),
                     ("Attitude from the firmware (scalar part first)", "-", ("q_BN[0]", "q_BN[1]", "q_BN[2]", "q_BN[3]"), ()),
                     ("Validity", "-", ("valid",), ())),
    "power": (("Battery current and the charge set point", "A", ("battery_current_A", "charge_current_set_A"), ()),
              ("Highest and lowest cell", "V", ("cell_v_max_V", "cell_v_min_V"), ()),
              ("State of charge", "-", ("soc_mean",), ()),
              ("Array power, shunt power and the switches", "W", ("array_power_W", "shunt_power_W"), ()),
              ("Array switches", "-", ("array_switch",), ())),
    "heater": (("Each heater's node, true", "degC", ("true_temp_degC[{i}]",), ()),
               ("Each heater's thermistor", "degC", ("temperature_degC[{i}]",), ()),
               ("Each heater's duty", "-", ("duty[{i}]",), ()),
               ("Heater power and what the bus allows", "W", ("total_heater_power_W", "power_available_W"), ())),
    "data_handling": (("Each partition's data", "Mbit", ("stored_Mbit[{i}]",), ()),
                      ("Data sent down, lost and dropped", "Mbit", ("sent_total_Mbit", "lost_total_Mbit",
                                                                    "dropped_total_Mbit"), ()),
                      ("Link access and the partition sent down", "-", ("link_access", "downlink_partition"), ()),
                      ("Record mask", "-", ("record_mask",), ())),
}
_SENSOR_COMMON = (("Status bits", "-", ("status_flags",), ()), ("The program's step time", "us", ("step_time_us",), ()))
_SPACECRAFT_PLOTS = (("Torque on the hub, x and y", "N*m", ("torque_Nm[0]", "torque_Nm[1]"), ()),
                     ("Torque on the hub, z", "N*m", ("torque_Nm[2]",), ()),
                     ("Status bits", "-", ("status_flags",), ()),
                     ("The program's step time", "us", ("step_time_us",), ()))
_COLOURS = ("#1f5fa8", "#b5560b")  # each above 4.5:1 on white
_WIDTH, _HEIGHT, _LEFT, _BOTTOM, _BUCKETS = 640, 170, 70, 24, 320


def _envelope(t: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """At most ``2 * _BUCKETS`` points that keep each bucket's minimum and
    maximum, so a one-step spike stays visible. A bucket without a number
    (dropped steps) gives no point."""
    if len(t) <= 2 * _BUCKETS:
        return t, y
    edges = np.linspace(0, len(t), _BUCKETS + 1).astype(int)
    ts, ys = [], []
    for a, b in zip(edges[:-1], edges[1:], strict=True):
        part = y[a:b]
        if np.isnan(part).all():
            continue
        lo, hi = a + int(np.nanargmin(part)), a + int(np.nanargmax(part))
        for k in sorted((lo, hi)):
            ts.append(t[k])
            ys.append(y[k])
    return np.asarray(ts), np.asarray(ys)


def _scale(values: list[np.ndarray]) -> tuple[float, float]:
    finite = np.concatenate([v[np.isfinite(v)] for v in values]) if values else np.array([])
    if finite.size == 0:
        return -1.0, 1.0
    lo, hi = float(finite.min()), float(finite.max())
    if hi - lo < 1e-12 * max(1.0, abs(hi)):
        lo, hi = lo - 1.0, hi + 1.0
    pad = 0.05 * (hi - lo)
    return lo - pad, hi + pad


_LEGEND_X = 68  # [px] the first line's name, right of the time axis's first label


def _svg(title: str, unit: str, t: np.ndarray, lines: list[tuple[str, np.ndarray]], limits: list[float]) -> str:
    """One plot as inline SVG: the lines, the limits dashed at +-value."""
    escape = _html.escape
    span = (float(t[0]), float(t[-1]) if t[-1] > t[0] else float(t[0]) + 1.0)
    low, high = _scale([y for _, y in lines] + [np.array([v, -v]) for v in limits])
    plot_w, plot_h = _WIDTH - _LEFT - 10, _HEIGHT - _BOTTOM - 22

    def x(v):
        return _LEFT + (v - span[0]) / (span[1] - span[0]) * plot_w

    def y(v):
        return 22 + (high - v) / (high - low) * plot_h

    parts = [f'<svg width="{_WIDTH}" height="{_HEIGHT}" role="img" '
             f'aria-label="{escape(title)}">',
             f'<text x="{_LEFT}" y="14" font-size="13">{escape(title)} [{escape(unit)}]</text>',
             f'<rect x="{_LEFT}" y="22" width="{plot_w}" height="{plot_h}" fill="none" stroke="#555"/>',
             f'<text x="{_LEFT - 4}" y="28" font-size="11" text-anchor="end">{high:.4g}</text>',
             f'<text x="{_LEFT - 4}" y="{22 + plot_h}" font-size="11" text-anchor="end">{low:.4g}</text>',
             f'<text x="{_LEFT}" y="{_HEIGHT - 6}" font-size="11">{span[0]:.4g} s</text>',
             f'<text x="{_LEFT + plot_w}" y="{_HEIGHT - 6}" font-size="11" text-anchor="end">{span[1]:.4g} s</text>']
    for value in limits:
        for v in (value, -value):
            if low <= v <= high:
                parts.append(f'<line x1="{_LEFT}" x2="{_LEFT + plot_w}" y1="{y(v):.1f}" y2="{y(v):.1f}" '
                             'stroke="#555" stroke-dasharray="4 3"/>')
    for k, (name, values) in enumerate(lines):
        ts, ys = _envelope(t, values)
        keep = np.isfinite(ys)
        points = " ".join(f"{x(a):.1f},{y(b):.1f}" for a, b in zip(ts[keep], ys[keep], strict=True))
        colour = _COLOURS[k % len(_COLOURS)]
        parts.append(f'<polyline fill="none" stroke="{colour}" stroke-width="1.3" points="{points}"/>')
        # The x in full, with no dx: Qt's SVG renderer (the app's plot) ignores dx, and the name then sat on
        # the "0 s" label (slice FIL-25's screenshot).
        parts.append(f'<text x="{_LEFT + _LEGEND_X + 200 * k}" y="{_HEIGHT - 6}" font-size="11" '
                     f'fill="{colour}">{escape(name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def plots(series: dict, case: dict, drive_current_max_A: float | None = None) -> list[str]:
    """The SVG plots of one case's series (design section 9.4)."""
    if "time_s" not in series or len(series["time_s"]) < 2:
        return []
    t = np.asarray(series["time_s"], dtype=float)
    limit_values = dict(case.get("wheel") or {})
    limit_values["current_max_A"] = drive_current_max_A
    rods = case.get("rods")
    specs = _PLOTS
    if rods is not None:
        limit_values.update({f"dipole_max_Am2[{i}]": m for i, m in enumerate(rods["dipole_max_Am2"])})
        specs = tuple((title.format(i=i), unit, tuple(n.format(i=i) for n in names),
                       tuple(n.format(i=i) for n in limits))
                      for i in range(len(rods["dipole_max_Am2"])) for title, unit, names, limits in _ROD_PLOTS)
        specs += _SPACECRAFT_PLOTS
    elif case.get("sensors") is not None:
        specs = _each_unit(_SENSOR_PLOTS.get(case["sensors"]["kind"], ()), len(case["sensors"]["names"]))
        specs += _SENSOR_COMMON
    elif case.get("thrusters") is not None:
        specs = _thruster_specs(series, len(case["thrusters"]["thrust_max_N"])) + _HUB_FORCE_PLOTS + _SPACECRAFT_PLOTS
    out = []
    for title, unit, names, limit_names in specs:
        lines = [(n, np.asarray(series[n], dtype=float)) for n in names if n in series]
        if not lines:
            continue
        limits = [float(limit_values[n]) for n in limit_names if limit_values.get(n) is not None]
        out.append(_svg(title, unit, t, lines, limits))
    return out


def _each_unit(specs: tuple, count: int) -> tuple:
    """``specs`` with a name ``x[{i}]`` as one line for each of the
    ``count`` units (heaters, partitions): the padded inputs stay out."""
    return tuple((title, unit, tuple(n.format(i=i) for n in names for i in (range(count) if "{i}" in n else (0,))),
                  limits) for title, unit, names, limits in specs)


def _thruster_specs(series: dict, count: int) -> tuple:
    """The per-thruster plots of the thrusters that were asked to fire or fired."""
    used = [i for i in range(count)
            if np.nanmax(np.abs(np.asarray(series.get(f"impulse_total_Ns[{i}]", [0.0]), dtype=float))) > 0.0
            or np.nanmax(np.abs(np.asarray(series.get(f"impulse_cmd_total_Ns[{i}]", [0.0]), dtype=float))) > 0.0]
    return tuple((title.format(i=i), unit, tuple(n.format(i=i) for n in names), limits)
                 for i in used for title, unit, names, limits in _THRUSTER_PLOTS)


def _cell(value) -> str:
    if value is None:
        return "-"
    return f"{value:.6g}" if isinstance(value, float) else str(value)


def _table(headers: Sequence[str], rows: Sequence[Sequence], numeric: Sequence[int] = (),
           verdict_column: int | None = None) -> str:
    escape = _html.escape
    out = ["<table><thead><tr>" + "".join(f"<th>{escape(h)}</th>" for h in headers) + "</tr></thead><tbody>"]
    for row in rows:
        cells = []
        for i, value in enumerate(row):
            text = escape(_cell(value))
            if i == verdict_column:
                cells.append(f'<td class="{escape(str(value)).replace(" ", "-")}">{text}</td>')
            else:
                cells.append(f'<td class="number">{text}</td>' if i in numeric else f"<td>{text}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def _summary_html(summary: dict) -> str:
    counts, interface, compiler = summary["counts"], summary["interface"], summary["compiler"]
    rows = [("Project", f"{summary['project_name']} ({summary['project_id']})"),
            ("Scenario", summary["scenario"] or "-"),
            ("Interface", f"{interface['title']} ({interface['kind']} version {interface['version']})"),
            ("Spacecraft and device", f"{summary['spacecraft']}, {summary['device']}"),
            ("Step rate", f"{summary['rate_hz']:g} Hz"), ("Build key", summary["build_key"] or "-"),
            ("Program SHA-256", summary["program_sha256"] or "-"),
            ("Compiler", " ".join(str(compiler[k]) for k in ("name", "version", "target") if compiler[k]) or "-"),
            ("Date (UTC)", summary["created_utc"]),
            ("Cases", f"{counts['passed']} passed, {counts['failed']} failed, {counts['error']} with errors")]
    return _table(("Item", "Value"), rows)


def html(report: dict, series_by_case: dict | None = None, drive_current_max_A: float | None = None) -> str:
    """The report as one offline HTML page: no script, no font, no image
    and no link to fetch; the plots are inline SVG."""
    escape = _html.escape
    summary = report["summary"]
    title = f"Firmware test report: {summary['project_name']}"
    parts = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
             f"<title>{escape(title)}</title>", f"<style>{_STYLE}</style>", "</head>", "<body>",
             f"<h1>{escape(title)}</h1>", "<h2>Summary</h2>", _summary_html(summary)]
    parts.append("<h2>Verdicts</h2>")
    rows = [(v["case"], v["requirement"], v["metric"], v["value"], v["comparator"], v["limit"], v["margin"],
             v["unit"], v["verdict"]) for v in report["verdicts"]]
    parts.append(_table(("Case", "Requirement", "Metric", "Value", "Rule", "Limit", "Margin", "Unit", "Verdict"),
                        rows, numeric=(3, 5, 6), verdict_column=8))
    if report.get("word_size"):
        parts += _word_size_html(report)
    parts.append("<h2>Findings</h2>")
    findings = report["findings"]
    parts.append("<ul>" + "".join(f"<li>{escape(f['kind'])}{': ' + escape(f['case']) if f['case'] else ''}: "
                                  f"{escape(f['text'])}</li>" for f in findings) + "</ul>"
                 if findings else "<p>No findings.</p>")
    for case in report["cases"]:
        parts += _case_html(case, (series_by_case or {}).get(case["id"]), drive_current_max_A)
    parts.append("<h2>What this report cannot hold constant</h2>")
    parts += [f"<p>{escape(text)}</p>" for text in summary["not_constant"]]
    parts += ["</body>", "</html>"]
    return "\n".join(parts) + "\n"


def _word_size_html(report: dict) -> list[str]:
    """The verdicts of the other word size's build beside the report's own (slice FIL-40)."""
    other = report["word_size"]
    parts = [f"<h2>The {other['bits']}-bit build</h2>"]
    if other["error"]:
        return parts + [f"<p>Not run: {_html.escape(other['error'])}</p>"]
    own = {(v["case"], v["metric"], v["signal"]): v for v in report["verdicts"]}
    rows = []
    for row in other["verdicts"]:
        mine = own.get((row["case"], row["metric"], row["signal"]), {})
        rows.append((row["case"], row["metric"], mine.get("value"), mine.get("verdict", ""), row["value"],
                     row["verdict"]))
    parts.append(f"<p>Build key {_html.escape(other['build_key'] or '-')}, program SHA-256 "
                 f"{_html.escape(other['program_sha256'] or '-')}.</p>")
    parts.append(_table(("Case", "Metric", "Value", "Verdict", f"Value ({other['bits']}-bit)",
                         f"Verdict ({other['bits']}-bit)"), rows, numeric=(2, 4), verdict_column=5))
    return parts


def fault_text(fault: dict) -> str:
    """One fault of a case in words: "seized from 2 s to the end (300
    steps)"; a bit flip names its input and bit."""
    what = fault["kind"] if fault["kind"] != "bit_flip" else f"bit {fault['bit']} of {fault['signal']} flipped"
    if fault["kind"] in ("current_bias", "friction"):
        what += f" {fault['value']:g} {'A' if fault['kind'] == 'current_bias' else 'N*m'}"
    until = "the end" if fault["end_s"] is None else f"{fault['end_s']:g} s"
    when = f"at {fault['start_s']:g} s" if fault["kind"] == "bit_flip" else f"from {fault['start_s']:g} s to {until}"
    return f"{what} {when} ({fault['steps_applied']} steps)"


def _case_html(case: dict, series: dict | None, drive_current_max_A: float | None) -> list[str]:
    escape = _html.escape
    verdict_class = escape(case["verdict"]).replace(" ", "-")
    parts = [f"<h2>Case {escape(case['id'])}: {escape(case['title'] or case['kind'])}</h2>",
             f'<p>Verdict: <span class="{verdict_class}">{escape(case["verdict"])}</span>. '
             f"{case['steps']} steps, {case['dropped_steps']} dropped, {case['unwritten_steps']} unwritten.</p>"]
    if case["error"]:
        parts.append(f"<p>Error: {escape(case['error'])}</p>")
    if case.get("faults"):
        parts.append("<p>Faults: " + "; ".join(escape(fault_text(f)) for f in case["faults"]) + ".</p>")
    if series:
        parts += plots(series, case, drive_current_max_A)
    if case["program_output"]:
        parts.append(f"<details><summary>Program output (the last {OUTPUT_TAIL} characters)</summary>"
                     f"<pre>{escape(case['program_output'])}</pre></details>")
    return parts


# ---- the evidence folder -------------------------------------------------------------------------------------

def _firmware_block(report: dict, case: dict) -> dict:
    """The ``firmware`` block of a case's provenance (design section 14)."""
    summary = report["summary"]
    return {"interface": summary["interface"]["kind"], "interface_version": summary["interface"]["version"],
            "build_key": summary["build_key"], "program_sha256": summary["program_sha256"],
            "compiler": summary["compiler"], "device": summary["device"],
            "device_period_s": 1.0 / summary["rate_hz"], "isolation": case["isolation"]}


def write_evidence(folder: str | Path, report: dict, results: Sequence[CaseResult], interface, *,
                   build_record: dict | None = None, scenario_as_run: str | None = None,
                   drive_current_max_A: float | None = None) -> list[Path]:
    """Write the evidence folder of design section 9.5 into ``folder``
    (created if needed); the files written, in order. Raises OSError."""
    from . import codegen

    folder = Path(folder)
    (folder / "cases").mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    def put(relative: str, text: str) -> None:
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        written.append(path)

    series_by_case = {r.case.id: r.bench.series for r in results if _has_series(r)}
    put(REPORT_NAME, json.dumps(report, indent=1, sort_keys=True) + "\n")
    put(HTML_NAME, html(report, series_by_case, drive_current_max_A))
    for case_id, series in series_by_case.items():
        put(f"cases/{case_id}.csv", csv_text(series))
    put("interface/" + interface.header_name, codegen.header(interface))
    put("interface/" + interface.icd_name, codegen.icd(interface))
    if build_record:
        put("build.json", json.dumps(build_record, indent=1, sort_keys=True) + "\n")
    provenance = {"cases": {c["id"]: {"firmware": _firmware_block(report, c)} for c in report["cases"]}}
    put("provenance.json", json.dumps(provenance, indent=1, sort_keys=True) + "\n")
    if scenario_as_run is not None:
        put("scenario_as_run.json", scenario_as_run)
    return written
