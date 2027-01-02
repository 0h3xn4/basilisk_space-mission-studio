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
"""The regression baseline of the transparency work (docs/transparency_audit.md,
Phase 1a): what every template produces today, as fingerprints, so that a
refactor that moves a number is caught.

For each template, :func:`capture` runs it as ``spacemissionstudio run`` does,
capped at :data:`SPAN_DAYS` of simulated time (a Mission Sequence runs in full),
and records:

- every series: its units, columns, sample count, and per column the first,
  last, least, greatest and mean value and 11 evenly spaced samples;
- the events, the run warnings, the run-summary figures, the Mission Output
  rows and the run's seeds and integrator settings;
- the pre-run Explain text and checks;
- for spacecraft with drag, the lifetime over :data:`LIFETIME_YEARS`, with
  the CLI's default Cd (2.2) and with the spacecraft's own;
- for every spacecraft, the propellant budget after the run, or its refusal;
- for a Monte Carlo template, a batch of :data:`MONTE_CARLO_RUNS` runs;
- for spacecraft with a thermal model, its analysis on the run: every
  case's node temperatures, heaters (with their sized power), radiators and
  orbit-average heat flows (``thermal.records.tables``);
- for a scenario with an ``operations`` section, its plan (SRS-F-30): every
  activity, the requests not placed and why, the resource figures and the
  contested passes.

A few templates are also fingerprinted over their whole span
(:data:`LONG_SPANS`, ``tests/golden/long/``), for effects that build up
over days (audit CQ-06).

:func:`compare` reports every difference beyond what two computers can
disagree on (see "How numbers are compared" below).
``scripts/update_golden_outputs.py`` rewrites the stored fingerprints; a
change of a number needs an entry in ``docs/changes.md``.

How numbers are compared
------------------------

The same template, the same Basilisk wheel and the same Python packages do
not give the same last bits on every computer: CI's Linux runners and the
computer that wrote the baseline disagreed on 22 templates, Windows on all
31 (PR #150). What differed, and the rule that follows:

- Every number may differ by :data:`RELATIVE_TOLERANCE` of its quantity's
  scale (a column's greatest magnitude, a figure's own size). Measured on
  well-conditioned outputs: at most 3.8e-7 (a Windows run summary).
- A number near zero, or one that an ill-conditioned calculation gives, may
  also differ by the absolute floor of its unit (:data:`ABSOLUTE_FLOORS`).
  The angles of a circular orbit are the case in point: an arccos near 1
  returns 0 on one computer and 2^-26 = 1.5e-8 rad on another, and the
  argument of periapsis of an orbit with e = 1e-9 moved 1.4e-7 rad.
  Relative orbit elements are lengths made from such angles (a times an
  angle: 0.1 m at 7000 km), so they get their own floor
  (:data:`ANGLE_DERIVED_FLOORS`).
- An angle that wraps (RAAN, argument of periapsis, true anomaly, azimuth,
  longitude) compares modulo 2*pi, and only its first, last and sampled
  values: 0 and 6.283185 rad are one RAAN, and one sample crossing 2*pi
  moves a column's least, greatest and mean values by any amount.
- A sensor's noise comes from Basilisk's GaussMarkov, which draws from
  ``std::normal_distribution``; the C++ standard leaves its algorithm to the
  standard library, so Windows (MSVC) and Linux (libstdc++) draw different
  noise from the same seed. A sensor output (a series or Mission Output
  value under ``sensor.``) is therefore compared value by value only on the
  standard library that recorded it (``rng_library`` in the fingerprint);
  elsewhere only its sample count and its non-finite count are. A
  navigation error (``navigation_error.``: what ``simpleNav`` adds to what
  the flight software is told) is drawn by the same GaussMarkov, so it
  follows the same rule; the attitude it steers is held to the other
  library's tolerance below (template 41). Where the errors are large
  against the attitude (:data:`NAVIGATION_STEERED`: the datasheet errors
  of templates 07, 23 and 26, a sun heading within 0.9 deg), the other
  draws move every attitude-driven output by more than 1 %. There those
  outputs follow the sensor rule too, and only the orbit and pass
  geometry is compared value by value. Their run-summary figures (the
  lowest link margin moved by 7.8e-5 of itself) are held to 1 %. Their
  thermal analysis (template detail wave 3: 23, 26, 35 and 36 carry a
  thermal model) follows the attitude, so its numbers are held to 1 % or
  :data:`STEERED_THERMAL_FLOOR` (0.05 K, W, Wh or duty), whichever is
  larger; its texts still match exactly.
- Template 27's reaction wheels are driven through two flexible arrays
  whose hinge mode is barely damped (0.2 Hz, damping ratio 0.005), which
  amplifies last-bit differences: its wheel speeds moved by 1.04e-6 of
  their scale between two CI runs of the same commit on Linux (PR #266),
  where every other output stays within 1e-6. They are held to
  :data:`AMPLIFIED_SERIES` (about ten times that).
- Template 23's wheel speeds moved by 2.6e-6 of their scale between a
  Linux CI run and a Linux development machine (PR #471). Its torque rods'
  momentum management solves an ill-conditioned field-rod system (Basilisk
  prints "no convergence in 30 svdcmp iterations"), as template 33's does.
  It has the same tolerance as template 27's.
- Template 33's wheel speeds moved by 1.19e-6 of their scale between a
  Linux CI run and a Linux development machine on the same commit (PR
  #372, with NASA MSFC's December 2026 prediction); one sample near
  0.54 mrad/s took the difference. They have the same tolerance as
  template 27's.
- Template 26 has both: two lightly damped wings on drives (1 % damping)
  and that field-rod system. OpenBLAS uses other matrix kernels on a
  processor without AVX-512, and one of its wheel speeds then moves by
  2.39e-6 of its scale on the same machine (PR 631). Its wheel speeds have
  the same tolerance as template 27's.
- Template 48's wing comes to rest at its hinge and keeps a rate of some
  1e-9 rad/s, the integrator's error. Between the two kernels it moved by
  5.6e-9 rad/s. It has a floor of its own (:data:`SERIES_FLOORS`), about
  1/900 of the rate's largest value in the run.
- Every number of a thermal analysis has a floor (:data:`THERMAL_FLOOR`):
  a node's conducted heat, a small difference of large flows, moved by
  1.6e-10 W between the two kernels (template 48, PR 631).
- Template 51's torque rods solve the same ill-conditioned field-rod
  system: on Linux CI its commanded dipoles moved by up to 3.58e-6 and its
  wheel speeds by 1.04e-6 of their scale on one commit, where the
  development machine that recorded them and an earlier CI run matched
  within 1e-6 (PR 559). Both have the same tolerance as template 27's.
  On another library, the least and greatest rod command of templates 34
  and 51 are not compared (:data:`SPIKED_SERIES`). There the rod command
  of template 51 is held to 1 % of its scale (:data:`CROSS_LIBRARY_SERIES`):
  it moved by 7.47e-4 on one Windows runner and by 0 on another, and by
  1.86e-3 on Linux with another start (decision CI-12, PR 632).
- Templates 53 and 54 have two spacecraft joined at their ports. Basilisk
  computes the force of the joint from the difference of two positions
  measured from the Earth's center, and the last bit of such a position is
  1e-9 m. A stiff joint makes a small force and torque of that, and they
  stay in the rates, the wheels, the control torques and the loads of an
  arm's joints. A change of the start by 1e-14 of itself, or OpenBLAS's
  kernels for another processor, moves them on the same machine (measured
  with 14 runs, PR 632). These series have their own tolerance, about ten
  times the largest difference and at most 1 %, on every platform.
  The torque in the joined ports of template 54 is only this noise, so it
  has a floor (:data:`SERIES_FLOORS`). The orbits and all other outputs
  keep the usual tolerance.
- On another standard library (another platform: the baseline is written
  on Linux), every number is held to :data:`CROSS_LIBRARY_DEFAULT_TOLERANCE`
  (1e-5, measured on Windows, audit CQ-06), and the templates in
  :data:`CROSS_LIBRARY_TOLERANCES` to their own value, at most
  :data:`CROSS_LIBRARY_RELATIVE_TOLERANCE` (1 %). A spacecraft whose attitude loop closes through noisy sensors
  carries the other noise into its wheels (4.8e-6 of their scale on
  Windows), and template 21's switching magnetorquer controller moved by
  up to 7.6e-4 of scale between two commits on Windows whose only engine
  change (recorder seed names) changes nothing on Linux, bit for bit. The
  cause was not found (HISTORY.md); a switching controller amplifies any
  last-bit difference, so no small bound can be given. The fine check is
  therefore the recording platform's; elsewhere texts, counts, events and
  warnings still match exactly and numbers within 1 %.

Anything else must match exactly: texts, counts, events, warnings, keys.
A change smaller than these tolerances is not caught; it is still a change,
and ``docs/changes.md`` still needs it.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import math
import re
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

import numpy as np

PACKAGE = Path(__file__).resolve().parents[1] / "spacemissionstudio"
TEMPLATES = PACKAGE / "scenarios" / "templates"
GOLDEN = Path(__file__).resolve().parent / "golden"
# The Eros files a user installs (spacemissionstudio small-bodies --fetch);
# template 31 needs them, as conftest.real_small_body_files does.
REAL_SMALL_BODIES_DIR = Path.home() / ".cache" / "SpaceMissionStudio" / "small_bodies"

SPAN_DAYS = 0.25  # [day] longest simulated span of a template run
LIFETIME_YEARS = 1.0  # [year] lifetime look-ahead
MONTE_CARLO_RUNS = 2  # runs of the Monte Carlo batch
MONTE_CARLO_SPAN_DAYS = 0.05  # [day]
SAMPLES = 11  # evenly spaced samples kept per column
RELATIVE_TOLERANCE = 1e-6  # [-] of each quantity's own scale
# Series that a lightly damped mode amplifies, by (template, series kind):
# their own relative tolerance (module docstring), about ten times measured.
AMPLIFIED_SERIES = {
    ("27_flexible_solar_arrays.json", "rw_speeds"): 1e-5,  # [-] 1.04e-6 measured
    ("26_earth_observation_data_downlink.json", "rw_speeds"): 1e-5,  # [-] 2.39e-6 measured (PR 631)
    ("33_microsat_thermal.json", "rw_speeds"): 1e-5,  # [-] 1.19e-6 measured
    ("23_starter_complete_small_satellite.json", "rw_speeds"): 1e-5,  # [-] 2.6e-6 measured (PR #471)
    ("51_sun_tracking_solar_arrays.json", "mtb_dipole_commanded"): 1e-5,  # [-] 3.58e-6 measured (PR 559)
    ("51_sun_tracking_solar_arrays.json", "rw_speeds"): 1e-5,  # [-] 1.04e-6 measured (PR 559)
    # joined spacecraft (module docstring, PR 632): 4.32e-5 measured, a wheel speed
    **{("53_robotic_arm_catches_a_satellite.json", kind): 4e-4
       for kind in ("rw_speeds", "body_rate_omega_BN_B", "control_torque",
                    *(f"{joint}.{load}" for load in ("joint_force", "joint_torque")
                      for joint in ("sliding.boom stage 1", "sliding.boom stage 2", "hinged.upper arm",
                                    "hinged.forearm", "hinged.gripper")))},
    ("54_separation_and_solar_array_deployment.json", "control_torque"): 1e-2,  # [-] 2.04e-3 measured
    ("54_separation_and_solar_array_deployment.json", "body_rate_omega_BN_B"): 1e-2,  # [-] 8.5e-4 measured
    ("54_separation_and_solar_array_deployment.json", "rw_speeds"): 1.5e-3,  # [-] 1.48e-4 measured
    ("54_separation_and_solar_array_deployment.json", "separation.misalignment"): 1.5e-3,  # [-] 1.5e-4 measured
    ("54_separation_and_solar_array_deployment.json", "separation.force"): 6e-4,  # [-] 6.4e-5 measured
    ("54_separation_and_solar_array_deployment.json", "attitude_sigma_BN"): 3e-5,  # [-] 2.54e-6 measured
    **{("54_separation_and_solar_array_deployment.json", f"hinged.wing {wing}.{load}"): 6e-5  # [-] 5.26e-6 measured
       for wing in ("+z root", "+z fold 1", "-z root", "-z fold 1") for load in ("joint_force", "joint_torque")},
    # torque rods on an ill-conditioned field-rod system (svdcmp), as 51: the step without convergence comes at another
    # time. Measured on Linux (PR 643) with starts changed by 1e-14 to 5e-14 of themselves and OpenBLAS's kernels for
    # other processors. 3.58e-5 on Windows CI, where the other outputs stayed within 1e-5
    ("55_earth_observation_payloads.json", "mtb_dipole_commanded"): 2e-3,  # [-] 2.02e-4 measured
    ("55_earth_observation_payloads.json", "rw_speeds"): 2e-3,  # [-] 1.89e-4 measured
    ("55_earth_observation_payloads.json", "control_torque"): 1.3e-4,  # [-] 1.23e-5 measured
}
# On another C++ standard library (platform) than the one that recorded the
# baseline (module docstring): 7.6e-4 measured, in a switching controller.
CROSS_LIBRARY_RELATIVE_TOLERANCE = 1e-2  # [-]
# On another standard library, a template not listed below is held to
# this (audit CQ-06: 1 % for every template let a Windows regression under
# 1 % pass). Measured on Windows CI (PR #442, 2026-12-14; the golden test
# warns a "golden spread" in the log on another library): 46 of the 50
# fingerprints, the long cases included, were within 1e-6 of the Linux
# baseline, and 1.67e-6 (template 27) and 1.31e-6 (template 36) were the
# largest of the others below 1e-5. About ten times that, as for the
# amplified series.
CROSS_LIBRARY_DEFAULT_TOLERANCE = 1e-5  # [-]
# The templates held to more on another library: the measured spread on
# Windows, about ten times, at most the 1 % above.
# The templates whose attitude control flies on navigation errors drawn so
# large against their attitude that the other library's draws move every
# attitude-driven output beyond 1 % (template detail wave 1, PR #471,
# Windows: 07 up to 0.30 of scale, 23 1.64, 26 3.5e-3). On another library
# those outputs are compared by shape only, as sensor outputs are; their
# orbit and pass geometry still is value by value (:func:`_steered`).
NAVIGATION_STEERED = {"07_attitude_pointing_with_adcs_hardware", "23_starter_complete_small_satellite",
                      "26_earth_observation_data_downlink",
                      # 26's spacecraft and errors, flown by a plan (template detail wave 2)
                      "35_eo_operations_week", "36_constellation_operations",
                      # 07's satellite and errors, tumbling at the start
                      "58_flight_software_in_c"}
# [K, W, Wh, -] absolute floor of a NAVIGATION_STEERED template's thermal
# numbers on another library (module docstring): a temperature near 0 C
# held to 1 % of itself would be held to millikelvin.
STEERED_THERMAL_FLOOR = 0.05
# Outputs of the orbit, not of the attitude: the last part of a series name.
_ORBIT_OUTPUTS = {"position_N", "velocity_N", "has_access", "slant_range", "elevation", "azimuth"}
CROSS_LIBRARY_TOLERANCES: dict[str, float] = {
    # switching magnetorquer controller: 7.6e-4 between two Windows commits (module docstring); 0 on PR #442
    "21_disturbance_torques": CROSS_LIBRARY_RELATIVE_TOLERANCE,
    "23_starter_complete_small_satellite": 2e-4,  # [-] 1.47e-5 measured (14 numbers beyond 1e-6)
    # torque rods on an ill-conditioned field-rod system (svdcmp), as 34: 5.17e-5 of a wheel speed's scale measured
    # on Windows; a change of the orbit by 1e-14 of itself moves one by 1.19e-4 on Linux (PR 626)
    "33_microsat_thermal": 1e-3,
    # torque rods on an ill-conditioned field-rod system (svdcmp), as 23: one wheel-speed sample near
    # 0.06 rad/s moved by 2.36e-5 of scale on Windows when rkf78 took the mid-step environment (PR 532).
    # The steps without convergence come at other times on the two libraries: 4.47e-4 of a wheel speed's
    # scale with Basilisk 2.13.0 (PR 613)
    "34_microsat_flexible_thermal": 1e-3,
    "41_velocity_pointing_with_navigation_errors": CROSS_LIBRARY_RELATIVE_TOLERANCE,  # [-] 1.35e-3 measured
    # the same rods: one commanded dipole moved by 4.1e-5 of its scale on Windows CI (PR 631)
    "48_eo_detailed_thermal": 5e-4,
    # torque rods on an ill-conditioned field-rod system, as 34: 4.57e-5 measured on one Windows machine with
    # OpenBLAS's kernels for AVX-512 processors, 0 there with those for Haswell, Sandy Bridge and Zen. Its rod command
    # moves more and has a tolerance of its own (CROSS_LIBRARY_SERIES, decision CI-12)
    "51_sun_tracking_solar_arrays": 5e-4,
}
# Series held to more than their template on another library (decision CI-12), by (template, series kind), about
# ten times measured, at most 1 %. The rods' command of template 51 moved by 7.47e-4 of its scale on one Windows
# runner (develop d2e76b73, 2026-12-29), where the same tree gave 0 on another, and by 1.86e-3 on Linux with a start
# changed by 3e-14 of itself (PR 632): the step where its field-rod system (svdcmp) does not converge comes at
# another time. Its other outputs stayed within 5e-4.
CROSS_LIBRARY_SERIES = {("51_sun_tracking_solar_arrays.json", "mtb_dipole_commanded"): CROSS_LIBRARY_RELATIVE_TOLERANCE}

# Outputs whose least and greatest values are not compared on another library.
# The commanded dipole leaves its curve for a single step where Basilisk's
# svdcmp does not converge, and the last bits decide which step that is. A
# change of the start by 1e-14 of itself moves it on Linux too: by up to
# 4.9 A*m^2 for one step of 0.5 s, 1 to 3 steps in 17,281 (template 51). In the
# other templates with such rods, the rods' limit sets both values. Measured
# on Windows: 0.0474 of the scale (34) and 0.0901 (51, PR 613). The samples,
# the mean, the first and the last value keep the template's tolerance.
SPIKED_SERIES = {("34_microsat_flexible_thermal.json", "mtb_dipole_commanded"),
                 ("51_sun_tracking_solar_arrays.json", "mtb_dipole_commanded")}

# The long cases (audit CQ-06): a few templates run over their whole span,
# so that effects that build up over days are seen (drag decay, station
# keeping, solar activity past the 104-day chaining of ``long_run``).
# Fingerprinted as the others, in ``tests/golden/long/``; marked slow.
LONG_SPANS = {  # [day] template -> simulated span
    "02_elliptical_orbit_with_perturbations": 3.0,
    "18_leo_station_keeping": 14.0,
    "45_solar_activity_past_104_days": 110.0,
    "50_sun_earth_l2_halo_orbit": 120.0,  # the halo and its drift (decision LP-10), about 10 s
}
LONG_GOLDEN = GOLDEN / "long"

# Absolute floors by unit, each about ten times the largest last-bit
# difference measured across Linux and Windows (module docstring).
ABSOLUTE_FLOORS = {
    "rad": 1e-6,  # [rad] ill-defined angles of near-circular orbits: 1.4e-7 measured
    "deg": math.degrees(1e-6),  # [deg] the same angle floor
    "rad/s": 1e-12,  # [rad/s] body rates that should be zero: 2e-20 measured
    "m/s^2": 1e-9,  # [m/s^2] accelerations that should be zero: 2e-13 measured
    "-": 1e-12,  # [-] eccentricities of circular orbits: 2e-15 measured
    "km": 1e-6,  # [km] the mean semi-major axis change, a difference of two means of 7000 km: 5e-11 measured
    "N*m": 1e-12,  # [N*m]
}
# Floors of one series of one template, about ten times measured (module docstring).
SERIES_FLOORS = {
    ("48_eo_detailed_thermal.json", "solar_array.wing.deflection_rate"): 5e-8,  # [rad/s] 5.6e-9 measured
    ("54_separation_and_solar_array_deployment.json", "separation.torque"): 2.5e-6,  # [N*m] 2.45e-7 measured
}
# Every number of a thermal analysis [degC, W, W*h, or a duty of 1].
THERMAL_FLOOR = 2e-9  # 1.6e-10 W measured
# Relative orbit elements are a (semi-major axis) times angle differences, so
# they inherit the angles' last-bit noise: 0.103 m measured at 7000 km.
ANGLE_DERIVED_FLOORS = {"roe_formation.roe": 1.0, "roe_formation.roe_error": 1.0,  # [m]
                        "roe_formation.min_rn_separation": 1.0}  # [m] from the same elements
# Columns (or whole series) that hold angles that wrap at 2*pi.
WRAPPING_COLUMNS = {"argp", "raan", "true_anomaly", "azimuth"}
WRAPPING_SERIES = {"geo_station_keeping.longitude"}


def rng_library() -> str:
    """The C++ standard library whose ``std::normal_distribution`` Basilisk's
    noise uses on this platform (module docstring). Built with GCC, the Windows
    version draws the numbers of Linux, but Basilisk cuts the seed of its
    Gauss-Markov noise to 32 bits there: its noise is not compared either."""
    windows = "mingw" if "GCC" in sys.version else "msvc"
    return {"win32": windows, "darwin": "libc++"}.get(sys.platform, "libstdc++")

# Provenance keys that change from machine to machine or run to run.
_VOLATILE_PROVENANCE = {"run_started_utc", "dependency_versions", "data_files", "spacemissionstudio_version",
                        "basilisk_version", "qualified_basilisk_version", "basilisk_is_qualified",
                        "scenario_sha256"}
# Fields of a result that name this machine's files (paths, sizes and
# hashes): a lifetime's and a budget's data files, as the run's above.
# Also the calculation traces (engine.trace): they restate the numbers
# recorded here, with their inputs, and tests/test_trace.py recomputes each
# number from its trace; the baseline records the numbers.
# And a lifetime's options (since Phase 9): the ones this capture passed
# itself (max_years, drag_coeff), so inputs, not outputs.
# And a Mission Sequence's command states (since UXR-S6): the integrator's
# state after each labelled command, kept for a solve's goals. The series
# recorded here hold the run itself; tests/test_solve.py checks the states.
_MACHINE_FIELDS = {"data_files", "delta_v_trace", "propellant_trace", "traces", "trace", "related", "options",
                   "command_states"}


def template_paths() -> list[Path]:
    return sorted(TEMPLATES.glob("*.json"))


def _number(value):
    value = float(value)
    return value if math.isfinite(value) else repr(value)  # NaN and inf as text, so the JSON stays standard


def _column(values) -> dict:
    values = np.asarray(values, dtype=float).reshape(-1)
    if values.size == 0:
        return {"n": 0}
    finite = values[np.isfinite(values)]
    picks = np.unique(np.linspace(0, values.size - 1, SAMPLES).round().astype(int))
    summary = {"first": _number(values[0]), "last": _number(values[-1]), "samples": [_number(values[i]) for i in picks]}
    if finite.size:
        summary.update(min=_number(finite.min()), max=_number(finite.max()), mean=_number(finite.mean()))
    summary["non_finite"] = int(values.size - finite.size)
    return summary


def _plain(value):
    """``value`` as JSON: dataclasses, arrays, dates and tuples made plain."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)
                if f.name not in _MACHINE_FIELDS}
    if isinstance(value, np.ndarray):
        return _column(value) if value.ndim <= 1 else [_column(column) for column in value.T]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, (bool, str)) or value is None:
        return value
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return _number(value)
    return repr(value)


