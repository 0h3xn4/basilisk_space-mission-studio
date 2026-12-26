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

r"""
Downlink RF link-margin ESTIMATE: a simplified free-space-path-loss Eb/N0
budget, ported directly from ``../missionAnalysis``'s
``run_constellation_mission.py::_rf_link_margin_db()`` -- EIRP - FSPL
(- an optional antenna-pointing-loss term, see
:func:`link_budget_breakdown`; - the atmospheric gases' attenuation with
``link.atmospheric_loss: itu_r_p676``, :mod:`.gaseous_attenuation`; - the
loss of a chosen attenuation table) + G/T against the required Eb/N0 for the
assumed data rate. No rain or cloud model: a table (``budgets.link_tables``,
:func:`effective_link`) can hold one's figures, and another the Eb/N0 of the
modulation and coding. See
``schema.scenario.RFLinkConfig``'s docstring for what this does and does
NOT feed into.

This module has NO Basilisk import and is fully unit-testable here with
synthetic data -- it only consumes the already-recorded ``slant_range``/
``has_access``/``pointing_error_deg`` :class:`~engine.results.TimeSeries`
that ``engine.service.SimulationService.run()`` produces from Basilisk's
real, simulated orbit geometry (``groundLocation.GroundLocation``) and
attitude (``engine.fsw.build_comms_pointing``'s arbitrator, when a
spacecraft has ``schema.scenario.CommsPointingConfig`` configured); this
module never computes geometry or attitude itself.

A real, more physically-complete alternative exists in Basilisk itself
(``src/simulation/communication/{simpleAntenna,linkBudget}/`` -- a real
2D-Gaussian-beam antenna pattern + a compiled ``LinkBudget`` module
computing FSPL, atmospheric attenuation, and pointing loss from true
antenna geometry) but is deliberately NOT used here: no example scenario
anywhere in this checkout exercises it yet, so there is no reference
usage to confirm the wiring against the way every other module this
project uses was confirmed first -- see ``SpaceMissionStudio/HISTORY.md``'s
comms_pointing entry for the full reasoning. This module's own simplified,
already-proven approach is used instead, extended (not replaced) below.
"""

from __future__ import annotations

import functools
import math
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

import numpy as np

from .. import constants
from ..config import models
from ..schema.scenario import GroundStationConfig, RFLinkConfig
from . import gaseous_attenuation as gases
from .results import ResultSet, ResultsError, TimeSeries
from .trace import ModelChoice, Quantity, Trace

_C_LIGHT_M_S = constants.SPEED_OF_LIGHT_M_S  # [m/s]
_K_BOLTZMANN_DBW_HZ = -228.6  # [dBW/K/Hz] 10*log10(1.380649e-23)
MIN_TABLE_ELEVATION_DEG = 1.0  # [deg] the cosecant law below an attenuation table's first row stops here


def rule(name: str, scenario=None):
    """The value of ``link.<name>`` in effect for ``scenario``
    (config.parameters): the required margin and the "fixed" pattern's
    pointing loss."""
    from ..config import registry

    return registry.value(f"link.{name}", scenario)


def link_closes(margin_db: float, scenario=None, required_margin_db: float | None = None) -> bool:
    """True when ``margin_db`` (a NaN: no link) is at least the required
    margin, ``link.required_margin_db`` unless given."""
    required = rule("required_margin_db", scenario) if required_margin_db is None else required_margin_db  # [dB]
    return not math.isnan(margin_db) and margin_db >= required


def needs_link_gate(sc_config) -> bool:
    """True when a spacecraft's downlink is evaluated live, from its
    simulated attitude (``engine.data_handling``'s link gate): an RF link
    with a data-handling chain, or with an antenna pattern."""
    rf_link = sc_config.rf_link
    return rf_link is not None and (sc_config.data_handling is not None or rf_link.antenna_pattern != "fixed")


def cosine_exponent(peak_gain_dbi: float) -> float:
    """The exponent ``n`` of a ``cos^n(theta)`` power pattern with this
    peak gain: such a pattern, confined to the forward hemisphere, has
    directivity ``D0 = 2 (n + 1)`` (Balanis, *Antenna Theory*, ch. 2,
    directivity of ``U = cos^n(theta)``), taken here as the gain. A 6 dBi
    patch gives n = 1.0, a 9 dBi one n = 3.0."""
    return max(0.0, 10.0 ** (peak_gain_dbi / 10.0) / 2.0 - 1.0)


def half_power_beamwidth_deg(rf_link: RFLinkConfig) -> float | None:
    """Full angle [deg] within which the gain stays within 3 dB of the
    peak, for the "cosine" and "table" patterns (None for "fixed")."""
    if rf_link.antenna_pattern == "cosine":
        n = cosine_exponent(rf_link.tx_antenna_gain_dbi)
        return 180.0 if n == 0.0 else 2.0 * math.degrees(math.acos(0.5 ** (1.0 / n)))
    if rf_link.antenna_pattern == "table":
        angles = np.linspace(0.0, 180.0, 3601)  # [deg]
        below = angles[antenna_gain_dbi(rf_link, angles) < peak_gain_dbi(rf_link) - 3.0]
        return 2.0 * float(below[0]) if below.size else 360.0
    return None


def peak_gain_dbi(rf_link: RFLinkConfig) -> float:
    """Boresight gain [dBi]: ``tx_antenna_gain_dbi``, or the table's first row."""
    if rf_link.antenna_pattern == "table":
        return float(rf_link.antenna_gain_table[0][1])
    return rf_link.tx_antenna_gain_dbi


