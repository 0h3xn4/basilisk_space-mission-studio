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
"""The trapped radiation a spacecraft flies through in a run (Orbit ›
Radiation belts, idea I42-15): the flux of the Van Allen belts' protons
(NASA's AP8) and electrons (AE8, when the user has downloaded it) along
its orbit.

Nothing here is stored with the run, and nothing in the run changes: the
analysis uses the recorded positions only. For the Earth only; the other
bodies have no such map.

**What it gives** (:func:`trapped_radiation`), per particle:

- the omnidirectional flux of particles above each of the map's energies,
  over the run [1/(cm^2 s)];
- its mean over the run (the spectrum), its peak, the share of the time
  with flux, and the fluence of the run and of a year at the run's mean;
- the flux on a grid around the globe at one height (:func:`belt_map`),
  where the South Atlantic Anomaly shows.

It gives **no dose**: that needs the shielding and a transport model.

**The magnetic field.** A map is read at B/B0 and L
(:mod:`..engine.magnetic_shell`). The default field is the map's own:
IGRF at the year the map was made with (1960 or 1970), as the makers say
and as ECSS-E-ST-10-04C asks. The flux in today's field is too high in low
orbits: the field has weakened since, so the map's belts would come
down into the atmosphere, which the map does not know. The price: the
South Atlantic Anomaly is drawn where it was then; it has moved west by
about 0.3 deg a year. ``field="date"`` takes the field of the run's date.

**Solar activity.** ``"worst"`` (the default) takes the map with more flux:
AP8 MIN for protons, AE8 MAX for electrons. ``"minimum"`` and
``"maximum"`` take both of one kind.

**Accuracy.** The maps are averages over months of data from 1958 to 1978:
about a factor of 2, more at the belts' edges and in low orbits, and no
storms.

Numpy and ERFA only: no Basilisk, no Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..engine import geodesy, magnetic_shell, radiation_belts
from ..engine.scene3d import altitude_km, earth_fixed_frames, ground_track_deg, to_body_fixed

SOLAR_CHOICES = ("worst", "minimum", "maximum")
FIELD_CHOICES = ("map", "date")
_WORST = {"proton": "minimum", "electron": "maximum"}
PARTICLES = ("proton", "electron")
MAX_SAMPLES = 8000  # [-] a run with more is thinned (:func:`thinned`): the field lines take about 0.5 ms each
YEAR_S = 365.25 * 86400.0  # [s] a Julian year
DAY_S = 86400.0  # [s]
MAP_STEP_DEG = 5.0  # [deg] of the world map's grid
_COARSE_DEG = 9.0  # [deg] samples farther apart than this step over the anomaly's edges
_GOLDEN = 0.5 * (math.sqrt(5.0) - 1.0)  # [-]


class TrappedRadiationError(Exception):
    """The run has nothing to compute the belts for; carries the reason."""


@dataclass
class BeltFlux:
    """One particle over the run."""

    particle: str  # "proton" or "electron"
    map_key: str  # a key of radiation_belts.MAPS
    field_name: str  # the magnetic field used, e.g. "IGRF-14 at 1960.0"
    energies_mev: np.ndarray  # (k,) [MeV] the flux is of particles above each
    flux: np.ndarray  # (n, k) [1/(cm^2 s)]
    mean_flux: np.ndarray  # (k,) [1/(cm^2 s)] over the run's time
    peak_flux: np.ndarray  # (k,) [1/(cm^2 s)]
    time_share: np.ndarray  # (k,) [-] share of the run's time with flux
    l_shell: np.ndarray  # (n,) [-] infinite on a line that leaves the map
    field_gauss: np.ndarray  # (n,) [G]
    duration_s: float  # [s] of the run

    @property
    def label(self) -> str:
        return radiation_belts.MAPS[self.map_key].label

    @property
    def fluence(self) -> np.ndarray:
        """(k,) [1/cm^2] over the run."""
        return self.mean_flux * self.duration_s

    @property
    def fluence_per_year(self) -> np.ndarray:
        """(k,) [1/(cm^2 yr)] of a year at the run's mean flux."""
        return self.mean_flux * YEAR_S

    def column(self, energy_mev: float) -> int:
        """The index of the map energy nearest ``energy_mev``."""
        return int(np.argmin(np.abs(self.energies_mev - energy_mev)))


