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
"""The equation catalogue (``docs/developer/transparency-design.md``
section 5.2, decision TR-9): each equation that a calculation trace uses,
written once, with its result's symbol and unit, its reference and the
section of ``docs/models/`` that explains it.

A trace (``engine.trace.Trace``) names its entry by ``equation_id``. The
trace keeps its own equation text, which can hold the case at hand (a
model's name, the disposal kind); the catalogue holds the general form.
The app opens the model page from ``docs``.

``tests/test_equations.py`` checks that each producer names an entry of
this catalogue and that each ``docs`` anchor is a heading of its page.

No Basilisk, no GUI.
"""

from __future__ import annotations

from dataclasses import dataclass

_BUDGET = "docs/models/propellant-budget.md#how-each-number-was-computed"
_LIFETIME = "docs/models/lifetime.md#how-each-figure-was-computed"
_LINK = "docs/models/link-data-and-power.md#how-each-figure-was-computed"
_GASES = "docs/models/link-data-and-power.md#the-atmospheric-gases-atmospheric_loss"
_DEGRADATION = "docs/models/link-data-and-power.md#solar-array-degradation-degradation"
_DATA = "docs/models/link-data-and-power.md#data-handling"
_POWER = "docs/models/link-data-and-power.md#power"
_FIGURES = "docs/models/reading-results.md#how-each-figure-was-computed"
_EVENTS = "docs/models/reading-results.md#how-each-event-was-found"
_POINT = "docs/models/reading-results.md#a-plot-point-and-its-series"
_POWER_BUDGET = "docs/models/link-data-and-power.md#how-each-power-budget-figure-was-computed"
_SBS = "System Budget Studio's static power budget (its decision D-040)"
_POINTING = "docs/models/model-analyses.md#how-each-pointing-budget-figure-was-computed"
_PE = "ECSS control performance concepts, this project's own arithmetic"
_MASS = "docs/models/model-analyses.md#how-each-mass-budget-figure-was-computed"
_EXPLAIN = "docs/models/explain.md#how-each-tile-was-computed"
_MONTE_CARLO = "docs/models/monte-carlo-statistics.md#how-each-statistic-was-computed"
#: The table of physical constants: where a trace's constant (``constants.py``) is explained.
CONSTANTS_DOCS = "docs/models/constants.md#the-set"
HOW_COMPUTES_DOCS = "docs/models/how-spacemissionstudio-computes.md"  # Help › How SpaceMissionStudio Computes (TR-R1a-26)
_AD10 = "ESA AD10 (ESSB-HB-E-009)"
_OWN = "SpaceMissionStudio's own"


@dataclass(frozen=True)
class Equation:
    """One entry of the catalogue."""

    id: str  # "<area>.<name>", e.g. "propellant_budget.rocket_equation"
    title: str  # what it gives, e.g. "Propellant of a burn"
    text: str  # the general form, e.g. "m_p = m (1 - exp(-dV / Ve))"
    symbol: str  # the result's symbol
    unit: str  # the result's unit, e.g. "[kg]"
    reference: str  # the standard and clause, or "SpaceMissionStudio's own"
    docs: str  # "docs/models/<page>.md#<anchor>"

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "text": self.text, "symbol": self.symbol, "unit": self.unit,
                "reference": self.reference, "docs": self.docs}


