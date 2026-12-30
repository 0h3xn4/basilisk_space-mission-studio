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
"""Faults on the wheel bench (firmware-in-the-loop slice FIL-42; design
section 15.3): a case's ``faults`` change what the firmware reads and
what the wheel does, each on its schedule.

- ``encoder_off``: the measured speed reads 0 and the encoder count
  stops, as Basilisk's encoder in its ``SIGNAL_OFF`` state.
- ``encoder_stuck``: both keep the values they had when the fault began
  (``SIGNAL_STUCK``).
- ``current_bias``: ``value`` [A] added to the measured current.
- ``friction``: a torque of ``value`` [N*m] against the wheel's motion,
  never more than stops the wheel in one step. The wheel's own torque
  limit applies to the motor's torque and the friction together.
- ``seized``: the wheel's speed is set to 0 at each step and the motor's
  torque does not reach it, so it stands still whatever the motor does
  (a torque could not stop it: Basilisk holds a wheel's torque to its
  limit).
- ``bit_flip``: bit ``bit`` of the input ``signal`` as the firmware reads
  it (its 32-bit integer or float) flipped for the one step at
  ``start_s``.

The motor drive and the recorded motor torque are the drive's own: a
fault acts on the sensors and on the wheel.

The rods' bench (slice FIL-30) has :class:`RodFaults`: ``current_bias``
on one rod's measured current (``unit``) or on each, ``magnetometer_off``
(the field reads 0) and ``magnetometer_stuck`` (it keeps its value at the
start), ``coil_open`` (the rod's coil carries no current and makes no
dipole) and ``bit_flip`` of one input, an array's element as
``name[i]``. ``MtbEffector`` always gets the true field.

The thrusters' bench (slice FIL-31) has :class:`ValveFaults`:
``valve_stuck_closed`` and ``valve_stuck_open`` on one thruster's valve
(``unit``) or on each, and ``bit_flip`` of one input. A stuck valve's
position switch tells the truth: the firmware can see the fault.

The sensor bench (slice FIL-32) has :class:`SensorFaults`: ``sensor_off``
(the reading is 0) and ``sensor_stuck`` (it keeps its value at the start)
on one cell or axis (``unit``) or on each, and ``bit_flip`` of one input.
The sensor's kit names the inputs that are its reading.
"""
from __future__ import annotations

import math
import struct
from copy import copy
from collections.abc import Callable, Sequence

import numpy as np

INTEGER_INPUTS = ("cmd_mode", "cmd_seq", "encoder_count", "valve_state", "sample_count", "imu_status", "frame_count",
                   "st_status", "sections_on", "packets_in", "link_access", "lost_packets")
SIGNED_INPUTS = ("field_counts", "rate_counts", "accel_counts")  # int32_t


def flip_bit(name: str, value, bit: int):
    """``value`` of the input ``name`` with ``bit`` flipped in its 32-bit
    form: an unsigned or signed integer, or a float (``float`` in the
    interface)."""
    base = name.split("[")[0]
    if base in INTEGER_INPUTS:
        return (int(value) ^ (1 << bit)) & 0xFFFFFFFF
    if base in SIGNED_INPUTS:
        word = (int(value) & 0xFFFFFFFF) ^ (1 << bit)
        return word - (1 << 32) if word & 0x80000000 else word
    word = struct.unpack("<I", struct.pack("<f", float(value)))[0] ^ (1 << bit)
    return struct.unpack("<f", struct.pack("<I", word))[0]


def acting_steps(fault, steps: int, period_ns: int) -> np.ndarray:
    """For each step of a bench, whether ``fault`` acts in it."""
    times = np.arange(steps, dtype=np.int64) * int(period_ns) * 1e-9  # [s]
    if fault.kind == "bit_flip":
        return (times >= fault.start_s) & (times < fault.start_s + int(period_ns) * 1e-9)
    return (times >= fault.start_s) & (times < (math.inf if fault.end_s is None else fault.end_s))


