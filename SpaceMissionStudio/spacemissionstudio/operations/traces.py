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
"""How the plan's resource figures were computed (slice TR-R1b-10,
decision TR-84): traces built from the plan itself, so a plan made now
and a plan read from its file have the same traces.

- **Over the horizon,** per spacecraft (:func:`plan_traces`): the
  activities and the contacts, counted; the contact time, the sum of the
  contacts' durations; the lowest state of charge, the most memory, the
  data lost and the data downlinked, as the planner's energy and memory
  model (``operations.resources``) found them on its grid, with the
  battery's and the storage's capacities.
- **At a time** (:func:`status_traces`): the planned state of charge and
  memory, interpolated between the plan's two samples around it, and the
  time to the next activity.

No GUI.
"""

from __future__ import annotations

import bisect

from ..engine.trace import Quantity, Trace, helper

_OWN = "SpaceMissionStudio's own"
_MODEL = "the planner's energy and memory model (operations.resources)"


def _resources_source(name: str, key: str) -> str:
    return f"computed: the plan's resources of {name}, {key} ({_MODEL}, on the planner's grid)"


@helper
def _count_trace(prefix: str, name: str, key: str, quantity: str, activities: list, equation_id: str) -> Trace:
    return Trace(quantity, "N", len(activities), "[-]", "N = the number of the plan's activities of this kind", _OWN,
                 inputs=tuple(Quantity(f"activity {a.id} ({a.type})", f"a_{i + 1}", 1, "[-]",
                                       f"computed: the plan, {a.start_utc or a.start_s}")
                              for i, a in enumerate(activities)),
                 equation_id=equation_id, id=f"{prefix}{name}/{key}")


def plan_traces(plan) -> dict:
    """Each spacecraft's resource figures over the plan's horizon, by key
    ``<spacecraft>/<figure>``: ``activities``, ``contacts``,
    ``contact_time``, and with resources ``min_soc``, ``max_memory``,
    ``lost`` and ``downlinked``. Each trace's id is ``plan/<key>``."""
    prefix = "plan/"
    traces = {}
    names = list(dict.fromkeys([a.spacecraft for a in plan.activities] + list(plan.resources)))
    for name in names:
        mine = plan.of(name)
        contacts = [a for a in mine if a.kind == "contact"]
        others = [a for a in mine if a.kind != "contact"]
        traces[f"{name}/activities"] = _count_trace(prefix, name, "activities", f"Activities of {name}, not contacts",
                                                    others, "plan.count")
        traces[f"{name}/contacts"] = _count_trace(prefix, name, "contacts", f"Contacts of {name}", contacts,
                                                  "plan.count")
        traces[f"{name}/contact_time"] = Trace(
            f"Contact time of {name}", "T_c", sum(a.duration_s for a in contacts) / 60.0, "[min]",
            "T_c = sum of the contacts' durations / 60", _OWN,
            inputs=tuple(Quantity(f"duration of contact {a.id} ({a.station})", f"T_{i + 1}", a.duration_s, "[s]",
                                  f"computed: the plan, {a.start_utc or a.start_s} to {a.end_utc or a.end_s}")
                         for i, a in enumerate(contacts)),
            equation_id="plan.contact_time", id=f"{prefix}{name}/contact_time")
        resources = plan.resources.get(name)
        if not resources:
            continue
        if resources.get("min_soc") is not None:
            traces[f"{name}/min_soc"] = Trace(
                f"Lowest planned state of charge of {name}", "SoC_min", 100.0 * resources["min_soc"], "[%]",
                "SoC_min = 100 s_min, the lowest sample of the planned state of charge", _MODEL,
                inputs=(Quantity("lowest state of charge on the planner's grid", "s_min", resources["min_soc"], "[-]",
                                 _resources_source(name, "min_soc")),
                        Quantity("battery capacity", "C", resources.get("capacity_wh"), "[W*h]",
                                 "scenario: power.battery_capacity_wh")),
                notes=("the panel gives S (AU/r)^2 A eta max(0, cos theta) f_sun under the planned attitude, and so does "
                       "each solar array, a Sun-tracking one as near to the Sun as its axis allows; the "
                       "bus, the array drives, the instruments, the transmitter and the activities take their power; the battery is "
                       "kept within 0 and C",),
                equation_id="plan.lowest_soc", id=f"{prefix}{name}/min_soc")
        capacity = resources.get("capacity_bit")
        storage = Quantity("storage capacity", "M_cap", None if capacity is None else capacity / 1e9, "[Gbit]",
                           "scenario: data_handling.storage_capacity_gbit")
        for key, field, quantity, symbol, note in (
                ("max_memory", "max_memory_bit", "Most memory used", "M_max",
                 "the instruments' data in, the downlink out while the margin is enough"),
                ("lost", "lost_bit", "Data lost", "D_lost", "data above the storage capacity is lost"),
                ("downlinked", "downlinked_bit", "Data downlinked", "D_down",
                 "during a contact while the predicted margin is at least link.required_margin_db")):
            if resources.get(field) is None:
                continue
            traces[f"{name}/{key}"] = Trace(
                f"{quantity} by {name}", symbol, resources[field] / 1e9, "[Gbit]", f"{symbol} = D / 1e9", _MODEL,
                inputs=(Quantity(quantity.lower(), "D", resources[field], "[bit]", _resources_source(name, field)),
                        storage),
                notes=(note,), equation_id="plan.data", id=f"{prefix}{name}/{key}")
    return traces


