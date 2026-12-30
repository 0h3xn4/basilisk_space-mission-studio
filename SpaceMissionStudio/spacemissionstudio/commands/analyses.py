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

"""The analysis commands: ``reentry``, ``lifetime``, ``budget`` (propellant), ``link-budget``,
``control-margins``, ``radiation-belts``, ``radiation-dose``.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import sys

from .support import _load_hashed, _print_run_warnings, _print_table, _saved_runs, _write_record


def cmd_reentry(args: argparse.Namespace) -> int:
    """The preliminary re-entry casualty estimate of a spacecraft's 3D
    model (analyses.reentry)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..analyses import common, records, reentry

    try:
        sc = common.spacecraft(scenario, args.spacecraft)
        estimate = reentry.reentry_estimate(sc, args.scenario.resolve().parent, args.population_density, scenario)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"{sc.name}: {estimate.label}")
    print(f"  break-up at {estimate.breakup_altitude_km:g} km; survival-prone (eps = 1), demise-prone (eps = 0) "
          "beside it")
    for row in estimate.rows():
        fate = (f"demises at {row['demise_altitude_km']:.1f} km" if row["demise_altitude_km"] is not None
                else f"lands, {row['surviving_mass_kg']:.2f} kg, {row['impact_energy_j']:.3g} J")
        print(f"    {row['part']} ({row['material'] or 'no material'}, {row['mass_kg']:g} kg): {fate}; casualty area "
              f"{row['casualty_area_m2']:.3f} m^2 (demise-prone {row['demise_prone_casualty_area_m2']:.3f})"
              + (f" -- {row['note']}" if row["note"] else ""))
    print(f"  casualty area {estimate.casualty_area_m2:.3f} m^2 (demise-prone {estimate.casualty_area_demise_prone_m2:.3f})")
    if estimate.risk is not None:
        print(f"  casualty risk {estimate.risk:.3g} at {estimate.population_density_per_km2:g} people/km^2, limit "
              f"{estimate.risk_limit:g}: {'within' if estimate.compliant else 'OVER'}")
    for note in estimate.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        record = records.reentry_record(scenario, estimate)
        return _write_record(args, record, file_record)
    return 0