def antenna_gain_dbi(rf_link: RFLinkConfig, off_boresight_deg):
    """Spacecraft antenna gain [dBi] at ``off_boresight_deg`` (a number or
    an array) for the "cosine" and "table" patterns; "fixed" returns the
    peak gain everywhere (its pointing loss is applied separately)."""
    theta = np.abs(np.asarray(off_boresight_deg, dtype=float))  # [deg]
    peak = peak_gain_dbi(rf_link)
    if rf_link.antenna_pattern == "cosine":
        n = cosine_exponent(peak)
        floor = peak - rf_link.antenna_front_to_back_db
        cos_theta = np.cos(np.radians(np.minimum(theta, 90.0)))
        with np.errstate(divide="ignore"):
            front = peak + 10.0 * n * np.log10(cos_theta) if n > 0 else np.full_like(theta, peak)
        gain = np.where(theta < 90.0, np.maximum(front, floor), floor)
    elif rf_link.antenna_pattern == "table":
        angles, gains = np.asarray(rf_link.antenna_gain_table, dtype=float).T
        gain = np.interp(theta, angles, gains)  # holds the last gain beyond the last angle
    else:
        gain = np.full_like(theta, peak)
    return float(gain) if gain.ndim == 0 else gain


@dataclass
class EffectiveLink(RFLinkConfig):
    """A spacecraft's downlink with the entries its link tables choose
    (``budgets.link_tables``, decisions B-34 to B-37): ``required_ebno_db``
    is the Eb/N0 row's, and ``path_table`` the attenuation table."""

    path_table: object | None = None  # schema.budgets.AttenuationTableConfig
    required_source: str = ""  # where required_ebno_db comes from, for the traces
    tables: str = ""  # the path of the tables in the scenario


def effective_link(sc_config) -> Any:
    """The downlink of ``sc_config`` as every link budget uses it: its
    ``rf_link`` itself when its link tables choose nothing (None without a
    downlink), an :class:`EffectiveLink` when they choose one."""
    rf_link = sc_config.rf_link
    section = getattr(sc_config, "budgets", None)
    tables = section.link_tables if section is not None else None
    if rf_link is None or tables is None:
        return rf_link
    row, path_table = tables.ebn0_row(), tables.attenuation_table()
    if row is None and path_table is None:
        return rf_link
    where = "scenario: budgets.link_tables"
    values = {f.name: getattr(rf_link, f.name) for f in fields(RFLinkConfig)}
    source = ""
    if row is not None:
        values["required_ebno_db"] = row.required_ebno_db.known
        source = (f"{where}.ebn0[{row.name}]: {row.modulation}, {row.coding}, {row.error_kind.upper()} "
                  f"{row.error_rate:g} ({row.required_ebno_db.source})")
    return EffectiveLink(**values, path_table=path_table, required_source=source, tables=where)


def path_table_loss_db(table, elevation_deg: float) -> float:
    """[dB] The loss of attenuation table ``table`` at ``elevation_deg``:
    linear between its rows, the last row's above it. Below the first row
    the first row's loss grows as the path through the atmosphere does,
    ``1 / sin(elevation)`` (the cosecant law of ITU-R P.676 and P.618), the
    elevation taken as at least :data:`MIN_TABLE_ELEVATION_DEG`."""
    lowest_deg, lowest_db = table.rows[0]
    if elevation_deg < lowest_deg:
        used_deg = min(lowest_deg, max(elevation_deg, MIN_TABLE_ELEVATION_DEG))
        return lowest_db * math.sin(math.radians(lowest_deg)) / math.sin(math.radians(used_deg))
    return float(np.interp(elevation_deg, [row[0] for row in table.rows], [row[1] for row in table.rows]))


@dataclass
class LinkBudgetBreakdown:
    """Every intermediate quantity :func:`link_budget_breakdown` computes
    on the way to the final margin -- for telemetry/display (e.g.
    ``gui.mission_dashboard_widget``), not just the one final number
    :func:`link_margin_db` returns.
    """

    eirp_dbw: float
    fspl_db: float
    pointing_loss_db: float
    received_dbw: float
    n0_dbw_hz: float
    cn0_db_hz: float
    ebno_db: float
    margin_db: float
    atmospheric_loss_db: float = 0.0  # 0 with link.atmospheric_loss: none
    path_table_loss_db: float = 0.0  # 0 without a chosen attenuation table (budgets.link_tables)


def atmospheric_model(scenario=None) -> str:
    """The ``link.atmospheric_loss`` model in effect: "none" or "itu_r_p676"."""
    return models.active(gases.CHOICE, scenario).name


def surface(scenario=None) -> gases.Surface:
    """Every station's surface conditions (``link.surface_*``)."""
    return gases.Surface(rule("surface_pressure_hpa", scenario), rule("surface_temperature_k", scenario),
                         rule("surface_water_vapour_density_g_m3", scenario))


def atmospheric_zenith(rf_link: RFLinkConfig, scenario=None) -> gases.Zenith | None:
    """The gases' zenith terms on ``rf_link``'s frequency (the attenuation
    at elevation theta is their total over sin(theta)); None with
    any model but ``itu_r_p676``. Raises GaseousAttenuationError when
    Part 1 is not installed or the frequency is above 350 GHz."""
    if atmospheric_model(scenario) != "itu_r_p676":
        return None
    return _zenith(float(rf_link.frequency_hz), surface(scenario), str(gases.part1_path()))


@functools.lru_cache(maxsize=64)
def _zenith(frequency_hz: float, conditions: gases.Surface, part1_path: str) -> gases.Zenith:
    return gases.zenith(frequency_hz, conditions, gases.load_part1(Path(part1_path)))


def takes_elevation(rf_link: RFLinkConfig, scenario=None) -> bool:
    """Whether a budget of ``rf_link`` needs the station's elevation: with a
    ``link.atmospheric_loss`` model or a chosen attenuation table."""
    return atmospheric_model(scenario) != "none" or getattr(rf_link, "path_table", None) is not None


