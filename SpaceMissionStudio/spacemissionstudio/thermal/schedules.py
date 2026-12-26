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
"""Time-varying loads and heater set points from the run (thermal review
R7, decisions TL-01 to TL-07).

* **A dissipation's profile** (``schema.thermal.ThermalProfileConfig``)
  multiplies its power by a factor over the case's times: from a table
  of times (linear, repeated every ``repeat_s``), from the eclipse factor
  (``sunlight`` in full Sun, ``eclipse`` in full shadow, linear in the
  penumbra), from the flown plan's pointing mode (``<sc>.plan.mode``,
  ``"other"`` outside the listed modes or the plan), or from any ground
  station's access (``<station>.access_to_<sc>.has_access``). The heat
  goes into ``Loads.internal_w`` by the dissipation's shares
  (``Network.scheduled``).
* **Heater set points per mode** read the same plan mode, which goes to
  the solver as ``Loads.mode``.

A case flown on its own pass (R6) has the eclipse of that pass, but not
the run's plan or contacts: those profiles take their mean factor over the
run, with a note. Without a plan (or without contacts) the factor is that
of ``"other"``, with a note."""

from __future__ import annotations

import numpy as np

from ..schema import thermal as thermal_schema


def _held(times: np.ndarray, values: np.ndarray, at: np.ndarray) -> np.ndarray:
    """``values`` held from each sample of ``times`` to the next, at the
    times ``at``; NaN before the first sample."""
    k = np.searchsorted(times, at, side="right") - 1
    out = values[np.clip(k, 0, len(values) - 1)].astype(float)
    out[k < 0] = np.nan
    return out


def plan_mode(result, spacecraft: str, time_s: np.ndarray) -> np.ndarray | None:
    """The flown plan's pointing mode (an index into
    ``schema.thermal.PLAN_MODES``) at ``time_s``, NaN where none; None when
    the run flew no plan."""
    series = None if result is None else result.series.get(f"{spacecraft}.plan.mode")
    if series is None or not len(series.time_s):
        return None
    return _held(np.asarray(series.time_s, float), np.asarray(series.data[:, 0], float), np.asarray(time_s, float))


def in_contact(result, spacecraft: str, time_s: np.ndarray) -> np.ndarray | None:
    """1 where any ground station has access to ``spacecraft`` at
    ``time_s``, else 0; None when the run recorded no access."""
    if result is None:
        return None
    suffix = f".access_to_{spacecraft}.has_access"
    found = [s for name, s in result.series.items() if name.endswith(suffix) and len(s.time_s)]
    if not found:
        return None
    contact = np.zeros(len(time_s))
    for series in found:
        held = _held(np.asarray(series.time_s, float), np.asarray(series.data[:, 0], float), np.asarray(time_s, float))
        contact = np.maximum(contact, np.nan_to_num(held) > 0.5)
    return contact


def _mode_keys(mode: np.ndarray) -> np.ndarray:
    """Each sample's mode name (``"other"`` where none)."""
    names = np.array(thermal_schema.PLAN_MODES + ("other",), dtype=object)
    index = np.where(np.isnan(mode), len(thermal_schema.PLAN_MODES), np.nan_to_num(mode)).astype(int)
    return names[np.clip(index, 0, len(names) - 1)]


def factor(profile, time_s: np.ndarray, illumination: np.ndarray, mode: np.ndarray | None,
           contact: np.ndarray | None, own_pass: bool = False, run_mode: np.ndarray | None = None,
           run_contact: np.ndarray | None = None) -> tuple[np.ndarray, str]:
    """``(factor (n,) [-], how)`` of ``profile`` on ``time_s`` (module
    docstring). ``mode`` and ``contact`` are on ``time_s``; on a case's own
    pass, ``run_mode`` and ``run_contact`` are the run's, for their mean."""
    t = np.asarray(time_s, float)
    if profile.kind == "table":
        rows = np.asarray(profile.table, float)
        local = np.mod(t, profile.repeat_s) if profile.repeat_s else t
        return np.interp(local, rows[:, 0], rows[:, 1]), (
            f"table of {len(rows)} rows" + (f", every {profile.repeat_s:g} s" if profile.repeat_s else ""))
    if profile.kind == "eclipse":
        sun, shadow = profile.factor("sunlight"), profile.factor("eclipse")
        return shadow + (sun - shadow) * np.clip(np.asarray(illumination, float), 0.0, 1.0), (
            f"x{sun:g} in sunlight, x{shadow:g} in eclipse")
    if profile.kind == "modes":
        modes = run_mode if own_pass else mode
        if modes is None:
            return np.full(len(t), profile.factor("other")), "the run flew no plan: the factor of 'other'"
        keys = _mode_keys(modes)
        values = np.array([profile.factor(k) for k in keys], float)
        if own_pass:
            return np.full(len(t), float(values.mean())), "the run's mean over its plan (this case flies its own pass)"
        return values, "by the plan's pointing mode"
    contacts = run_contact if own_pass else contact
    if contacts is None:
        return np.full(len(t), profile.factor("other")), "the run has no ground contacts: the factor of 'other'"
    values = profile.factor("other") + (profile.factor("contact") - profile.factor("other")) * contacts
    if own_pass:
        return np.full(len(t), float(values.mean())), "the run's mean over its contacts (this case flies its own pass)"
    return values, f"in contact {100.0 * float(np.mean(contacts)):.0f} % of the time"