def _text(value: str) -> str:
    """``value`` with this machine's paths replaced, so text compares across machines."""
    for path, token in ((PACKAGE, "<package>"), (Path.home(), "<home>"), (Path(tempfile.gettempdir()), "<tmp>")):
        value = value.replace(str(path), token)
    return value


def _texts(values) -> list[str]:
    return [_text(str(v)) for v in values]


def _result(result) -> dict:
    from spacemissionstudio.engine import events as event_model
    from spacemissionstudio.engine import run_summary

    series = {}
    for name in sorted(result.series):
        s = result.series[name]
        series[name] = {"units": s.units, "columns": list(s.columns), "time_s": _column(s.time_s),
                        "data": [_column(s.data[:, i]) for i in range(s.data.shape[1])] if s.data.ndim == 2
                        else [_column(s.data)]}
    events = event_model.extract_events(result)
    provenance = result.provenance.to_dict() if result.provenance is not None else {}
    return {
        "series": series,
        "warnings": _texts(result.warnings),
        "events": [_plain(e) for e in events],
        "summary": [_plain(f) for f in run_summary.summarize(result, events)],
        "provenance": {k: _plain(v) for k, v in sorted(provenance.items()) if k not in _VOLATILE_PROVENANCE},
    }


def _capped(scenario, span_days: float = SPAN_DAYS):
    from spacemissionstudio.schema.command import runs_sequence

    capped = copy.deepcopy(scenario)
    if not runs_sequence(capped.mission_sequence):
        capped.sim_settings.duration_days = min(capped.sim_settings.duration_days, span_days)
    return capped