def elevation_loss_function(rf_link: RFLinkConfig, scenario=None):
    """``loss(elevation_deg) -> [dB]``: the atmosphere's
    (:func:`atmospheric_loss_function`) and the chosen attenuation table's,
    added; None with neither."""
    model = atmospheric_loss_function(rf_link, scenario)
    table = getattr(rf_link, "path_table", None)
    if table is None:
        return model
    if model is None:
        return functools.partial(path_table_loss_db, table)
    return lambda elevation_deg: model(elevation_deg) + path_table_loss_db(table, elevation_deg)


def atmospheric_loss_function(rf_link: RFLinkConfig, scenario=None):
    """``loss(elevation_deg) -> [dB]``, what the atmosphere takes from
    ``rf_link`` at an elevation, with the model ``link.atmospheric_loss``
    chooses: ITU-R P.676-13 Annex 2 (its zenith terms computed once), or a
    plugin's (``spacemissionstudio.plugins``); None with ``none``."""
    model = atmospheric_model(scenario)
    if model == "none":
        return None
    if model == "itu_r_p676":
        zenith_terms = atmospheric_zenith(rf_link, scenario)
        return lambda elevation_deg: gases.slant_path_db(zenith_terms, elevation_deg)
    from .. import plugins

    implementation = plugins.implementation(gases.CHOICE, model)
    return lambda elevation_deg: float(implementation(rf_link, elevation_deg, scenario))


def atmospheric_loss_db(rf_link: RFLinkConfig, elevation_deg: float | None, scenario=None) -> float:
    """[dB] What the atmosphere takes from the link at ``elevation_deg``:
    0 with ``link.atmospheric_loss: none``, else the chosen model's
    (:func:`atmospheric_loss_function`). A model needs the elevation: None
    raises ValueError."""
    loss = atmospheric_loss_function(rf_link, scenario)
    if loss is None:
        return 0.0
    if elevation_deg is None:
        raise ValueError(f"link.atmospheric_loss: {atmospheric_model(scenario)} needs the station's elevation")
    return loss(elevation_deg)


def access_elevation_deg(access, latitudes: tuple[float, float] | None = None) -> float:
    """[deg] The station's elevation of the spacecraft in an
    ``AccessMsgPayload``: from the geodetic horizon, as the recorded
    ``<station>.access_to_<spacecraft>.elevation`` series, when the
    station's (geocentric, geodetic) latitudes [rad] are given; Basilisk's
    own (the geocentric horizon) otherwise."""
    if latitudes is None:
        return math.degrees(float(access.elevation))
    from .geodesy import geodetic_elevation_azimuth

    elevation, _azimuth = geodetic_elevation_azimuth(np.asarray(access.r_BL_L, dtype=float), *latitudes)
    return math.degrees(float(elevation[0]))


def link_budget_breakdown(range_m: float, rf_link: RFLinkConfig, ground_station: GroundStationConfig,
                           pointing_error_deg: float = 0.0, scenario=None,
                           elevation_deg: float | None = None) -> LinkBudgetBreakdown:
    """The full link budget, every stage broken out -- see
    :class:`LinkBudgetBreakdown`. :func:`link_margin_db` is a thin
    wrapper returning just ``.margin_db``.

    ``pointing_error_deg`` (the ACTUAL achieved angle between the
    spacecraft's antenna boresight and the ground station, e.g. from
    ``{sc}.comms_pointing.pointing_error_deg`` -- see
    ``engine.fsw.build_comms_pointing``) only matters when
    ``rf_link.antenna_beamwidth_deg`` is also set; otherwise
    ``pointing_loss_db`` is always ``0.0``, matching this function's
    exact pre-pointing-loss behavior for every scenario that doesn't set
    that field. When both are given, applies the standard parabolic
    -reflector/Gaussian-main-lobe pointing-loss approximation
    ``12*(pointing_error_deg / antenna_beamwidth_deg)^2`` dB (the 12 is
    ``link.pointing_loss_coeff_db``; clamped to ``link.max_pointing_loss_db``
    -- the approximation itself is only meaningful within a few beamwidths
    of boresight, not an indication the link still "almost" closes far
    off-axis). ``scenario`` gives those parameters' values.

    ``elevation_deg`` (the station's elevation of the spacecraft) is needed
    with ``link.atmospheric_loss: itu_r_p676`` (:func:`atmospheric_loss_db`)
    and not used otherwise.
    """
    eirp_dbw = 10.0 * np.log10(rf_link.tx_power_w) + peak_gain_dbi(rf_link) - rf_link.implementation_loss_db
    fspl_db = 20.0 * np.log10(4.0 * np.pi * range_m * rf_link.frequency_hz / _C_LIGHT_M_S)
    pointing_loss = pointing_loss_db(rf_link, pointing_error_deg, scenario)
    atmospheric_loss = atmospheric_loss_db(rf_link, elevation_deg, scenario)
    received_dbw = eirp_dbw - fspl_db - pointing_loss - atmospheric_loss + ground_station.rx_antenna_gain_dbi
    path_loss = 0.0  # [dB] the chosen attenuation table's (budgets.link_tables)
    table = getattr(rf_link, "path_table", None)
    if table is not None:
        if elevation_deg is None:
            raise ValueError("the attenuation table of budgets.link_tables needs the station's elevation")
        path_loss = path_table_loss_db(table, elevation_deg)
        received_dbw = received_dbw - path_loss
    n0_dbw_hz = _K_BOLTZMANN_DBW_HZ + 10.0 * np.log10(ground_station.system_noise_temp_k)
    cn0_db_hz = received_dbw - n0_dbw_hz
    ebno_db = cn0_db_hz - 10.0 * np.log10(rf_link.data_rate_bps)
    margin_db = ebno_db - rf_link.required_ebno_db
    return LinkBudgetBreakdown(
        eirp_dbw=float(eirp_dbw), fspl_db=float(fspl_db), pointing_loss_db=float(pointing_loss),
        received_dbw=float(received_dbw), n0_dbw_hz=float(n0_dbw_hz), cn0_db_hz=float(cn0_db_hz),
        ebno_db=float(ebno_db), margin_db=float(margin_db), atmospheric_loss_db=float(atmospheric_loss),
        path_table_loss_db=path_loss,
    )


