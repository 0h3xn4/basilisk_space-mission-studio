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
"""The 3D View while a run runs: what the run gives it, as it goes.

* :class:`LiveFeed`: a thread-safe buffer between the run (the worker
  thread) and the view (the GUI thread), and the run's optional pacing
  to real time. The view drains it (:meth:`LiveFeed.drain`).
* The probe (:func:`attach`): a Basilisk ``sysModel.SysModel`` added to
  the dynamics task, last in it, only when a feed is given
  (``SimulationService.live_feed``). Every N dynamics steps it reads each
  spacecraft's state message (``r_BN_N``, ``v_BN_N``) and the attitude
  the run's results use (the error-free navigation attitude, else the
  navigation attitude, else the spacecraft state's ``sigma_BN`` in a
  full-attitude run without control; none in a translation-only run),
  each solar array drive's angle and tip, the sunlight that reaches
  each spacecraft, and the readings of the values card
  (``engine.live_readings``), and appends them to the feed. It only reads: no
  number the run computes changes. It is added after the run's random
  seeds are assigned, so it has none and is not in the provenance.
* Pacing: "as fast as possible" (0), or a factor of real time (1, 10,
  100, 1000): the probe sleeps, in slices of at most
  :data:`SLEEP_SLICE_S`, while the simulated time is ahead of the wall
  clock times the factor, and stops waiting as soon as the run is
  cancelled. A run slower than the factor is not made to catch up.

The probe, the samples and the pace are in C++ (``cpp/step_modules/liveView.h``,
decision NP-1): no step of a run runs Python for the view. An installation
without the extension has them in Python, with the same samples but no
readings: its steps do not get more to do (decision VAL-12).

This module is Basilisk-free except :func:`attach` and :func:`start`.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from . import live_readings

_logger = logging.getLogger(__name__)

#: The pacing choices: label, simulated seconds per real second (0: as fast as possible).
PACING = (("As fast as possible", 0.0), ("1× real time", 1.0), ("10× real time", 10.0),
          ("100× real time", 100.0), ("1000× real time", 1000.0))
SAMPLES_PER_ORBIT = 200  # [-] the probe samples about this often per orbit
PACED_SAMPLE_RATE_HZ = 20.0  # [Hz] with pacing, at least this many samples per real second where the step allows
MAX_SAMPLES = 20000  # [-] the probe samples a run's Duration at most this many times
MAX_PACED_SAMPLES = 100000  # [-] the same, for a run held to real time (watched, so sampled finer)
MOST_AT_ONCE = 1 << 62  # [-] samples that the view takes at once: all
SLEEP_SLICE_S = 0.05  # [s] the longest the probe sleeps before it looks at Cancel again
CATCH_UP_LIMIT_S = 1.0  # [s] a run this far behind its pace starts its pace again from where it is


def sample_interval_s(period_s: float | None, duration_s: float, step_s: float, pacing: float = 0.0) -> float:
    """How often the probe samples [s], a whole number of dynamics steps:
    ``period_s / SAMPLES_PER_ORBIT`` (``duration_s / 2000`` without an
    orbit period), with pacing at most ``pacing / PACED_SAMPLE_RATE_HZ``,
    and never more than :data:`MAX_SAMPLES` (paced, :data:`MAX_PACED_SAMPLES`)
    over ``duration_s``."""
    step_s = max(float(step_s), 1e-9)  # [s]
    if period_s is not None and math.isfinite(period_s) and period_s > 0.0:
        wanted = period_s / SAMPLES_PER_ORBIT  # [s]
    else:
        wanted = max(duration_s, step_s) / 2000.0  # [s]
    if pacing > 0.0:
        wanted = min(wanted, pacing / PACED_SAMPLE_RATE_HZ)
    wanted = max(wanted, duration_s / (MAX_PACED_SAMPLES if pacing > 0.0 else MAX_SAMPLES))
    return round(max(1, round(wanted / step_s)) * step_s, 9)  # [s] to the nanosecond


@dataclass
class LiveSamples:
    """Samples drained from a feed: ``n`` times, ``k`` spacecraft."""

    times_s: np.ndarray  # (n,) [s] from the scenario's epoch
    position_m: np.ndarray  # (n, k, 3) [m] frame N
    velocity_m_s: np.ndarray  # (n, k, 3) [m/s] frame N
    sigma_BN: np.ndarray  # (n, k, 3) [-] MRP; NaN for a spacecraft without an attitude
    drive_rad: np.ndarray  # (n, d, 2) [rad] each solar array drive's angle and tip, in the order of LiveFeed.drives
    sunlight: np.ndarray  # (n, k) [-] 1 in full sunlight, 0 in the umbra; NaN in a run without the Sun
    joints: np.ndarray  # (n, j) [rad] or [m] each joint of an arm or a boom, in the order of LiveFeed.joints
    readings: np.ndarray  # (n, m) each value of the card, in the order and the units of LiveFeed.readings


class LiveFeed:
    """Samples of a run as it goes, from the probe to the view.

    ``pacing``: simulated seconds per real second (0: as fast as
    possible); ``interval_s``: how often to sample [s] (None: chosen by
    :func:`sample_interval_s`); ``duration_s``: the run's Duration [s];
    ``should_cancel``: the run's cancel flag, which ends any wait;
    ``clock`` and ``sleep``: for the tests."""

    def __init__(self, pacing: float = 0.0, interval_s: float | None = None, duration_s: float = 0.0,
                 should_cancel: Callable[[], bool] | None = None, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._lock = threading.Lock()
        self._samples: list[tuple] = []
        self._pacing = max(0.0, float(pacing))
        self._reference: tuple[float, float] | None = None  # (wall clock [s], simulated time [s]) the pace counts from
        self.interval_s = interval_s  # [s] as asked; None: automatic
        self.interval_used_s: float | None = None  # [s] as the probe chose it
        self.duration_s = float(duration_s)  # [s]
        self.should_cancel = should_cancel
        self.clock, self.sleep = clock, sleep
        self.offset_s = 0.0  # [s] added to the probe's time: a segment's start in a segmented run
        self.names: list[str] = []
        self.attitude: list[bool] = []
        self.drives: list[tuple[str, str]] = []  # (spacecraft, solar array) of each drive
        self.joints: list[tuple[str, str]] = []  # (spacecraft, segment) of each joint of an arm or a boom
        self.readings: list[tuple[str, str]] = []  # (spacecraft, key) of each reading (engine.live_readings)
        self.readings_left_out = False  # the probe in Python: the run has readings, and its samples have none
        self._numbers: list[int] = []  # how many numbers each reading is the sum of
        self._delta_v: dict[str, list[live_readings.Number]] = {}  # the numbers of each spacecraft's delta-V now
        self._spent: dict[str, np.ndarray] = {}  # [m/s] the first one of them: see spent()
        self.extent_m = 0.0  # [m] the largest apoapsis (or distance) at the start, for the view's first camera
        self.mu_m3_s2 = 0.0  # [m^3/s^2] the central body's GM the run uses, for the orbit's elements; 0: not known
        self.count = 0  # samples pushed
        self.slept_s = 0.0  # [s] time spent waiting for the pace
        self._hurried = False
        self._native: Any = None  # the LiveSamples of the extension, from the start of a run that has it

    # -- the probe's side (the worker thread) ---------------------------------------
    def start(self, names: list[str], attitude: list[bool], extent_m: float,
              drives: list[tuple[str, str]] | None = None, joints: list[tuple[str, str]] | None = None) -> None:
        with self._lock:
            if not self.names:
                self.names, self.attitude, self.drives = list(names), list(attitude), list(drives or [])
                self.joints = list(joints or [])
            self.extent_m = max(self.extent_m, float(extent_m))

    def read(self, numbers: dict[tuple[str, str], list[live_readings.Number]]) -> None:
        """The numbers of each reading, as (spacecraft, key): a segment of a run has the same as the first one."""
        with self._lock:
            self.readings, self._numbers = list(numbers), [len(parts) for parts in numbers.values()]
            self._delta_v = {name: parts for (name, key), parts in numbers.items() if key == "delta_v"}

    def spent(self, name: str) -> np.ndarray:
        """[m/s] The delta-V of ``name`` in the segments before, as an array of one number: burns add to it."""
        self._spent[name] = np.array([live_readings.spent_m_s(self._delta_v.get(name, []))])
        return self._spent[name]

    def burned(self, name: str, delta_v_m_s: float) -> None:
        """An impulsive burn, between two steps of the run."""
        if name in self._spent:
            self._spent[name][0] += delta_v_m_s

    def push(self, t_s: float, position_m, velocity_m_s, sigma_BN, drive_rad=(), sunlight=None,
             joints=()) -> None:
        """One sample of every spacecraft, every drive and every joint at ``t_s``."""
        with self._lock:
            self._samples.append((float(t_s), position_m, velocity_m_s, sigma_BN, drive_rad,
                                  (math.nan,) * len(position_m) if sunlight is None else sunlight, joints))
            self.count += 1

    def cancelled(self) -> bool:
        return self._hurried or self.should_cancel is not None and bool(self.should_cancel())

    def native(self, extension) -> Any:
        """The samples in C++, from now on in place of those here: one for all segments of a run."""
        with self._lock:
            if self._native is None:
                self._native = extension.LiveSamples()
                self._native.setPacing(self._pacing)
                if self._hurried:
                    self._native.hurry()
            return self._native

    def pace(self, t_s: float) -> None:
        """Wait while simulated time ``t_s`` is ahead of the pace."""
        pacing = self._pacing
        if pacing <= 0.0:
            return
        now = self.clock()
        with self._lock:
            if self._reference is None:
                self._reference = (now, t_s)
            wall0, sim0 = self._reference
        due = wall0 + (t_s - sim0) / pacing  # [s] wall clock
        if now - due > CATCH_UP_LIMIT_S:  # slower than the pace: no rush to catch up
            with self._lock:
                self._reference = (now, t_s)
            return
        while now < due and not self.cancelled() and self._pacing == pacing:
            wait = min(SLEEP_SLICE_S, due - now)
            self.sleep(wait)
            self.slept_s += wait
            now = self.clock()

    # -- the view's side (the GUI thread) ----------------------------------------------
    @property
    def pacing(self) -> float:
        return self._pacing

    def set_pacing(self, pacing: float) -> None:
        """Change the pace while the run goes (it counts from now)."""
        with self._lock:
            self._pacing = max(0.0, float(pacing))
            self._reference = None
            if self._native is not None:
                self._native.setPacing(self._pacing)

    def hurry(self) -> None:
        """The run was cancelled: nothing waits for the pace any more."""
        with self._lock:
            self._hurried = True
            if self._native is not None:
                self._native.hurry()

    def pending(self) -> int:
        with self._lock:
            return len(self._samples) if self._native is None else self._native.pending()

    def drain(self, limit: int | None = None) -> LiveSamples | None:
        """The samples pushed since the last drain (at most ``limit``, the
        oldest first), or None."""
        if self._native is not None:
            return self._drain_native(limit)
        with self._lock:
            if not self._samples:
                return None
            taken = self._samples if limit is None else self._samples[:limit]
            self._samples = [] if limit is None else self._samples[limit:]
        count = len(self.names) or len(taken[0][1])
        return LiveSamples(times_s=np.array([s[0] for s in taken], dtype=float),
                           position_m=np.array([s[1] for s in taken], dtype=float).reshape(-1, count, 3),
                           velocity_m_s=np.array([s[2] for s in taken], dtype=float).reshape(-1, count, 3),
                           sigma_BN=np.array([s[3] for s in taken], dtype=float).reshape(-1, count, 3),
                           drive_rad=np.array([s[4] for s in taken], dtype=float).reshape(len(taken), -1, 2),
                           sunlight=np.array([s[5] for s in taken], dtype=float).reshape(-1, count),
                           joints=np.array([s[6] for s in taken], dtype=float).reshape(len(taken), -1),
                           readings=np.zeros((len(taken), 0)))

    def _drain_native(self, limit: int | None) -> LiveSamples | None:
        """The same from C++, where a sample is one row of numbers: :func:`_sources` has their order."""
        numbers = np.array(self._native.take(MOST_AT_ONCE if limit is None else max(0, limit)), dtype=float)
        self.count, self.slept_s = self._native.count(), self._native.waitedS()
        if not numbers.size:
            return None
        craft, drives = len(self.names), len(self.drives)
        rows = numbers.reshape(-1, 1 + 10 * craft + 2 * drives + len(self.joints) + sum(self._numbers))
        count = len(rows)
        times, position, velocity, sigma, drive, sunlight, joints, numbers = np.split(
            rows, np.cumsum([1, 3 * craft, 3 * craft, 3 * craft, 2 * drives, craft, len(self.joints)]), axis=1)
        parts = np.split(numbers, np.cumsum(self._numbers)[:-1], axis=1) if self._numbers else []
        return LiveSamples(times_s=times[:, 0], position_m=position.reshape(count, craft, 3), velocity_m_s=velocity.reshape(count, craft, 3),
                           sigma_BN=sigma.reshape(count, craft, 3), drive_rad=drive.reshape(count, drives, 2), sunlight=sunlight,
                           joints=joints, readings=np.array([part.sum(axis=1) for part in parts]).reshape(-1, count).T)


def _orbit(mu: float | None, r_m: np.ndarray, v_m_s: np.ndarray) -> tuple[float | None, float]:
    """The orbit period [s] (None if unbound or without mu) and the
    apoapsis radius (or the distance when unbound) [m]."""
    radius = float(np.linalg.norm(r_m))  # [m]
    if not mu or radius == 0.0:
        return None, radius
    energy = 0.5 * float(v_m_s @ v_m_s) - mu / radius  # [m^2/s^2]
    if energy >= 0.0:
        return None, radius
    a = -mu / (2.0 * energy)  # [m]
    h2 = float(np.sum(np.cross(r_m, v_m_s) ** 2))  # [m^4/s^2]
    e = math.sqrt(max(0.0, 1.0 - h2 / (mu * a)))  # [-]
    return 2.0 * math.pi * math.sqrt(a ** 3 / mu), a * (1.0 + e)


def _first_look(feed: LiveFeed, states, mu: float | None, duration_s: float, step_s: float) -> float:
    """How often to sample [s], from the orbits at the start; the feed gets it, and the largest distance."""
    orbits = [_orbit(mu, np.array(m.read().r_BN_N, dtype=float), np.array(m.read().v_BN_N, dtype=float)) for m in states]
    periods = [p for p, _ in orbits if p is not None]
    interval = feed.interval_s or feed.interval_used_s or sample_interval_s(
        min(periods) if periods else None, feed.duration_s or duration_s, step_s, feed.pacing)
    feed.interval_used_s = interval
    feed.start([], [], max((r for _, r in orbits), default=0.0))
    return interval


_PROBE_CLASS = None


def _probe_class():
    """The class of the probe in Python, for an installation without the extension; made on first use (it needs Basilisk)."""
    global _PROBE_CLASS
    if _PROBE_CLASS is not None:
        return _PROBE_CLASS
    from Basilisk.architecture import sysModel
    from Basilisk.utilities import macros

    from .orbit_maintenance import _eclipse_illumination_fraction

    class LiveProbe(sysModel.SysModel):
        """Reads each spacecraft's state (and attitude) and sunlight and
        each solar array drive and joint every ``interval_ns`` and pushes
        them to the feed; reads only."""

        def __init__(self, feed: LiveFeed, states, attitudes, drives, joints, eclipses, mu,
                     step_s: float, duration_s: float):
            super().__init__()
            self.ModelTag = "liveViewProbe"
            self.feed, self.states, self.attitudes, self.drives = feed, states, attitudes, drives
            self.joints, self.eclipses, self.mu = joints, eclipses, mu
            self.stepS, self.durationS = step_s, duration_s
            self.intervalNs = 0
            self.nextNs = 0
            self.failed = False

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            try:
                self.intervalNs = max(1, macros.sec2nano(_first_look(self.feed, self.states, self.mu, self.durationS, self.stepS)))
                self.nextNs = int(CurrentSimNanos)
            except Exception:  # noqa: BLE001 -- the view must never break the run
                _logger.exception("The live 3D View's probe could not start; the run goes on without it")
                self.failed = True

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.failed or CurrentSimNanos < self.nextNs:
                return
            try:
                while self.nextNs <= CurrentSimNanos:
                    self.nextNs += self.intervalNs
                t_s = CurrentSimNanos * macros.NANO2SEC + self.feed.offset_s  # [s]
                states = [m.read() for m in self.states]
                sigma = []
                for state, (msg, from_state) in zip(states, self.attitudes):
                    if msg is None:
                        sigma.append((math.nan, math.nan, math.nan))
                    else:
                        sigma.append(tuple(state.sigma_BN if from_state else msg.read().sigma_BN))
                self.feed.push(t_s, [tuple(s.r_BN_N) for s in states], [tuple(s.v_BN_N) for s in states], sigma,
                               [(angle.read().theta, 0.0 if tip is None else tip.read().theta)
                                for angle, tip in self.drives],
                               [math.nan if m is None else _eclipse_illumination_fraction(m.read())
                                for m in self.eclipses],
                               [float(getattr(m.read(), leaf)) for m, leaf in self.joints])
                self.feed.pace(t_s)
            except Exception:  # noqa: BLE001 -- the view must never break the run
                _logger.exception("The live 3D View's probe failed; the run goes on without it")
                self.failed = True

    _PROBE_CLASS = LiveProbe
    return LiveProbe


class NativeProbe:
    """The probe in C++. ``module`` is the one in the task: Python sets it up, and :meth:`start` tells it when to sample."""

    def __init__(self, extension, readings, feed: LiveFeed, states, attitudes, drives, joints, eclipses, mu, step_s: float,
                 duration_s: float):
        from Basilisk.architecture import sysModel

        self.feed, self.states, self.mu, self.step_s, self.duration_s = feed, states, mu, step_s, duration_s
        self.sources = _sources(states, attitudes, drives, joints, eclipses)  # keeps the messages too
        self.sources += [(*number, math.nan) for numbers in readings.values() for number in numbers]
        feed.read(readings)
        self.samples = feed.native(extension)
        self.module = extension.LiveProbe()
        self.module.ModelTag = "liveViewProbe"
        self.module.moduleID = sysModel.SysModel().moduleID  # Basilisk's own count (decision STEP-4)
        self.module.setSamples(self.samples)
        for message, field, element, instead in self.sources:
            self.module.addNumber(0 if message is None else _address(message, field, element), instead)

    def start(self) -> None:
        """Once every module has reset, so that the messages have the first state."""
        from Basilisk.utilities import macros

        try:
            interval = _first_look(self.feed, self.states, self.mu, self.duration_s, self.step_s)
        except Exception:  # noqa: BLE001 -- the view must never break the run
            _logger.exception("The live 3D View's probe could not start; the run goes on without it")
            return
        self.module.setTimes(0, max(1, macros.sec2nano(interval)), float(self.feed.offset_s))


def _sources(states, attitudes, drives, joints, eclipses) -> list[tuple[object | None, str, int, float]]:
    """Each number of a sample in its order: message, field, element, and the number of a run without the message."""
    found: list[tuple[object | None, str, int, float]] = []
    for name in ("r_BN_N", "v_BN_N"):
        found += [(message, name, i, math.nan) for message in states for i in range(3)]
    for state, (message, from_state) in zip(states, attitudes, strict=True):
        found += [(state if from_state else message, "sigma_BN", i, math.nan) for i in range(3)]
    for angle, tip in drives:
        found += [(angle, "theta", 0, 0.0), (tip, "theta", 0, 0.0)]
    found += [(message, "illuminationFactor", 0, math.nan) for message in eclipses]
    return found + [(message, leaf, 0, math.nan) for message, leaf in joints]


def _address(message, field: str, element: int) -> int:
    """Where a double of a message is. The probe reads it there: a subscription would be a connection of the run."""
    from Basilisk.architecture import messaging

    elsewhere = live_readings.address(message, field)  # in a controller, say
    if elsewhere is not None:
        return elsewhere
    fields = getattr(messaging, f"{type(message).__name__.removesuffix('_C')}Payload").__dtype__.fields
    if field == "illuminationFactor" and field not in fields:
        field = "shadowFactor"  # see orbit_maintenance._eclipse_illumination_fraction
    kind, offset = fields[field][:2]
    if kind.base.str != "<f8":
        raise TypeError(f"{field} is {kind.base.str}, not a double")
    return int(message.getPayloadAddress()) + int(offset) + 8 * element


def attitude_source(service, handle) -> tuple[object | None, bool]:
    """The message the run's ``attitude_sigma_BN`` comes from, as the
    results take it (``SimulationService._extract_results``): ``(msg,
    from_state)``; ``(None, False)`` without one."""
    if handle.truth_nav is not None:
        return handle.truth_nav.attOutMsg, False
    if getattr(handle, "attitude_msg", None) is not None:
        return handle.attitude_msg, False
    if service.scenario.simulation_mode == "full_attitude":
        return handle.sc_object.scStateOutMsg, True
    return None, False


def drive_sources(handle) -> dict[str, tuple[object, object | None]]:
    """The messages ``drive_angle`` and ``drive_elevation`` of the results
    come from, of each solar array of ``handle`` with a drive
    (``solar_arrays.build_solar_arrays``): its angle, and a two-axis
    drive's tip (else None)."""
    arrays = handle.solar_arrays
    if arrays is None:
        return {}
    return {name: (body.spinningBodyOutMsgs[0], drive.elevationRefOutMsg if drive is not None and drive.twoAxis else None)
            for name, body, recorder, drive in zip(arrays.names, arrays.bodies, arrays.drive_recorders, arrays.drives)
            if recorder is not None}