def _explain(scenario) -> dict:
    from spacemissionstudio.engine import scenario_checks, scenario_explainer

    return {"explanation": _plain(scenario_explainer.explain(scenario)),
            "warnings": _texts(scenario_checks.scenario_warnings(scenario)),
            "plausibility": _texts(scenario_checks.plausibility_warnings(scenario, base_dir=TEMPLATES)),
            "passes": _texts(scenario_checks.pass_summary(scenario))}


def _lifetimes(scenario) -> dict:
    from spacemissionstudio.engine import lifetime

    out = {}
    for sc in scenario.spacecraft:
        if not sc.enable_drag:
            continue
        for label, drag_coeff in (("cd_2.2", 2.2), ("own_cd", None)):
            try:
                end = lifetime.end_of_life(scenario, sc.name, max_years=LIFETIME_YEARS, drag_coeff=drag_coeff)
                out[f"{sc.name}/{label}"] = _plain(end)
            except Exception as exc:  # noqa: BLE001 -- a refusal is an output too
                out[f"{sc.name}/{label}"] = {"refused": f"{type(exc).__name__}: {_text(str(exc))}"}
    return out


# Templates whose budget is also taken with an Isp set, as most templates
# have no orbit thruster and their budget is refused.
BUDGET_WITH_ISP = {"22_starter_first_leo_satellite": 220.0, "26_earth_observation_data_downlink": 220.0}  # [s]


