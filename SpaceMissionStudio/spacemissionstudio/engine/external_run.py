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

"""Open an external ephemeris as a run (42 review I42-22, decisions VW-6 to
VW-9): a CCSDS OEM, and optionally an AEM for its attitude, become a
read-only run (a scenario and a :class:`ResultSet`) that the views show
as they show a simulated one, without simulating anything.

The scenario says where the states came from: one spacecraft per
``OBJECT_NAME``, its first state as the initial orbit (cartesian), the
epoch of the first state and the span of the file. The result holds what
the file holds, in SI units: ``<sc>.position_N``, ``<sc>.velocity_N``,
with an AEM ``<sc>.attitude_sigma_BN``, and for an Earth-centred file
``<sc>.eclipse.illumination_factor`` from the Earth's cylindrical shadow
(a note says so). Frames: EME2000, ICRF and GCRF (taken as EME2000, as
for an OPM); time systems UTC, TAI, TT and TDB (converted to UTC).
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from . import ccsds_adm, ccsds_odm
from .results import ResultSet, TimeSeries

#: An OEM's CENTER_NAME and the central body of the run made from it.
CENTRAL_BODIES = {"EARTH": "earth", "MOON": "moon", "SUN": "sun", "MARS BARYCENTER": "mars barycenter",
                  "MARS": "mars barycenter", "JUPITER BARYCENTER": "jupiter barycenter", "VENUS": "venus",
                  "MERCURY": "mercury"}
_EARTH_RADIUS_M = 6378137.0  # [m] WGS-84, for the cylindrical shadow
IMPORTED_NOTE = "note: imported from {file}: the states are the file's, nothing was simulated"
SHADOW_NOTE = ("note: the eclipse of an opened ephemeris is the Earth's cylindrical shadow (no penumbra), from "
               "an analytic Sun direction")


class ExternalRunError(ValueError):
    """The files cannot be opened as a run; the message says why."""


@dataclass
class _Track:
    """One object's states in UTC: times, positions [m], velocities [m/s]."""

    times: list[datetime] = field(default_factory=list)
    r_m: list = field(default_factory=list)
    v_m_s: list = field(default_factory=list)


def _tracks(oem_text: str) -> tuple[dict[str, _Track], str, list[str]]:
    """Each object's states, the central body and notes from an OEM."""
    try:
        message = ccsds_odm.read(oem_text)
    except ccsds_odm.OdmError as exc:
        raise ExternalRunError(f"the file is not a CCSDS OEM that can be read: {exc}") from exc
    if message.kind != "OEM" or not message.segments:
        raise ExternalRunError("the file is not an OEM with states (an OPM or OMM is an initial condition: "
                               "import it into a scenario instead)")
    tracks: dict[str, _Track] = {}
    notes: list[str] = []
    centres = set()
    for segment in message.segments:
        name = (segment.get("OBJECT_NAME") or "object").strip()
        centres.add((segment.get("CENTER_NAME") or "").strip().upper())
        frame = ccsds_odm.text_value(segment.get("REF_FRAME"))
        if frame not in ("EME2000", "ICRF", "GCRF"):
            raise ExternalRunError(f"{name}: REF_FRAME {frame} cannot be shown (EME2000, ICRF or GCRF)")
        if frame != "EME2000":
            notes.append(f"note: {name}: {frame} taken as EME2000 (SPICE J2000): the frames differ by ~23 mas")
        scale = segment.get("TIME_SYSTEM") or ""
        track = tracks.setdefault(name, _Track())
        for epoch, state in zip(segment.epochs, segment.states):
            try:
                track.times.append(ccsds_odm._to_utc(ccsds_odm._parse_time(epoch), scale))
            except (ValueError, ccsds_odm.OdmError) as exc:
                raise ExternalRunError(f"{name}: {exc}") from exc
            track.r_m.append([1000.0 * value for value in state[:3]])
            track.v_m_s.append([1000.0 * value for value in state[3:6]])
    if len(centres) != 1 or next(iter(centres)) not in CENTRAL_BODIES:
        raise ExternalRunError(f"the OEM's CENTER_NAME is {', '.join(sorted(centres)) or 'missing'}; a run is "
                               f"centred on one of {', '.join(sorted(CENTRAL_BODIES))}")
    for name, track in tracks.items():
        order = np.argsort(np.array([t.timestamp() for t in track.times]), kind="stable")
        track.times = [track.times[k] for k in order]
        track.r_m = [track.r_m[k] for k in order]
        track.v_m_s = [track.v_m_s[k] for k in order]
        if len(track.times) < 2:
            raise ExternalRunError(f"{name}: the OEM has fewer than two states")
    return tracks, CENTRAL_BODIES[next(iter(centres))], notes