@dataclass
class TrappedRadiation:
    """The belts along one spacecraft's orbit."""

    spacecraft: str
    solar: str  # of SOLAR_CHOICES
    field_choice: str  # of FIELD_CHOICES
    epoch_utc: str
    time_s: np.ndarray  # (n,) [s] elapsed TDB since the epoch
    altitude_km: np.ndarray  # (n,) [km] above WGS-84
    track_deg: np.ndarray  # (n, 2) [deg] geocentric latitude and longitude
    belts: dict  # particle -> BeltFlux; no "electron" while AE8 is not installed
    mean_altitude_km: float  # [km] over the run's time
    notes: list = field(default_factory=list)


@dataclass
class BeltMapGrid:
    """The flux around the globe at one height."""

    particle: str
    map_key: str
    altitude_km: float  # [km] above WGS-84
    latitudes_deg: np.ndarray  # (h,) [deg] geodetic, from south to north
    longitudes_deg: np.ndarray  # (w,) [deg] from west to east
    energies_mev: np.ndarray  # (k,) [MeV]
    flux: np.ndarray  # (h, w, k) [1/(cm^2 s)]


def spacecraft_names(scenario, result) -> list[str]:
    """The spacecraft whose belts can be computed: those of a run about the
    Earth with recorded positions, in the scenario's order."""
    if scenario is None or result is None or scenario.gravity.central_body != "earth":
        return []
    series = getattr(result, "series", {}) or {}
    return [sc.name for sc in scenario.spacecraft
            if f"{sc.name}.position_N" in series and len(series[f"{sc.name}.position_N"].time_s)]


def map_key(particle: str, solar: str) -> str:
    """The belt map of ``particle`` for a choice of :data:`SOLAR_CHOICES`."""
    wanted = _WORST[particle] if solar == "worst" else solar
    return next(key for key, info in radiation_belts.MAPS.items()
                if info.particle == particle and info.solar == wanted)


def thinned(time_s: np.ndarray, most: int) -> tuple[np.ndarray, np.ndarray]:
    """``(indices, weights [s])`` of at most ``most`` samples that stand
    for all of ``time_s``: the weights are the time each stands for. Of
    more samples, one is taken from each of ``most`` equal groups, at a
    place in the group that changes from group to group, so that the
    samples do not fall in step with the orbit or the day."""
    n = len(time_s)
    weights = np.zeros(n)
    if n > 1:
        step = np.diff(time_s)
        weights[:-1] += 0.5 * step
        weights[1:] += 0.5 * step
    else:
        weights[:] = 1.0
    if n <= most:
        return np.arange(n), weights
    edges = np.linspace(0, n, most + 1).round().astype(int)
    size = np.diff(edges)
    indices = edges[:-1] + np.floor(np.mod(np.arange(most) * _GOLDEN, 1.0) * size).astype(int)
    return indices, np.add.reduceat(weights, edges[:-1])


class _Shells:
    """B/B0, B and L of a set of points, computed once per field."""

    def __init__(self, points_re: np.ndarray, field_choice: str, year: float) -> None:
        self._points, self._choice, self._year = points_re, field_choice, year
        self._known: dict[float, tuple] = {}

    def at(self, info) -> tuple[str, np.ndarray, np.ndarray, np.ndarray]:
        """``(field name, B/B0, B [G], L)`` for the map ``info``."""
        of_map = self._choice == "map"
        year = info.field_year if of_map else self._year
        if year not in self._known:
            field_model = magnetic_shell.InternalField.igrf(year)
            # B0 = M / L^3, as the maps: with the map's own moment in its own field, with the date's otherwise. (NASA's
            # radbelt takes the least field on the traced line: about 10 % more flux in the South Atlantic Anomaly.)
            moment = radiation_belts.MAP_MOMENT_GAUSS if of_map else field_model.dipole_moment_gauss
            strength, l_shell = magnetic_shell.magnetic_shell(field_model, self._points, moment)
            finite = np.isfinite(l_shell)
            ratio = np.where(finite, strength * np.where(finite, l_shell, 1.0) ** 3 / moment, np.inf)
            self._known[year] = (field_model.name, ratio, strength, l_shell)
        return self._known[year]


def _check_choices(solar: str, field_choice: str) -> None:
    if solar not in SOLAR_CHOICES:
        raise TrappedRadiationError(f"solar activity {solar!r} is not one of {', '.join(SOLAR_CHOICES)}")
    if field_choice not in FIELD_CHOICES:
        raise TrappedRadiationError(f"magnetic field {field_choice!r} is not one of {', '.join(FIELD_CHOICES)}")