def needs_mode(network) -> bool:
    """Whether the network reads the plan's mode (a profile by mode, a
    heater with set points per mode)."""
    return any(h.mode_k for h in network.heaters) or any(p.kind == "modes" for _n, _w, p in network.scheduled)


def scheduled_loads(network, spacecraft: str, result, time_s: np.ndarray, illumination: np.ndarray,
                    own_pass: bool = False, run_time_s: np.ndarray | None = None
                    ) -> tuple[np.ndarray | None, np.ndarray | None, list[str]]:
    """``(heat (n, m) [W] on time_s, plan mode (n,) for the heaters, notes)``
    of ``network``'s profiled dissipations (``Network.scheduled``) and
    heaters with set points per mode; None where there are none. On a case's
    own pass, ``run_time_s`` are the run's times (module docstring)."""
    mode_wanted = needs_mode(network)
    contact_wanted = any(p.kind == "contacts" for _n, _w, p in network.scheduled)
    mode = plan_mode(result, spacecraft, time_s) if mode_wanted and not own_pass else None
    contact = in_contact(result, spacecraft, time_s) if contact_wanted and not own_pass else None
    run_mode = run_contact = None
    if own_pass and run_time_s is not None:
        run_mode = plan_mode(result, spacecraft, run_time_s) if mode_wanted else None
        run_contact = in_contact(result, spacecraft, run_time_s) if contact_wanted else None
    notes = []
    internal = None
    if network.scheduled:
        internal = np.zeros((len(time_s), len(network.names)))
        for name, weights, profile in network.scheduled:
            values, how = factor(profile, time_s, illumination, mode, contact, own_pass, run_mode, run_contact)
            internal += values[:, None] * np.asarray(weights)[None, :]
            power = float(np.sum(weights))
            notes.append(f"dissipation {name}: {profile.kind} profile, {how}; {float(np.min(values)) * power:.3g} to "
                         f"{float(np.max(values)) * power:.3g} W (mean {float(np.mean(values)) * power:.3g} W)")
    for heater in network.heaters:
        if heater.mode_k and (own_pass or mode is None):
            notes.append(f"heater {heater.name}: " + ("this case flies its own pass" if own_pass else
                                                      "the run flew no plan") + ", so its base set points hold")
    return internal, mode, notes


def heater_budget(case, spacecraft: str, result, period_s: float):
    """``(note, finding)`` comparing the case's heaters with the run's power
    budget (R7, decision TL-06): their orbit-average power and energy per
    orbit, beside the mean surplus of the run's power budget (the mean net
    power into the battery, which has no thermal heater in it). The finding
    (``thermal.heater_power``, else None) when the heaters take more than
    that surplus. ``(None, None)`` without heaters that run."""
    from ..engine.findings import Finding

    total = float(sum(h.orbit_average_w for h in case.heaters))
    if total <= 0.0:
        return None, None
    energy = total * period_s / 3600.0
    series = None if result is None else result.series.get(f"{spacecraft}.battery_net_power")
    note = f"heaters: {total:.3g} W orbit average ({energy:.3g} Wh per orbit)"
    if series is None or not len(series.time_s):
        return note + "; the run has no power budget to compare with", None
    surplus = float(np.mean(series.data[:, 0]))
    note += f"; the run's power budget, without them, has a mean surplus of {surplus:.3g} W"
    if total <= surplus:
        return note, None
    return note, Finding(f"{spacecraft}: thermal {case.name}: the heaters take {total:.3g} W orbit average, more "
                         f"than the power budget's mean surplus of {surplus:.3g} W", "thermal.heater_power",
                         actual=f"{total:.3g} W", limit=f"{surplus:.3g} W")