@helper
def _interpolated(name: str, key: str, quantity: str, symbol: str, unit: str, scale: float, t: float,
                  time: list, values: list, source_key: str) -> Trace:
    """``scale`` times the plan's profile ``values`` at ``t``, linear
    between the two samples around it (held at the ends)."""
    k = bisect.bisect_right(time, t)
    lo, hi = max(k - 1, 0), min(k, len(time) - 1)
    source = _resources_source(name, source_key)
    inputs = (Quantity("time", "t", t, "[s]", "option: the time cursor"),
              Quantity("sample before", "t_0", time[lo], "[s]", source),
              Quantity("value at t_0", "y_0", values[lo], "[-]", source),
              Quantity("sample after", "t_1", time[hi], "[s]", source),
              Quantity("value at t_1", "y_1", values[hi], "[-]", source),
              Quantity("unit factor", "k", scale, "[-]", "computed: the shown unit"))
    if hi == lo or time[hi] == time[lo]:
        value = scale * values[lo]
    else:
        value = scale * (values[lo] + (min(max(t, time[lo]), time[hi]) - time[lo]) / (time[hi] - time[lo])
                         * (values[hi] - values[lo]))
    return Trace(quantity, symbol, value, unit, f"{symbol} = k (y_0 + (t - t_0) / (t_1 - t_0) (y_1 - y_0))", _OWN,
                 inputs=inputs, notes=("each sample is the state at the end of the planner's step it closes",),
                 equation_id="plan.interpolated", id=f"plan/{name}/{key}")


def status_traces(plan, name: str, t: float) -> dict:
    """``name``'s planned figures at time ``t`` [s] (the Plan page's status
    at the time cursor), by key ``<spacecraft>/soc_at``,
    ``<spacecraft>/memory_at`` and ``<spacecraft>/next_in``."""
    traces = {}
    resources = plan.resources.get(name)
    if resources and resources.get("time_s"):
        time = [float(v) for v in resources["time_s"]]
        traces[f"{name}/soc_at"] = _interpolated(name, "soc_at", f"Planned state of charge of {name}", "SoC", "[%]",
                                                 100.0, t, time, resources["soc"], "soc")
        traces[f"{name}/memory_at"] = _interpolated(name, "memory_at", f"Planned memory of {name}", "M", "[Gbit]",
                                                    1e-9, t, time, resources["memory_bit"], "memory_bit")
    following = next((a for a in sorted(plan.of(name), key=lambda a: a.start_s) if a.start_s > t), None)
    if following is not None:
        traces[f"{name}/next_in"] = Trace(
            f"Time to {name}'s next activity", "dt", (following.start_s - t) / 60.0, "[min]", "dt = (t_a - t) / 60",
            _OWN, inputs=(Quantity(f"start of {following.id} ({following.type})", "t_a", following.start_s, "[s]",
                                   "computed: the plan"),
                          Quantity("time", "t", t, "[s]", "option: the time cursor")),
            equation_id="plan.time_to_next", id=f"plan/{name}/next_in")
    return traces
