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
_LINK_TABLES = "docs/models/link-data-and-power.md#the-link-tables-budgetslink_tables"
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
_THERMAL = "docs/models/thermal.md#how-each-summary-value-was-computed"
_TH = "SpaceMissionStudio's thermal model"
_MASS = "docs/models/model-analyses.md#how-each-mass-budget-figure-was-computed"
_EXPLAIN = "docs/models/explain.md#how-each-tile-was-computed"
_MONTE_CARLO = "docs/models/monte-carlo-statistics.md#how-each-statistic-was-computed"
#: The table of physical constants: where a trace's constant (``constants.py``) is explained.
CONSTANTS_DOCS = "docs/models/constants.md#the-set"
HOW_COMPUTES_DOCS = "docs/models/how-spacemissionstudio-computes.md"  # Help › How SpaceMissionStudio Computes (TR-R1a-26)
_AD10 = "ESA AD10 (ESSB-HB-E-009)"
_OWN = "SpaceMissionStudio's own"
_DESIGN = "docs/models/model-analyses.md#how-each-design-check-figure-was-computed"
_RAYS = "ray casting against the model's parts (model3d.raycast)"
_RUN_ANALYSES = "docs/models/model-analyses.md#how-each-model-analysis-figure-was-computed"
_REENTRY = "docs/models/reentry.md#how-each-figure-was-computed"
_PLAN = "docs/models/operations.md#how-each-resource-figure-was-computed"
_DAS = "NASA DAS 3.0 User's Guide (NASA/TP-2019-220300), simplified"
_FIL = "docs/models/firmware-in-the-loop.md#how-each-test-metric-is-computed"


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
    Equation("link.path_attenuation_table", "Attenuation table", "A_table = the rows, linear in the elevation",
             "A_table", "[dB]", "the table's own source (budgets.link_tables)", _LINK_TABLES),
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
    # The thermal summary (thermal.results).
    Equation("thermal.extreme", "Lowest or highest temperature of a node", "T = min or max of T_k", "T", "[degC]",
             _TH, _THERMAL),
    Equation("thermal.mean", "Mean temperature of a node", "T_mean = sum of T_k / N", "T_mean", "[degC]", _TH,
             _THERMAL),
    Equation("thermal.cold_margin", "Cold margin of a node", "dT_cold = T_min - T_op,min", "dT_cold", "[K]", _TH,
             _THERMAL),
    Equation("thermal.hot_margin", "Hot margin of a node", "dT_hot = T_op,max - T_max", "dT_hot", "[K]", _TH,
             _THERMAL),
    Equation("thermal.limit_status", "A node's range against its limits",
             "below or above survival, then operating; else within", "status", "[-]", _TH, _THERMAL),
    Equation("thermal.orbit_average", "Orbit average", "Q = J / T_w", "Q", "[W]", _TH, _THERMAL),
    Equation("thermal.heater_duty", "Duty of a heater", "d = t_on / T_run", "d", "[-]", _TH, _THERMAL),
    Equation("thermal.heater_energy", "Energy of a heater", "E = t_on * P / 3600", "E", "[W*h]", _TH, _THERMAL),
    Equation("thermal.heater_sized", "Sized power of a heater",
             "P = the least constant power that holds the setpoint", "P", "[W]", f"{_TH} (decision T-12)", _THERMAL),
    Equation("thermal.radiator_absorbed", "Heat absorbed by a radiator", "Q_a = f_vis (Q_sol + Q_alb) + f_ir Q_ir",
             "Q_a", "[W]", _TH, _THERMAL),
    Equation("thermal.radiator_rejected", "Heat rejected by a radiator", "Q_r = Q_e - Q_a", "Q_r", "[W]", _TH,
             _THERMAL),
    # The run's events (engine.events).
    Equation("events.span", "An event's start, end and duration",
             "t_start = (t_before + t_first) / 2, t_end = (t_last + t_after) / 2; T = t_end - t_start", "T", "[s]",
             _OWN, _EVENTS),
    Equation("events.max_elevation", "A pass's highest elevation", "el_max = max of el over the pass", "el_max",
             "[deg]", _OWN, _EVENTS),
    Equation("events.lowest_sunlight", "An eclipse's lowest sunlight", "f_min = min of f over the eclipse x 100",
             "f_min", "[%]", _OWN, _EVENTS),
    Equation("events.burn_delta_v", "A burn's delta-V", "dV = dV_after - dV_before", "dV", "[m/s]", _OWN,
             _EVENTS),
    Equation("events.burn_propellant", "A finite burn's propellant", "m = m_after - m_before", "m", "[kg]", _OWN,
             _EVENTS),
    Equation("events.burn_gravity_loss", "A finite burn's gravity loss", "L = L_after - L_before", "L", "[m/s]", _OWN,
             _EVENTS),
    Equation("events.window_data", "Data downlinked in a window", "D = (D_end - D_before) / 1e9", "D", "[Gbit]",
             _OWN, _EVENTS),
    Equation("events.link_data", "Data sent in a link contact", "D = (D_end - D_before) / 1e9", "D", "[Gbit]",
             _OWN, _EVENTS),
    Equation("events.closest_range", "A close approach's least range", "rho_min = min of |r_2 - r_1| over the span",
             "rho_min", "[m]", _OWN, _EVENTS),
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
    # The design checks (analyses.design_checks, TR-R1b-07).
    Equation("design.blocked_share", "Blocked share of a cone", "B = 100 n_b / n", "B", "[%]", _RAYS, _DESIGN),
    Equation("design.standard_error", "Standard error of a blocked share", "sigma = 100 sqrt(b (1 - b) / n)",
             "sigma", "[%]", "the binomial standard error", _DESIGN),
    Equation("design.part_share", "Share of a cone that one part blocks", "B_k = 100 n_k / n", "B_k", "[%]", _RAYS,
             _DESIGN),
    Equation("design.com_full", "Centre of mass with the fuel tank full",
             "c_bol = (m_dry c_dry + m_p r_tank) / (m_dry + m_p)", "c_bol", "[m]", _OWN, _DESIGN),
    Equation("design.com_empty", "Centre of mass without propellant", "c = c_dry", "c", "[m]", _OWN, _DESIGN),
    Equation("design.torque", "Torque of a thruster at full thrust", "tau = F (r - c) x t", "tau", "[N*m]", _OWN,
             _DESIGN),
    Equation("design.arm_change", "Movement of a thruster's torque arm", "d = 1000 |a_eol - a_bol|", "d", "[mm]",
             _OWN, _DESIGN),
    Equation("design.rank", "Rank of the thrusters' force and torque matrix",
             "r = number of singular values over the tolerance", "r", "[-]", "numpy.linalg.matrix_rank (SVD)",
             _DESIGN),
    Equation("design.protrusion", "Distance of a part outside the launcher envelope", "d = 1000 (x - x_lim)", "d",
             "[mm]", _OWN, _DESIGN),
    Equation("design.count", "Parts outside the launcher envelope", "N = number of parts with d > 0", "N", "[-]",
             _OWN, _DESIGN),
    Equation("design.faceting_error", "Largest faceting error of the envelope check", "e = 1000 r (1 - cos(pi / n))",
             "e", "[mm]", _OWN, _DESIGN),
    Equation("design.launcher_mass", "Launch mass checked against the launcher", "m = m_stowed + m_p", "m", "[kg]",
             _OWN, _DESIGN),
    Equation("design.com_height", "Centre of mass above the separation plane", "h = (c - o) . u", "h", "[m]", _OWN,
             _DESIGN),
    Equation("design.com_lateral", "Centre of mass off the envelope axis", "rho = |(c - o) - u ((c - o) . u)|", "rho",
             "[m]", _OWN, _DESIGN),
    # The model analyses of a run (analyses.run_analyses, TR-R1b-08).
    Equation("analyses.largest_magnitude", "Largest magnitude of a vector series", "x_max = |x_k|, the largest sample",
             "x_max", "[-]", _OWN, _RUN_ANALYSES),
    Equation("analyses.time_average", "Time average of a magnitude", "x_mean = J / T", "x_mean", "[-]", _OWN,
             _RUN_ANALYSES),
    Equation("analyses.sample_mean", "Mean of the samples", "x_mean = S / n", "x_mean", "[-]", _OWN, _RUN_ANALYSES),
    Equation("analyses.window_average", "Average of a vector over a window", "x_avg = J / (t_1 - t_0)", "x_avg", "[-]",
             _OWN, _RUN_ANALYSES),
    Equation("analyses.gravity_gradient_worst", "Gravity gradient torque, worst case",
             "T_gg = 3 mu / (2 r^3) (I_max - I_min)", "T_gg", "[N*m]", "NASA SP-8024", _RUN_ANALYSES),
    Equation("analyses.srp_worst", "Solar radiation pressure torque, worst case", "T_srp = P A (1 + q) L", "T_srp",
             "[N*m]", "NASA TP-3289", _RUN_ANALYSES),
    Equation("analyses.aero_worst", "Aerodynamic torque, worst case", "T_aero = F L", "T_aero", "[N*m]", _OWN,
             _RUN_ANALYSES),
    Equation("analyses.dipole_worst", "Residual dipole torque, worst case", "T_m = m B", "T_m", "[N*m]", _OWN,
             _RUN_ANALYSES),
    Equation("analyses.momentum_per_orbit", "Momentum needed per orbit about an axis",
             "H_req = |H(t_k) - H(t_0)|, the largest over any whole orbit", "H_req", "[N*m*s]", _OWN, _RUN_ANALYSES),
    Equation("analyses.momentum_over_run", "Momentum needed about an axis over a short run",
             "H_req = |H(t_k)|, the largest over the run", "H_req", "[N*m*s]", _OWN, _RUN_ANALYSES),
    Equation("analyses.secular_torque", "Secular (mean) disturbance torque about an axis",
             "T_sec = (H(t_1) - H(t_0)) / (t_1 - t_0)", "T_sec", "[N*m]", _OWN, _RUN_ANALYSES),
    Equation("analyses.cyclic_momentum", "Cyclic momentum about an axis",
             "H_cyc = (max - min) / 2 of H(t) - H(t_0) - T_sec (t - t_0)", "H_cyc", "[N*m*s]", _OWN, _RUN_ANALYSES),
    Equation("analyses.secular_dipole", "Torque-rod dipole that cancels the secular torque", "m_sec = |T_sec| / B_min",
             "m_sec", "[A*m^2]", _OWN, _RUN_ANALYSES),
    Equation("analyses.wheel_momentum_needed", "Wheel momentum needed with a margin on the cyclic momentum",
             "H_need = (1 + m) H_cyc", "H_need", "[N*m*s]", _OWN, _RUN_ANALYSES),
    Equation("analyses.time_between_dumps", "Time between momentum dumps", "t_d = max(H_w - H_need, 0) / |T_sec| / 3600",
             "t_d", "[h]", _OWN, _RUN_ANALYSES),
    Equation("analyses.wheel_capacity", "Momentum the wheels hold about an axis", "H_w = sum h_j |g_j . e|", "H_w",
             "[N*m*s]", _OWN, _RUN_ANALYSES),
    Equation("analyses.share_on", "Share of the samples on", "p = 100 n_on / n", "p", "[%]", _OWN, _RUN_ANALYSES),
    Equation("analyses.time_on", "Time on", "T = T_on / 60", "T", "[min]", _OWN, _RUN_ANALYSES),
    Equation("analyses.mean_percent", "Mean of a fraction, in percent", "s_mean = 100 S / n", "s_mean", "[%]", _OWN,
             _RUN_ANALYSES),
    Equation("analyses.largest_percent", "Largest sample of a fraction, in percent", "s_max = 100 s_k", "s_max", "[%]",
             _OWN, _RUN_ANALYSES),
    Equation("analyses.integral", "Integral of a series over the run", "x = J / k", "x", "[-]", _OWN, _RUN_ANALYSES),
    Equation("analyses.erosion", "Erosion depth by atomic oxygen", "d = F Y 1e4", "d", "[um]", _OWN, _RUN_ANALYSES),
    Equation("analyses.smallest_sample", "Smallest sample of a series", "x_min = x_k, the smallest sample", "x_min",
             "[-]", _OWN, _RUN_ANALYSES),
    # The preliminary re-entry estimate (analyses.reentry, TR-R1b-09).
    Equation("reentry.demise_altitude", "Demise altitude of a fragment",
             "h_d = the altitude where E >= m c_p (T_m - T_0) + m h_f", "h_d", "[km]", _DAS, _REENTRY),
    Equation("reentry.demised", "Surviving mass of a fragment that demised", "m_s = 0", "m_s", "[kg]", _DAS, _REENTRY),
    Equation("reentry.surviving_mass", "Surviving mass of a fragment that lands",
             "m_s = m (1 - min(max(E - m c_p (T_m - T_0), 0), m h_f) / (m h_f))", "m_s", "[kg]", _DAS, _REENTRY),
    Equation("reentry.no_demise", "Surviving mass of a fragment without thermal values", "m_s = m", "m_s", "[kg]",
             _DAS, _REENTRY),
    Equation("reentry.impact_energy", "Impact energy of a fragment", "E_i = m_s v^2 / 2", "E_i", "[J]", _DAS,
             _REENTRY),
    Equation("reentry.casualty_area", "Casualty area of a fragment",
             "A_c = (0.6 + sqrt(S / 4))^2 when E_i > E_lim, else 0", "A_c", "[m^2]", "Kelley, NTRS 20120002794, Eq. 1",
             _REENTRY),
    Equation("reentry.total_area", "Casualty area of the spacecraft", "A_c = sum of A_c,i", "A_c", "[m^2]", _DAS,
             _REENTRY),
    Equation("reentry.risk", "Casualty risk", "E_c = A_c rho_pop 1e-6", "E_c", "[-]", _DAS, _REENTRY),
    Equation("reentry.verdict", "Casualty risk against the limit", "within when E_c <= E_lim", "status", "[-]",
             "NASA-STD-8719.14B Req. 4.7-1a", _REENTRY),
    # The operations plan's resources (operations.traces, TR-R1b-10).
    Equation("plan.count", "Activities of a kind in the plan", "N = the number of the plan's activities of this kind",
             "N", "[-]", _OWN, _PLAN),
    Equation("plan.contact_time", "Contact time", "T_c = sum of the contacts' durations / 60", "T_c", "[min]", _OWN,
             _PLAN),
    Equation("plan.lowest_soc", "Lowest planned state of charge", "SoC_min = 100 s_min", "SoC_min", "[%]",
             "the planner's energy model (operations.resources)", _PLAN),
    Equation("plan.data", "Planned data volume", "D_Gbit = D / 1e9", "D_Gbit", "[Gbit]",
             "the planner's memory model (operations.resources)", _PLAN),
    Equation("plan.interpolated", "A planned resource at a time",
             "y = k (y_0 + (t - t_0) / (t_1 - t_0) (y_1 - y_0))", "y", "[-]", _OWN, _PLAN),
    Equation("plan.time_to_next", "Time to the next activity", "dt = (t_a - t) / 60", "dt", "[min]", _OWN, _PLAN),
    # Firmware in the loop: the test metrics (fil.metrics, design section 9.2).
    Equation("fil.rise_time", "Rise time of a step", "t_r = t(y_0 + 0.9 (y_f - y_0)) - t(y_0 + 0.1 (y_f - y_0))",
             "t_r", "[s]", _OWN, _FIL),
    Equation("fil.overshoot", "Overshoot of a step", "OS = 100 max(0, max(sign(y_f - y_0) (y - y_f))) / |y_f - y_0|",
             "OS", "[%]", _OWN, _FIL),
    Equation("fil.settling_time", "Settling time of a step", "t_s = (first sample after the last one outside y_f +- b) - t_0",
             "t_s", "[s]", _OWN, _FIL),
    Equation("fil.steady_state_error", "Steady-state error", "e_ss = |mean(c - y)| over the last 10 % of the window",
             "e_ss", "[-]", _OWN, _FIL),
    Equation("fil.max_abs", "Largest magnitude", "y_max = max |y|", "y_max", "[-]", _OWN, _FIL),
    Equation("fil.min", "Smallest value", "y_min = min y", "y_min", "[-]", _OWN, _FIL),
    Equation("fil.max", "Largest value", "y_max = max y", "y_max", "[-]", _OWN, _FIL),
    Equation("fil.mean", "Mean value", "y_mean = sum(y) / N", "y_mean", "[-]", _OWN, _FIL),
    Equation("fil.change", "Change over the window", "dy = y(t_1) - y(t_0)", "dy", "[-]", _OWN, _FIL),
    Equation("fil.rms_error", "RMS error against the command", "e_rms = sqrt(mean((c - y)^2))", "e_rms", "[-]", _OWN,
             _FIL),
    Equation("fil.flag_latency", "Latency of a status bit", "t_lat = t(first sample with bit b set, at or after t_e) - t_e",
             "t_lat", "[s]", _OWN, _FIL),
    Equation("fil.sign_changes_rate", "Sign changes per second", "f_sc = n / T", "f_sc", "[1/s]", _OWN, _FIL),
    Equation("fil.step_time_p99", "The program's own step time, 99th percentile", "t_99 = percentile(step time, 99)",
             "t_99", "[us]", _OWN, _FIL),
    Equation("fil.target_step_time_p99", "The step time on the target, 99th percentile",
             "t_99,target = S * percentile(step time, 99)", "t_99,target", "[us]", _OWN, _FIL),
    Equation("fil.budget_overruns", "Steps over the budget on the target",
             "N_over = the count of steps with S * step time > T", "N_over", "[-]", _OWN, _FIL),
    Equation("fil.dropped_steps", "Dropped steps", "N = the count of steps later than the deadline", "N", "[-]", _OWN,
             _FIL),
    Equation("fil.unwritten_steps", "Steps with an output not written", "N = the count of such steps", "N", "[-]",
             _OWN, _FIL),
    Equation("fil.max_residual", "Largest difference from the reference run", "r_max = max |y - y_ref|", "r_max",
             "[-]", _OWN, _FIL),
    Equation("fil.ratio_to_reference", "Ratio to the reference run", "k = a / a_ref", "k", "[-]", _OWN, _FIL),
    Equation("fil.longest_near_zero", "Longest time near zero", "T_0 = the longest run of samples with |y| <= b", "T_0",
             "[s]", _OWN, _FIL),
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