def _budgets(scenario, result, isp_s: float | None = None) -> dict:
    from spacemissionstudio.engine import propellant_budget

    out = {}
    for sc in scenario.spacecraft:
        budget_scenario = scenario
        if isp_s is not None:
            budget_scenario = copy.deepcopy(scenario)
            from spacemissionstudio.schema.scenario import PropellantBudgetConfig

            target = next(s for s in budget_scenario.spacecraft if s.name == sc.name)
            if target.propellant_budget is None:
                target.propellant_budget = PropellantBudgetConfig()
            target.propellant_budget.isp_s = isp_s
        try:
            out[sc.name] = _plain(propellant_budget.compute_budget(budget_scenario, sc.name, result))
        except Exception as exc:  # noqa: BLE001 -- a refusal is an output too
            out[sc.name] = {"refused": f"{type(exc).__name__}: {_text(str(exc))}"}
    return out


def _monte_carlo(scenario) -> dict:
    from spacemissionstudio.engine import monte_carlo_results
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    batch_scenario = copy.deepcopy(scenario)
    batch_scenario.sim_settings.duration_days = min(batch_scenario.sim_settings.duration_days, MONTE_CARLO_SPAN_DAYS)
    batch_scenario.monte_carlo.num_runs = MONTE_CARLO_RUNS
    batch_scenario.monte_carlo.thread_count = 1
    with tempfile.TemporaryDirectory() as folder:
        failed = run_monte_carlo(batch_scenario, batch_scenario.monte_carlo, Path(folder) / "batch")
        batch = monte_carlo_results.load(Path(folder) / "batch")
        names = [sc.name for sc in batch_scenario.spacecraft]
        return {"failed": list(failed),
                "spread": {name: _plain(monte_carlo_results.final_spread(batch, name)) for name in names},
                "runs": _plain(monte_carlo_results.run_table(batch)),
                "summary": _texts(monte_carlo_results.summary_lines(batch))}