class BenchFaults:
    """The faults of one bench case: :meth:`inputs` changes the firmware's
    inputs of a step, :meth:`torque` the torque on the wheel."""

    def __init__(self, faults: Sequence):
        self.faults = list(faults)
        self._held: dict[int, dict] = {}  # an encoder fault's values at its start, by fault index
        self.steps_active = [0] * len(self.faults)

    def __bool__(self) -> bool:
        return bool(self.faults)

    def inputs(self, t: float, values: dict, period_s: float) -> dict:
        """The inputs of the step at ``t`` [s] with the faults that act
        (``values`` itself without faults)."""
        if not self.faults:
            return values
        out = dict(values)
        for index, fault in enumerate(self.faults):
            if fault.kind == "bit_flip":
                if fault.start_s <= t < fault.start_s + period_s:
                    out[fault.signal] = flip_bit(fault.signal, out[fault.signal], fault.bit)
                    self.steps_active[index] += 1
                continue
            if not fault.active(t):
                self._held.pop(index, None)
                continue
            self.steps_active[index] += fault.kind in ("encoder_off", "encoder_stuck", "current_bias")
            if fault.kind == "current_bias":
                out["current_meas_A"] = out["current_meas_A"] + fault.value
            elif fault.kind in ("encoder_off", "encoder_stuck"):
                held = self._held.setdefault(index, {"speed_meas_rad_s": out["speed_meas_rad_s"],
                                                     "encoder_count": out["encoder_count"]})
                out["encoder_count"] = held["encoder_count"]
                out["speed_meas_rad_s"] = 0.0 if fault.kind == "encoder_off" else held["speed_meas_rad_s"]
        return out

    def schedule(self, steps: int, period_ns: int) -> list[np.ndarray]:
        """For each fault, whether it acts in each step (for the bench in
        C++). In a seized wheel, no friction acts."""
        found = [acting_steps(fault, steps, period_ns) for fault in self.faults]
        for fault, acts in zip(self.faults, found, strict=True):
            if fault.kind == "friction":
                for other, seized in zip(self.faults, found, strict=True):
                    acts &= ~seized if other.kind == "seized" else True
        return found

    def count(self, active: list[np.ndarray], begun: int, done: int) -> None:
        """After a run in C++: the steps in which each fault acted. The
        faults of the wheel act once the firmware has answered."""
        self.steps_active = [int(np.count_nonzero(acts[:done if fault.kind in ("friction", "seized") else begun]))
                             for fault, acts in zip(self.faults, active, strict=True)]

    def seized(self, t: float) -> bool:
        """A ``seized`` fault acts at ``t`` [s]: the bench holds the wheel."""
        held = False
        for index, fault in enumerate(self.faults):
            if fault.kind == "seized" and fault.active(t):
                self.steps_active[index] += 1
                held = True
        return held

    def wheel_torque(self, t: float, motor_torque: float, speed: float, inertia: float, period_s: float,
                     hold: Callable[[], None]) -> float:
        """[N*m] The torque on the wheel at ``t`` [s]. A seized wheel is
        held (``hold()`` sets its speed to 0) and gets no torque."""
        if not self.faults:
            return motor_torque
        if self.seized(t):
            hold()
            return 0.0
        return self.torque(t, motor_torque, speed, inertia, period_s)

    def torque(self, t: float, motor_torque: float, speed: float, inertia: float, period_s: float) -> float:
        """[N*m] The torque on the wheel at ``t`` [s]: the motor's, with
        the friction faults that act."""
        stopping = -inertia * speed / period_s  # [N*m] the torque that stops the wheel within the step
        torque = motor_torque
        for index, fault in enumerate(self.faults):
            if fault.kind != "friction" or not fault.active(t):
                continue
            self.steps_active[index] += 1
            drag = -math.copysign(fault.value, speed) if speed != 0.0 else 0.0
            torque += max(drag, stopping) if drag < 0.0 else min(drag, stopping)
        return torque

    def rows(self) -> list[dict]:
        """Each fault and the steps it acted, for the report."""
        return [{"kind": f.kind, "start_s": f.start_s, "end_s": f.end_s, "value": f.value, "signal": f.signal,
                 "bit": f.bit, "steps_applied": n} for f, n in zip(self.faults, self.steps_active, strict=True)]


