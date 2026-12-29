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
"""The events of a run, read from its recorded series (UX/UI guidelines:
"events as a timeline with a sortable, exportable table").

One model for every kind: ground-station passes, eclipses, manoeuvre
burns, thruster firings, mode changes, data downlinks, close approaches
between two spacecraft and the contacts of a scenario's links. Each :class:`Event` is a
contiguous run of samples where a recorded series says the event is on.
Its start is midway between the last sample off and the first sample on,
and its end midway between the last sample on and the first sample off
(:func:`edge_times`; at an end of the record, that end's sample), so a
duration is not short by a sample and a one-sample event does not last
0 s (audit 2026-12 SIM-05). Nothing is simulated or estimated here: a
kind of event appears only when the run recorded the series it comes
from.

:func:`trace_of` gives how one event was found (``engine.trace``): the
series and the rule that says it is on, the first and last samples and
the samples either side of them (each edge is known to within half a
recording interval), and how its delta-V, data, elevation or sunlight was
taken. It reads the run again for that one event, so a run of 10,000
events costs nothing until one is asked about; the rules it states are the
ones extraction uses (:data:`_BURN_SOURCES`, :data:`_MODE_SOURCES` and the
``_on_*`` functions).

Basilisk-free: it reads a :class:`engine.results.ResultSet` only.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from collections.abc import Callable, Iterable

import numpy as np

from ..config import registry
from . import relative_motion
from .results import ResultSet, TimeSeries
from .trace import Quantity, Trace

ACCESS = "pass"
ECLIPSE = "eclipse"
BURN = "burn"
THRUSTER = "thruster firing"
MODE = "mode"
DOWNLINK = "downlink"
PROXIMITY = "close approach"  # two spacecraft nearer than results.proximity_event_range_m (decision PX-11)
LINK_CONTACT = "link contact"  # a scenario link closes (schema.links, decision XL-9); its spacecraft is the link
KINDS = (ACCESS, ECLIPSE, BURN, THRUSTER, MODE, DOWNLINK, PROXIMITY, LINK_CONTACT)
# The model analyses' events (analyses.run_analyses), only in a run that asks for them.
BLINDING = "blinding"
OBSTRUCTION = "obstruction"
VISIBLE = "visible"
SUN_OUTAGE = "Sun outage"  # Comms › Sun outages (analyses.sun_outage), added when its page has looked at the run
MODEL_KINDS = (BLINDING, OBSTRUCTION, VISIBLE, SUN_OUTAGE)
# The thermal analysis's events (thermal.results): a node outside its limits, added when a case is solved.
THERMAL_LIMIT = "thermal limit"
THERMAL_KINDS = (THERMAL_LIMIT,)
# The operations plan's activities (Run › Plan), added when a plan is made or opened.
PLANNED = "planned activity"
PLAN_KINDS = (PLANNED,)
# A camera had a target of the operations section in its field of view (analyses.target_views, decision FOV-7).
TARGET_SEEN = "target in view"
TARGET_KINDS = (TARGET_SEEN,)
# What came from the NASA cFS of the run (cfs.report.CfsReport): commands for the flight software, and events of its apps.
CFS_COMMAND, CFS_EVENT = "cFS command", "cFS event"
CFS_KINDS = (CFS_COMMAND, CFS_EVENT)
ALL_KINDS = KINDS + MODEL_KINDS + THERMAL_KINDS + PLAN_KINDS + TARGET_KINDS + CFS_KINDS

# The measured values an event can carry (Event.quantities): key -> (column
# heading, unit, format). The Events table gives each its own column and the
# CSV export a ``<key>_<unit>`` column (docs/ux-audit.md U-31).
QUANTITIES: dict[str, tuple[str, str, str]] = {
    "max_elevation": ("Max elevation", "deg", ".1f"),
    "lowest_sunlight": ("Lowest sunlight", "%", ".0f"),
    "delta_v": ("Delta-V", "m/s", ".3f"),
    "propellant": ("Propellant", "kg", ".3f"),
    "gravity_loss": ("Gravity loss", "m/s", ".3f"),
    "data": ("Data", "Gbit", ".3f"),
    "magnitude": ("Brightest", "mag", ".1f"),
    "temperature": ("Extreme temperature", "degC", ".1f"),
    "closest_range": ("Closest range", "m", ".1f"),
}
_CSV_UNITS = {"deg": "deg", "%": "percent", "m/s": "m_s", "Gbit": "gbit", "mag": "mag", "degC": "degc", "m": "m",
              "kg": "kg"}

# The phasing controller's states (engine.orbit_maintenance.PhasingKeepingController).
_PHASING_IDLE, _PHASING_BURN_OUT, _PHASING_DRIFT, _PHASING_BURN_RESTORE = range(4)
_PHASING_FIRING = 4  # a Basilisk formation law firing (engine.formation_control.FIRING)
# engine.roe_formation states (not imported: events must load without Basilisk)
_ROE_IN_PLANE, _ROE_OUT_OF_PLANE, _ROE_DRIFTING, _ROE_CONTINUOUS = 2, 3, 4, 5

# Each burn: label -> (series suffix, ("column", index) or ("state", value), cumulative delta-V series suffix).
_BURN_SOURCES: dict[str, tuple[str, tuple[str, int], str]] = {
    "station-keeping burn": (".station_keeping.burn_on", ("column", 0), ".station_keeping.delta_v"),
    "east-west burn": (".geo_station_keeping.burn_on", ("column", 0), ".geo_station_keeping.east_west.delta_v"),
    "north-south burn": (".geo_station_keeping.burn_on", ("column", 1),
                         ".geo_station_keeping.north_south.delta_v"),
    "phasing burn (start drift)": (".phasing_keeping.state", ("state", _PHASING_BURN_OUT), ".phasing_keeping.delta_v"),
    "phasing burn (stop drift)": (".phasing_keeping.state", ("state", _PHASING_BURN_RESTORE),
                                  ".phasing_keeping.delta_v"),
    "formation control firing": (".phasing_keeping.state", ("state", _PHASING_FIRING), ".phasing_keeping.delta_v"),
    "ROE burn (in-plane)": (".roe_formation.state", ("state", _ROE_IN_PLANE), ".roe_formation.delta_v"),
    "ROE burn (out-of-plane)": (".roe_formation.state", ("state", _ROE_OUT_OF_PLANE), ".roe_formation.delta_v"),
    "ROE control firing": (".roe_formation.state", ("state", _ROE_CONTINUOUS), ".roe_formation.delta_v"),
    "finite burn": (".finite_burn.burn_on", ("column", 0), ".finite_burn.delta_v"),
}
# What a burn carries beside its delta-V, of the cumulative series that has it: (quantity, series suffix, symbol, words,
# equation).
_BURN_EXTRAS: dict[str, tuple[tuple[str, str, str, str, str], ...]] = {
    "finite burn": (("propellant", ".finite_burn.propellant_used", "m", "propellant used", "events.burn_propellant"),
                    ("gravity_loss", ".finite_burn.gravity_loss", "L", "gravity loss", "events.burn_gravity_loss")),
}
# Each mode: label -> (series suffix, ("above", 0.5), ("not above", 0.5) or ("state", value), detail).
_MODE_SOURCES: dict[str, tuple[str, tuple[str, float], str]] = {
    "ground-station pointing": (".comms_pointing.active_mode", ("above", 0.5), "comms mode"),
    "Sun pointing": (".comms_pointing.active_mode", ("not above", 0.5), "power mode"),
    "ROE drift": (".roe_formation.state", ("state", _ROE_DRIFTING), "to the target's along-track offset"),
    "phasing drift": (".phasing_keeping.state", ("state", _PHASING_DRIFT), "between the two burns"),
}
# The attitude timeline (engine.attitude_timeline): one mode event per span of one entry in force.
_ATTITUDE_ENTRY = ".attitude_timeline.entry"
_ATTITUDE_LABEL = "attitude entry "
# The pointing modes (engine.mode_manager): one mode event per span of one of the further modes.
_POINTING_MODE = ".pointing_modes.mode"
_POINTING_LABEL = "pointing mode "
_REFERENCE = "SpaceMissionStudio's events (docs/models/reading-results.md)"


@dataclass(frozen=True)
class Event:
    """One event: ``start_s`` to ``end_s`` [s] of elapsed (TDB) time since the epoch."""

    kind: str
    spacecraft: str
    start_s: float  # [s]
    end_s: float  # [s]
    label: str
    detail: str = ""
    other: str = ""  # the ground station of a pass
    quantities: tuple[tuple[str, float], ...] = ()  # (QUANTITIES key, value in its unit)
    note: str = ""  # what the detail says that is not a quantity (the thrusters that fired, the mode)

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s  # [s]

    def quantity(self, key: str) -> float | None:
        """The value of quantity ``key`` (in its :data:`QUANTITIES` unit), or None."""
        return dict(self.quantities).get(key)

    @property
    def row(self) -> str:
        """The timeline row this event is drawn on."""
        return f"{self.other} - {self.spacecraft}" if self.other else f"{self.spacecraft} {self.kind}"


def intervals(time_s: np.ndarray, on: np.ndarray) -> list[tuple[int, int]]:
    """``(first, last)`` sample indices of every contiguous run of ``on``."""
    on = np.asarray(on, dtype=bool)
    if on.size == 0:
        return []
    changes = np.flatnonzero(np.diff(np.concatenate([[False], on, [False]]).astype(int)))
    return list(zip(changes[0::2].tolist(), (changes[1::2] - 1).tolist()))


def edge_times(time_s: np.ndarray, first: int, last: int) -> tuple[float, float]:
    """``(start, end)`` [s] of the run of samples ``first..last``: each edge
    midway between the samples either side of it, or the record's own end
    sample where the run reaches it (audit 2026-12 SIM-05)."""
    time_s = np.asarray(time_s, dtype=float)
    start = 0.5 * (time_s[first - 1] + time_s[first]) if first > 0 else time_s[first]
    end = 0.5 * (time_s[last] + time_s[last + 1]) if last + 1 < time_s.size else time_s[last]
    return float(start), float(end)


def sample_span(time_s: np.ndarray, start_s: float, end_s: float) -> tuple[int, int]:
    """The ``(first, last)`` samples of an event from ``start_s`` to ``end_s``
    (the inverse of :func:`edge_times`): the first sample at or after the
    start and the last at or before the end."""
    first = int(np.searchsorted(time_s, start_s, side="left"))
    last = int(np.searchsorted(time_s, end_s, side="right")) - 1
    return first, last


def _column(series: TimeSeries, index: int = 0) -> np.ndarray:
    return series.data[:, index] if series.data.shape[0] else np.zeros(0)


def _on_access(series: TimeSeries) -> np.ndarray:
    return _column(series) != 0


def _on_shaded(series: TimeSeries) -> np.ndarray:
    return _column(series) < 1.0


def _on_firing(series: TimeSeries) -> np.ndarray:
    return np.any(series.data > 0.0, axis=1)


def _on_link_closed(series: TimeSeries) -> np.ndarray:
    return _column(series) > 0.5


def _on_rule(series: TimeSeries, rule: tuple[str, float]) -> np.ndarray:
    """A burn's or a mode's rule (:data:`_BURN_SOURCES`, :data:`_MODE_SOURCES`)."""
    how, arg = rule
    if how == "column":
        return _column(series, int(arg)) != 0
    if how == "state":
        return np.rint(_column(series)).astype(int) == arg
    above = _column(series) > arg
    return above if how == "above" else ~above


def _rule_text(column: str, rule: tuple[str, float]) -> str:
    how, arg = rule
    return {"column": f"{column} != 0", "state": f"round({column}) == {arg}", "above": f"{column} > {arg}",
            "not above": f"{column} <= {arg}"}[how]


def _spans(series: TimeSeries, on: np.ndarray, make: Callable[[int, int], Event]) -> list[Event]:
    return [make(first, last) for first, last in intervals(series.time_s, on)]


def _delta_v_samples(series: TimeSeries, start_s: float, end_s: float) -> tuple[int, int]:
    """The samples a burn's delta-V is read between: the last before
    ``start_s`` and the first after ``end_s`` (the run's ends at most)."""
    before = max(int(np.searchsorted(series.time_s, start_s, side="left")) - 1, 0)
    after = min(int(np.searchsorted(series.time_s, end_s, side="right")), series.time_s.size - 1)
    return before, after


def _delta_v_between(result: ResultSet, name: str, start_s: float, end_s: float) -> float | None:
    """What a burn added to the cumulative series ``name`` (its delta-V [m/s]) between two times."""
    series = result.series.get(name)
    if series is None or series.time_s.size == 0:
        return None
    values = _column(series)
    before, after = _delta_v_samples(series, start_s, end_s)
    return float(values[after] - values[before])  # [m/s]


def _passes(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        prefix, _, part = name.rpartition(".")
        if part != "has_access" or ".access_to_" not in prefix:
            continue
        station, _, spacecraft = prefix.partition(".access_to_")
        elevation = result.series.get(f"{prefix}.elevation")

        def make(first, last, series=series, station=station, spacecraft=spacecraft, elevation=elevation):
            detail, quantities = "", ()
            if elevation is not None and elevation.time_s.shape == series.time_s.shape:
                peak = math.degrees(float(np.max(_column(elevation)[first:last + 1])))  # [deg]
                detail, quantities = f"max elevation {peak:.1f} deg", (("max_elevation", peak),)
            return Event(ACCESS, spacecraft, *edge_times(series.time_s, first, last),
                         f"pass over {station}", detail, station, quantities)

        events += _spans(series, _on_access(series), make)
    return events


def _eclipses(result: ResultSet) -> list[Event]:
    events = []
    umbra = registry.value_of_run("results.umbra_sunlight_fraction", result)  # [-] below it the Sun is hidden
    for name, series in result.series.items():
        if not name.endswith(".eclipse.illumination_factor"):
            continue
        spacecraft = name[:-len(".eclipse.illumination_factor")]
        factor = _column(series)

        def make(first, last, series=series, spacecraft=spacecraft, factor=factor):
            deepest = float(np.min(factor[first:last + 1]))  # [-]
            label = "umbra" if deepest < umbra else "penumbra"
            return Event(ECLIPSE, spacecraft, *edge_times(series.time_s, first, last),
                         f"eclipse ({label})", f"lowest sunlight {deepest:.0%}",
                         quantities=(("lowest_sunlight", deepest * 100.0),))

        events += _spans(series, _on_shaded(series), make)
    return events


def _burns(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        for label, (suffix, rule, delta_v_suffix) in _BURN_SOURCES.items():
            if not name.endswith(suffix) or (rule[0] == "column" and rule[1] >= series.data.shape[1]):
                continue
            spacecraft = name[:-len(suffix)]
            events += _spans(series, _on_rule(series, rule),
                             _burn_maker(result, series, spacecraft, label, spacecraft + delta_v_suffix))
    return events


def _burn_maker(result, series, spacecraft, label, delta_v_name):
    def make(first, last):
        start, end = edge_times(series.time_s, first, last)
        delta_v = _delta_v_between(result, delta_v_name, start, end)
        if delta_v is None:
            return Event(BURN, spacecraft, start, end, label)
        extras = [(key, value) for key, suffix, *_shown in _BURN_EXTRAS.get(label, ())
                  if (value := _delta_v_between(result, spacecraft + suffix, start, end)) is not None]
        return Event(BURN, spacecraft, start, end, label, f"delta-V {delta_v:.3f} m/s",
                     quantities=(("delta_v", delta_v), *extras))
    return make


def _thruster_firings(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        if not name.endswith(".thruster_on_time") or series.data.shape[0] == 0:
            continue
        spacecraft = name[:-len(".thruster_on_time")]
        firing = _on_firing(series)

        def make(first, last, series=series, spacecraft=spacecraft):
            fired = [c for i, c in enumerate(series.columns) if np.any(series.data[first:last + 1, i] > 0.0)]
            return Event(THRUSTER, spacecraft, *edge_times(series.time_s, first, last),
                         "thruster firing", ", ".join(fired), note=", ".join(fired))

        events += _spans(series, firing, make)
    return events


def _modes(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        for label, (suffix, rule, detail) in _MODE_SOURCES.items():
            if not name.endswith(suffix):
                continue
            spacecraft = name[:-len(suffix)]
            events += _spans(series, _on_rule(series, rule), lambda f, la, s=series, sc=spacecraft, lb=label,
                             d=detail: Event(MODE, sc, *edge_times(s.time_s, f, la), lb, d, note=d))
        if name.endswith(_ATTITUDE_ENTRY):
            events += _numbered_modes(series, name[:-len(_ATTITUDE_ENTRY)], _ATTITUDE_LABEL, "attitude timeline")
        if name.endswith(_POINTING_MODE):
            events += _numbered_modes(series, name[:-len(_POINTING_MODE)], _POINTING_LABEL, "mode manager")
    return events


def _numbered_modes(series: TimeSeries, spacecraft: str, name: str, source: str) -> list[Event]:
    """Each span in which one entry of the attitude timeline, or one of the
    further pointing modes, is in force (the series holds its number, 1 for
    the first; 0 before any, or in the spacecraft's own mode)."""
    values = _column(series)
    events = []
    for number in sorted({int(round(v)) for v in values if np.isfinite(v) and v >= 0.5}):
        label = f"{name}{number}"

        def entry_event(first: int, last: int, label: str = label) -> Event:
            return Event(MODE, spacecraft, *edge_times(series.time_s, first, last), label, source, note=source)

        events += _spans(series, np.rint(values) == number, entry_event)
    return events


def _downlinks(result: ResultSet) -> list[Event]:
    """Each window in which a spacecraft's link to a station closes and data
    went down (engine.data_handling), with how much. A pass that empties
    the memory early still counts as one downlink; two stations whose
    windows overlap both show the bits sent in the overlap."""
    events = []
    for name, series in result.series.items():
        prefix, _, part = name.rpartition(".")
        if part != "link_closed" or ".access_to_" not in prefix:
            continue
        station, _, spacecraft = prefix.partition(".access_to_")
        downlinked = result.series.get(f"{spacecraft}.data_handling.data_downlinked")
        if downlinked is None or downlinked.time_s.shape != series.time_s.shape:
            continue
        values = _column(downlinked)
        for first, last in intervals(series.time_s, _on_link_closed(series)):
            bits = values[last] - values[max(first - 1, 0)]  # [bit]
            if bits > 0:
                events.append(Event(DOWNLINK, spacecraft, *edge_times(series.time_s, first, last),
                                    f"downlink to {station}", f"{bits / 1e9:.3g} Gbit", station,
                                    (("data", bits / 1e9),)))
    return events


def _on_flag(series: TimeSeries, index: int = -1) -> np.ndarray:
    return _column(series, index) > 0.5


def _on_finite(series: TimeSeries) -> np.ndarray:
    return np.isfinite(_column(series))


def _blinding(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        if ".blinding." not in name:
            continue
        spacecraft, item = name.split(".blinding.", 1)
        if item == "all_star_trackers":
            label = "all star trackers blinded"
        else:
            label = f"{item} blinded"

        def make(first, last, series=series, spacecraft=spacecraft, label=label):
            data = np.asarray(series.data, dtype=float)[first:last + 1]
            by = [column for k, column in enumerate(series.columns[:3]) if data.shape[1] > 3 and data[:, k].max() > 0.5]
            return Event(BLINDING, spacecraft, *edge_times(series.time_s, first, last), label,
                         ("by " + ", ".join(by)) if by else "", note=", ".join(by))

        events += _spans(series, _on_flag(series), make)
    return events


def _obstructions(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        if not name.endswith(".antenna_obstructed") or ".access_to_" not in name:
            continue
        station, spacecraft = name[:-len(".antenna_obstructed")].split(".access_to_", 1)

        def make(first, last, series=series, spacecraft=spacecraft, station=station):
            return Event(OBSTRUCTION, spacecraft, *edge_times(series.time_s, first, last),
                         "antenna obstructed", f"a part between the antenna and {station}", other=station)

        events += _spans(series, _on_flag(series, 0), make)
    return events


def _visibility(result: ResultSet) -> list[Event]:
    events = []
    for name, series in result.series.items():
        if not name.endswith(".visual_magnitude") or ".brightness_of_" not in name:
            continue
        site, spacecraft = name[:-len(".visual_magnitude")].split(".brightness_of_", 1)

        def make(first, last, series=series, spacecraft=spacecraft, site=site):
            brightest = float(np.nanmin(_column(series)[first:last + 1]))  # [mag]
            return Event(VISIBLE, spacecraft, *edge_times(series.time_s, first, last), "visible",
                         f"brightest {brightest:.1f} mag", other=site, quantities=(("magnitude", brightest),))

        events += _spans(series, _on_finite(series), make)
    return events


def _proximity_range_m(result: ResultSet) -> float:
    return float(registry.value_of_run("results.proximity_event_range_m", result))  # [m]


def _proximity(result: ResultSet) -> list[Event]:
    """Each span two spacecraft are nearer than the proximity range, once
    per pair (the first in the run's order is the event's spacecraft, the
    other its ``other``): the same range as Results › Relative Motion,
    from the run's positions (decision PX-11)."""
    names = relative_motion.spacecraft_with_states(result)
    if len(names) < 2:
        return []
    limit = _proximity_range_m(result)
    events = []
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            time_s, rng = relative_motion.pair_range(result, first, second)
            with np.errstate(invalid="ignore"):
                on = rng < limit
            for start, stop in intervals(time_s, on):
                # [m] to the millimetre: two spacecraft at one place differ by 1e-9 m of rounding noise
                closest = round(float(np.nanmin(rng[start:stop + 1])), 3)
                events.append(Event(PROXIMITY, first, *edge_times(time_s, start, stop), "close approach",
                                    f"closest {closest:,.1f} m", other=second,
                                    quantities=(("closest_range", closest),)))
    return events


_LINK_PREFIX, _LINK_CLOSED = "link.", ".link_closed"


def _link_contacts(result: ResultSet) -> list[Event]:
    """Each span a scenario link closes (``link.<name>.link_closed``),
    with the data it sent (decision XL-9). The event's "spacecraft" is the
    link's name, so its Timeline row reads "<link> link contact"."""
    events = []
    for name, series in result.series.items():
        if not (name.startswith(_LINK_PREFIX) and name.endswith(_LINK_CLOSED)):
            continue
        link = name[len(_LINK_PREFIX):-len(_LINK_CLOSED)]
        volume = result.series.get(f"{_LINK_PREFIX}{link}.data_volume")

        def make(first, last, series=series, link=link, volume=volume):
            quantities, detail = (), ""
            if volume is not None:
                values = _column(volume)
                end = min(last + 1, values.size - 1)
                sent = float(values[end] - values[first]) / 1e9  # [Gbit]
                quantities, detail = (("data", sent),), f"{sent:.3f} Gbit sent"
            return Event(LINK_CONTACT, link, *edge_times(series.time_s, first, last), "link closed", detail,
                         quantities=quantities)

        events += _spans(series, _on_flag(series, 0), make)
    return events


def _from_cfs(result: ResultSet) -> list[Event]:
    """The commands and the events of cFS, each at the time of the step in which it came."""
    report = result.cfs
    if report is None:
        return []
    return [Event(CFS_COMMAND, report.spacecraft, each.time_s, each.time_s, each.meaning or each.text, each.result)
            for each in report.commands] + [
        Event(CFS_EVENT, report.spacecraft, each.time_s, each.time_s, f"{each.app}: {each.text}", each.kind) for each in report.events]


_EXTRACTORS = (_passes, _eclipses, _burns, _thruster_firings, _modes, _downlinks, _proximity, _link_contacts,
               _blinding, _obstructions, _visibility, _from_cfs)


# -- how one event was found ---------------------------------------------------------------------

def _source(result: ResultSet, event: Event) -> tuple[str, np.ndarray, str]:
    """(the series ``event`` was found in, where its rule is true, the rule)."""
    sc, other = event.spacecraft, event.other
    if event.kind == ACCESS:
        name = f"{other}.access_to_{sc}.has_access"
        return name, _on_access(result.series[name]), "has_access != 0 (the station sees the spacecraft)"
    if event.kind == ECLIPSE:
        name = f"{sc}.eclipse.illumination_factor"
        return name, _on_shaded(result.series[name]), "illumination_factor < 1 (any shading)"
    if event.kind == BURN:
        suffix, rule, _delta_v = _BURN_SOURCES[event.label]
        series = result.series[sc + suffix]
        column = series.columns[int(rule[1])] if rule[0] == "column" else series.columns[0]
        return sc + suffix, _on_rule(series, rule), _rule_text(column, rule)
    if event.kind == THRUSTER:
        name = f"{sc}.thruster_on_time"
        return name, _on_firing(result.series[name]), "any thruster's on-time > 0"
    if event.kind == MODE and event.label.startswith(_ATTITUDE_LABEL):
        number = int(event.label[len(_ATTITUDE_LABEL):])
        series = result.series[sc + _ATTITUDE_ENTRY]
        return sc + _ATTITUDE_ENTRY, np.rint(_column(series)) == number, f"entry == {number} (that entry in force)"
    if event.kind == MODE:
        suffix, rule, _detail = _MODE_SOURCES[event.label]
        series = result.series[sc + suffix]
        return sc + suffix, _on_rule(series, rule), _rule_text(series.columns[0], rule)
    if event.kind == DOWNLINK:
        name = f"{other}.access_to_{sc}.link_closed"
        return name, _on_link_closed(result.series[name]), "link_closed > 0.5 (the link closes), with data sent"
    if event.kind == BLINDING:
        item = "all_star_trackers" if event.label == "all star trackers blinded" else event.label[:-len(" blinded")]
        name = f"{sc}.blinding.{item}"
        series = result.series[name]
        return name, _on_flag(series), f"{series.columns[-1]} > 0.5 (inside an exclusion cone)"
    if event.kind == OBSTRUCTION:
        name = f"{other}.access_to_{sc}.antenna_obstructed"
        return name, _on_flag(result.series[name], 0), "antenna_obstructed > 0.5 (a part on the ray to the station)"
    if event.kind == VISIBLE:
        name = f"{other}.brightness_of_{sc}.visual_magnitude"
        return name, _on_finite(result.series[name]), "visual_magnitude defined (site dark, spacecraft lit and up)"
    if event.kind == LINK_CONTACT:
        name = f"{_LINK_PREFIX}{sc}{_LINK_CLOSED}"
        return name, _on_flag(result.series[name], 0), "link_closed > 0.5 (in view, margin at least the required)"
    if event.kind == PROXIMITY:
        limit = _proximity_range_m(result)
        _time_s, rng = relative_motion.pair_range(result, sc, other)
        with np.errstate(invalid="ignore"):
            on = rng < limit
        return (f"{sc}.position_N", on, f"|{other}.position_N - {sc}.position_N| < {limit:g} m "
                "(parameter results.proximity_event_range_m)")
    raise ValueError(f"no rule for an event of kind {event.kind!r}")


def _sample(name: str, time_s: np.ndarray, index: int) -> str:
    return f"last run: {name}, sample {index} (t = {float(time_s[index]):.10g} s)"


def trace_of(result: ResultSet, event: Event) -> list[Trace]:
    """How ``event`` was found in ``result``: its span first, then the
    trace of each value it carries (delta-V, data, elevation, sunlight).
    Raises ``KeyError`` when ``result`` lacks the event's series."""
    name, on, rule = _source(result, event)
    series = result.series[name]
    time_s = series.time_s
    first, last = sample_span(time_s, event.start_s, event.end_s)
    if not (0 <= first <= last < time_s.size) or not (on[first:last + 1].all() and (first == 0 or not on[first - 1])
            and (last + 1 == time_s.size or not on[last + 1])):
        raise ValueError(f"{event.label} is not a run of samples of {name} where {rule}")
    intermediates, notes = [], ["Times are elapsed seconds since the scenario epoch (TDB)."]
    t_start, t_end = edge_times(time_s, first, last)  # [s]
    if first > 0:
        intermediates.append(Quantity("the sample before, with the rule false", "t_before",
                                      float(time_s[first - 1]), "[s]", _sample(name, time_s, first - 1)))
    if last + 1 < time_s.size:
        intermediates.append(Quantity("the sample after, with the rule false", "t_after",
                                      float(time_s[last + 1]), "[s]", _sample(name, time_s, last + 1)))
    intermediates += [
        Quantity("start", "t_start", t_start, "[s]", "computed: (t_before + t_first) / 2" if first > 0
                 else "computed: t_first, the record's first sample"),
        Quantity("end", "t_end", t_end, "[s]", "computed: (t_last + t_after) / 2" if last + 1 < time_s.size
                 else "computed: t_last, the record's last sample")]
    notes.append("Each edge is midway between a sample with the rule false and the next with it true, so it is "
                 "known to within half a recording interval." if first > 0 and last + 1 < time_s.size else
                 "It runs to an end of the run's record, which may cut it short.")
    values = _value_traces(result, event, name, first, last)
    intermediates += [Quantity(value.quantity.lower(), value.symbol, value.value, value.unit, f"trace: {value.quantity}")
                      for value in values]
    span = Trace(f"{event.label} ({event.spacecraft})", "T", event.duration_s, "[s]",
                 f"on where {rule}; t_start = (t_before + t_first) / 2, t_end = (t_last + t_after) / 2 (at an end "
                 "of the record, that sample); T = t_end - t_start",
                 _REFERENCE,
                 inputs=(Quantity("first sample with the rule true", "t_first", float(time_s[first]), "[s]",
                                  _sample(name, time_s, first)),
                         Quantity("last sample with the rule true", "t_last", float(time_s[last]), "[s]",
                                  _sample(name, time_s, last))),
                 intermediates=tuple(intermediates), notes=tuple(notes), equation_id="events.span")
    return [span] + values


def _value_traces(result: ResultSet, event: Event, name: str, first: int, last: int) -> list[Trace]:
    """The traces of what ``event`` carries, each read as extraction reads it."""
    sc = event.spacecraft
    if event.kind == ACCESS and event.quantity("max_elevation") is not None:
        elevation_name = name.rsplit(".", 1)[0] + ".elevation"
        elevation = result.series[elevation_name]
        at = first + int(np.argmax(_column(elevation)[first:last + 1]))
        return [Trace("Max elevation", "el_max", math.degrees(float(_column(elevation)[at])), "[deg]",
                      "el_max = the highest el over the pass's samples, in degrees", _REFERENCE,
                      inputs=(Quantity("elevation at its highest", "el", float(_column(elevation)[at]), "[rad]",
                                       _sample(elevation_name, elevation.time_s, at)),),
                                       equation_id="events.max_elevation")]
    if event.kind == ECLIPSE:
        factor = _column(result.series[name])
        at = first + int(np.argmin(factor[first:last + 1]))
        umbra = registry.value_of_run("results.umbra_sunlight_fraction", result)  # [-]
        deepest = float(factor[at])  # [-]
        return [Trace("Lowest sunlight", "f_min", deepest * 100.0, "[%]",
                      "f_min = the lowest f over the eclipse x 100; umbra when f < u there, else penumbra",
                      _REFERENCE,
                      inputs=(Quantity("illumination factor at its lowest", "f", deepest, "[-]",
                                       _sample(name, result.series[name].time_s, at)),
                              Quantity("sunlight below which it is umbra", "u", umbra, "[-]",
                                       "parameter: results.umbra_sunlight_fraction")),
                      intermediates=(Quantity("umbra or penumbra", "kind", "umbra" if deepest < umbra else "penumbra",
                                              "[-]", "computed: f < u"),), equation_id="events.lowest_sunlight")]
    if event.kind == BURN and event.quantity("delta_v") is not None:
        delta_v_name = sc + _BURN_SOURCES[event.label][2]
        series = result.series[delta_v_name]
        before, after = _delta_v_samples(series, event.start_s, event.end_s)
        values = _column(series)
        return [Trace("Delta-V", "dV", float(values[after] - values[before]), "[m/s]",
                      "dV = dV_after - dV_before: the cumulative delta-V at the sample after the burn less at the "
                      "sample before it", _REFERENCE,
                      inputs=(Quantity("cumulative delta-V before the burn", "dV_before", float(values[before]),
                                       "[m/s]", _sample(delta_v_name, series.time_s, before)),
                              Quantity("cumulative delta-V after the burn", "dV_after", float(values[after]),
                                       "[m/s]", _sample(delta_v_name, series.time_s, after))),
                                       equation_id="events.burn_delta_v"), *_burn_extra_traces(result, event)]
    if event.kind == DOWNLINK:
        data_name = f"{sc}.data_handling.data_downlinked"
        series = result.series[data_name]
        values = _column(series)
        before = max(first - 1, 0)
        return [Trace("Data downlinked", "D", float(values[last] - values[before]) / 1e9, "[Gbit]",
                      "D = (D_end - D_before) / 1e9: the data downlinked by the window's last sample less by the "
                      "sample before it", _REFERENCE,
                      inputs=(Quantity("data downlinked before the window", "D_before", float(values[before]), "[bit]",
                                       _sample(data_name, series.time_s, before)),
                              Quantity("data downlinked by its end", "D_end", float(values[last]), "[bit]",
                                       _sample(data_name, series.time_s, last))), equation_id="events.window_data")]
    if event.kind == LINK_CONTACT and event.quantity("data") is not None:
        volume_name = f"{_LINK_PREFIX}{sc}.data_volume"
        series = result.series[volume_name]
        values = _column(series)
        end = min(last + 1, values.size - 1)
        return [Trace("Data sent", "D", float(values[end] - values[first]) / 1e9, "[Gbit]",
                      "D = (D_end - D_before) / 1e9: the link's data volume at the sample after the contact less at "
                      "its first sample (each interval counts when the link closes at its start)", _REFERENCE,
                      inputs=(Quantity("data volume before the contact's data", "D_before", float(values[first]),
                                       "[bit]", _sample(volume_name, series.time_s, first)),
                              Quantity("data volume after it", "D_end", float(values[end]), "[bit]",
                                       _sample(volume_name, series.time_s, end))),
                      equation_id="events.link_data")]
    if event.kind == PROXIMITY:
        time_s, rng = relative_motion.pair_range(result, sc, event.other)
        at = first + int(np.nanargmin(rng[first:last + 1]))
        when = float(time_s[at])  # [s]
        return [Trace("Closest range", "rho_min", round(float(rng[at]), 3), "[m]",
                      "rho_min = the least |r_2 - r_1| over the span's samples, to the millimetre (the Hill frame's "
                      "range: a rotation doesn't change a distance)", _REFERENCE,
                      inputs=(Quantity(f"position of {sc} there", "r_1", _vector_text(result, f"{sc}.position_N", when),
                                       "[m]", _sample(f"{sc}.position_N", time_s, at)),
                              Quantity(f"position of {event.other} there", "r_2",
                                       _vector_text(result, f"{event.other}.position_N", when), "[m]",
                                       f"last run: {event.other}.position_N, at t = {when:.10g} s (linear between "
                                       "its samples where it was recorded at other times)")),
                      equation_id="events.closest_range")]
    return []


def _burn_extra_traces(result: ResultSet, event: Event) -> list[Trace]:
    """The traces of a burn's other quantities (:data:`_BURN_EXTRAS`), read as its delta-V is."""
    traces = []
    for key, suffix, symbol, words, equation in _BURN_EXTRAS.get(event.label, ()):
        name = event.spacecraft + suffix
        series, unit = result.series[name], f"[{QUANTITIES[key][1]}]"
        before, after = _delta_v_samples(series, event.start_s, event.end_s)
        values = _column(series)
        traces.append(Trace(QUANTITIES[key][0], symbol, float(values[after] - values[before]), unit,
                            f"{symbol} = {symbol}_after - {symbol}_before: the cumulative {words} at the sample after "
                            "the burn less at the sample before it", _REFERENCE,
                            inputs=(Quantity(f"cumulative {words} before the burn", f"{symbol}_before",
                                             float(values[before]), unit, _sample(name, series.time_s, before)),
                                    Quantity(f"cumulative {words} after the burn", f"{symbol}_after",
                                             float(values[after]), unit, _sample(name, series.time_s, after))),
                            equation_id=equation))
    return traces


def _vector_text(result: ResultSet, name: str, time_s: float) -> str:
    """A position at ``time_s`` [s] (linear between samples), as text: "(x, y, z)" to the micrometre."""
    series = result.series[name]
    values = [np.interp(time_s, series.time_s, series.data[:, k]) for k in range(3)]
    return "(" + ", ".join(f"{float(v):.6f}" for v in values) + ")"


def extract_events(result: ResultSet | None) -> list[Event]:
    """Every event in ``result``, sorted by start time. Never raises: a
    series that cannot be read is skipped (the rest still show)."""
    if result is None:
        return []
    events: list[Event] = []
    for extractor in _EXTRACTORS:
        try:
            events += extractor(result)
        except (ValueError, IndexError, TypeError):
            continue
    return sorted(events, key=lambda e: (e.start_s, e.kind, e.spacecraft, e.label))


def missing_kinds(result: ResultSet | None) -> dict[str, str]:
    """Kinds this run could not show, and why (the series was not recorded)."""
    names = list(result.series) if result is not None else []
    reasons = {
        ACCESS: ("no ground stations", lambda n: n.endswith(".has_access")),
        ECLIPSE: ("no Sun ephemeris (add 'sun' to the third-body perturbers)",
                  lambda n: n.endswith(".eclipse.illumination_factor")),
        BURN: ("no station-keeping, formation control or finite burn",
               lambda n: n.endswith((".burn_on", ".phasing_keeping.state", ".roe_formation.state"))),
        MODE: ("no comms pointing, attitude timeline or formation control",
               lambda n: n.endswith((".comms_pointing.active_mode", ".phasing_keeping.state",
                                     ".roe_formation.state", _ATTITUDE_ENTRY))),
        DOWNLINK: ("no data handling", lambda n: n.endswith(".data_handling.downlink_rate")),
    }
    missing = {kind: why for kind, (why, has) in reasons.items() if not any(has(n) for n in names)}
    if len(relative_motion.spacecraft_with_states(result)) < 2:
        missing[PROXIMITY] = "fewer than two spacecraft"
    if not any(n.startswith(_LINK_PREFIX) and n.endswith(_LINK_CLOSED) for n in names):
        missing[LINK_CONTACT] = "no links (Scenario › Links)"
    return missing


def write_csv(events: Iterable[Event], path: str | Path, epoch_utc: str | None = None) -> Path:
    """The events as CSV. With an epoch, UTC start and end columns are added;
    then one ``<quantity>_<unit>`` column per :data:`QUANTITIES` entry any
    event carries (empty where an event has none)."""
    events = list(events)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    utc = _utc_columns(events, epoch_utc)
    keys = present_quantities(events)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["kind", "spacecraft", "ground_station", "event", "start_s", "end_s", "duration_s",
                         "detail"] + (["start_utc", "end_utc"] if utc else [])
                        + [f"{key}_{_CSV_UNITS[QUANTITIES[key][1]]}" for key in keys])
        for index, event in enumerate(events):
            writer.writerow([event.kind, event.spacecraft, event.other, event.label, f"{event.start_s:.3f}",
                             f"{event.end_s:.3f}", f"{event.duration_s:.3f}", event.detail]
                            + (list(utc[index]) if utc else [])
                            + [_csv_number(event.quantity(key)) for key in keys])
    return path


def present_quantities(events: Iterable[Event]) -> list[str]:
    """The :data:`QUANTITIES` keys any of ``events`` carries, in table order."""
    carried = {key for event in events for key, _value in event.quantities}
    return [key for key in QUANTITIES if key in carried]


def _csv_number(value: float | None) -> str:
    return "" if value is None else repr(float(value))


def _utc_columns(events: list[Event], epoch_utc: str | None) -> list[tuple[str, str]]:
    if not epoch_utc or not events:
        return []
    from . import time_system

    try:
        starts = time_system.elapsed_to_utc(epoch_utc, [e.start_s for e in events])
        ends = time_system.elapsed_to_utc(epoch_utc, [e.end_s for e in events])
    except ValueError:
        return []
    return [(utc_text(s), utc_text(e)) for s, e in zip(starts, ends)]


def utc_text(moment: datetime, timespec: str = "milliseconds") -> str:
    """ISO UTC text rounded (not cut) to ``timespec`` ("seconds" or "milliseconds")."""
    half = timedelta(seconds=0.5) if timespec == "seconds" else timedelta(milliseconds=0.5)
    return (moment + half).isoformat(sep=" ", timespec=timespec)
