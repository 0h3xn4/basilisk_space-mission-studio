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
"""The published atmosphere profiles a run with ``atmosphere_model:
"tabular"`` interpolates (transparency plan, Phase 6b): the tables Basilisk
ships in ``supportData/AtmosphereData``, read by its own
``Basilisk.utilities.readAtmTable`` and interpolated by its
``TabularAtmosphere`` module. Their sources and the conditions they were
made for are Basilisk's ``supportData/AtmosphereData/support/README.txt``
and namelists, as recorded below.

Each profile is one column: density and temperature by altitude only, the
same everywhere and at every time, with no space-weather dependence; above
its top (and below its bottom) the density is 0.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AtmosphereTable:
    name: str  # schema.scenario.ATMOSPHERE_TABLES
    title: str
    data_file: str  # the member of Basilisk's DataFile.AtmosphereData
    reader: str  # readAtmTable's type name
    bottom_km: float  # [km] the table's lowest altitude
    top_km: float  # [km] its highest: above it the density is 0
    source: str
    conditions: str  # what it was made for


TABLES: dict[str, AtmosphereTable] = {table.name: table for table in (
    AtmosphereTable(
        "us_standard_1976", "U.S. Standard Atmosphere, 1976", "USStandardAtmosphere1976", "StdAtm76",
        -4.996, 87.179,  # [km] -5 and 86 km of geopotential altitude
        "U.S. Standard Atmosphere, 1976 (NOAA, NASA, USAF; NOAA-S/T 76-1562); the table was generated with "
        "digitaldutch.com's atmosphere calculator, every 500 m (Basilisk's AtmosphereData README).",
        "The standard's mid-latitude year-round mean; the table ends at 86 km of geopotential altitude, 87.2 km of height."),
    AtmosphereTable(
        "earthgram_2016_nominal", "Earth-GRAM 2016, nominal profile", "EarthGRAMNominal", "EarthGRAM",
        0.0, 200.0,  # [km]
        "NASA's Earth Global Reference Atmospheric Model 2016 (Earth-GRAM 2016), its mean density and "
        "temperature, every 500 m (Basilisk's AtmosphereData README and EarthGRAM_bsk_namelist.txt).",
        "40 deg N, 105.27 deg W, 2021-09-21 21 h; F10.7 230 (daily and mean), Ap 16.3."),
    AtmosphereTable(
        "nrlmsise00_nominal", "NRLMSISE-00, nominal profile", "NRLMSISE00Nominal", "MSIS",
        0.0, 499.5,  # [km]
        "NRLMSISE-00, from NASA CCMC's ModelWeb, every 500 m (Basilisk's AtmosphereData README).",
        "40 deg N, 40 deg E, 2021-04-01 21 h UT; the solar and geomagnetic indices were ModelWeb's defaults "
        "and are not recorded in the file."),
)}


#: The tables whose altitudes are geopotential ones, and the radius [m] of the Earth that the US Standard Atmosphere,
#: 1976, turns them into heights with (its equation 19).
GEOPOTENTIAL = ("us_standard_1976",)
_STANDARD_RADIUS_M = 6356766.0  # [m]


def table(name: str) -> AtmosphereTable:
    return TABLES[name]


def data_file(name: str):
    """The table's Basilisk ``DataFile`` member (Basilisk)."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

    return getattr(DataFile.AtmosphereData, TABLES[name].data_file)