def margin_at_one_metre_db(rf_link: RFLinkConfig, ground_station: GroundStationConfig) -> float:
    """Every range-, pointing- and elevation-independent term of the
    margin [dB]: ``link_margin_db(r, ..., angle, scenario, elevation) ==
    margin_at_one_metre_db(...) - 20 log10(r) - pointing loss -
    elevation_loss_function(...)(elevation)``. For callers evaluating the
    margin every simulation step (``engine.data_handling``)."""
    if isinstance(rf_link, EffectiveLink):
        rf_link = replace(rf_link, path_table=None)
    return link_budget_breakdown(1.0, rf_link, ground_station, 0.0).margin_db


def pointing_loss_db(rf_link: RFLinkConfig, off_boresight_deg: float, scenario=None) -> float:
    """The gain toward the station below the peak [dB], as
    :func:`link_budget_breakdown` applies it."""
    if rf_link.antenna_pattern != "fixed":
        return peak_gain_dbi(rf_link) - antenna_gain_dbi(rf_link, off_boresight_deg)
    if rf_link.antenna_beamwidth_deg is not None and off_boresight_deg != 0.0:
        coefficient_db = rule("pointing_loss_coeff_db", scenario)  # [dB]
        return min(rule("max_pointing_loss_db", scenario),
                   coefficient_db * (off_boresight_deg / rf_link.antenna_beamwidth_deg) ** 2)
    return 0.0


def link_margin_db(range_m: float, rf_link: RFLinkConfig, ground_station: GroundStationConfig,
                    pointing_error_deg: float = 0.0, scenario=None, elevation_deg: float | None = None) -> float:
    """Downlink Eb/N0 margin [dB] at the given slant range: positive means
    the link closes with that much margin to spare; negative means it
    doesn't close at that range with these parameters. See
    :func:`link_budget_breakdown` for every intermediate quantity and
    for what ``pointing_error_deg`` and ``elevation_deg`` do.
    """
    return link_budget_breakdown(range_m, rf_link, ground_station, pointing_error_deg, scenario,
                                 elevation_deg).margin_db


_LINK_EQUATION = "the link equation (docs/models/link-data-and-power.md)"


def slant_range_at_elevation_m(semi_major_axis_m: float, ground_station: GroundStationConfig,
                               elevation_deg: float | None = None) -> float:
    """The slant range [m] to a spacecraft on a circular orbit of radius
    ``semi_major_axis_m`` seen at ``elevation_deg`` (the station's minimum
    elevation unless given), from a station at height ``altitude_m`` on a
    sphere of Earth's equatorial radius: the longest range of a pass, where
    a downlink is hardest to close.

        rho = sqrt(r^2 - (R cos(eps))^2) - R sin(eps),  R = R_E + h_gs
    """
    eps = math.radians(ground_station.min_elevation_deg if elevation_deg is None else elevation_deg)
    radius = constants.EARTH_EQUATORIAL_RADIUS_M + ground_station.altitude_m  # [m]
    return math.sqrt(semi_major_axis_m ** 2 - (radius * math.cos(eps)) ** 2) - radius * math.sin(eps)