class RodFaults:
    """The faults of one case on the rods' bench (slice FIL-30):
    :meth:`inputs` changes the firmware's inputs of a step,
    :meth:`open_rods` names the rods whose coil is open."""

    def __init__(self, faults: Sequence, rods: int):
        self.faults = list(faults)
        self.rods = rods
        self._held: dict[int, list] = {}  # a magnetometer fault's field at its start, by fault index
        self.steps_active = [0] * len(self.faults)

    def rods_of(self, fault) -> range | tuple[int, ...]:
        return range(self.rods) if fault.unit is None else (fault.unit,)

    def inputs(self, t: float, values: dict, period_s: float) -> dict:
        """The inputs of the step at ``t`` [s] with the faults that act; the
        arrays are copies, ``values`` stays as it is."""
        out = {k: list(v) if isinstance(v, list) else v for k, v in values.items()}
        for index, fault in enumerate(self.faults):
            if fault.kind == "bit_flip":
                if fault.start_s <= t < fault.start_s + period_s:
                    _flip(out, fault.signal, fault.bit)
                    self.steps_active[index] += 1
                continue
            if not fault.active(t):
                self._held.pop(index, None)
                continue
            if fault.kind == "current_bias":
                for rod in self.rods_of(fault):
                    out["coil_current_meas_A"][rod] += fault.value
            elif fault.kind in ("magnetometer_off", "magnetometer_stuck"):
                held = self._held.setdefault(index, list(out["field_meas_T"]))
                out["field_meas_T"] = [0.0, 0.0, 0.0] if fault.kind == "magnetometer_off" else list(held)
            else:  # coil_open: counted where the coil is stepped
                continue
            self.steps_active[index] += 1
        return out

    def count(self, active: list[np.ndarray], begun: int, done: int) -> None:
        """After a run in C++: the steps in which each fault acted. An open
        coil acts once the firmware has answered."""
        self.steps_active = [int(np.count_nonzero(acts[:done if fault.kind == "coil_open" else begun]))
                             for fault, acts in zip(self.faults, active, strict=True)]

    def open_rods(self, t: float) -> set[int]:
        """The rods whose coil is open at ``t`` [s]."""
        found: set[int] = set()
        for index, fault in enumerate(self.faults):
            if fault.kind == "coil_open" and fault.active(t):
                self.steps_active[index] += 1
                found.update(self.rods_of(fault))
        return found

    def rows(self) -> list[dict]:
        """Each fault and the steps it acted, for the report."""
        return [{"kind": f.kind, "start_s": f.start_s, "end_s": f.end_s, "value": f.value, "signal": f.signal,
                 "bit": f.bit, "unit": f.unit, "steps_applied": n}
                for f, n in zip(self.faults, self.steps_active, strict=True)]


