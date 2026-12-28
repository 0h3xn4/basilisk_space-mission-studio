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
"""The wheel imbalance jitter measured in a short Basilisk run (review
idea I42-06, decision WJ-6), next to the estimate of
:mod:`engine.wheel_jitter`.

The run holds one spacecraft's hub (its mass, inertia and centre of
mass) and its reaction wheels as Basilisk's ``JitterSimple`` model, each
turning at the speed :mod:`engine.wheel_jitter` takes (or a speed given),
with no gravity, no other effector and no flight software: the hub alone,
as the estimate assumes. The step gives each period of the fastest wheel
:data:`STEPS_PER_PERIOD` steps; the run lasts :data:`PERIODS` periods of the
slowest wheel, at least :data:`MIN_DURATION_S`.

The attitude is read as a rotation vector from the start (four times
the arctangent of the MRP's length, along it). The body starts at rest,
so it also drifts slowly; a least-squares fit of a quadratic plus a sine
and a cosine at each wheel frequency takes the drift out and gives the
measured amplitude per frequency and body axis. The spectrum is the
amplitude spectrum of the attitude less the quadratic (a Hann window,
scaled so a sine shows its amplitude).

Basilisk is imported here; nothing in the GUI imports this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import wheel_jitter

#: [-] Steps per period of the fastest wheel.
STEPS_PER_PERIOD = 64
#: [-] Periods of the slowest wheel the run lasts.
PERIODS = 60
#: [s] The shortest run.
MIN_DURATION_S = 1.0
#: The wheel params the run passes on (geometry, inertia, type): friction, torque limits and the like stay out.
_RUN_KEYS = ("rw_type", "maxMomentum", "Js", "Omega_max", "rWB_B")


class JitterRunError(Exception):
    """The run cannot be made: no wheel with an imbalance and a speed."""


@dataclass(frozen=True)
class MeasuredTone:
    """One wheel frequency in the run: the wheels at it, the measured
    amplitude per body axis [rad] and the estimate's (the wheels' swings
    added with the phase they have at the start of the run)."""

    frequency_hz: float
    wheels: tuple  # tuple[str]
    measured_rad: tuple  # (x, y, z) [rad]
    estimated_rad: tuple  # (x, y, z) [rad]


@dataclass(frozen=True)
class JitterRun:
    """A short run's result: the step and the duration [s], each tone, the
    RMS of the attitude less its drift per body axis [rad], and the
    spectrum (frequencies [Hz], amplitude per body axis [rad])."""

    spacecraft: str
    step_s: float
    duration_s: float
    tones: tuple  # tuple[MeasuredTone]
    rms_rad: tuple  # (x, y, z) [rad]
    spectrum_hz: np.ndarray
    spectrum_rad: np.ndarray  # shape (n, 3)
    skipped: tuple  # tuple[str]: wheels with an imbalance and no speed
    with_modes: tuple = ()  # tuple[str]: run wheels whose rotor modes the run and this estimate leave out (WJ-14)

    def spectrum_rows(self) -> list[tuple]:
        """The spectrum as CSV rows, angles in arcsec."""
        rows: list[tuple[str, ...]] = [("Frequency [Hz]", "x [arcsec]", "y [arcsec]", "z [arcsec]")]
        rows += [(f"{f:.6g}",) + tuple(f"{v * wheel_jitter.ARCSEC_PER_RAD:.6g}" for v in amplitude)
                 for f, amplitude in zip(self.spectrum_hz, self.spectrum_rad)]
        return rows


def _rotation_vectors(sigma: np.ndarray) -> np.ndarray:
    """[rad] The rotation vector of each MRP row: ``4 atan(|s|) s / |s|``."""
    norm = np.linalg.norm(sigma, axis=1)
    scale = np.where(norm > 0.0, 4.0 * np.arctan(norm) / np.where(norm > 0.0, norm, 1.0), 4.0)
    return sigma * scale[:, None]


def fit_tones(time_s: np.ndarray, signal: np.ndarray, frequencies_hz) -> tuple:
    """``(amplitudes, residual)``: a least-squares fit of ``signal`` (n x 3)
    by a quadratic plus a sine and a cosine at each frequency; the
    amplitude per frequency and axis (len(frequencies) x 3) and the signal
    less the quadratic."""
    t = time_s - time_s[0]
    columns = [np.ones_like(t), t, t * t]
    for f in frequencies_hz:
        columns += [np.cos(2.0 * math.pi * f * t), np.sin(2.0 * math.pi * f * t)]
    design = np.column_stack(columns)
    coefficients, *_ = np.linalg.lstsq(design, signal, rcond=None)
    tones = coefficients[3:].reshape(len(frequencies_hz), 2, 3)
    amplitudes = np.hypot(tones[:, 0, :], tones[:, 1, :])
    return amplitudes, signal - design[:, :3] @ coefficients[:3]


def spectrum(time_s: np.ndarray, signal: np.ndarray) -> tuple:
    """``(frequencies [Hz], amplitudes (m x 3))``: the one-sided amplitude
    spectrum of ``signal`` with a Hann window, scaled so a sine shows its
    amplitude."""
    n = len(time_s)
    window = np.hanning(n)
    step = float(time_s[1] - time_s[0])
    transform = np.fft.rfft(signal * window[:, None], axis=0)
    return np.fft.rfftfreq(n, step), 2.0 * np.abs(transform) / window.sum()


def _estimate(imbalances: list, inertia, center_of_mass) -> np.ndarray:
    """[rad] The rigid-hub swing per axis of wheels at one frequency, each
    with the phase Basilisk gives its rotor at the start (``w2Hat0_B``)."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities import simIncludeRW

    inertia = np.asarray(inertia, dtype=float).reshape(3, 3)
    total = np.zeros(3, dtype=complex)
    for imbalance in imbalances:
        factory = simIncludeRW.rwFactory()
        payload = factory.create("custom", list(imbalance.spin_axis), Js=1.0, useMaxTorque=False)
        w2 = np.asarray(payload.w2Hat0_B, dtype=float).reshape(3)
        w3 = np.cross(np.asarray(imbalance.spin_axis), w2)
        arm = np.asarray(imbalance.position_m) - np.asarray(center_of_mass, dtype=float)
        u = imbalance.static_kg_m * np.cross(arm, w2) + imbalance.dynamic_kg_m2 * w2
        v = imbalance.static_kg_m * np.cross(arm, w3) + imbalance.dynamic_kg_m2 * w3
        total += np.linalg.solve(inertia, u) - 1j * np.linalg.solve(inertia, v)
    return np.abs(total)