def link_budget_traces(range_m: float, rf_link: RFLinkConfig, ground_station: GroundStationConfig,
                       pointing_error_deg: float = 0.0, scenario=None, range_source: str = "option: the range asked for",
                       pointing_source: str = "option: the pointing error asked for",
                       elevation_deg: float | None = None,
                       elevation_source: str = "option: the elevation asked for") -> dict:
    """How each figure of :func:`link_budget_breakdown` was computed
    (``engine.trace``, transparency plan Phase 4a), keyed ``eirp``, ``fspl``,
    ``pointing_loss``, (with ``link.atmospheric_loss: itu_r_p676``)
    ``atmospheric_loss``, ``received``, ``n0``, ``cn0``, ``ebno``, ``margin``
    and ``closes``. The values are the breakdown's own; ``range_source``,
    ``pointing_source`` and ``elevation_source`` say where the range, the
    pointing error and the elevation came from (a run's series, the
    minimum-elevation geometry, an option)."""
    b = link_budget_breakdown(range_m, rf_link, ground_station, pointing_error_deg, scenario, elevation_deg)
    gs, rf = f"scenario: ground_stations[{ground_station.name}]", "scenario: rf_link"
    peak_source = (f"{rf}.antenna_gain_table, first row" if rf_link.antenna_pattern == "table"
                   else f"{rf}.tx_antenna_gain_dbi")
    traces = {"eirp": Trace(
        "EIRP", "EIRP", b.eirp_dbw, "[dBW]", "EIRP = 10 log10(P_tx) + G_tx - L_impl", _LINK_EQUATION,
        inputs=(Quantity("transmitter power", "P_tx", rf_link.tx_power_w, "[W]", f"{rf}.tx_power_w"),
                Quantity("antenna peak gain", "G_tx", peak_gain_dbi(rf_link), "[dBi]", peak_source),
                Quantity("implementation loss", "L_impl", rf_link.implementation_loss_db, "[dB]",
                         f"{rf}.implementation_loss_db")), equation_id="link.eirp")}
    traces["fspl"] = Trace(
        "Free-space path loss", "FSPL", b.fspl_db, "[dB]", "FSPL = 20 log10(4 pi r f / c)", _LINK_EQUATION,
        inputs=(Quantity("slant range", "r", range_m, "[m]", range_source),
                Quantity("frequency", "f", rf_link.frequency_hz, "[Hz]", f"{rf}.frequency_hz"),
                Quantity("speed of light", "c", _C_LIGHT_M_S, "[m/s]", "constant: SPEED_OF_LIGHT_M_S")),
                equation_id="link.free_space_loss")
    angle = Quantity("angle between the boresight and the station", "theta", pointing_error_deg, "[deg]",
                     pointing_source)
    if rf_link.antenna_pattern == "fixed" and rf_link.antenna_beamwidth_deg is not None:
        pointing = Trace("Pointing loss", "L_point", b.pointing_loss_db, "[dB]",
                         "L_point = min(L_max, k (theta / theta_3dB)^2)  (0 at theta = 0)",
                         "the parabolic/Gaussian main-lobe approximation",
                         inputs=(angle, Quantity("half-power beamwidth", "theta_3dB", rf_link.antenna_beamwidth_deg,
                                                 "[deg]", f"{rf}.antenna_beamwidth_deg"),
                                 Quantity("coefficient", "k", rule("pointing_loss_coeff_db", scenario), "[dB]",
                                          "parameter: link.pointing_loss_coeff_db"),
                                 Quantity("largest loss", "L_max", rule("max_pointing_loss_db", scenario), "[dB]",
                                          "parameter: link.max_pointing_loss_db")),
                                          equation_id="link.pointing_loss_main_lobe")
    elif rf_link.antenna_pattern == "fixed":
        pointing = Trace("Pointing loss", "L_point", b.pointing_loss_db, "[dB]", "L_point = 0",
                         "no beamwidth given: the gain is the peak in every direction", inputs=(angle,),
                         equation_id="link.pointing_loss_none")
    else:
        pointing = Trace("Pointing loss", "L_point", b.pointing_loss_db, "[dB]", "L_point = G_tx - G(theta)",
                         "the antenna pattern: cos^n(theta), n from the peak gain (Balanis, Antenna Theory, ch. 2)"
                         if rf_link.antenna_pattern == "cosine" else "the antenna pattern: the gain table, interpolated",
                         inputs=(angle, Quantity("antenna peak gain", "G_tx", peak_gain_dbi(rf_link), "[dBi]",
                                                 peak_source)),
                         intermediates=(Quantity("gain toward the station", "G(theta)",
                                                 float(antenna_gain_dbi(rf_link, pointing_error_deg)), "[dBi]",
                                                 f"computed: the {rf_link.antenna_pattern} pattern"),),
                                                 equation_id="link.pointing_loss_pattern")
    traces["pointing_loss"] = pointing
    zenith_terms = atmospheric_zenith(rf_link, scenario)
    losses: tuple[Quantity, ...] = (
        Quantity("EIRP", "EIRP", b.eirp_dbw, "[dBW]", "trace: EIRP"),
        Quantity("free-space path loss", "FSPL", b.fspl_db, "[dB]", "trace: Free-space path loss"),
        Quantity("pointing loss", "L_point", b.pointing_loss_db, "[dB]", "trace: Pointing loss"))
    received_equation = "C = EIRP - FSPL - L_point + G_rx"
    if zenith_terms is not None:
        traces["atmospheric_loss"] = _atmospheric_trace(b.atmospheric_loss_db, rf_link, zenith_terms, elevation_deg,
                                                        elevation_source, scenario)
        losses += (Quantity("atmospheric gases", "A_gas", b.atmospheric_loss_db, "[dB]", "trace: Atmospheric gases"),)
        received_equation = "C = EIRP - FSPL - L_point - A_gas + G_rx"
    elif atmospheric_model(scenario) != "none":  # a plugin's model (spacemissionstudio.plugins)
        found = models.active(gases.CHOICE, scenario)
        traces["atmospheric_loss"] = Trace(
            "Atmospheric gases", "A_gas", b.atmospheric_loss_db, "[dB]", f"A_gas = {found.name}(f, theta)",
            f"{found.title} (plugin {found.plugin}): " + "; ".join(found.references),
            inputs=(Quantity("elevation", "theta", elevation_deg, "[deg]", elevation_source),
                    Quantity("frequency", "f", rf_link.frequency_hz, "[Hz]", "scenario: rf_link.frequency_hz")),
            notes=(found.method,), equation_id="link.atmospheric_loss_plugin",
            model=ModelChoice(gases.CHOICE, found.name, found.plugin))
        losses += (Quantity("atmospheric gases", "A_gas", b.atmospheric_loss_db, "[dB]", "trace: Atmospheric gases"),)
        received_equation = "C = EIRP - FSPL - L_point - A_gas + G_rx"
    table = getattr(rf_link, "path_table", None)
    if table is not None:
        traces["path_attenuation"] = _path_table_trace(b.path_table_loss_db, rf_link, elevation_deg, elevation_source)
        losses += (Quantity("attenuation table", "A_table", b.path_table_loss_db, "[dB]",
                            "trace: Attenuation table"),)
        received_equation = received_equation.replace(" + G_rx", " - A_table + G_rx")
    traces["received"] = Trace(
        "Received power", "C", b.received_dbw, "[dBW]", received_equation, _LINK_EQUATION,
        inputs=losses + (Quantity("station receive gain", "G_rx", ground_station.rx_antenna_gain_dbi, "[dBi]",
                                  f"{gs}.rx_antenna_gain_dbi"),), equation_id="link.received_power")
    traces["n0"] = Trace(
        "Noise density", "N0", b.n0_dbw_hz, "[dBW/Hz]", "N0 = 10 log10(k_B) + 10 log10(T_sys)", _LINK_EQUATION,
        inputs=(Quantity("Boltzmann's constant", "10 log10(k_B)", _K_BOLTZMANN_DBW_HZ, "[dBW/K/Hz]",
                         "constant: 10 log10(1.380649e-23 J/K), rounded to -228.6 as link budgets write it"),
                Quantity("system noise temperature", "T_sys", ground_station.system_noise_temp_k, "[K]",
                         f"{gs}.system_noise_temp_k")), equation_id="link.noise_density")
    traces["cn0"] = Trace(
        "Carrier to noise density", "C/N0", b.cn0_db_hz, "[dB-Hz]", "C/N0 = C - N0", _LINK_EQUATION,
        inputs=(Quantity("received power", "C", b.received_dbw, "[dBW]", "trace: Received power"),
                Quantity("noise density", "N0", b.n0_dbw_hz, "[dBW/Hz]", "trace: Noise density")),
                equation_id="link.carrier_to_noise")
    traces["ebno"] = Trace(
        "Energy per bit to noise density", "Eb/N0", b.ebno_db, "[dB]", "Eb/N0 = C/N0 - 10 log10(R_b)", _LINK_EQUATION,
        inputs=(Quantity("carrier to noise density", "C/N0", b.cn0_db_hz, "[dB-Hz]",
                         "trace: Carrier to noise density"),
                Quantity("data rate", "R_b", rf_link.data_rate_bps, "[bit/s]", f"{rf}.data_rate_bps")),
                equation_id="link.energy_per_bit")
    traces["margin"] = Trace(
        "Link margin", "M", b.margin_db, "[dB]", "M = Eb/N0 - (Eb/N0)_req", _LINK_EQUATION,
        inputs=(Quantity("energy per bit to noise density", "Eb/N0", b.ebno_db, "[dB]",
                         "trace: Energy per bit to noise density"),
                Quantity("required Eb/N0", "(Eb/N0)_req", rf_link.required_ebno_db, "[dB]",
                         getattr(rf_link, "required_source", "") or f"{rf}.required_ebno_db")), equation_id="link.margin")
    required = rule("required_margin_db", scenario)  # [dB]
    traces["closes"] = Trace(
        "The link closes", "closes", "yes" if link_closes(b.margin_db, scenario) else "no", "[-]",
        "closes: M >= M_req", "SpaceMissionStudio's rule (docs/models/link-data-and-power.md)",
        inputs=(Quantity("link margin", "M", b.margin_db, "[dB]", "trace: Link margin"),
                Quantity("required margin", "M_req", required, "[dB]", "parameter: link.required_margin_db")),
                equation_id="link.closes")
    return traces


