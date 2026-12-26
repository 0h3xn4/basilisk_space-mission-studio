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

"""Decision logs of the controllers (transparency release R5, slices
TR-R5-17 and TR-R5-18; the plan's kind E traces, decision TR-4).

A SpaceMissionStudio controller (station keeping, phasing keeping, GEO
station keeping, the data ledger, the downlink gate) decides things a
Basilisk module does not show: a burn starts because the smoothed
altitude fell below the target less the deadband, a link closes because
its margin reached the required margin. In a debug run each controller
gets a :class:`DecisionLog`, and it records each decision it makes: the
time, the rule that fired, the outcome and the values it compared.

- Only a debug run records (decision TR-4): a controller's
  ``decisionLog`` is None otherwise, and each place that decides tests
  it first, so a normal run computes nothing more.
- A controller records a decision when its state changes (a burn starts
  or ends, a link closes or opens), not at each step.
- A log keeps at most :data:`MAX_DECISIONS` decisions; it counts those
  it drops.
- A long run's later segments add their mission time offset, so each
  decision has the run's mission time.

:func:`attach` gives each controller of a built run its log;
:func:`for_series` finds the decisions that made a sample of a logged
series (``engine.point_trace``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The most decisions one log keeps; later ones are counted, not kept.
MAX_DECISIONS = 10_000

#: The series families each controller's decisions explain: the second
#: part of a series name, ``<spacecraft>.<family>.<quantity>``.
FAMILIES = ("station_keeping", "phasing_keeping", "geo_station_keeping", "data_handling", "link")


@dataclass(frozen=True)
class Decision:
    """One decision: ``t_s`` the mission time [s], the controller's
    ``spacecraft``, ``family`` (:data:`FAMILIES`) and ``controller`` (its
    model tag), the ``rule`` that fired, the ``outcome`` and the
    ``values`` it compared, each ``(name, value, unit)``."""

    t_s: float
    spacecraft: str
    family: str
    controller: str
    rule: str
    outcome: str
    values: tuple[tuple[str, float, str], ...] = ()

    def to_dict(self) -> dict:
        return {"t_s": self.t_s, "spacecraft": self.spacecraft, "family": self.family,
                "controller": self.controller, "rule": self.rule, "outcome": self.outcome,
                "values": [{"name": name, "value": value, "unit": unit} for name, value, unit in self.values]}

    def text(self) -> str:
        """The decision in one line."""
        compared = ", ".join(f"{name} {value:.6g}{' ' + unit if unit and unit != '-' else ''}"
                             for name, value, unit in self.values)
        return f"t = {self.t_s:,.3f} s: {self.outcome}, because {self.rule}" + (f" ({compared})" if compared else "")


@dataclass
class DecisionLog:
    """The decisions of one controller in a debug run."""

    spacecraft: str
    family: str
    controller: str
    offset_s: float = 0.0  # [s] a long run's segment start
    decisions: list[Decision] = field(default_factory=list)
    dropped: int = 0

    def record(self, t_s: float, rule: str, outcome: str, *values: tuple[str, float, str]) -> None:
        """Keep a decision made at the controller's time ``t_s`` [s]."""
        if len(self.decisions) >= MAX_DECISIONS:
            self.dropped += 1
            return
        self.decisions.append(Decision(float(t_s) + self.offset_s, self.spacecraft, self.family, self.controller,
                                       rule, outcome, tuple((n, float(v), u) for n, v, u in values)))


def note(log: DecisionLog | None, t_s: float, rule: str, outcome: str, *values: tuple[str, float, str]) -> None:
    """Keep a decision in ``log`` when there is one (a debug run); do
    nothing otherwise (decision TR-4: a normal run computes nothing more)."""
    if log is not None:
        log.record(t_s, rule, outcome, *values)


def _controllers(handle) -> list[tuple[str, Any]]:
    found = [("station_keeping", getattr(handle, "station_keeping_controller", None)),
             ("geo_station_keeping", getattr(handle, "geo_station_keeping_controller", None))]
    phasing = getattr(handle, "phasing_keeping_controller", None)
    if phasing is not None and type(phasing).__name__ == "PhasingKeepingController":
        found.append(("phasing_keeping", phasing))
    data = getattr(handle, "data_handling", None)
    if data is not None:
        found += [("data_handling", getattr(data, "ledger", None)), ("link", getattr(data, "gate", None))]
    return [(family, controller) for family, controller in found if controller is not None]


def attach(service, logs: list[DecisionLog]) -> list[DecisionLog]:
    """Give each controller of the built ``service`` a new log, appended
    to ``logs`` (a debug session's, across a long run's segments)."""
    offset_s = float(getattr(service, "mission_elapsed_offset_s", 0.0) or 0.0)  # [s]
    for name, handle in service.spacecraft_handles.items():
        for family, controller in _controllers(handle):
            log = DecisionLog(name, family, str(getattr(controller, "ModelTag", "")), offset_s)
            controller.decisionLog = log
            logs.append(log)
    return logs


def records(logs: list[DecisionLog]) -> list[dict]:
    """Every decision of ``logs``, in time order, as dictionaries."""
    found = sorted((d for log in logs for d in log.decisions), key=lambda d: d.t_s)
    return [d.to_dict() for d in found]


def _family_of(series_name: str) -> tuple[str, str] | None:
    """(spacecraft, family) of a series a controller logs, or None."""
    parts = series_name.split(".")
    if len(parts) >= 3 and parts[1] in FAMILIES:
        return parts[0], parts[1]
    if len(parts) >= 3 and parts[1].startswith("access_to_") and parts[-1] in (
            "link_margin_db", "antenna_off_boresight", "link_closed"):
        return parts[1][len("access_to_"):], "link"
    return None


def for_series(decisions: list[dict], series_name: str, t_s: float) -> list[dict]:
    """The decisions that explain a sample of ``series_name`` at ``t_s``
    [s]: the last one of the series' controller at or before that time,
    and every one of the same time (a step can make several)."""
    found = _family_of(series_name)
    if found is None or not decisions:
        return []
    spacecraft, family = found
    before = [d for d in decisions if d["spacecraft"] == spacecraft and d["family"] == family
              and d["t_s"] <= t_s + 1e-9]
    if family == "link":  # one gate per spacecraft, decisions per station: the series' station
        station = series_name.split(".")[0]
        before = [d for d in before if d.get("outcome", "").endswith(f"to {station}")]
    if not before:
        return []
    last_t = before[-1]["t_s"]
    return [d for d in before if d["t_s"] == last_t]