def _attitudes(aem_text: str) -> dict[str, tuple[list[datetime], np.ndarray]]:
    """Each object's attitude [BN] as MRPs, from an AEM whose frame A is
    inertial and frame B the body."""
    from .attitude import dcm_to_mrp

    try:
        message = ccsds_adm.read(aem_text)
    except ccsds_adm.AdmError as exc:
        raise ExternalRunError(f"the attitude file is not an AEM 2.0 that can be read: {exc}") from exc
    out: dict[str, tuple[list, list]] = {}
    for segment in message.segments:
        name = segment.metadata["OBJECT_NAME"].strip()
        frame_a = segment.metadata["REF_FRAME_A"].strip().upper()
        if frame_a not in ("EME2000", "ICRF", "GCRF"):
            raise ExternalRunError(f"{name}: the AEM's REF_FRAME_A is {frame_a}; the attitude must be from "
                                   "EME2000, ICRF or GCRF to the body")
        scale = segment.metadata["TIME_SYSTEM"]
        times, sigmas = out.setdefault(name, ([], []))
        for epoch, dcm in zip(segment.epochs, segment.dcm_bn):
            times.append(ccsds_odm._to_utc(epoch, scale))
            sigmas.append(dcm_to_mrp(dcm))
    return {name: (times, np.asarray(sigmas, dtype=float)) for name, (times, sigmas) in out.items()}


def _base_scenario() -> dict:
    """The scenario an opened file starts from: template 01, emptied."""
    from .. import api

    data = json.loads(api.template("01_two_body_circular_orbit").read_text(encoding="utf-8"))
    return data


def open_as_run(oem_path, aem_path=None) -> tuple[object, ResultSet]:
    """``(scenario, result)`` of the OEM at ``oem_path`` and, optionally,
    the AEM at ``aem_path``. Raises :class:`ExternalRunError` (or OSError)
    with what is wrong."""
    from ..ccsds_files import read_message
    from ..schema.scenario import parse_scenario_text

    oem_path = Path(oem_path)
    tracks, central_body, notes = _tracks(read_message(oem_path))
    attitudes = _attitudes(read_message(Path(aem_path))) if aem_path else {}
    unknown = sorted(set(attitudes) - set(tracks))
    if unknown:
        raise ExternalRunError(f"the AEM's object {unknown[0]!r} is not in the OEM (its objects: "
                               f"{', '.join(sorted(tracks))})")
    epoch = min(track.times[0] for track in tracks.values())
    # epoch_utc holds milliseconds: the rest goes into the sample times (1 ms is 7.5 m along a low orbit).
    epoch = epoch.replace(microsecond=epoch.microsecond // 1000 * 1000)
    end = max(track.times[-1] for track in tracks.values())
    data = _base_scenario()
    data["name"] = f"{oem_path.stem} (opened ephemeris)"
    data["description"] = f"Opened from {oem_path.name}" + (f" and {Path(aem_path).name}" if aem_path else "") + \
        ": the states are the file's, nothing is simulated (42 review I42-22)."
    data["epoch_utc"] = epoch.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    data["gravity"] = {**data.get("gravity", {}), "central_body": central_body, "third_body_perturbers": []}
    data["sim_settings"]["duration_days"] = max((end - epoch).total_seconds() / 86400.0, 1e-6)
    template = data["spacecraft"][0]
    data["spacecraft"] = []
    for name, track in tracks.items():
        sc = copy.deepcopy(template)
        sc["name"] = name
        sc["orbit"] = {"type": "cartesian", "position_km": [v / 1000.0 for v in track.r_m[0]],
                       "velocity_km_s": [v / 1000.0 for v in track.v_m_s[0]]}
        sc.pop("model", None)
        data["spacecraft"].append(sc)
    scenario = parse_scenario_text(json.dumps(data), str(oem_path))
    result = ResultSet(scenario_name=scenario.name)
    for name, track in tracks.items():
        t_s = np.array([(t - epoch).total_seconds() for t in track.times])
        r, v = np.asarray(track.r_m, dtype=float), np.asarray(track.v_m_s, dtype=float)
        result.add(TimeSeries(f"{name}.position_N", t_s, ("x", "y", "z"), r, units="m"))
        result.add(TimeSeries(f"{name}.velocity_N", t_s, ("x", "y", "z"), v, units="m/s"))
        if central_body == "earth":
            result.add(TimeSeries(f"{name}.eclipse.illumination_factor", t_s, ("illumination_factor",),
                                  illumination(r, epoch, t_s)[:, None], units="-"))
        if name in attitudes:
            times, sigmas = attitudes[name]
            a_s = np.array([(t - epoch).total_seconds() for t in times])
            result.add(TimeSeries(f"{name}.attitude_sigma_BN", a_s, ("s1", "s2", "s3"), sigmas, units="-"))
    result.warnings = [IMPORTED_NOTE.format(file=oem_path.name)] + notes + \
        ([SHADOW_NOTE] if central_body == "earth" else [])
    return scenario, result


def illumination(r_m: np.ndarray, epoch: datetime, t_s: np.ndarray) -> np.ndarray:
    """1 in sunlight, 0 in the Earth's cylindrical shadow, at positions
    ``r_m`` [m] (EME2000) ``t_s`` [s] after ``epoch`` (UTC)."""
    from .scene3d import julian_date, sun_direction_eci

    sun = sun_direction_eci(julian_date(epoch, np.asarray(t_s, dtype=float)))
    along = np.sum(r_m * sun, axis=1)
    across = np.linalg.norm(r_m - along[:, None] * sun, axis=1)
    return np.where((along < 0.0) & (across < _EARTH_RADIUS_M), 0.0, 1.0)