@contextlib.contextmanager
def isolated():
    """A home of its own, as tests/conftest.py gives every test: no
    downloaded space weather (the bundled file is used), no installed Earth
    orientation files (IAU_EARTH), and the user's installed Eros files. So
    the fingerprint means the same in a test and in the update script."""
    from spacemissionstudio.engine import earth_orientation, small_bodies, spaceweather

    with tempfile.TemporaryDirectory() as home:
        home = Path(home)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(Path, "home", lambda: home))
            for module, name, value in (
                    (spaceweather, "DEFAULT_CACHE_DIR", home / ".cache" / "SpaceMissionStudio" / "spaceweather"),
                    (earth_orientation, "DEFAULT_DIR", home / ".cache" / "SpaceMissionStudio" / "earth_orientation"),
                    (earth_orientation, "SYSTEM_DIR", home / "share" / "earth_orientation"),
                    (small_bodies, "DEFAULT_DIR", REAL_SMALL_BODIES_DIR),
                    (small_bodies, "SYSTEM_DIR", home / "share" / "small_bodies")):
                stack.enter_context(mock.patch.object(module, name, value))
            yield


def capture(path: Path, span_days: float = SPAN_DAYS) -> dict:
    """The fingerprint of the template at ``path`` (see the module
    docstring), its run capped at ``span_days`` (:data:`LONG_SPANS` for
    the long cases)."""
    with isolated():
        return _capture(path, span_days)