def _positions_km(result, name: str) -> tuple[np.ndarray, np.ndarray]:
    """``(time (n,) [s], position from the Earth's centre (n, 3) [km], frame N)``."""
    series = result.series[f"{name}.position_N"]
    time_s = np.asarray(series.time_s, dtype=float)
    position = np.asarray(series.data, dtype=float)[:, :3]
    centre = result.series.get("ephemeris.earth.position_N")
    if centre is not None:
        position = position - np.column_stack([np.interp(time_s, centre.time_s, np.asarray(centre.data)[:, k])
                                               for k in range(3)])
    return time_s, position / 1e3


def trapped_radiation(result, scenario, name: str, solar: str = "worst",
                      field_choice: str = "map") -> TrappedRadiation:
    """The belts along the orbit of spacecraft ``name`` in ``result``."""
    _check_choices(solar, field_choice)
    if name not in spacecraft_names(scenario, result):
        raise TrappedRadiationError(f"{name}: the belts need a run about the Earth with recorded positions")
    all_times, all_positions = _positions_km(result, name)
    indices, weights = thinned(all_times, MAX_SAMPLES)
    time_s, position = all_times[indices], all_positions[indices]
    frames = earth_fixed_frames(scenario.epoch_utc, time_s)
    ellipsoid = geodesy.WGS84
    altitude = altitude_km(position, ellipsoid.semi_major_axis_m / 1e3, ellipsoid.flattening)
    duration = float(all_times[-1] - all_times[0])
    share = weights / weights.sum()
    shells = _Shells(to_body_fixed(position, frames.dcm_FN) / magnetic_shell.REFERENCE_RADIUS_KM, field_choice,
                     _year(scenario, field_choice))
    belts = {}
    for particle in PARTICLES:
        if not radiation_belts.available(particle):
            continue
        key = map_key(particle, solar)
        belt = radiation_belts.load(key)
        field_name, ratio, strength, l_shell = shells.at(belt.info)
        flux = belt.flux(ratio, l_shell, belt.energies_mev)
        belts[particle] = BeltFlux(particle, key, field_name, np.array(belt.energies_mev), flux, share @ flux,
                                   flux.max(axis=0), share @ (flux > 0.0), l_shell, strength, duration)
    return TrappedRadiation(name, solar, field_choice, scenario.epoch_utc, time_s, altitude,
                            ground_track_deg(position, frames.dcm_FN), belts, float(share @ altitude),
                            _notes(all_times, all_positions, duration, field_choice, belts))


def _year(scenario, field_choice: str) -> float:
    """The decimal year of the run's epoch. Raises when IGRF does not cover it and it is needed."""
    year = magnetic_shell.decimal_year(scenario.epoch_utc)
    if field_choice == "date" and not magnetic_shell.FIRST_YEAR <= year <= magnetic_shell.LAST_YEAR:
        raise TrappedRadiationError(f"the run is in {year:.0f}: IGRF-14 covers {magnetic_shell.FIRST_YEAR:.0f} to "
                                    f"{magnetic_shell.LAST_YEAR:.0f}. Use the maps' own magnetic field")
    return year


def _notes(time_s: np.ndarray, position_km: np.ndarray, duration_s: float, field_choice: str, belts: dict) -> list:
    notes = []
    if "electron" not in belts:
        notes.append(radiation_belts.MISSING_ELECTRONS)
    if field_choice == "map":
        years = " and ".join(sorted({f"{radiation_belts.MAPS[b.map_key].field_year:.0f}" for b in belts.values()}))
        notes.append(f"The maps are read in the magnetic field they were made with ({years}), so the South Atlantic "
                     "Anomaly is where it was then. It has moved west by about 0.3° a year since.")
    else:
        notes.append("The maps are read in the magnetic field of the run's date, not the one they were made with: "
                     "the flux in low orbits is too high.")
    if duration_s < DAY_S:
        notes.append(f"The run covers {duration_s / 3600.0:.3g} h. An orbit meets all longitudes in about a day: "
                     "the means and the yearly fluence need a run of at least that.")
    if len(time_s) > 1:
        unit = position_km / np.linalg.norm(position_km, axis=1)[:, None]
        cosine = np.clip(np.einsum("ij,ij->i", unit[1:], unit[:-1]), -1.0, 1.0)
        turn = math.degrees(float(np.median(np.arccos(cosine))))  # [deg] around the Earth from sample to sample
        if turn > _COARSE_DEG:
            notes.append(f"The run has a sample every {duration_s / (len(time_s) - 1) / 60.0:.3g} min, {turn:.0f}° "
                         "around the Earth: a pass through a belt's edge can fall between two. Use a smaller output "
                         "interval.")
    notes.append("The maps are long-term averages, good to about a factor of 2. They have no storms, no solar "
                 "particles and no cosmic rays, and this is flux, not dose.")
    return notes


