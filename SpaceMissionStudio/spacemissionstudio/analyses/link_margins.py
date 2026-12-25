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
"""The margin of every RF link over a run (workspaces review 2026-12,
slice C-3, WK-05): one row per link, read from the series the run
recorded, so the margin of a run is on a page of its own, not only in the
plots.

Two kinds of link record a margin:

* a spacecraft's downlink (``rf_link``) to each ground station:
  ``<station>.access_to_<spacecraft>.has_access`` and ``.link_margin_db``
  (and ``.link_closed`` when the spacecraft points its antenna);
* a link of the scenario (``scenario.links``, I42-17):
  ``link.<name>.in_view``, ``.margin``, ``.link_closed``, ``.doppler`` and
  ``.data_volume``.

====================  ======================================================
Passes                the runs of samples in view
Time in view          each sample in view counts from midway after the
                      sample before to midway before the next (the
                      eclipses' and passes' own rule, ``engine.events``)
Lowest / mean margin  over the samples in view with a margin [dB]
Closed                the share of the time in view with the link closed:
                      the recorded ``link_closed``, else the margin at least
                      ``link.required_margin_db``
Doppler               the largest recorded Doppler shift, absolute [kHz]
Data                  the last recorded ``data_volume`` [Gbit]
====================  ======================================================

Nothing is computed again from the geometry: a link the run did not
record has a row that says so.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DOWNLINK = "Downlink to a station"


@dataclass(frozen=True)
class LinkMargin:
    """One RF link over the run."""

    name: str  # "eo-sat to kiruna", or the scenario link's name
    kind: str  # DOWNLINK, or the scenario link's kind ("crosslink", "downlink", "uplink")
    transmitter: str
    receiver: str
    recorded: bool  # the run recorded the link
    passes: int = 0
    in_view_min: float = 0.0  # [min]
    lowest_db: float | None = None  # [dB]
    mean_db: float | None = None  # [dB]
    closed_percent: float | None = None  # [%] of the time in view
    doppler_khz: float | None = None  # [kHz] the largest |Doppler|
    data_gbit: float | None = None  # [Gbit]
    margin_series: str = ""  # the series of the margin, for the plots


def _weights(time_s: np.ndarray) -> np.ndarray:
    """[s] each sample's share of the run: midway to its neighbours."""
    if time_s.size < 2:
        return np.zeros(time_s.size)
    middles = (time_s[1:] + time_s[:-1]) / 2.0
    return np.diff(np.concatenate(([time_s[0]], middles, [time_s[-1]])))


def _values(result, name: str) -> tuple[np.ndarray, np.ndarray] | None:
    series = result.series.get(name) if result is not None else None
    if series is None or not series.data.shape[0]:
        return None
    return np.asarray(series.time_s, dtype=float), np.asarray(series.data[:, 0], dtype=float)


def _on_times(time_s: np.ndarray, found) -> np.ndarray:
    """A recorded 0/1 series at ``time_s`` (the nearest sample before each)."""
    if found is None:
        return np.zeros(time_s.size, dtype=bool)
    other_t, other = found
    if other_t.shape == time_s.shape and np.array_equal(other_t, time_s):
        return np.nan_to_num(other) > 0.5
    index = np.clip(np.searchsorted(other_t, time_s, side="right") - 1, 0, other.size - 1)
    return np.nan_to_num(other[index]) > 0.5


def _row(name, kind, transmitter, receiver, view, margin, closed, required_db, doppler=None, volume=None,
         margin_series="") -> LinkMargin:
    if view is None or margin is None:
        return LinkMargin(name, kind, transmitter, receiver, recorded=False, margin_series=margin_series)
    view_t, view_v = view
    in_view = np.nan_to_num(view_v) > 0.5
    weights = _weights(view_t)
    passes = int(np.count_nonzero(in_view[1:] & ~in_view[:-1]) + (1 if in_view.size and in_view[0] else 0))
    seen_s = float(weights[in_view].sum())  # [s]
    margin_t, margin_v = margin
    seen = np.isfinite(margin_v) & _on_times(margin_t, view)
    lowest = float(margin_v[seen].min()) if seen.any() else None
    margin_weights = _weights(margin_t)
    mean = (float(np.average(margin_v[seen], weights=margin_weights[seen])) if seen.any()
            and margin_weights[seen].sum() > 0.0 else lowest)
    if closed is not None:
        shut = _on_times(margin_t, closed) & _on_times(margin_t, view)
    else:
        with np.errstate(invalid="ignore"):
            shut = seen & (margin_v >= required_db)
    view_at_margin = float(margin_weights[_on_times(margin_t, view)].sum())
    closed_percent = float(margin_weights[shut].sum()) / view_at_margin * 100.0 if view_at_margin > 0.0 else None
    doppler_khz = None
    if doppler is not None and np.isfinite(doppler[1]).any():
        doppler_khz = float(np.nanmax(np.abs(doppler[1]))) * 1.0e-3  # [Hz] -> [kHz]
    data_gbit = None
    if volume is not None and np.isfinite(volume[1]).any():
        data_gbit = float(volume[1][np.isfinite(volume[1])][-1]) * 1.0e-9  # [bit] -> [Gbit]
    return LinkMargin(name, kind, transmitter, receiver, True, passes, seen_s / 60.0, lowest, mean, closed_percent,
                      doppler_khz, data_gbit, margin_series)


def link_margins(result, scenario) -> list[LinkMargin]:
    """A :class:`LinkMargin` per RF link of ``scenario`` (as run) in
    ``result`` (None: no run, every row unrecorded): each spacecraft's
    downlink to each ground station, then the scenario's links."""
    from ..engine import link_budget
    from ..schema import links as links_schema

    if scenario is None:
        return []
    required = float(link_budget.rule("required_margin_db", scenario))  # [dB]
    rows = []
    for spacecraft in scenario.spacecraft:
        if spacecraft.rf_link is None:
            continue
        for station in scenario.ground_stations:
            prefix = f"{station.name}.access_to_{spacecraft.name}"
            rows.append(_row(f"{spacecraft.name} to {station.name}", DOWNLINK, spacecraft.name, station.name,
                             _values(result, f"{prefix}.has_access"), _values(result, f"{prefix}.link_margin_db"),
                             _values(result, f"{prefix}.link_closed"), required,
                             margin_series=f"{prefix}.link_margin_db"))
    names = [spacecraft.name for spacecraft in scenario.spacecraft]
    for link in getattr(scenario, "links", None) or []:
        prefix = f"{links_schema.SERIES_PREFIX}.{link.name}"
        rows.append(_row(link.name, link.kind(names), link.transmitter, link.receiver,
                         _values(result, f"{prefix}.in_view"), _values(result, f"{prefix}.margin"),
                         _values(result, f"{prefix}.link_closed"), required, _values(result, f"{prefix}.doppler"),
                         _values(result, f"{prefix}.data_volume"), margin_series=f"{prefix}.margin"))
    return rows