_ENTRIES = (
    # The propellant budget (engine.propellant_budget).
    Equation("propellant_budget.none", "A contributor without a value", "x = 0", "x", "[-]", _OWN, _BUDGET),
    Equation("propellant_budget.entered", "A value entered in the scenario", "x = entered", "x", "[-]",
             "the scenario", _BUDGET),
    Equation("propellant_budget.run_delta_v", "Delta-V flown in the last run, scaled to the mission",
             "dV = dV_run * k", "dV", "[m/s]", f"{_AD10} Sec. 6.2.7 (via simulation)", _BUDGET),
    Equation("propellant_budget.run_propellant", "Propellant used in the last run, scaled to the mission",
             "m_p = dm_tank * s * k", "m_p", "[kg]", f"{_AD10} Sec. 6.2.7 (via simulation)", _BUDGET),
    Equation("propellant_budget.efficiency", "Thruster efficiency",
             "eta = cos(alpha) * cos(beta) * eta_plume * eta_mod", "eta", "[-]", f"{_AD10} Sec. 5.11", _BUDGET),
    Equation("propellant_budget.dry_mass", "Dry mass with the system margin", "m_dry = m_sc * (1 + f_sys)",
             "m_dry", "[kg]", f"{_AD10} Sec. 5.10", _BUDGET),
    Equation("propellant_budget.exhaust_speed", "Effective exhaust speed", "Ve = eta * Isp * g0", "Ve", "[m/s]",
             f"{_AD10} Sec. 5.11", _BUDGET),
    Equation("propellant_budget.in_plane_sweep", "In-plane orbit control from a launch-delay sweep or trade",
             "dV = the sweep's or the trade's figure for this case", "dV", "[m/s]", f"{_AD10} Sec. 5.5", _BUDGET),
    Equation("propellant_budget.in_plane_drag", "In-plane orbit control against drag",
             "dV = sum over the mission of |a_drag| * dt", "dV", "[m/s]", _OWN, _BUDGET),
    Equation("propellant_budget.injection_in_plane", "Launcher injection errors, in-plane",
             "dV = max(v * da / (2 a), v * de / 2)", "dV", "[m/s]", f"{_AD10} Sec. 6.1.1", _BUDGET),
    Equation("propellant_budget.injection_out_of_plane", "Launcher injection errors, out-of-plane",
             "dV = 2 v sin(di / 2)", "dV", "[m/s]", f"{_AD10} Sec. 6.1.1", _BUDGET),
    Equation("propellant_budget.collision_avoidance", "Collision avoidance",
             "dV = N * f * 2 * v * dA / (2 a)", "dV", "[m/s]", f"{_AD10} Secs. 6.2.4, 5.6", _BUDGET),
    Equation("propellant_budget.rocket_equation", "Propellant of a burn (the rocket equation)",
             "m_p = m * (1 - exp(-dV / Ve))", "m_p", "[kg]", f"{_AD10} Secs. 6.1.3, 6.2.7, 6.3.4", _BUDGET),
    Equation("propellant_budget.attitude_propellant", "Attitude control by thrusters", "m_p = m_att * f", "m_p",
             "[kg]", f"{_AD10} Sec. 5.6", _BUDGET),
    Equation("propellant_budget.clearance", "Clearance of the operational orbit", "dV = v * dA / (2 a)", "dV",
             "[m/s]", f"{_AD10} Sec. 6.3.2", _BUDGET),
    Equation("propellant_budget.uncontrolled_reentry", "Uncontrolled re-entry within the disposal lifetime",
             "dV = the apogee burn that lowers the perigee to the highest h_p with a lifetime of at most T",
             "dV", "[m/s]", f"{_AD10} Secs. 6.3.3, 6.3.1.2, 5.2, 5.3, 5.9", _BUDGET),
    Equation("propellant_budget.controlled_reentry", "Controlled re-entry", "dV = dV_before + dV_last * (1 + f)",
             "dV", "[m/s]", f"{_AD10} Sec. 5.6", _BUDGET),
    Equation("propellant_budget.graveyard", "Graveyard orbit",
             "dr = dr0 + k * Cr * A / m_dry; dV = two Hohmann burns from a to a + dr", "dV", "[m/s]",
             f"{_AD10} Sec. 6.3.1.3", _BUDGET),
    Equation("propellant_budget.tank_fraction", "Residual or loading uncertainty", "m_p = f * m_tank", "m_p",
             "[kg]", f"{_AD10} Secs. 5.8, 6.4", _BUDGET),
    Equation("propellant_budget.total", "Propellant load", "m_p = sum of the rows' propellant, iterated", "m_p",
             "[kg]", f"{_AD10} Sec. 6.5", _BUDGET),
    # The orbital lifetime (engine.lifetime).
    Equation("lifetime.mass", "Mass during the decay", "m = m_dry + m_p - m_burn", "m", "[kg]", "the scenario",
             _LIFETIME),
    Equation("lifetime.ballistic_coefficient", "Ballistic coefficient", "B = Cd * A / m", "B", "[m^2/kg]",
             f"{_AD10} Secs. 5.2, 5.3", _LIFETIME),
    Equation("lifetime.disposal_rule", "A disposal rule met or not", "met: re-entered and L <= T", "met", "[-]",
             "IADC guideline, ISO 24113; ESA Zero Debris approach", _LIFETIME),
    Equation("lifetime.perigee_height", "Perigee height of the mean orbit", "h_p = a (1 - e) - R", "h_p", "[km]",
             "first-order J2 mean elements", _LIFETIME),
    Equation("lifetime.deorbit_burn", "Deorbit burn at apogee",
             "dV = sqrt(mu (2 / r_a - 1 / a)) - sqrt(mu (2 / r_a - 1 / a'))", "dV", "[m/s]",
             "vis-viva; the rocket equation", _LIFETIME),
    Equation("lifetime.orbital_lifetime", "Orbital lifetime",
             "L: the time until the orbit-averaged perigee reaches h_re, integrating d(a, e)/dt from drag and J2",
             "L", "[year]", "SpaceMissionStudio's decay model", _LIFETIME),
    # The link budget (engine.link_budget).
    Equation("link.eirp", "EIRP", "EIRP = 10 log10(P_tx) + G_tx - L_impl", "EIRP", "[dBW]", "the link equation",
             _LINK),
    Equation("link.free_space_loss", "Free-space path loss", "FSPL = 20 log10(4 pi r f / c)", "FSPL", "[dB]",
             "the link equation", _LINK),
    Equation("link.pointing_loss_main_lobe", "Pointing loss, main-lobe approximation",
             "L_point = min(L_max, k (theta / theta_3dB)^2)", "L_point", "[dB]",
             "the parabolic/Gaussian main-lobe approximation", _LINK),
    Equation("link.pointing_loss_none", "Pointing loss without a beamwidth", "L_point = 0", "L_point", "[dB]",
             _OWN, _LINK),
    Equation("link.pointing_loss_pattern", "Pointing loss from the antenna pattern", "L_point = G_tx - G(theta)",
             "L_point", "[dB]", "the antenna pattern (cos^n or a gain table)", _LINK),
    Equation("link.atmospheric_loss_itu", "Atmospheric gases, ITU-R P.676-13",
             "A_gas = (gamma_o h_o + gamma_w h_w) / sin(theta)", "A_gas", "[dB]",
             "ITU-R P.676-13 Annex 2, eqs. (29) to (37)", _GASES),
    Equation("link.atmospheric_loss_plugin", "Atmospheric gases, a plugin's model", "A_gas = model(f, theta)",
             "A_gas", "[dB]", "the plugin's references", _GASES),
    Equation("link.received_power", "Received power", "C = EIRP - FSPL - L_point - A_gas + G_rx", "C", "[dBW]",
             "the link equation", _LINK),
    Equation("link.noise_density", "Noise density", "N0 = 10 log10(k_B) + 10 log10(T_sys)", "N0", "[dBW/Hz]",
             "the link equation", _LINK),
    Equation("link.carrier_to_noise", "Carrier to noise density", "C/N0 = C - N0", "C/N0", "[dB-Hz]",
             "the link equation", _LINK),
    Equation("link.energy_per_bit", "Energy per bit to noise density", "Eb/N0 = C/N0 - 10 log10(R_b)", "Eb/N0",
             "[dB]", "the link equation", _LINK),
    Equation("link.margin", "Link margin", "M = Eb/N0 - (Eb/N0)_req", "M", "[dB]", "the link equation", _LINK),
    Equation("link.closes", "The link closes", "closes: M >= M_req", "closes", "[-]", _OWN, _LINK),
    # Data handling and power (engine.data_budget, engine.power_state, engine.solar_degradation).
    Equation("data.ledger_count", "A data ledger count at the end", "x = the ledger's cumulative count at the end",
             "x", "[bit]", _OWN, _DATA),
    Equation("data.stored_end", "Data on board at the end", "S = the memory's total at the end", "S", "[bit]",
             _OWN, _DATA),
    Equation("data.memory_full", "Memory full at some point", "full when L > 0", "full", "[-]", _OWN, _DATA),
    Equation("power.battery_charge", "Battery charge, as recorded", "E = the battery's stored energy", "E",
             "[W*h]", _OWN, _POWER),
    Equation("power.net_power", "Net power, as recorded", "P_net = the power into the battery less the power drawn",
             "P_net", "[W]", _OWN, _POWER),
    Equation("power.state_of_charge", "State of charge", "SOC = 100 * E / E_cap, held to 0..100", "SOC", "[%]",
             _OWN, _POWER),
    Equation("power.degradation_yearly_rate", "Solar panel efficiency, yearly rate",
             "eta = eta_BOL F_UV F_thermal (1 - D)^t", "eta", "[-]", "NASA/TM-2003-212513; NASA TM-86194",
             _DEGRADATION),
    Equation("power.degradation_dose", "Solar panel efficiency, displacement damage dose",
             "eta = eta_BOL F_UV F_thermal (1 - C log10(1 + D_d t / D_x))", "eta", "[-]",
             "Walters et al., NASA/CP-2007-214494, eq. 2; NASA TM-86194", _DEGRADATION),
    Equation("power.degradation_plugin", "Solar panel efficiency, a plugin's model",
             "eta = eta_BOL F_UV F_thermal F(t)", "eta", "[-]", "the plugin's references", _DEGRADATION),
    # The mass budget (analyses.mass_budget).
    Equation("mass.growth_percent", "Growth allowance of a line, in percent",
             "p = the policy's allowance for the maturity category and the column", "p", "[%]",
             "the mass margin policy in force (AIAA S-120-2006 by default)", _MASS),
    Equation("mass.no_category", "Growth allowance of a line without a maturity category", "p = 0", "p", "[%]",
             _OWN, _MASS),
    Equation("mass.line_growth", "Growth allowance of a line, in kilograms", "m_g = m * p / 100", "m_g", "[kg]",
             "the mass margin policy in force", _MASS),
    Equation("mass.sum", "A mass total", "m = sum of the terms", "m", "[kg]", _OWN, _MASS),
    Equation("mass.system_margin", "System margin", "m_sm = (m_b + m_g) * p_sys / 100", "m_sm", "[kg]",
             "the mass margin policy in force", _MASS),
    Equation("mass.launch_mass", "Launch mass", "m_L = m_b + m_g + m_sm + m_p", "m_L", "[kg]", _OWN, _MASS),
    Equation("mass.headroom", "Headroom to the launch mass limit", "H = m_lim - m_L", "H", "[kg]", _OWN, _MASS),
    # The static power budget (analyses.power_budget).
    Equation("power_budget.effective", "Effective power of an item in a system mode", "P_eff = P_avg * d", "P_eff",
             "[W]", _SBS, _POWER_BUDGET),
    Equation("power_budget.margin", "Power of an item with its unit margin", "P_m = P * (1 + p / 100)", "P_m", "[W]",
             _SBS, _POWER_BUDGET),
    Equation("power_budget.sum", "A power total", "P = sum of the terms", "P", "[W]", _SBS, _POWER_BUDGET),
    Equation("power_budget.system_margin", "Load with the system margin", "P_sys = P_um * (1 + p_sys / 100)",
             "P_sys", "[W]", _SBS, _POWER_BUDGET),
    Equation("power_budget.source", "Power at the source", "P_src = P / (eta * (1 - l))", "P_src", "[W]", _SBS,
             _POWER_BUDGET),
    Equation("power_budget.duty_average", "Duty-cycle average of the system modes", "P = sum_k d_k * P_k", "P",
             "[W]", _SBS, _POWER_BUDGET),
    # The pointing error budget (engine.pointing_budget), in arcsec.
    Equation("pointing.share_table", "Share of a contributor in an index, from the selection table",
             "s = the table's share for the behaviour and the index", "s", "[-]", f"{_PE} (PE-7)", _POINTING),
    Equation("pointing.share_mean_window", "Share of a periodic contributor in the mean index",
             "s = min(1, 1 / (pi r)), r = t / T", "s", "[-]", f"{_PE} (PE-11)", _POINTING),
    Equation("pointing.share_relative_window", "Share of a periodic contributor in the relative index",
             "s = the largest distance from the window mean, r = t / T", "s", "[-]", f"{_PE} (PE-7)", _POINTING),
    Equation("pointing.share_change_window", "Share of a periodic contributor in the drift or reproducibility index",
             "s = 2 min(1, 1 / (pi r)), r = t / T", "s", "[-]", f"{_PE} (PE-12)", _POINTING),
    Equation("pointing.term_mean", "Mean of a contributor in an index", "m = s * mu", "m", "[arcsec]", _PE,
             _POINTING),
    Equation("pointing.term_std", "Standard deviation of a contributor in an index", "sigma = s * w * f", "sigma",
             "[arcsec]", f"{_PE} (PE-13)", _POINTING),
    Equation("pointing.sum_means", "Mean about an axis", "m = sum of the terms' means", "m", "[arcsec]",
             f"{_PE} (PE-4)", _POINTING),
    Equation("pointing.group_sum", "Standard deviation of a correlated group", "sigma_g = sum of the deviations",
             "sigma_g", "[arcsec]", f"{_PE} (PE-4)", _POINTING),
    Equation("pointing.root_sum_square", "Standard deviation about an axis", "sigma = sqrt(sum of the squares)",
             "sigma", "[arcsec]", f"{_PE} (PE-4)", _POINTING),
    Equation("pointing.normal_factor", "Factor of a probability about one axis", "k: P(|X| <= k) = P", "k", "[-]",
             "the two-sided standard-normal factor", _POINTING),
    Equation("pointing.cone_factor", "Factor of a probability about the line of sight", "k = sqrt(-2 ln(1 - P))",
             "k", "[-]", f"{_PE} (PE-10)", _POINTING),
    Equation("pointing.axis_mean", "Mean of a requirement about one axis", "m = |m_axis|", "m", "[arcsec]", _PE,
             _POINTING),
    Equation("pointing.cone_mean", "Mean of a requirement about the line of sight", "m = sqrt(m_a^2 + m_b^2)", "m",
             "[arcsec]", f"{_PE} (PE-6)", _POINTING),
    Equation("pointing.axis_std", "Standard deviation of a requirement about one axis", "sigma = sigma_axis",
             "sigma", "[arcsec]", _PE, _POINTING),
    Equation("pointing.cone_std", "Standard deviation of a requirement about the line of sight",
             "sigma = max(sigma_a, sigma_b)", "sigma", "[arcsec]", f"{_PE} (PE-10)", _POINTING),
    Equation("pointing.value", "Value at the requirement's probability", "v = m + k * sigma", "v", "[arcsec]", _PE,
             _POINTING),
    Equation("pointing.margin", "Margin of a requirement", "M = L - v", "M", "[arcsec]", _PE, _POINTING),
    Equation("pointing.status", "A requirement met or not", "met when M >= 0", "status", "[-]", _PE, _POINTING),
    # The run's events (engine.events).
    Equation("events.span", "An event's start, end and duration", "T = t_end - t_start", "T", "[s]", _OWN,
             _EVENTS),
    Equation("events.max_elevation", "A pass's highest elevation", "el_max = max of el over the pass", "el_max",
             "[deg]", _OWN, _EVENTS),
    Equation("events.lowest_sunlight", "An eclipse's lowest sunlight", "f_min = min of f over the eclipse x 100",
             "f_min", "[%]", _OWN, _EVENTS),
    Equation("events.burn_delta_v", "A burn's delta-V", "dV = dV_after - dV_before", "dV", "[m/s]", _OWN,
             _EVENTS),
    Equation("events.window_data", "Data downlinked in a window", "D = (D_end - D_before) / 1e9", "D", "[Gbit]",
             _OWN, _EVENTS),
    # The run's headline figures (engine.run_summary, engine.mean_elements).
    Equation("run_summary.run_length", "Run length", "T = t_end / 3600", "T", "[h]", _OWN, _FIGURES),
    Equation("run_summary.delta_v", "Total delta-V", "dV = sum_k dV_k at the end", "dV", "[m/s]", _OWN,
             _FIGURES),
    Equation("run_summary.propellant_used", "Propellant used", "m = sum over the tanks of (m0 - m1)", "m", "[kg]",
             _OWN, _FIGURES),
    Equation("run_summary.mean_sma_change", "Mean semi-major axis change",
             "da = (mean of a over the last window - mean of a over the first) / 1000", "da", "[km]", _OWN,
             _FIGURES),
    Equation("run_summary.lowest_link_margin", "Lowest link margin", "M_min = min of M while in view", "M_min",
             "[dB]", _OWN, _FIGURES),
    Equation("run_summary.lowest_battery_charge", "Lowest battery charge", "E_min = min of E over the run",
             "E_min", "[W*h]", _OWN, _FIGURES),
    Equation("run_summary.passes", "Passes", "N = number of passes over every station", "N", "[-]", _OWN,
             _FIGURES),
    Equation("run_summary.contact_time", "Contact time", "T_c = sum of the passes' durations / 60", "T_c", "[min]",
             _OWN, _FIGURES),
    Equation("run_summary.eclipses", "Eclipses", "N = N_umbra + N_penumbra", "N", "[-]", _OWN, _FIGURES),
    Equation("run_summary.eclipse_time", "Eclipse time", "T_e = sum of the eclipses' durations / 60", "T_e", "[min]",
             _OWN, _FIGURES),
    Equation("run_summary.data_downlinked", "Data downlinked", "D = D_end / 1e9", "D", "[Gbit]", _OWN, _FIGURES),
    Equation("run_summary.orbital_period", "Orbital period", "T = 2 pi sqrt(a^3 / mu) / 60", "T", "[min]",
             "Kepler's third law", _FIGURES),
    Equation("run_summary.mean_altitude", "Altitude", "h = mean of |r| over the run - R", "h", "[km]", _OWN,
             _FIGURES),
    Equation("run_summary.altitude_extreme", "Lowest or highest altitude", "h = min or max of |r| over the run - R",
             "h", "[km]", _OWN, _FIGURES),
    # One value of a series (engine.point_trace).
    Equation("point.osculating_elements", "Osculating elements of a recorded state",
             "(a, e, i, RAAN, omega, f) = rv2elem(mu, r, v)", "x", "[-]",
             "Basilisk orbitalMotion.rv2elem (Schaub & Junkins)", _POINT),
    Equation("point.mean_elements", "Mean elements of a recorded state",
             "mean = clMeanOscMap(R_eq, J2, rv2elem(mu, r, v), -1)", "x", "[-]",
             "Basilisk orbitalMotion.clMeanOscMap, first order in J2", _POINT),
    Equation("point.recorded_sample", "A sample of a series", "y = y_k", "y", "[-]", "the run", _POINT),
    Equation("point.series", "A series of the run and how it was made", "y_k = y(t_k), k = 0 ... n - 1", "y", "[-]",
             "the run", _POINT),
    Equation("point.interpolated", "A value between two samples", "y = y_0 + (t - t_0) / (t_1 - t_0) * (y_1 - y_0)",
             "y", "[-]", "the readout's linear interpolation", _POINT),
    Equation("mean_elements.first_order_j2", "Mean orbital elements",
             "mean = osculating with J2's short-period terms removed (clMeanOscMap)", "mean", "[-]",
             "Brouwer, first order in J2 (Basilisk orbitalMotion)", _FIGURES),
    # Explain's tiles (engine.scenario_explainer.tile_traces).
    Equation("explain.setting", "A value the scenario sets", "x = the value as set", "x", "[-]", "the scenario",
             _EXPLAIN),
    Equation("explain.count", "Number of spacecraft", "N = the number of spacecraft", "N", "[-]", _OWN, _EXPLAIN),
    Equation("explain.run_length", "How long the run lasts",
             "T = the Duration, or the sum of the Mission Sequence's fixed steps", "T", "[d]", _OWN, _EXPLAIN),
    Equation("explain.altitude", "Altitude of the semi-major axis", "h = a - R", "h", "[km]", _OWN, _EXPLAIN),
    Equation("explain.sso_test", "The Sun-synchronous label",
             "SSO when the gravity has the Earth's J2 and |i - i_SSO(a, e)| <= tol", "orbit", "[-]", _OWN, _EXPLAIN),
    # A Monte Carlo batch's statistics (engine.monte_carlo_statistics, engine.monte_carlo_results).
    Equation("monte_carlo.count", "Runs that recorded an outcome", "N = the number of runs with a value of x", "N",
             "[-]", _OWN, _MONTE_CARLO),
    Equation("monte_carlo.extreme", "Lowest or highest value over the runs", "x = min or max of x_1 ... x_N", "x",
             "[-]", _OWN, _MONTE_CARLO),
    Equation("monte_carlo.percentile", "A percentile over the runs",
             "x_p = the p-th percentile of x_1 ... x_N, by monte_carlo.percentile_method", "x_p", "[-]",
             "Hyndman and Fan, The American Statistician 50(4), 1996", _MONTE_CARLO),
    Equation("monte_carlo.spread", "The 1-sigma spread over the runs",
             "sigma = sqrt(sum_k (x_k - mean)^2 / (N - ddof)), ddof by monte_carlo.spread_statistic", "sigma",
             "[-]", _OWN, _MONTE_CARLO),
)

#: The catalogue: ``equation_id`` to its entry.
EQUATIONS: dict[str, Equation] = {entry.id: entry for entry in _ENTRIES}
if len(EQUATIONS) != len(_ENTRIES):  # pragma: no cover - a duplicated id is a programming error
    raise ValueError("an equation id is in the catalogue twice")


def equation(equation_id: str) -> Equation | None:
    """The catalogue's entry ``equation_id``, or None."""
    return EQUATIONS.get(equation_id)


def used(traces) -> dict[str, dict]:
    """The catalogue entries that ``traces`` (and the traces they hold)
    name, as JSON (``{id: entry}``), for an export such as ``trace.json``."""
    found: dict[str, dict] = {}
    for trace in traces:
        entry = EQUATIONS.get(getattr(trace, "equation_id", ""))
        if entry is not None:
            found[entry.id] = entry.to_dict()
    return dict(sorted(found.items()))