def belt_map(scenario, particle: str, altitude: float, solar: str = "worst", field_choice: str = "map",
             step_deg: float = MAP_STEP_DEG) -> BeltMapGrid:
    """The flux of ``particle`` on a grid around the globe at ``altitude``
    [km], for every energy of its map."""
    _check_choices(solar, field_choice)
    key = map_key(particle, solar)
    belt = radiation_belts.load(key)
    latitudes = np.arange(-90.0, 90.0 + 0.5 * step_deg, step_deg)
    longitudes = np.arange(-180.0, 180.0 + 0.5 * step_deg, step_deg)
    points = np.array([geodesy.geodetic_to_pcpf(math.radians(lat), math.radians(lon), altitude * 1e3)
                       for lat in latitudes for lon in longitudes[:-1]])  # 180 E is 180 W
    shells = _Shells(points / 1e3 / magnetic_shell.REFERENCE_RADIUS_KM, field_choice, _year(scenario, field_choice))
    _name, ratio, _strength, l_shell = shells.at(belt.info)
    flux = belt.flux(ratio, l_shell, belt.energies_mev).reshape(len(latitudes), len(longitudes) - 1, -1)
    return BeltMapGrid(particle, key, altitude, latitudes, longitudes, np.array(belt.energies_mev),
                       np.concatenate([flux, flux[:, :1]], axis=1))


#: The columns of :func:`spectrum_rows`.
SPECTRUM_HEADERS = ("Above [MeV]", "Mean flux [1/(cm² s)]", "Peak flux [1/(cm² s)]", "Time with flux [%]",
                    "Fluence of the run [1/cm²]", "Fluence of a year [1/cm²]")


def spectrum_rows(belt: BeltFlux) -> list[tuple]:
    """Per energy of the map, the columns of :data:`SPECTRUM_HEADERS` as text."""
    return [(f"{energy:g}", f"{mean:.3g}", f"{peak:.3g}", f"{100.0 * share:.1f}", f"{run:.3g}", f"{year:.3g}")
            for energy, mean, peak, share, run, year in zip(belt.energies_mev, belt.mean_flux, belt.peak_flux,
                                                            belt.time_share, belt.fluence, belt.fluence_per_year)]


def record(found: TrappedRadiation, scenario, result=None) -> dict:
    """The analysis record of ``found`` (kind ``trapped_radiation``), as the
    command line's ``--out`` and the page's Save write it: the choices, the
    maps and their files, the spectra, the notes and the provenance."""
    from .. import dependencies
    from ..engine.analysis_records import _provenance

    data_files = {"igrf14": dependencies.file_record(magnetic_shell.COEFFICIENTS_PATH)}
    belts = {}
    for particle, belt in found.belts.items():
        data_files[belt.map_key] = dependencies.file_record(radiation_belts.map_path(belt.map_key))
        belts[particle] = {"map": belt.label, "magnetic_field": belt.field_name,
                           "energies_mev": belt.energies_mev, "mean_flux_cm2_s": belt.mean_flux,
                           "peak_flux_cm2_s": belt.peak_flux, "time_share": belt.time_share,
                           "fluence_cm2": belt.fluence, "fluence_per_year_cm2": belt.fluence_per_year}
    provenance = _provenance(scenario, data_files)
    if result is not None:
        provenance["run"] = result.provenance_record()
    return {"kind": "trapped_radiation", "spacecraft": found.spacecraft,
            "inputs": {"solar_activity": found.solar, "magnetic_field": found.field_choice},
            "model": {"method": "NASA AP8/AE8 omnidirectional integral flux at B/B0 and L (engine.radiation_belts, "
                                "engine.magnetic_shell)"},
            "results": {"duration_s": next(iter(found.belts.values())).duration_s,
                        "mean_altitude_km": found.mean_altitude_km, "belts": belts},
            "notes": list(found.notes), "provenance": provenance}