def joint_sources(handle) -> dict[str, tuple[object, str]]:
    """Per segment of ``handle``'s arms and booms, the message with its
    joint's position and the name of that in it (``arms.Chain``)."""
    return {segment.name: (chain.state_message(index), "theta" if chain.kind == "hinged" else "rho")
            for chain in handle.arm_chains for index, segment in enumerate(chain.segments)}


def attach(service, feed: LiveFeed):
    """Add the probe to ``service``'s dynamics task, last in it
    (``SimulationService.initialize`` calls this after the seeds are
    assigned and before ``InitializeSimulation``). Returns the probe."""
    from . import step_modules

    handles = list(service.spacecraft_handles.items())
    attitudes = [attitude_source(service, handle) for _name, handle in handles]
    drives = {(name, array): messages for name, handle in handles for array, messages in drive_sources(handle).items()}
    joints = {(name, segment): source for name, handle in handles for segment, source in joint_sources(handle).items()}
    feed.start([name for name, _handle in handles], [msg is not None for msg, _ in attitudes], 0.0, list(drives),
               list(joints))
    feed.mu_m3_s2 = float(service.mu or 0.0)
    settings = (feed, [handle.sc_object.scStateOutMsg for _name, handle in handles], attitudes, list(drives.values()),
                list(joints.values()), [handle.eclipse_out_msg for _name, handle in handles], service.mu,
                service.scenario.sim_settings.dynamics_task_rate_s, service.scenario.sim_settings.duration_days * 86400.0)
    extension = step_modules.extension()
    readings = {(name, key): numbers for (name, handle), attitude in zip(handles, attitudes, strict=True)
                for key, numbers in live_readings.of(service, handle, attitude, feed.spent(name)).items()}
    if extension is None:
        probe = _probe_class()(*settings)
        feed.readings_left_out = bool(readings)
    else:
        probe = NativeProbe(extension, readings, *settings)
    # default priority: after every other model
    service.scSim.AddModelToTask(service.dyn_task_name, probe if extension is None else probe.module)
    return probe


def start(probe) -> None:
    """After ``InitializeSimulation``: the probe in C++ gets its times. The one in Python did this in its reset."""
    if isinstance(probe, NativeProbe):
        probe.start()