def load(name: str, path) -> tuple[list, list, list]:
    """``(altitudes [m], densities [kg/m^3], temperatures [K])`` of the
    table at ``path``, ascending, by Basilisk's own reader (Basilisk). The
    altitudes are heights above the surface: the US Standard Atmosphere
    lists geopotential altitudes, which are less by 0.3 % at 20 km and
    1.3 % at 86 km."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.utilities.readAtmTable import readAtmTable

    altitudes, densities, temperatures = readAtmTable(str(path), TABLES[name].reader)
    if name in GEOPOTENTIAL:
        altitudes = [_STANDARD_RADIUS_M * h / (_STANDARD_RADIUS_M - h) for h in altitudes]
    return list(altitudes), list(densities), list(temperatures)


def above_the_table(name: str, perigee_altitudes_km: dict, top_km: float | None = None) -> list[str]:
    """The spacecraft (``{name: perigee altitude [km]}``) whose perigee is
    above the table's top (``top_km`` [km] for a table of your own): drag
    on them is 0."""
    top_km = TABLES[name].top_km if top_km is None else top_km
    return [spacecraft for spacecraft, perigee_km in perigee_altitudes_km.items() if perigee_km > top_km]


#: The name of a table of your own (``space_weather.atmosphere_table``, decision AT-1).
USER = "user"
#: [km] The altitudes the constant atmosphere covers: below any orbit, beyond the Moon (decision AT-2).
CONSTANT_SPAN_KM = (-1000.0, 1.0e6)


def user_table_path(space_weather, base_dir=None):
    """The path of ``space_weather.atmosphere_table_file``: as written
    when absolute, else relative to ``base_dir`` (the scenario file's
    folder) when there is one."""
    from pathlib import Path

    path = Path(str(space_weather.atmosphere_table_file)).expanduser()
    return path if path.is_absolute() or base_dir is None else Path(base_dir) / path


class UserTableError(ValueError):
    """A table of your own that cannot be read; the message names the line."""


def load_user(path) -> tuple[list, list, list]:
    """``(altitudes [m], densities [kg/m^3], temperatures [K])`` of a table
    of your own (decision AT-1): a CSV or whitespace-separated text file,
    one row per altitude, with the altitude [km], the density [kg/m^3] and
    optionally the temperature [K] (0 when left out: drag does not use
    it). Lines that are empty, start with ``#`` or hold no number (a
    header) are skipped. At least two rows, altitudes strictly rising,
    densities finite and not below 0. Raises :class:`UserTableError`."""
    import math
    from pathlib import Path

    altitudes: list[float] = []
    densities: list[float] = []
    temperatures: list[float] = []
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise UserTableError(f"the atmosphere table {path} cannot be read: {exc.strerror or exc}") from None
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        cells = [cell for cell in stripped.replace(";", ",").replace(",", " ").split() if cell]
        try:
            values = [float(cell) for cell in cells]
        except ValueError:
            if not altitudes:
                continue  # a header
            raise UserTableError(f"{path}, line {number}: {stripped!r} is not numbers") from None
        if len(values) not in (2, 3) or not all(math.isfinite(v) for v in values):
            raise UserTableError(f"{path}, line {number}: give the altitude [km], the density [kg/m^3] and "
                                 "optionally the temperature [K]")
        if values[1] < 0.0:
            raise UserTableError(f"{path}, line {number}: the density {values[1]:g} kg/m^3 is below 0")
        if altitudes and values[0] * 1000.0 <= altitudes[-1]:
            raise UserTableError(f"{path}, line {number}: the altitudes must rise from row to row")
        altitudes.append(values[0] * 1000.0)  # [m]
        densities.append(values[1])  # [kg/m^3]
        temperatures.append(values[2] if len(values) == 3 else 0.0)  # [K]
    if len(altitudes) < 2:
        raise UserTableError(f"{path}: the table needs at least two rows")
    return altitudes, densities, temperatures


def constant(density_kg_m3: float) -> tuple[list, list, list]:
    """``(altitudes [m], densities [kg/m^3], temperatures [K])`` of the
    constant atmosphere (decision AT-2): two rows of the same density over
    :data:`CONSTANT_SPAN_KM`, which Basilisk's TabularAtmosphere
    interpolates to that density at every altitude in it."""
    low, high = CONSTANT_SPAN_KM
    return [low * 1000.0, high * 1000.0], [float(density_kg_m3)] * 2, [0.0, 0.0]
