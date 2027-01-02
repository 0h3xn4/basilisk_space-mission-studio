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
"""References from python-control (BSD-3-Clause): discrete filters, stability
margins and step responses.

    python control_refs.py"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import control
import numpy as np
import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

PROGRAM, MADE_WITH = f"python-control {control.__version__}", "control_refs.py"


def continuous(given) -> tuple[control.TransferFunction, float]:
    """The filter as docs/models defines it, and the frequency [rad/s] that the transform keeps."""
    w, z = 2.0 * math.pi * given["frequency_hz"], given.get("damping", 0.0)
    if given["kind"] == "low_pass":
        return control.tf([w], [1.0, w]), w
    if given["kind"] == "low_pass_2":
        return control.tf([w * w], [1.0, 2.0 * z * w, w * w]), w
    if given["kind"] == "notch":
        return control.tf([1.0, 2.0 * z * w * given["depth"], w * w], [1.0, 2.0 * z * w, w * w]), w
    pole = 2.0 * math.pi * given["pole_hz"]
    return control.tf([1.0 / w, 1.0], [1.0 / pole, 1.0]), math.sqrt(w * pole)


def discrete(given, step: float) -> control.TransferFunction:
    law, kept = continuous(given)
    return control.sample_system(law, step, method="bilinear", prewarp_frequency=kept)


def limit_db(body, law, upward: bool) -> float:
    """The gain [dB] where a closed pole leaves the unit circle (up), or the lowest stable gain (down), by bisection;
    -1 or 1: none within 100 dB."""
    def stable(db: float) -> bool:
        return max(abs(control.feedback(control.series(body, law, control.ss([], [], [], [[10.0 ** (db / 20.0)]], body.dt)),
                                        1).poles())) < 1.0

    size, sign = 0.0, 1.0 if upward else -1.0
    while stable(sign * size):
        size += 0.5
        if size > 100.0:
            return -sign
    good, bad = size - 0.5, size
    while bad - good > 1e-7:
        middle = 0.5 * (good + bad)
        good, bad = (middle, bad) if stable(sign * middle) else (good, middle)
    return sign * good


def margins(opened) -> dict:
    """The phase and the delay margin over every crossing, as python-control finds them."""
    _gains, phases, _distances, _w_gain, w_phase, _w = control.stability_margins(opened, returnall=True)
    delay = min(math.radians(p % 360.0) / w for p, w in zip(phases, w_phase, strict=True))
    return {"phase_deg": float(min(abs(p) for p in phases)), "crossover_hz": float(max(w_phase) / (2.0 * math.pi)),
            "delay_s": delay}


def released(whole, axis: int, steps: int, step: float) -> dict:
    """The settling time and the overshoot of an angle released from 1 at rest."""
    start = np.zeros(whole.nstates)
    start[axis] = 1.0
    answer = control.initial_response(whole, np.arange(steps) * step, start).outputs[axis]
    outside = np.flatnonzero(np.abs(answer) > 0.02)
    return {"settling_s": float((outside[-1] + 1) * step), "overshoot": max(0.0, float(-answer.min()))}


def coupled() -> None:
    """CTL-05: loops about three axes that act on each other, each opened at one torque with the others closed."""
    inverse, found, sampled = np.linalg.inv(np.reshape(cases.COUPLED_INERTIA, (3, 3))), {}, {}
    none = np.zeros((3, 3))
    for name, loop in cases.COUPLED_LOOPS.items():
        step = loop["step_s"]
        body = control.sample_system(control.ss(np.block([[none, np.eye(3)], [none, none]]), np.vstack([none, inverse]),
                                                np.eye(6), np.zeros((6, 3))), step, method="zoh")
        if "matrix" in loop:
            gains = np.array(loop["matrix"])
            law = control.ss([], [], [], gains[:, :6], step)
            if gains.shape[1] == 9:  # the integral of the angle counts this step's angle
                both = gains[:, :6] + np.hstack([gains[:, 6:] * step, none])
                law = control.ss(np.eye(3), np.hstack([step * np.eye(3), none]), gains[:, 6:], both, step)
        else:
            law = control.sample_system(control.ss(*(np.array(loop[k]) for k in "abcd")), step,
                                        method=loop.get("method", "bilinear"))
            sampled[name] = {k: np.asarray(m).tolist() for k, m in zip("abcd", (law.A, law.B, law.C, law.D), strict=True)}
        opened, whole = control.series(body, law), control.feedback(body, law)
        slowest = float(-step / math.log(max(abs(whole.poles()))))
        axes = []
        for axis in range(3):
            others = np.diag([0.0 if k == axis else 1.0 for k in range(3)])
            one = control.feedback(opened, control.ss([], [], [], others, step))[axis, axis]
            one = control.ss(one.A, one.B, one.C, one.D, step)
            # From the frequency response: a polynomial of this many states has lost its figures (its gain is not 1 at the
            # crossover that it gives).
            seen = control.frequency_response(one, np.geomspace(1e-3, 0.999 * math.pi / step, 20000))
            measured = margins(control.frd(seen.complex, seen.omega, smooth=True))
            gain = abs(one(np.exp(2j * math.pi * measured["crossover_hz"] * step)))
            assert abs(gain - 1.0) < 1e-6, f"{name}: the gain is {gain} at the crossover"
            still = control.ss([], [], [], [[1.0]], step)
            axes.append({**measured, "gain_db": limit_db(one, still, True), "low_gain_db": limit_db(one, still, False),
                         "slowest_s": slowest, **released(whole, axis, math.ceil(12.0 * slowest / step), step)})
        found[name] = axes
    reference_file.write("control_coupled", PROGRAM, MADE_WITH, {"loops": cases.COUPLED_LOOPS, "inertia": cases.COUPLED_INERTIA},
                         {"loops": found, "sampled": sampled},
                         "margins about each axis with the loops of the others closed; gain_db -1 or low_gain_db 1: none; "
                         "sampled: the matrices of the laws with states at their step")


def loops() -> None:
    step_filters = {name: discrete(given, 0.1) for name, given in cases.FILTERS.items()}
    filters = {name: [*(f.num[0][0] / f.den[0][0][0]), *(f.den[0][0][1:] / f.den[0][0][0])] for name, f in step_filters.items()}
    found = {}
    for name, loop in cases.LOOPS.items():
        step, axes = loop["step_s"], []
        for kp, kd, ki, moment in zip(loop["kp"], loop["kd"], loop["ki"], cases.LOOP_INERTIA, strict=True):
            body = control.sample_system(control.ss([[0.0, 1.0], [0.0, 0.0]], [[0.0], [1.0 / moment]], np.eye(2),
                                                    np.zeros((2, 1))), step, method="zoh")
            law = control.ss([], [], [], [[kp, kd]], step)
            if ki:  # the integral of the angle counts this step's angle
                law = control.ss([[1.0]], [[step, 0.0]], [[ki]], [[kp + ki * step, kd]], step)
            for kind in loop["filters"]:
                law = control.series(law, control.ss(discrete(cases.FILTERS[kind], step)))
            opened = control.series(body, law)
            row = {**margins(opened), "gain_db": limit_db(body, law, True), "low_gain_db": limit_db(body, law, False)}
            closed = control.feedback(opened, 1)
            row["slowest_s"] = float(-step / math.log(max(abs(closed.poles()))))
            # Released from an angle of 1 at rest: the response of the angle.
            row.update(released(control.feedback(body, law), 0, math.ceil(12.0 * row["slowest_s"] / step), step))
            axes.append(row)
        found[name] = axes
    run = cases.MARGIN_RUN
    body = control.tf([1.0], [run["inertia_kg_m2"], 0.0, 0.0])
    smooth = margins(body * control.tf([run["P"], run["K"] / 4.0], [1.0]))
    sampled = control.sample_system(control.ss([[0.0, 1.0], [0.0, 0.0]], [[0.0], [1.0 / run["inertia_kg_m2"]]], np.eye(2),
                                               np.zeros((2, 1))), run["step_s"], method="zoh")
    law = control.ss([], [], [], [[run["K"] / 4.0, run["P"]]], run["step_s"])
    stepped = {"gain_db": limit_db(sampled, law, True)}
    delays = 0
    while True:  # the most whole steps of delay with which the sampled loop is stable
        late = control.series(sampled, law, control.ss(control.tf([1.0], [1.0] + [0.0] * (delays + 1), run["step_s"])))
        if max(abs(control.feedback(late, 1).poles())) >= 1.0:
            break
        delays += 1
    reference_file.write("control_loops", PROGRAM, MADE_WITH,
                         {"filters": cases.FILTERS, "loops": cases.LOOPS, "inertia": cases.LOOP_INERTIA, "run": run},
                         {"filters": filters, **found, "run_continuous": smooth, "run_sampled": stepped,
                          "run_delay_steps": delays},
                         "filters: numerator, then the denominator after its first 1; loops: margins about each axis; "
                         "gain_db -1 or low_gain_db 1: none")


if __name__ == "__main__":
    loops()
    coupled()