class ValveFaults:
    """The faults of one case on the thrusters' bench (slice FIL-31):
    :meth:`inputs` changes the firmware's inputs of a step, :meth:`stuck`
    names the valves stuck shut or open."""

    def __init__(self, faults: Sequence, thrusters: int):
        self.faults = list(faults)
        self.thrusters = thrusters
        self.steps_active = [0] * len(self.faults)

    def inputs(self, t: float, values: dict, period_s: float) -> dict:
        """The inputs of the step at ``t`` [s] with the bit flips that act;
        the arrays are copies, ``values`` stays as it is."""
        out = {k: list(v) if isinstance(v, list) else v for k, v in values.items()}
        for index, fault in enumerate(self.faults):
            if fault.kind == "bit_flip" and fault.start_s <= t < fault.start_s + period_s:
                _flip(out, fault.signal, fault.bit)
                self.steps_active[index] += 1
        return out

    def count(self, active: list[np.ndarray], begun: int) -> None:
        """After a run in C++: the steps in which each fault acted."""
        self.steps_active = [int(np.count_nonzero(acts[:begun])) for acts in active]

    def stuck(self, t: float) -> dict[int, str]:
        """{thruster: "closed" or "open"} of the valves stuck in the step
        at ``t`` [s]; a later fault wins."""
        found: dict[int, str] = {}
        for index, fault in enumerate(self.faults):
            if fault.kind in ("valve_stuck_closed", "valve_stuck_open") and fault.active(t):
                self.steps_active[index] += 1
                units = range(self.thrusters) if fault.unit is None else (fault.unit,)
                found.update(dict.fromkeys(units, fault.kind.rsplit("_", 1)[1]))
        return found

    def rows(self) -> list[dict]:
        """Each fault and the steps it acted, for the report."""
        return [{"kind": f.kind, "start_s": f.start_s, "end_s": f.end_s, "value": f.value, "signal": f.signal,
                 "bit": f.bit, "unit": f.unit, "steps_applied": n}
                for f, n in zip(self.faults, self.steps_active, strict=True)]


class SensorFaults:
    """The faults of one case on the sensor bench (slice FIL-32):
    :meth:`inputs` changes the firmware's inputs of a step. ``readings``
    are the inputs that hold the sensor's reading (arrays or scalars); a
    fault's ``unit`` picks one element of each array."""

    def __init__(self, faults: Sequence, readings: Sequence[str]):
        self.faults = list(faults)
        self.readings = tuple(readings)
        self._held: dict[int, dict] = {}  # a stuck fault's readings at its start, by fault index
        self.steps_active = [0] * len(self.faults)

    def inputs(self, t: float, values: dict, period_s: float) -> dict:
        """The inputs of the step at ``t`` [s] with the faults that act;
        the arrays are copies, ``values`` stays as it is."""
        out = {k: list(v) if isinstance(v, list) else v for k, v in values.items()}
        for index, fault in enumerate(self.faults):
            if fault.kind == "bit_flip":
                if fault.start_s <= t < fault.start_s + period_s:
                    _flip(out, fault.signal, fault.bit)
                    self.steps_active[index] += 1
                continue
            if not fault.active(t):
                self._held.pop(index, None)
                continue
            held = self._held.setdefault(index, {n: copy(out[n]) for n in self.readings})
            for name in self.readings:
                out[name] = self._reading(fault, out[name], held[name])
            self.steps_active[index] += 1
        return out

    def count(self, active: list[np.ndarray], begun: int) -> None:
        """After a run in C++: the steps in which each fault acted."""
        self.steps_active = [int(np.count_nonzero(acts[:begun])) for acts in active]

    @staticmethod
    def _reading(fault, value, held):
        """One reading with the fault: 0 (off) or its value at the start
        (stuck). A scalar (a sample counter) changes only when the fault
        hits every element."""
        if not isinstance(value, list):
            if fault.unit is not None:
                return value
            return 0 if fault.kind == "sensor_off" else held
        units = range(len(value)) if fault.unit is None else (fault.unit,)
        out = list(value)
        for i in units:
            out[i] = 0 if fault.kind == "sensor_off" else held[i]
        return out

    def rows(self) -> list[dict]:
        """Each fault and the steps it acted, for the report."""
        return [{"kind": f.kind, "start_s": f.start_s, "end_s": f.end_s, "value": f.value, "signal": f.signal,
                 "bit": f.bit, "unit": f.unit, "steps_applied": n}
                for f, n in zip(self.faults, self.steps_active, strict=True)]


def _flip(values: dict, signal: str, bit: int) -> None:
    """Flip ``bit`` of the input ``signal`` (``name`` or ``name[i]``) in ``values``."""
    name, _, rest = signal.partition("[")
    if not rest:
        values[name] = flip_bit(name, values[name], bit)
        return
    index = int(rest.rstrip("]"))
    values[name][index] = flip_bit(name, values[name][index], bit)