def _path_table_trace(value_db: float, rf_link, elevation_deg: float | None, elevation_source: str) -> Trace:
    """How the chosen attenuation table gave its loss."""
    table = rf_link.path_table
    where = f"{rf_link.tables}.attenuation[{table.name}]"
    lowest_deg, lowest_db = table.rows[0]
    notes: tuple[str, ...] = ()
    if elevation_deg is not None and elevation_deg < lowest_deg:
        notes = (f"The elevation is below the table's lowest row ({lowest_deg:g} deg): its loss ({lowest_db:g} dB) "
                 "grows as 1 / sin(elevation), the cosecant law.",)
    return Trace(
        "Attenuation table", "A_table", value_db, "[dB]", "A_table = the rows, linear in the elevation",
        f"the scenario's table ({table.source})",
        inputs=(Quantity("elevation", "theta", elevation_deg, "[deg]", elevation_source),
                Quantity("rows", "(theta_i, A_i)", "; ".join(f"{e:g} deg {a:g} dB" for e, a in table.rows), "[-]",
                         where)),
        notes=notes, equation_id="link.path_attenuation_table")


def _atmospheric_trace(value_db: float, rf_link: RFLinkConfig, zenith_terms: gases.Zenith, elevation_deg: float,
                       elevation_source: str, scenario) -> Trace:
    """How the gases' attenuation was computed (ITU-R P.676-13 Annex 2)."""
    conditions = surface(scenario)
    used_deg = gases.method_elevation_deg(elevation_deg)
    notes = ()
    if used_deg != elevation_deg:
        notes += (f"The elevation is below {gases.MIN_ELEVATION_DEG:g} deg, Annex 2's lowest: the loss is the one at "
                  f"{gases.MIN_ELEVATION_DEG:g} deg, less than the real one.",)
    if zenith_terms.frequency_ghz != rf_link.frequency_hz / 1e9:
        notes += (f"The frequency is below {gases.MIN_FREQUENCY_GHZ:g} GHz, Annex 2's lowest: the loss is the one "
                  f"at {gases.MIN_FREQUENCY_GHZ:g} GHz, more than the real one.",)
    parameter = "parameter: link."
    return Trace(
        "Atmospheric gases", "A_gas", value_db, "[dB]", "A_gas = (gamma_o h_o + gamma_w h_w) / sin(theta)",
        "ITU-R P.676-13 Annex 2, eqs. (29) to (37) (docs/models/link-data-and-power.md)",
        inputs=(Quantity("elevation", "theta", elevation_deg, "[deg]", elevation_source),
                Quantity("frequency", "f", rf_link.frequency_hz, "[Hz]", "scenario: rf_link.frequency_hz"),
                Quantity("surface pressure", "P_s", conditions.pressure_hpa, "[hPa]",
                         parameter + "surface_pressure_hpa"),
                Quantity("surface temperature", "T_s", conditions.temperature_k, "[K]",
                         parameter + "surface_temperature_k"),
                Quantity("surface water-vapour density", "rho_ws", conditions.water_vapour_density_g_m3, "[g/m^3]",
                         parameter + "surface_water_vapour_density_g_m3"),
                Quantity("oxygen equivalent-height coefficients", "a_o..d_o", gases.PART1_NAME, "[-]",
                         f"data: ITU-R P.676-13 Part 1, SHA-256 {gases.PART1_SHA256}")),
        intermediates=(
            Quantity("oxygen specific attenuation", "gamma_o", zenith_terms.gamma_o_db_km, "[dB/km]",
                     "computed: 0.1820 f N''_oxygen, Annex 1 Table 1 (44 lines) and the dry continuum"),
            Quantity("oxygen equivalent height", "h_o", zenith_terms.h_o_km, "[km]",
                     "computed: a_o + b_o T_s + c_o P_s + d_o rho_ws, Part 1 interpolated in frequency"),
            Quantity("water-vapour specific attenuation", "gamma_w", zenith_terms.gamma_w_db_km, "[dB/km]",
                     "computed: 0.1820 f N''_water vapour, Annex 1 Table 2 (35 lines)"),
            Quantity("water-vapour equivalent height", "h_w", zenith_terms.h_w_km, "[km]",
                     "computed: Annex 2 eq. (37), Table 4"),
            Quantity("elevation used", "theta_used", used_deg, "[deg]",
                     f"computed: max(theta, {gases.MIN_ELEVATION_DEG:g} deg)")),
        notes=notes, equation_id="link.atmospheric_loss_itu", model=ModelChoice(gases.CHOICE, "itu_r_p676"))