def cmd_lifetime(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    name = args.spacecraft or scenario.spacecraft[0].name
    try:
        from ..engine import lifetime
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    # Unset options take the scenario's defaults (lifetime.default_*: config.parameters).
    max_years = lifetime.rule("default_horizon_years", scenario) if args.max_years is None else args.max_years
    percentile = (lifetime.rule("default_forecast_percentile", scenario) if args.forecast_percentile is None
                  else args.forecast_percentile)
    drag_coeff = (lifetime.rule("default_drag_coeff", scenario) if args.drag_coeff is None
                  else None if args.drag_coeff == "own" else float(args.drag_coeff))
    try:
        end = lifetime.end_of_life(scenario, name, deorbit_perigee_km=args.deorbit_perigee_km,
                                   max_years=max_years, forecast_percentile=percentile, drag_coeff=drag_coeff)
    except lifetime.LifetimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    result = end.lifetime
    if end.deorbit is not None:
        plan = end.deorbit
        print(f"Deorbit burn: {plan.delta_v_m_s:.1f} m/s, {plan.propellant_kg:.2f} kg of "
              f"{plan.propellant_available_kg:.2f} kg -> perigee {plan.perigee_km:.0f} km")
    if result.reentered:
        print(f"{name}: re-entry {result.reentry_utc:%Y-%m-%d}, {result.lifetime_years:.2f} years from "
              f"{result.start_utc:%Y-%m-%d}")
    else:
        print(f"{name}: still in orbit after {result.horizon_years:.1f} years")
    for years, label, _key in lifetime.disposal_rules(scenario):
        verdict = ("met" if result.meets(years) else "not met") if result.known(years) else "not known"
        print(f"  {label}: {verdict}")
    _print_run_warnings(result.warnings, args.explain)
    if args.explain:
        print()
        print("How each figure was computed:")
        for trace in end.traces.values():
            print()
            print("\n".join(trace.text()))
    if args.out is not None:
        from ..engine import analysis_records

        record = analysis_records.lifetime_record(scenario, name, end, max_years, percentile, drag_coeff,
                                                  args.deorbit_perigee_km)
        return _write_record(args, record, file_record)
    return 0


def _print_altitude_trade(pb, scenario, name, result, altitudes):
    """(exit status, the trade or None)."""
    print(f"{name}: launch-delay sweep per altitude (several minutes; altitudes run in parallel)...")
    try:
        trade = pb.altitude_trade(scenario, name, altitudes or None, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3, None
    print(f"{'Altitude':>8} {'Incl.':>6} {'Worst launch':<12} {'In-plane dV':>12} {'Disposal dV':>12} "
          f"{'Prop. [kg]':>10}  Fits tank")
    for case in trade.altitudes:
        worst = case.worst
        fits = {True: "yes", False: "no", None: "-"}[trade.fits(case)]
        print(f"{case.altitude_km:>6g}km {case.inclination_deg:>6.2f} {worst.launch_utc:%Y-%m-%d}   "
              f"{worst.delta_v_of('Operations', 'In-plane'):>12.2f} {worst.delta_v_of('End of life', ''):>12.2f} "
              f"{worst.budget.total_propellant_kg:>10.3f}  {fits}")
    for note in trade.notes:
        print(f"NOTE: {note}")
    return 0, trade


def cmd_budget(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    name = args.spacecraft or scenario.spacecraft[0].name
    if args.explain and (args.launch_delays or args.altitudes is not None):
        print("ERROR: --explain explains the budget itself; it does not go with --launch-delays or --altitudes",
              file=sys.stderr)
        return 2
    try:
        from ..engine import propellant_budget as pb
        from ..engine.service import SimulationService
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    result = None
    if args.run:
        print(f"Running {scenario.name!r} for the simulated contributors...")
        try:
            result = SimulationService(scenario).run()
        except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
            print(f"ERROR: run failed: {exc}", file=sys.stderr)
            return 3
    if args.altitudes is not None or args.launch_delays:  # --out writes the sweep or the trade (Phase 9a)
        from ..engine import analysis_records

        if args.altitudes is not None:
            code, trade = _print_altitude_trade(pb, scenario, name, result, args.altitudes)
            record = analysis_records.trade_record(scenario, name, trade, result) if trade is not None else None
        else:
            code, sweep = _print_launch_delays(pb, scenario, name, result)
            record = analysis_records.sweep_record(scenario, name, sweep, result) if sweep is not None else None
        if code or args.out is None:
            return code
        return _write_record(args, record, file_record)
    try:
        budget = pb.compute_budget(scenario, name, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    print(f"{name}: dry mass {budget.dry_mass_kg:.1f} kg, Isp {budget.isp_s:g} s, efficiency {budget.efficiency:.3f}")
    print(f"{'Phase':<18} {'Contributor':<52} {'dV [m/s]':>9} {'Prop. [kg]':>10}  Margin")
    for row in budget.rows:
        dv = "" if row.delta_v_m_s is None else f"{row.delta_v_m_s:.2f}"
        print(f"{row.phase:<18} {row.contributor:<52} {dv:>9} {row.propellant_kg:>10.3f}  {row.margin} ({row.source})")
    print(f"{'Total':<71} {budget.total_delta_v_m_s:>9.2f} {budget.total_propellant_kg:>10.3f}")
    for note in budget.notes:
        print(f"NOTE: {note}")
    if args.explain:
        _print_budget_traces(budget)
    if args.out is not None:
        from ..engine import analysis_records

        return _write_record(args, analysis_records.budget_record(scenario, name, budget, result), file_record)
    return 0


def cmd_link_budget(args: argparse.Namespace) -> int:
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..engine import link_budget

    try:  # the app's Link Budget at a Geometry computes it the same way (decision FA-13)
        found = link_budget.budget_at_geometry(scenario, args.spacecraft, args.station, args.range_km,
                                               args.elevation_deg, args.pointing_deg)
    except link_budget.GeometryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return exc.status
    traces = found.traces
    print(f"{found.spacecraft.name} to {found.station.name}, {found.where}:")
    for key in link_budget.FIGURES:
        if key not in traces:
            continue
        trace = traces[key]
        print(f"  {trace.quantity:<36} {trace.value:>10.2f} {trace.unit}")
    required = traces["closes"].input("M_req")
    verdict = "closes" if traces["closes"].value == "yes" else "does not close"
    print(f"The link {verdict} (required margin {required:g} dB, link.required_margin_db)")
    if args.explain:
        print()
        print("How each figure was computed:")
        for trace in traces.values():
            print()
            print("\n".join(trace.text()))
    if args.out is not None:
        from ..engine import analysis_records

        record = analysis_records.link_budget_record(scenario, found.spacecraft.name, found.station.name,
                                                     found.range_m, found.range_source, args.pointing_deg, traces,
                                                     found.elevation_deg)
        return _write_record(args, record, file_record)
    return 0


def _print_budget_traces(budget) -> None:
    """How each number of ``budget`` was computed (``engine.trace``): the
    budget-wide values, then each row's delta-V and propellant."""
    print()
    print("How each number was computed:")
    for key in ("efficiency", "exhaust_speed", "dry_mass"):
        print()
        print("\n".join(budget.traces[key].text()))
    for row in budget.rows:
        for trace in (row.delta_v_trace, row.propellant_trace):
            if trace is not None:
                print()
                print("\n".join(trace.text()))
    print()
    print("\n".join(budget.traces["total_propellant"].text()))


def _print_launch_delays(pb, scenario, name, result):
    """(exit status, the sweep or None)."""
    print(f"{name}: budget for the planned launch and up to 5 years late (ESA AD10 Sec. 5.5)...")
    try:
        sweep = pb.launch_delay_sweep(scenario, name, result)
    except pb.BudgetError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3, None
    print(f"{'Launch':<11} {'Delay':>6} {'In-plane dV':>12} {'Disposal dV':>12} {'Total dV':>9} {'Prop. [kg]':>10}")
    worst = sweep.worst
    for case in sweep.cases:
        in_plane = case.delta_v_of("Operations", "In-plane")
        disposal = case.delta_v_of("End of life", "")
        mark = "  <- worst" if case is worst else ""
        print(f"{case.launch_utc:%Y-%m-%d} {case.delay_years:>5g}y {in_plane:>12.2f} {disposal:>12.2f} "
              f"{case.budget.total_delta_v_m_s:>9.2f} {case.budget.total_propellant_kg:>10.3f}{mark}")
    for note in sweep.notes:
        print(f"NOTE: {note}")
    return 0, sweep


def cmd_control_margins(args: argparse.Namespace) -> int:
    """The attitude loop of a spacecraft: what its gains give (natural
    frequency, damping, settling time) and, unless ``--gains-only``, its
    gain and delay margins found by running the scenario again with a gain
    and a delay in the loop (analyses.control_margins)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..analyses import control_margins
    from ..engine import control_gains

    names = control_margins.controlled_spacecraft(scenario)
    name = args.spacecraft or (names[0] if names else None)
    if name is None:
        print("ERROR: no spacecraft has an attitude controller (fsw_mode or comms_pointing)", file=sys.stderr)
        return 1
    try:
        prepared = control_margins.prepare(scenario, name)
    except control_margins.ControlMarginsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{name}: attitude loop, K {prepared.gain_k:.4g} N*m, P {prepared.gain_p:.4g} N*m*s, flight software step "
          f"{prepared.step_s:g} s")
    print("  small-angle response per body axis: natural frequency [Hz], damping ratio, settling time to "
          f"{100.0 * control_gains.SETTLING_BAND:g} % [s], overshoot [%]")
    for axis, frequency, damping, settling, overshoot in control_gains.response_rows(prepared.responses):
        print(f"    {axis}: {frequency}, {damping}, {settling}, {overshoot}")
    for prediction in prepared.predictions:
        print(f"    {prediction.axis}: crossover {prediction.crossover_rad_s:.4g} rad/s, phase margin "
              f"{prediction.phase_margin_deg:.3g} deg, delay margin {prediction.delay_margin_s:.4g} s")
    if args.gains_only:
        for note in prepared.notes:
            print(f"NOTE: {note}")
        return 0
    try:
        result = control_margins.control_margins(
            scenario, name, max_gain=args.max_gain, min_gain=args.min_gain,
            progress=lambda text, done: print(f"  run {done}: {text}", flush=True))
    except control_margins.ControlMarginsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print("  margins:")
    for label, value, unit in result.summary_rows():
        print(f"    {label}: {value} {unit}".rstrip())
    for note in result.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        from ..analyses import control_margins as margins

        return _write_record(args, margins.record(result, scenario), file_record)
    return 0


def cmd_controller_test(args: argparse.Namespace) -> int:
    """A turn that settles, flown with the spacecraft's own attitude
    controller and with others (analyses.controller_test)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..analyses import controller_test as ct

    names = ct.testable_spacecraft(scenario)
    name = args.spacecraft or (names[0] if names else None)
    if name is None:
        print("ERROR: no spacecraft has an attitude controller to test (a pointing mode, in a full-attitude scenario)",
              file=sys.stderr)
        return 1
    codes = None if args.controllers is None else [code.strip() for code in args.controllers.split(",")
                                                   if code.strip() not in ("", "none")]
    try:
        result = ct.controller_test(
            scenario, name, turn_deg=args.turn, axis=args.axis, band_deg=args.band, duration_s=args.duration, codes=codes,
            progress=lambda text, done, runs: print(f"  run {done + 1} of {runs}: {text}", flush=True),
            programs=[each.strip() for each in (args.programs or "").split(",") if each.strip()],
            scenario_path=str(args.scenario), run_build_commands=args.run_build_commands)
    except ct.ControllerTestError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"{name}: a turn of {result.turn_deg:g} deg (axis: {result.axis}), settled within {result.band_deg:g} deg, "
          f"{result.duration_s:.4g} s for each run")
    for run in result.runs:
        print(f"  {run.label}: {run.outcome}")
        for header, cell in list(zip(ct.HEADERS, run.row(), strict=True))[2:]:
            if cell:
                print(f"    {header}: {cell}")
    for note in result.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        return _write_record(args, ct.record(result, scenario), file_record)
    return 0


def _run_or_saved(args: argparse.Namespace, scenario):
    """The run to use: saved run ``--run``, else the scenario run now; or
    the exit status, the reason printed."""
    if args.run is not None:
        from ..engine import run_store

        root, saved = _saved_runs(args.store)
        entry = next((entry for entry in saved if entry.number == args.run), None)
        if entry is None:
            print(f"ERROR: no saved run {args.run} in {root} ('spacemissionstudio runs' lists them)", file=sys.stderr)
            return 1
        try:
            return run_store.load_result(root, entry)
        except run_store.RunStoreError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    try:
        from .. import api
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Running {scenario.name!r}...")
    try:
        result = api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    _print_run_warnings(result.warnings, False)
    return result


def _belts_of(args: argparse.Namespace):
    """``(scenario, its file record, the run, the belts along the orbit)``
    for ``radiation-belts`` and ``radiation-dose``; or the exit status,
    the reason printed."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..analyses import trapped_radiation as belts
    from ..engine.radiation_belts import RadiationDataError

    name = args.spacecraft or scenario.spacecraft[0].name
    if scenario.gravity.central_body != "earth":  # before a run that would be for nothing
        print("ERROR: the radiation belt maps are of the Earth only", file=sys.stderr)
        return 1
    result = _run_or_saved(args, scenario)
    if isinstance(result, int):
        return result
    try:
        found = belts.trapped_radiation(result, scenario, name, solar=args.solar, field_choice=args.field)
    except (belts.TrappedRadiationError, RadiationDataError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return scenario, file_record, result, found


def cmd_radiation_belts(args: argparse.Namespace) -> int:
    """The trapped protons and electrons along a spacecraft's orbit
    (analyses.trapped_radiation): per energy the mean and the peak flux,
    the share of the time with flux, and the fluence of the run and of a
    year. Runs the scenario, or reads saved run ``--run``."""
    answer = _belts_of(args)
    if isinstance(answer, int):
        return answer
    from ..analyses import trapped_radiation as belts

    scenario, file_record, result, found = answer
    print(f"{found.spacecraft}: trapped radiation, mean altitude {found.mean_altitude_km:.0f} km")
    for belt in found.belts.values():
        print(f"{belt.particle}s ({belt.label}, {belt.field_name}):")
        _print_table(belts.SPECTRUM_HEADERS, belts.spectrum_rows(belt), left=0)
    for note in found.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        return _write_record(args, belts.record(found, scenario, result), file_record)
    return 0


def cmd_radiation_dose(args: argparse.Namespace) -> int:
    """The dose of the trapped protons and electrons behind an aluminium
    shield (analyses.radiation_dose), per thickness, for ``--years`` at the
    mean flux of the run."""
    from ..analyses import radiation_dose
    from ..engine.shielding_dose import GEOMETRIES, MATERIALS, ShieldingDoseError

    try:  # before a run that would be for nothing
        radiation_dose.checked_years(args.years)
        thickness = radiation_dose.checked_thickness(args.shield or radiation_dose.TABLE_THICKNESS_MM)
    except ShieldingDoseError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    answer = _belts_of(args)
    if isinstance(answer, int):
        return answer
    scenario, file_record, result, found = answer
    try:
        dose = radiation_dose.dose(found, args.material.replace("-", "_"), args.shape, args.years)
    except ShieldingDoseError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{dose.spacecraft}: dose of the trapped radiation in {dose.years:g} yr, in "
          f"{MATERIALS[dose.material].label.lower()}, {GEOMETRIES[dose.geometry][0].lower()} of aluminium")
    _print_table(radiation_dose.table_headers(dose), radiation_dose.table_rows(dose, thickness), left=0)
    for note in dose.notes:
        print(f"NOTE: {note}")
    if args.out is not None:
        return _write_record(args, radiation_dose.record(dose, found, scenario, result, thickness), file_record)
    return 0