def _capture(path: Path, span_days: float = SPAN_DAYS) -> dict:
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.command import runs_sequence

    scenario = load_scenario(path)
    run = _capped(scenario, span_days)
    service = SimulationService(run)
    command_rows = None
    if runs_sequence(run.mission_sequence):
        from spacemissionstudio.engine.mission_engine import MissionEngine

        # The templates are the app's own: a script block (template 46) runs
        # without the consent a scenario from elsewhere needs.
        result, command_summary = MissionEngine(run, service=service, allow_scripts=True).run()
        command_rows = _plain(command_summary)
        if not command_rows.get("burns"):  # only a sequence with finite burns has a list of them
            command_rows.pop("burns", None)
    else:
        result = service.run()
    fingerprint = {
        "template": path.name,
        "rng_library": rng_library(),
        "span_days": None if runs_sequence(run.mission_sequence) else run.sim_settings.duration_days,
        "explain": _explain(scenario),
        "run": _result(result),
        "mission_output": command_rows,
        "lifetime": _lifetimes(scenario),
        "budget": _budgets(run, result),
    }
    if path.stem in BUDGET_WITH_ISP:
        fingerprint["budget_with_isp"] = _budgets(run, result, BUDGET_WITH_ISP[path.stem])
    if scenario.monte_carlo.enabled:
        fingerprint["monte_carlo"] = _monte_carlo(scenario)
    if any(sc.thermal is not None for sc in run.spacecraft):
        fingerprint["thermal"] = _thermal(run, result, path.parent)
    if getattr(scenario, "operations", None) is not None:
        fingerprint["operations"] = _operations(scenario)
    return fingerprint


def _operations(scenario) -> dict:
    """The operations plan of the template as shipped (its own geometry,
    the whole horizon): every activity, the requests not placed and why,
    each spacecraft's resource figures, the contested passes."""
    from spacemissionstudio.operations import analysis

    plan = analysis.plan(scenario).plan
    return _plain({
        "activities": [[a.id, a.spacecraft, a.type, a.start_s, a.end_s, a.target or a.station or a.request]
                       for a in plan.activities],
        "unscheduled": [[u.request, u.spacecraft, u.reason, u.placed, u.needed] for u in plan.unscheduled],
        "resources": {name: {key: r[key] for key in ("min_soc", "max_memory_bit", "lost_bit", "downlinked_bit")}
                      for name, r in plan.resources.items()},
        "contested_passes": len(plan.contention),
        "score": plan.score.get("value"),
    })


def _thermal(scenario, result, base_dir) -> dict:
    from spacemissionstudio.thermal import analysis, records

    out = {}
    for sc in scenario.spacecraft:
        if sc.thermal is not None:
            done = analysis.analyse(scenario, result, sc.name, base_dir, step_check=False)
            out[sc.name] = _plain(records.tables(done))
    return out


@dataclasses.dataclass(frozen=True)
class _Rule:
    """How the numbers under a part of a fingerprint compare."""

    scale: float | None = None  # greatest magnitude of the quantity, None for a number on its own
    relative: float = RELATIVE_TOLERANCE  # [-] of the scale
    floor: float = 0.0  # absolute floor of its unit
    wraps: bool = False  # an angle that wraps at 2*pi [rad] or 360 [deg]
    period: float = 2.0 * math.pi
    noise_only_shape: bool = False  # a sensor output recorded on another standard library
    spiked: bool = False  # one of SPIKED_SERIES, recorded on another standard library
    template: str = ""  # the fingerprint's template, for AMPLIFIED_SERIES
    cross_library_series: bool = False  # on another library, with CROSS_LIBRARY_SERIES (not when measuring the spread)


def _unit_of_header(header: str) -> str:
    """"sat-1 inclination [deg]" -> "deg"; "" without one."""
    match = re.search(r"\[([^\]]+)\]\s*$", header)
    return match.group(1) if match else ""


def _series_rule(name: str, series: dict, column: str, other_library: bool, base: _Rule) -> _Rule:
    kind = name.split(".", 1)[1] if "." in name else name
    units = series.get("units", "")
    floor = ANGLE_DERIVED_FLOORS.get(kind, ABSOLUTE_FLOORS.get(units, 0.0))
    floor = max(floor, SERIES_FLOORS.get((base.template, kind), 0.0))
    relative = max(base.relative, AMPLIFIED_SERIES.get((base.template, kind), 0.0))
    if base.cross_library_series:
        relative = max(relative, CROSS_LIBRARY_SERIES.get((base.template, kind), 0.0))
    wraps = units in ("rad", "deg") and (column in WRAPPING_COLUMNS or kind in WRAPPING_SERIES)
    return dataclasses.replace(base, relative=relative, floor=floor, wraps=wraps, period=360.0 if units == "deg" else 2.0 * math.pi,
                               spiked=other_library and (base.template, kind) in SPIKED_SERIES,
                               noise_only_shape=other_library and (_is_noise(kind)
                                                                   or _steered(name, base.template)))