def link_margin_series(result: ResultSet, ground_station_name: str, spacecraft_name: str,
                        rf_link: RFLinkConfig, ground_station: GroundStationConfig,
                        comms_pointing_target_ground_station: str | None = None,
                        scenario=None) -> TimeSeries:
    """Builds a ``"<gs>.access_to_<sc>.link_margin_db"`` :class:`TimeSeries`
    from that pair's already-recorded ``slant_range``/``has_access`` series
    (see ``engine.service.SimulationService.run()``'s access-analysis
    wiring). The margin is only defined while ``has_access`` is true --
    there is no link (and so no meaningful margin) outside an access
    window, so those samples are ``NaN`` rather than a misleadingly large
    negative number.

    ``comms_pointing_target_ground_station`` is the spacecraft's own
    ``schema.scenario.CommsPointingConfig.target_ground_station`` (``None``
    if it has no ``comms_pointing`` configured at all -- the pre-existing
    behavior, below, is then unchanged). When it's set and EQUALS
    ``ground_station_name``, this additionally gates on the spacecraft's
    own ``{spacecraft_name}.comms_pointing.active_mode`` series (when
    present) -- real geometric ``has_access`` only means the ground
    station is visible, not that the spacecraft has actually
    (mode-)switched its antenna to point at it yet, so a sample only gets
    a defined margin once BOTH are true -- and feeds its own, real,
    simulated ``{spacecraft_name}.comms_pointing.pointing_error_deg`` into
    :func:`link_margin_db` for that sample, so the margin reflects the
    actually-achieved antenna pointing rather than assuming perfect
    boresight.

    When it's set but does NOT equal ``ground_station_name`` -- i.e. this
    spacecraft's single antenna is committed elsewhere, to a DIFFERENT
    ground station, by ``comms_pointing`` -- the margin is ALWAYS ``NaN``
    for this pair, regardless of this station's own ``has_access``: a
    spacecraft with ``comms_pointing`` configured has exactly one antenna
    under that mode arbitrator's control, so geometric visibility of some
    OTHER, non-targeted station was never a real link attempt (unlike the
    ``comms_pointing_target_ground_station is None`` case, which has no
    single committed antenna to speak of and so keeps the plain, always
    -perfect-pointing ``has_access``-only gate for every station it's
    evaluated against).

    With a ``link.atmospheric_loss`` model (ITU-R P.676 or a plugin's) each
    sample's margin takes the model's loss at that sample's
    ``{prefix}.elevation``.
    """
    prefix = f"{ground_station_name}.access_to_{spacecraft_name}"
    range_series = result.series.get(f"{prefix}.slant_range")
    access_series = result.series.get(f"{prefix}.has_access")
    if range_series is None or access_series is None:
        raise ResultsError(
            f"no access-analysis series found for ground station {ground_station_name!r} / spacecraft "
            f"{spacecraft_name!r} -- was this pair actually simulated? (expected "
            f"{prefix}.slant_range/{prefix}.has_access in result.series)"
        )

    margin_db = np.full(len(range_series.time_s), np.nan)

    if comms_pointing_target_ground_station is not None \
            and comms_pointing_target_ground_station != ground_station_name:
        # This station was never the antenna's actual target -- no real
        # link attempt here, ever, regardless of its own has_access.
        return TimeSeries(f"{prefix}.link_margin_db", range_series.time_s, ("link_margin_db",),
                           margin_db.reshape(-1, 1), units="dB")

    active_mode_series = result.series.get(f"{spacecraft_name}.comms_pointing.active_mode")
    pointing_error_series = result.series.get(f"{spacecraft_name}.comms_pointing.pointing_error_deg")

    # The comms pointing arbitrator is flight software: with a flight
    # software rate of its own (decision TRATE-3) its mode and pointing
    # error are recorded at that rate, coarser than the slant range. Each
    # is then held from its last sample, as the actuators hold the command
    # between flight-software steps (decision TRATE-6). On one grid (every
    # run without that rate) they are used as they are.
    active_mode_series = _held_on(active_mode_series, range_series.time_s, prefix)
    pointing_error_series = _held_on(pointing_error_series, range_series.time_s, prefix)

    elevation_series = None
    if takes_elevation(rf_link, scenario):
        elevation_series = result.series.get(f"{prefix}.elevation")
        if elevation_series is None or len(elevation_series.time_s) != len(range_series.time_s):
            raise ResultsError(f"{prefix}: link.atmospheric_loss or an attenuation table needs the elevation series {prefix}.elevation, "
                               "on the slant range's time grid")

    has_access = access_series.data[:, 0] > 0.5
    if active_mode_series is not None:
        has_access = has_access & (active_mode_series.data[:, 0] > 0.5)
    for i in np.nonzero(has_access)[0]:
        pointing_error_deg = float(pointing_error_series.data[i, 0]) if pointing_error_series is not None else 0.0
        elevation_deg = math.degrees(float(elevation_series.data[i, 0])) if elevation_series is not None else None
        margin_db[i] = link_margin_db(float(range_series.data[i, 0]), rf_link, ground_station, pointing_error_deg,
                                      scenario, elevation_deg)

    return TimeSeries(f"{prefix}.link_margin_db", range_series.time_s, ("link_margin_db",),
                       margin_db.reshape(-1, 1), units="dB")