def run(sc, speeds_rpm: dict | None = None, steps_per_period: int = STEPS_PER_PERIOD,
        periods: int = PERIODS) -> JitterRun:
    """Run spacecraft ``sc``'s wheels with their imbalance (module
    docstring). ``speeds_rpm`` gives a wheel's speed by its name, over the
    one :mod:`engine.wheel_jitter` takes."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging
    from Basilisk.simulation import reactionWheelStateEffector, spacecraft
    from Basilisk.utilities import SimulationBaseClass, macros, simIncludeRW

    speeds_rpm = dict(speeds_rpm or {})
    imbalances, skipped = [], []
    params_by_name = {a.name: a.params for a in sc.actuators if a.kind == "reaction_wheel"}
    for imbalance in wheel_jitter.wheel_imbalance(sc):
        if not imbalance.has_imbalance:
            continue
        rpm = speeds_rpm.get(imbalance.wheel, imbalance.speed_rpm)
        if not rpm:
            skipped.append(imbalance.wheel)
            continue
        imbalances.append((imbalance, abs(float(rpm))))
    if not imbalances:
        raise JitterRunError(f"{sc.name}: no reaction wheel has both an imbalance and a speed")
    frequencies = sorted({rpm / 60.0 for _, rpm in imbalances})
    step_ns = max(1000, int(1e9 / (frequencies[-1] * steps_per_period)))  # [ns]
    duration_s = max(MIN_DURATION_S, periods / frequencies[0])  # [s]

    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("jitter")
    process.addTask(sim.CreateNewTask("jitter_task", step_ns))
    body = spacecraft.Spacecraft()
    body.ModelTag = f"{sc.name}_jitter"
    body.hub.mHub = float(sc.dry_mass_kg)
    body.hub.r_BcB_B = [[float(v)] for v in sc.center_of_mass_b_m]
    body.hub.IHubPntBc_B = np.asarray(sc.inertia_kg_m2, dtype=float).reshape(3, 3).tolist()
    factory = simIncludeRW.rwFactory()
    for imbalance, rpm in imbalances:
        params = params_by_name[imbalance.wheel]
        kwargs = {key: params[key] for key in _RUN_KEYS if key in params and key != "rw_type"}
        for key in ("maxMomentum", "Js", "Omega_max"):
            if key in kwargs:
                kwargs[key] = float(kwargs[key])
        if "rWB_B" in kwargs:
            kwargs["rWB_B"] = [float(v) for v in kwargs["rWB_B"]]
        wheel = factory.create(params.get("rw_type", "custom"), list(imbalance.spin_axis), Omega=float(rpm),
                               RWModel=messaging.JitterSimple, useMaxTorque=False, **kwargs)
        wheel.U_s = imbalance.static_kg_m
        wheel.U_d = imbalance.dynamic_kg_m2
        if wheel.Omega_max > 0.0:  # the run turns the wheel at the speed asked, even above its limit
            wheel.Omega_max = max(wheel.Omega_max, 1.01 * rpm * macros.RPM)
    wheels = reactionWheelStateEffector.ReactionWheelStateEffector()
    wheels.ModelTag = f"{sc.name}_jitter_wheels"
    factory.addToSpacecraft(wheels.ModelTag, wheels, body)
    sim.AddModelToTask("jitter_task", wheels, 20)
    sim.AddModelToTask("jitter_task", body, 10)
    recorder = body.scStateOutMsg.recorder()
    sim.AddModelToTask("jitter_task", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(duration_s))
    sim.ExecuteSimulation()

    time_s = np.asarray(recorder.times(), dtype=float) * 1e-9
    angles = _rotation_vectors(np.asarray(recorder.sigma_BN, dtype=float))
    amplitudes, detrended = fit_tones(time_s, angles, frequencies)
    tones = []
    for index, frequency in enumerate(frequencies):
        members = [imbalance for imbalance, rpm in imbalances if math.isclose(rpm / 60.0, frequency)]
        estimate = _estimate(members, sc.inertia_kg_m2, sc.center_of_mass_b_m)
        tones.append(MeasuredTone(frequency, tuple(m.wheel for m in members),
                                  tuple(float(v) for v in amplitudes[index]), tuple(float(v) for v in estimate)))
    hz, amplitude = spectrum(time_s, detrended)
    rms = np.sqrt(np.mean((detrended - detrended.mean(axis=0)) ** 2, axis=0))
    with_modes = tuple(imbalance.wheel for imbalance, _ in imbalances if imbalance.modes is not None)
    return JitterRun(sc.name, step_ns * 1e-9, duration_s, tuple(tones), tuple(float(v) for v in rms), hz, amplitude,
                     tuple(skipped), with_modes)


def report_lines(result: JitterRun) -> list[str]:
    """A run's result as text: one row per tone, measured beside the
    estimate, then the RMS per axis."""
    arcsec = wheel_jitter.ARCSEC_PER_RAD
    lines = [f"{result.spacecraft}: wheel imbalance jitter measured in a Basilisk run of {result.duration_s:.4g} s, "
             f"step {result.step_s * 1e3:.4g} ms (JitterSimple wheels, hub only)"]
    header = ("Frequency [Hz]", "Wheels", "Measured x/y/z [arcsec]", "Estimate x/y/z [arcsec]")
    rows = [header] + [(f"{tone.frequency_hz:.4g}", ", ".join(tone.wheels),
                        " / ".join(f"{v * arcsec:.4g}" for v in tone.measured_rad),
                        " / ".join(f"{v * arcsec:.4g}" for v in tone.estimated_rad)) for tone in result.tones]
    widths = [max(len(row[k]) for row in rows) for k in range(len(header))]
    for row in rows:
        lines.append("  " + "  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip())
    lines.append("  RMS of the attitude less its drift, x/y/z [arcsec]: "
                 + " / ".join(f"{v * arcsec:.4g}" for v in result.rms_rad))
    if result.skipped:
        lines.append("  not run (no speed): " + ", ".join(result.skipped))
    if result.with_modes:
        lines.append("  rotor modes left out here (JitterSimple has none; the estimate beside it leaves them out "
                     "too): " + ", ".join(result.with_modes))
    return lines