def _steered(name: str, template: str) -> bool:
    """An output of a :data:`NAVIGATION_STEERED` template that its attitude
    moves: anything but its orbit and pass geometry."""
    if Path(template).stem not in NAVIGATION_STEERED:
        return False
    kind = name.split(".", 1)[1] if "." in name else name
    return kind.rsplit(".", 1)[-1] not in _ORBIT_OUTPUTS and not kind.startswith("orbit_elements")


def _is_noise(name: str) -> bool:
    """An output GaussMarkov draws (module docstring): a sensor output or a
    navigation error, by its name with or without the spacecraft's."""
    return ".sensor." in f".{name}" or ".navigation_error." in f".{name}"


def cross_library_tolerance(template: str) -> float:
    """The relative tolerance of ``template`` (a file name) on another
    standard library than the recording one."""
    return CROSS_LIBRARY_TOLERANCES.get(Path(template).stem, CROSS_LIBRARY_DEFAULT_TOLERANCE)


def compare(golden, actual, path: str = "", rule: _Rule | None = None,
            cross_library_relative: float | None = None) -> list[str]:
    """Every difference between two fingerprints, as ``path: golden -> actual``,
    beyond what two computers can disagree on (module docstring).
    ``cross_library_relative`` replaces the template's tolerance on another
    standard library (:func:`cross_library_spread` measures with it)."""
    if rule is None and isinstance(golden, dict) and "template" in golden:
        other_library = golden.get("rng_library", "libstdc++") != rng_library()
        template = str(golden.get("template", ""))
        relative = RELATIVE_TOLERANCE
        if other_library:
            relative = (cross_library_relative if cross_library_relative is not None
                        else cross_library_tolerance(template))
        base = _Rule(relative=relative, template=template,
                     cross_library_series=other_library and cross_library_relative is None)
        problems = []
        for key in sorted(set(golden) | set(actual)):
            if key == "rng_library":
                continue
            if key not in actual or key not in golden:
                problems.append(f"{path}/{key}: {'missing now' if key not in actual else 'new'}")
            elif key == "run":
                problems.extend(_compare_run(golden[key], actual[key], f"{path}/run", other_library, base))
            elif key == "mission_output":
                problems.extend(_compare_mission_output(golden[key], actual[key], f"{path}/{key}", other_library,
                                                        base))
            elif key == "monte_carlo":
                problems.extend(_compare_monte_carlo(golden[key], actual[key], f"{path}/{key}", base))
            elif key == "thermal" and other_library and Path(template).stem in NAVIGATION_STEERED:
                steered = dataclasses.replace(base, relative=max(base.relative, CROSS_LIBRARY_RELATIVE_TOLERANCE),
                                              floor=STEERED_THERMAL_FLOOR)
                problems.extend(compare(golden[key], actual[key], f"{path}/{key}", steered))
            elif key == "thermal":
                problems.extend(compare(golden[key], actual[key], f"{path}/{key}",
                                        dataclasses.replace(base, floor=THERMAL_FLOOR)))
            else:
                problems.extend(compare(golden[key], actual[key], f"{path}/{key}", base))
        return problems
    rule = rule or _Rule()
    if isinstance(golden, dict) and isinstance(actual, dict):
        if "min" in golden and "max" in golden and isinstance(golden["min"], float):
            rule = dataclasses.replace(rule, scale=max(abs(golden["min"]), abs(golden["max"]), 1e-300))
        problems = []
        for key in sorted(set(golden) | set(actual)):
            if key not in actual:
                problems.append(f"{path}/{key}: missing now")
            elif key not in golden:
                problems.append(f"{path}/{key}: new")
            elif rule.noise_only_shape and key not in ("n", "non_finite"):
                continue
            elif rule.wraps and key in ("min", "max", "mean"):
                continue
            elif rule.spiked and key in ("min", "max"):
                continue
            else:
                problems.extend(compare(golden[key], actual[key], f"{path}/{key}", rule))
        return problems
    if isinstance(golden, list) and isinstance(actual, list):
        if len(golden) != len(actual):
            return [f"{path}: {len(golden)} items -> {len(actual)}"]
        problems = []
        for i, (g, a) in enumerate(zip(golden, actual)):
            problems.extend(compare(g, a, f"{path}[{i}]", rule))
        return problems
    if isinstance(golden, float) and isinstance(actual, (int, float)) and not isinstance(actual, bool):
        difference = abs(actual - golden)
        if rule.wraps:
            difference = difference % rule.period
            difference = min(difference, rule.period - difference)
        reference = rule.scale if rule.scale is not None else max(abs(golden), 1e-300)
        if difference > max(rule.relative * reference, rule.floor):
            return [f"{path}: {golden!r} -> {actual!r} (difference {difference / reference:.3g} of its scale)"]
        return []
    if golden != actual:
        return [f"{path}: {golden!r} -> {actual!r}"]
    return []


def cross_library_spread(golden: dict, actual: dict) -> tuple[int, float]:
    """On another standard library: how many numbers differ from the
    baseline by more than :data:`RELATIVE_TOLERANCE` of their scale, and
    the largest such difference (0.0 when none). What a template's entry
    in :data:`CROSS_LIBRARY_TOLERANCES` is set from."""
    problems = compare(golden, actual, cross_library_relative=RELATIVE_TOLERANCE)
    found = [float(match.group(1)) for problem in problems
             if (match := re.search(r"\(difference ([0-9.e+-]+|inf|nan) of its scale\)$", problem))]
    return len(problems), max(found, default=0.0)