def _held_on(series, time_s, prefix: str):
    """``series`` on the grid ``time_s``: itself when it has that grid,
    else each value held from its last sample at or before each time (a
    time before its first sample takes the first). None stays None."""
    if series is None or (len(series.time_s) == len(time_s) and np.array_equal(series.time_s, time_s)):
        return series
    if len(series.time_s) == 0:
        raise ResultsError(f"{prefix}: {series.name!r} has no samples to hold on the slant range's time grid")
    index = np.clip(np.searchsorted(series.time_s, time_s, side="right") - 1, 0, len(series.time_s) - 1)
    return TimeSeries(series.name, np.asarray(time_s), series.columns, series.data[index], units=series.units)


# -- the budget at one chosen geometry (``link-budget``; the app's Link Budget at a Geometry, FA-13) ------------

# Where the command line's inputs come from, as its traces and messages name them.
CLI_INPUTS = {"range": "--range-km", "elevation": "--elevation-deg",
              "range_source": "option: link-budget --range-km",
              "elevation_source": "option: link-budget --elevation-deg",
              "pointing_source": "option: link-budget --pointing-deg"}


class GeometryError(ValueError):
    """The inputs give no budget; ``status`` is the command line's exit
    status for it (2 a usage error, 3 an input the scenario does not have)."""

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class GeometryBudget:
    """:func:`budget_at_geometry`'s answer: who to whom, the range and the
    elevation with their sources, where it is ("at 1,234.5 km, the slant
    range at 10 deg elevation") and the traces of
    :func:`link_budget_traces`."""

    spacecraft: object  # schema.scenario.SpacecraftConfig
    station: GroundStationConfig
    range_m: float  # [m]
    range_source: str
    elevation_deg: float  # [deg]
    elevation_source: str
    where: str
    traces: dict


def budget_at_geometry(scenario, spacecraft: str | None = None, station: str | None = None,
                       range_km: float | None = None, elevation_deg: float | None = None,
                       pointing_deg: float = 0.0, inputs: dict | None = None) -> GeometryBudget:
    """The link budget of ``spacecraft``'s ``rf_link`` (the first with one
    when None) to ``station`` (the first station when None) at one
    geometry: ``range_km``, else the slant range of its circular orbit
    (radius ``a``) at ``elevation_deg`` (the station's minimum elevation
    when None), with a pointing error of ``pointing_deg``. ``inputs`` names
    where the range, elevation and pointing come from
    (:data:`CLI_INPUTS`: the command line's options). Raises
    :class:`GeometryError`."""
    inputs = CLI_INPUTS | (inputs or {})
    sc = next((s for s in scenario.spacecraft if s.name == spacecraft), None) if spacecraft \
        else next((s for s in scenario.spacecraft if s.rf_link is not None), None)
    if sc is None or sc.rf_link is None:
        raise GeometryError(f"{spacecraft or 'no spacecraft'}: no rf_link to budget", 3)
    rf_link = effective_link(sc)
    gs = next((g for g in scenario.ground_stations if g.name == station), None) if station \
        else (scenario.ground_stations[0] if scenario.ground_stations else None)
    if gs is None:
        raise GeometryError(f"no ground station {station or ''}".rstrip(), 3)
    elevation_source = (inputs["elevation_source"] if elevation_deg is not None
                        else f"scenario: ground_stations[{gs.name}].min_elevation_deg")
    elevation = gs.min_elevation_deg if elevation_deg is None else elevation_deg  # [deg]
    if range_km is not None:
        range_m, range_source = range_km * 1e3, inputs["range_source"]
        where = f"at {range_km:g} km"
        if elevation_deg is None and takes_elevation(rf_link, scenario):
            taker = "link.atmospheric_loss" if atmospheric_model(scenario) != "none" else "the attenuation table"
            raise GeometryError(f"give {inputs['elevation']} with {inputs['range']}: {taker} takes the elevation", 2)
    else:
        if sc.orbit.type != "classical_elements":
            raise GeometryError(f"give {inputs['range']}: the minimum-elevation range needs the orbit's classical "
                                "elements", 2)
        a_m = sc.orbit.semi_major_axis_km * 1e3  # [m]
        try:
            range_m = slant_range_at_elevation_m(a_m, gs, elevation)
        except ValueError:
            range_m = float("nan")
        if not range_m > 0.0:
            raise GeometryError("the orbit does not rise above that elevation", 3)
        range_source = (f"computed: rho = sqrt(r^2 - (R cos(eps))^2) - R sin(eps), r = a = {a_m:.10g} m "
                        f"(scenario: orbit.semi_major_axis_km), eps = {elevation:g} deg ({elevation_source}), "
                        f"R = R_E + {gs.altitude_m:g} m")
        where = f"at {range_m / 1e3:,.1f} km, the slant range at {elevation:g} deg elevation"
    try:
        traces = link_budget_traces(range_m, rf_link, gs, pointing_deg, scenario, range_source,
                                    inputs["pointing_source"], elevation, elevation_source)
    except gases.GaseousAttenuationError as exc:
        raise GeometryError(str(exc), 2) from exc
    return GeometryBudget(sc, gs, range_m, range_source, elevation, elevation_source, where, traces)


# The figures the command line prints, in its order (each where the budget has it).
FIGURES = ("eirp", "fspl", "pointing_loss", "atmospheric_loss", "path_attenuation", "received", "n0", "cn0", "ebno", "margin")