def _compare_run(golden: dict, actual: dict, path: str, other_library: bool, base: _Rule) -> list[str]:
    problems = []
    for key in sorted(set(golden) | set(actual)):
        if key not in actual or key not in golden:
            problems.append(f"{path}/{key}: {'missing now' if key not in actual else 'new'}")
        elif key == "series":
            problems.extend(_compare_series(golden[key], actual[key], f"{path}/{key}", other_library, base))
        elif key == "summary":
            problems.extend(_compare_figures(golden[key], actual[key], f"{path}/{key}", other_library, base))
        else:
            problems.extend(compare(golden[key], actual[key], f"{path}/{key}", base))
    return problems


def _compare_series(golden: dict, actual: dict, path: str, other_library: bool, base: _Rule) -> list[str]:
    problems = []
    for name in sorted(set(golden) | set(actual)):
        where = f"{path}/{name}"
        if name not in actual or name not in golden:
            problems.append(f"{where}: {'missing now' if name not in actual else 'new'}")
            continue
        g, a = golden[name], actual[name]
        for key in sorted(set(g) | set(a)):
            if key not in a or key not in g:
                problems.append(f"{where}/{key}: {'missing now' if key not in a else 'new'}")
            elif key == "data" and isinstance(g[key], list) and isinstance(a[key], list) and len(g[key]) == len(a[key]):
                columns = g.get("columns") or [""] * len(g[key])
                for i, (gc, ac) in enumerate(zip(g[key], a[key])):
                    column = columns[i] if i < len(columns) else ""
                    problems.extend(compare(gc, ac, f"{where}/data[{i}]",
                                            _series_rule(name, g, column, other_library, base)))
            else:
                problems.extend(compare(g[key], a[key], f"{where}/{key}", base))
    return problems


def _compare_figures(golden: list, actual: list, path: str, other_library: bool, base: _Rule) -> list[str]:
    """Run-summary figures: each value held to its unit's floor. On another
    library a :data:`NAVIGATION_STEERED` template's figures, some of which
    its attitude moves (the lowest link margin, the lowest battery charge),
    are held to :data:`CROSS_LIBRARY_RELATIVE_TOLERANCE`."""
    if len(golden) != len(actual):
        return [f"{path}: {len(golden)} items -> {len(actual)}"]
    if other_library and Path(base.template).stem in NAVIGATION_STEERED:
        base = dataclasses.replace(base, relative=max(base.relative, CROSS_LIBRARY_RELATIVE_TOLERANCE))
    problems = []
    for i, (g, a) in enumerate(zip(golden, actual)):
        unit = g.get("unit", "") if isinstance(g, dict) else ""
        problems.extend(compare(g, a, f"{path}[{i}]", dataclasses.replace(base, floor=ABSOLUTE_FLOORS.get(unit, 0.0))))
    return problems


def _compare_mission_output(golden, actual, path: str, other_library: bool, base: _Rule) -> list[str]:
    """Mission Output rows: a reported value under ``sensor.`` follows the
    sensor rule (module docstring)."""
    if not (isinstance(golden, dict) and isinstance(actual, dict)):
        return compare(golden, actual, path, base)
    problems = []
    for key in sorted(set(golden) | set(actual)):
        if key not in actual or key not in golden:
            problems.append(f"{path}/{key}: {'missing now' if key not in actual else 'new'}")
        elif key == "reports" and isinstance(golden[key], list) and isinstance(actual[key], list) \
                and len(golden[key]) == len(actual[key]):
            for i, (g, a) in enumerate(zip(golden[key], actual[key])):
                for field in sorted(set(g) | set(a)):
                    where = f"{path}/reports[{i}]/{field}"
                    if field not in a or field not in g:
                        problems.append(f"{where}: {'missing now' if field not in a else 'new'}")
                    elif field == "values" and isinstance(g[field], dict) and isinstance(a[field], dict):
                        for name in sorted(set(g[field]) | set(a[field])):
                            if name not in a[field] or name not in g[field]:
                                problems.append(f"{where}/{name}: {'missing now' if name not in a[field] else 'new'}")
                                continue
                            noisy = other_library and (_is_noise(name) or _steered(name, base.template))
                            problems.extend(compare(g[field][name], a[field][name], f"{where}/{name}",
                                                    dataclasses.replace(base, noise_only_shape=noisy)))
                    else:
                        problems.extend(compare(g[field], a[field], where, base))
        else:
            problems.extend(compare(golden[key], actual[key], f"{path}/{key}", base))
    return problems


def _compare_monte_carlo(golden: dict, actual: dict, path: str, base: _Rule) -> list[str]:
    """The batch: each column of the run table held to the floor of the unit
    in its header ("sat-1 inclination [deg]")."""
    problems = []
    for key in sorted(set(golden) | set(actual)):
        if key not in actual or key not in golden:
            problems.append(f"{path}/{key}: {'missing now' if key not in actual else 'new'}")
        elif key == "runs" and len(golden[key]) == 2 == len(actual[key]):
            headers, rows = golden[key]
            problems.extend(compare(headers, actual[key][0], f"{path}/runs[0]", base))
            if len(rows) != len(actual[key][1]):
                problems.append(f"{path}/runs[1]: {len(rows)} items -> {len(actual[key][1])}")
                continue
            for r, (g_row, a_row) in enumerate(zip(rows, actual[key][1])):
                if len(g_row) != len(a_row):
                    problems.append(f"{path}/runs[1][{r}]: {len(g_row)} items -> {len(a_row)}")
                    continue
                for c, (g, a) in enumerate(zip(g_row, a_row)):
                    unit = _unit_of_header(headers[c]) if c < len(headers) else ""
                    problems.extend(compare(g, a, f"{path}/runs[1][{r}][{c}]",
                                            dataclasses.replace(base, floor=ABSOLUTE_FLOORS.get(unit, 0.0))))
        else:
            problems.extend(compare(golden[key], actual[key], f"{path}/{key}", base))
    return problems
