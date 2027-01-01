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

"""The spacecraft design commands: ``model``, ``check-design``, ``budgets``, ``model-analyses``,
``thermal``.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..schema import ScenarioValidationError, load_scenario
from .monte_carlo import _print_node_limits
from .support import _load_hashed, _save, _saved_runs, _write_record


def _export_model(derived, obj_path, gltf_path) -> bool:
    """``model --export-obj`` and ``--export-gltf``: write the drawn parts;
    False (and the reason on stderr) when there are none."""
    from ..model3d import model as model3d
    from ..model3d.mesh_files import write_gltf
    from ..model3d.obj_io import write_obj

    groups = model3d.obj_groups(derived)
    if not groups:
        print("ERROR: the model has no part that can be drawn", file=sys.stderr)
        return False
    if obj_path:
        path = write_obj(obj_path, groups)
        print(f"  wrote {path} and {path.with_suffix('.mtl').name} (body frame, metres, +z up)")
    if gltf_path:
        path = write_gltf(gltf_path, groups)
        print(f"  wrote {path} (glTF 2.0, metres, the body's +z as glTF's +y up)")
    return True


def _export_stk(sc, path, base_dir) -> bool:
    """``model --export-stk-gltf``: the model as glTF for STK (review slice
    S15, ``model3d.gltf_stk``); False (and the reason on stderr) when it
    has no part to draw."""
    from ..model3d.gltf_stk import write_stk_gltf

    try:
        written = write_stk_gltf(path, sc, base_dir)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return False
    print(f"  wrote {written} (glTF 2.0 for STK: {len(sc.model.joints)} joint(s) as articulations, mounted equipment "
          "as attach points)")
    return True


def _write_exports(args, sc, derived, base_dir) -> bool:
    """The files ``model`` was asked to write for one spacecraft (``--export-obj``,
    ``--export-gltf``, ``--export-stk-gltf``); False when one could not be written."""
    export_gltf = getattr(args, "export_gltf", None)
    export_stk = getattr(args, "export_stk_gltf", None)
    if (args.export_obj or export_gltf) and not _export_model(derived, args.export_obj, export_gltf):
        return False
    return not export_stk or _export_stk(sc, export_stk, base_dir)


def cmd_model(args: argparse.Namespace) -> int:
    """Report a spacecraft's 3D model: its parts, the mass properties and
    facets it gives, and whether the spacecraft's stored values match;
    optionally apply them to the file, or export the model as .obj."""
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    from ..model3d import model as model3d

    with_model = [sc for sc in scenario.spacecraft if sc.model is not None]
    if args.spacecraft:
        with_model = [sc for sc in with_model if sc.name == args.spacecraft]
        if not with_model:
            print(f"ERROR: no spacecraft {args.spacecraft!r} with a 3D model", file=sys.stderr)
            return 1
    if not with_model:
        print("No spacecraft in this scenario has a 3D model.")
        return 0
    export_gltf = getattr(args, "export_gltf", None)
    export_stk = getattr(args, "export_stk_gltf", None)
    if (args.export_obj or export_gltf or export_stk) and len(with_model) > 1:
        option = "--export-obj" if args.export_obj else "--export-gltf" if export_gltf else "--export-stk-gltf"
        print(f"ERROR: {option} writes one model; name it with --spacecraft", file=sys.stderr)
        return 1
    base_dir = args.scenario.resolve().parent
    orbit_only = scenario.simulation_mode == "orbit_only"
    failed = False
    for sc in with_model:
        derived = model3d.derive(sc.model, base_dir)
        parts = ", ".join(f"{p.name} ({p.shape}, {p.mass_kg:g} kg{'' if p.counts_toward_mass else ', not counted'})"
                          for p in sc.model.parts)
        print(f"{sc.name}: 3D model, {len(sc.model.parts)} part(s): {parts}")
        props = derived.mass_properties
        if props is not None:
            print(f"  mass properties ({sc.model.mass_properties_source}):")
            for line in model3d.principal_summary(props):
                print(f"    {line}")
        if derived.faces:
            areas = derived.projected_areas_m2()
            seen = ", ".join(f"{axis} {area:.3g}" for axis, area in areas.items())
            print(f"  facets: {len(derived.faces)}, {sum(f.area_m2 for f in derived.faces):.3g} m^2 in all; "
                  f"seen from {seen} m^2")
        for message in derived.errors:
            print(f"  ERROR: {message}")
            failed = True
        for message in derived.warnings:
            print(f"  WARNING: {message}")
        if args.apply:
            written = model3d.apply(sc, derived, orbit_only=orbit_only)
            print(f"  applied: {', '.join(written) if written else 'nothing (applying is switched off)'}")
        else:
            stale = model3d.stale_fields(sc, derived, orbit_only=orbit_only)
            print(f"  stored values: {'differ in ' + ', '.join(stale) if stale else 'match the model'}")
        if not _write_exports(args, sc, derived, base_dir):
            return 1
    if args.apply:
        try:
            scenario.validate()
        except ScenarioValidationError as exc:
            print(f"INVALID after applying, not saved: {exc}", file=sys.stderr)
            return 1
        _save(scenario, args.scenario, "model --apply")
        print(f"Saved {args.scenario}")
    return 1 if failed else 0


def cmd_check_design(args: argparse.Namespace) -> int:
    """The static design checks of a spacecraft's 3D model (fields of view,
    thrusters and plumes, mass budget, launcher envelope), their findings,
    and optionally the record and the tables (analyses.design_checks)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    from ..analyses import common, design_checks, records

    base_dir = args.scenario.resolve().parent
    try:
        sc = common.spacecraft(scenario, args.spacecraft)
        report = design_checks.design_checks(sc, samples=args.samples, base_dir=base_dir)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"{sc.name}: design checks{'' if sc.model is not None else ' (no 3D model: the mass budget only)'}")
    for row in report.fov.rows() if report.fov is not None else []:
        print(f"  field of view: {row['item']} ({row['configuration']}, {row['field_of_view_deg']:g} deg): "
              f"{row['blocked_percent']:.1f} % blocked +- {row['standard_error_percent']:.1f} %"
              + (f" by {row['blocking_parts']}" if row["blocking_parts"] else ""))
    if report.authority is not None:
        authority = report.authority
        print(f"  thrusters: {len(authority.columns)}, authority rank {authority.rank('bol')} of 6 "
              f"(beginning of life), {authority.rank('eol')} (end)")
        for row in authority.rows():
            torque = ", ".join(f"{v:.4g}" for v in row["torque_bol_n_m"])
            print(f"    {row['thruster']}: {row['thrust_n']:g} N, torque [{torque}] N*m, arm moves "
                  f"{1000.0 * row['arm_change_m']:.1f} mm to the end of life")
    for p in report.plumes:
        print(f"  plume: {p.thruster} ({p.half_angle_deg:g} deg): {100.0 * p.blocked_fraction:.1f} % of the cone "
              "meets " + (", ".join(p.by_part) if p.by_part else "nothing"))
    mass = report.mass
    print(f"  mass budget ({mass.policy}): basic dry {mass.basic_dry_kg:.2f} kg, growth {mass.growth_kg:.2f} kg, "
          f"system margin {mass.system_margin_kg:.2f} kg, propellant {mass.propellant_kg:.2f} kg, launch "
          f"{mass.launch_mass_kg:.2f} kg"
          + ("" if mass.mass_limit_kg is None else f" against {mass.mass_limit_kg:g} kg ({mass.limit_source})")
          + (f"; incomplete: {len(mass.unknown)} line(s) of unknown mass" if mass.unknown else ""))
    if report.launcher is not None:
        check = report.launcher
        print(f"  launcher ({check.envelope}, {check.configuration}): "
              + ("fits" if check.fits else f"{len(check.protrusions)} part(s) outside")
              + f"; faceting error up to {1000.0 * check.largest_faceting_error_m:.2f} mm. {check.out_of_scope}")
    findings = report.findings()
    for finding in findings:
        print(f"FINDING: {finding}")
    if args.explain:
        from ..engine.findings import explanation_lines

        for finding in findings:
            print(f"{finding}:")
            for line in explanation_lines(finding):
                print(f"  {line}")
    if not findings:
        print("No design finding.")
    record = None
    if args.out is not None or args.tables is not None:
        record = records.design_record(scenario, report)
        record["provenance"].update(file_record)
    if args.tables is not None:
        try:
            paths = records.write_tables(records.design_tables(report), args.tables, record)
        except OSError as exc:
            print(f"ERROR: could not write {args.tables}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote {len(paths)} table(s) to {args.tables}")
    if args.out is not None:
        return _write_record(args, record, {})
    return 0


def _watts(value, unit: str = "") -> str:
    """A power of the budgets command [W] (with ``unit`` after it), or
    "unknown"."""
    return "unknown" if value is None else f"{value:.6g}{unit}"


def _pointing_only_error(args: argparse.Namespace, batch_dir) -> str:
    """What is wrong with ``--run`` or ``--batch`` given without
    ``--pointing`` (both measure pointing errors), or ""."""
    if args.run is not None and not args.pointing:
        return "--run needs --pointing: it measures the pointing errors of a saved run"
    if batch_dir is not None and not args.pointing:
        return "--batch needs --pointing: it measures the pointing errors over a Monte Carlo batch"
    return ""


def _print_power_budget_csv(budget) -> None:
    """The power budget's totals per mode as CSV on standard output."""
    import csv

    rows = budget.mode_rows()
    names = list(rows[0]) if rows else ["mode", "duty_cycle"]
    writer = csv.DictWriter(sys.stdout, fieldnames=names, lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: ("" if v is None else v) for k, v in row.items()} for row in rows)


def _write_budget_report(scenario, spacecraft: str | None, paths: list) -> int:
    """The budget report into each of ``paths``: its ending gives the format."""
    from ..analyses import budget_report, common

    try:
        report = budget_report.build(scenario, spacecraft)
        for path in paths:
            print(f"wrote {budget_report.write(report, path)}")
    except (common.AnalysisError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:
        print(f"ERROR: a PDF needs PySide6 (pip install -e '.[gui]'); .csv and .md do not -- {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ERROR: cannot write the report: {exc}", file=sys.stderr)
        return 3
    return 0


def cmd_budgets(args: argparse.Namespace) -> int:
    """The static power budget of a spacecraft's ``budgets`` section per
    system mode (analyses.power_budget): the totals, each bus, the
    duty-cycle average and the findings; ``--csv`` prints the totals as CSV.
    ``--report`` writes every budget of every spacecraft (or of
    ``--spacecraft``) to a file instead (analyses.budget_report)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    if getattr(args, "report", None):
        return _write_budget_report(scenario, args.spacecraft, args.report)
    from ..analyses import common, power_budget

    try:
        sc = common.spacecraft(scenario, args.spacecraft)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if sc.budgets is None:
        print(f"ERROR: {sc.name} has no budgets section (idm-import --budgets makes one from an IDM-CIC model)",
              file=sys.stderr)
        return 1
    batch_dir = getattr(args, "batch", None)
    wrong = _pointing_only_error(args, batch_dir)
    if wrong:
        print(f"ERROR: {wrong}", file=sys.stderr)
        return 1
    if args.pointing:
        return _print_pointing_budget(sc, args.csv, args.run, args.store, batch_dir)
    budget = power_budget.power_budget(sc)
    if args.csv:
        _print_power_budget_csv(budget)
        return 0
    items = sum(1 for m in budget.modes[:1] for _ in m.rows)
    print(f"{sc.name}: power budget, {len(budget.modes)} system mode(s), {items} item(s) with power modes"
          + ("" if budget.complete else "; incomplete (unknown values below)"))
    header = ("Mode", "Duty [-]", "Load [W]", "With unit margins [W]", "With system margin [W]", "Source [W]",
              "Source with margins [W]", "Peak [W]", "Peak source with margins [W]")
    table = [header] + [(m.mode, "" if m.duty_cycle is None else f"{m.duty_cycle:g}", _watts(m.average.load_w),
                         _watts(m.average.unit_margined_w), _watts(m.average.system_margined_w),
                         _watts(m.average.source_w), _watts(m.average.source_margined_w), _watts(m.peak.load_w),
                         _watts(m.peak.source_margined_w)) for m in budget.modes]
    widths = [max(len(row[k]) for row in table) for k in range(len(header))]
    for row in table:
        print("  " + "  ".join(cell.ljust(w) if k == 0 else cell.rjust(w) for k, (cell, w) in
                               enumerate(zip(row, widths))))
    for m in budget.modes:
        for bus in m.buses:
            efficiency = "unknown" if bus.converter_efficiency is None else f"{bus.converter_efficiency:g}"
            print(f"  {m.mode}, bus {bus.bus} (efficiency {efficiency}): load {_watts(bus.average.load_w, ' W')}, "
                  f"with margins {_watts(bus.average.system_margined_w, ' W')}, at the source with margins "
                  f"{_watts(bus.average.source_margined_w, ' W')}")
    average = budget.duty_cycle_average()
    if average is not None:
        print(f"  duty-cycle average: load {_watts(average.load_w, ' W')}, at the source with margins "
              f"{_watts(average.source_margined_w, ' W')}")
    _print_budget_findings(budget.findings, args.explain)
    return 0


def _print_budget_findings(findings, explain: bool) -> None:
    """The findings of a power budget, with ``explain`` also their rules."""
    for finding in findings:
        print(f"FINDING: {finding}")
    if explain:
        from ..engine.findings import explanation_lines

        for finding in findings:
            print(f"{finding}:")
            for line in explanation_lines(finding):
                print(f"  {line}")


def _print_pointing_budget(sc, as_csv: bool, run: int | None = None, store=None, batch_dir=None) -> int:
    """The pointing error budget of ``sc``'s ``budgets.pointing`` section
    (engine.pointing_budget): per requirement the value at its probability,
    the margin and its status, then the contributors that enter it; with
    ``as_csv``, the same as CSV. Angles in arcsec. With ``run`` (a saved
    run's number in the run store ``store``), the indices measured from
    that run follow, beside the budget's values (PE-33). With ``batch_dir``
    (a Monte Carlo batch's folder), the indices over its runs follow
    (PEB-D, PE-42); a folder without a summary is an input error."""
    from ..engine import pointing_budget

    if sc.budgets.pointing is None:
        print(f"ERROR: {sc.name} has no pointing budget (budgets.pointing; the Budgets area's Pointing tab makes one)",
              file=sys.stderr)
        return 1
    measured = None
    if run is not None:
        from ..engine import run_store

        root, saved = _saved_runs(store)
        by_number = {entry.number: entry for entry in saved}
        if run not in by_number:
            print(f"ERROR: no saved run {run} in {root} ('spacemissionstudio runs' lists them)", file=sys.stderr)
            return 1
        try:
            result = run_store.load_result(root, by_number[run])
        except run_store.RunStoreError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        measured = pointing_budget.measured_indices(sc, result)
    over_batch = None
    if batch_dir is not None:
        from ..engine import monte_carlo_results

        try:
            over_batch = pointing_budget.batch_measured_indices(sc, monte_carlo_results.load(batch_dir))
        except monte_carlo_results.MonteCarloResultsError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    budget = pointing_budget.pointing_budget(sc)
    if as_csv:
        import csv

        rows = pointing_budget.csv_rows(budget)
        if measured is not None:
            rows += [()] + pointing_budget.measured_csv_rows(measured)
        if over_batch is not None:
            rows += [()] + pointing_budget.batch_csv_rows(over_batch)
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerows(["" if value is None else value for value in row] for row in rows)
        return 0
    for line in pointing_budget.report_lines(budget):
        print(line)
    if measured is not None:
        for line in pointing_budget.measured_lines(measured, f"run {run}"):
            print(line)
    if over_batch is not None:
        for line in pointing_budget.batch_lines(over_batch, str(batch_dir)):
            print(line)
    return 0


def cmd_wheel_jitter(args: argparse.Namespace) -> int:
    """The pointing jitter of a spacecraft's reaction wheel imbalance
    (engine.wheel_jitter): per wheel its speed, imbalance, torque and swing
    about each body axis; ``--run`` also measures it in a short Basilisk run
    (engine.wheel_jitter_run), ``--spectrum`` writes that run's spectrum."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    from ..analyses import common
    from ..engine import wheel_jitter

    try:
        sc = common.spacecraft(scenario, args.spacecraft)
    except common.AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    wheels = {a.name for a in sc.actuators if a.kind == "reaction_wheel"}
    if not wheels:
        print(f"ERROR: {sc.name} has no reaction wheel", file=sys.stderr)
        return 1
    speeds = {}
    for text in args.speed or []:
        name, _, value = text.rpartition("=")
        try:
            speeds[name] = float(value)
        except ValueError:
            name = ""
        if name not in wheels or not speeds.get(name):
            print(f"ERROR: --speed {text!r} must be WHEEL=RPM with a wheel of {sc.name} ({', '.join(sorted(wheels))}) "
                  "and a speed that is not zero", file=sys.stderr)
            return 1
    if (speeds or args.spectrum) and not args.run:
        print("ERROR: --speed and --spectrum need --run", file=sys.stderr)
        return 1
    for line in wheel_jitter.report_lines(sc):
        print(line)
    if not args.run:
        return 0
    from ..engine import wheel_jitter_run

    try:
        result = wheel_jitter_run.run(sc, speeds)
    except wheel_jitter_run.JitterRunError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for line in wheel_jitter_run.report_lines(result):
        print(line)
    if args.spectrum:
        import csv

        with open(args.spectrum, "w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(result.spectrum_rows())
        print(f"Wrote the spectrum to {args.spectrum}")
    return 0


def _print_rows(title: str, rows: list) -> None:
    if not rows:
        return
    print(f"  {title}:")
    for row in rows:
        print("    " + ", ".join(f"{k} {v:.4g}" if isinstance(v, float) else f"{k} {v}" for k, v in row.items()
                                if v is not None and v != ""))


def cmd_model_analyses(args: argparse.Namespace) -> int:
    """Run the scenario and report each spacecraft's model analyses
    (disturbance torques, blinding, antenna obstruction, array shading,
    exposure, brightness: analyses.run_analyses)."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    chosen = [sc for sc in scenario.spacecraft if sc.model_analyses is not None
              and (args.spacecraft is None or sc.name == args.spacecraft)]
    if not chosen:
        print("ERROR: no spacecraft " + (f"{args.spacecraft!r} " if args.spacecraft else "")
              + "with model_analyses set", file=sys.stderr)
        return 1
    if args.out is not None and len(chosen) > 1:
        print("ERROR: --out writes one spacecraft's record; name it with --spacecraft", file=sys.stderr)
        return 2
    try:
        from .. import api
        from ..analyses import records, run_analyses
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Running {scenario.name!r}...")
    try:
        result = api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    for sc in chosen:
        report = run_analyses.report(result, scenario, sc, args.scenario.resolve().parent)
        print(f"{sc.name}: model analyses")
        budget = report.disturbances
        if budget is not None:
            _print_rows("disturbance torques [N*m]", budget.rows())
            per_orbit = budget.required_momentum_n_m_s()
            print(f"    momentum: {budget.momentum_max_n_m_s:.4g} N*m*s largest over the run, per body axis "
                  f"{', '.join(f'{v:.4g}' for v in per_orbit)} N*m*s "
                  + ("per orbit" if budget.momentum_per_orbit_n_m_s is not None else "over the run"))
            _print_sizing(budget.sizing(args.wheel_margin / 100.0))
        for title, rows in (("blinding", report.blinding), ("antenna obstruction", report.obstruction),
                            ("array shading", report.shading), ("surface exposure", report.exposure),
                            ("brightness", report.brightness)):
            _print_rows(title, rows)
        for note in report.notes + (budget.notes if budget is not None else []):
            print(f"NOTE: {note}")
        for finding in report.findings():
            print(f"FINDING: {finding}")
        if args.tables is not None or args.out is not None:
            record = records.run_record(scenario, report, result)
            record["provenance"].update(file_record)
            if args.tables is not None:
                folder = args.tables / sc.name if len(chosen) > 1 else args.tables
                try:
                    paths = records.write_tables(report.tables(), folder, record)
                except OSError as exc:
                    print(f"ERROR: could not write {folder}: {exc}", file=sys.stderr)
                    return 3
                print(f"wrote {len(paths)} table(s) to {folder}")
            if args.out is not None:
                code = _write_record(args, record, {})
                if code:
                    return code
    return 0


def _print_sizing(sizing) -> None:
    """Print the actuator sizing (42 review I42-04), per body axis x, y, z."""
    def axes(values) -> str:
        return ", ".join(f"{float(v):.4g}" for v in values)

    span = "over the whole orbits" if sizing.whole_orbits else "over the run"
    print(f"    sizing {span}, per body axis: secular torque {axes(sizing.secular_torque_n_m)} N*m, cyclic momentum "
          f"{axes(sizing.cyclic_amplitude_n_m_s)} N*m*s, wheels need {axes(sizing.wheel_needed_n_m_s)} N*m*s "
          f"(margin {100.0 * sizing.margin:g} %)")
    dumps = sizing.time_between_dumps_s()
    if dumps is not None:
        print(f"    the wheels hold {axes(sizing.wheel_capacity_n_m_s)} N*m*s: time between dumps "
              + ", ".join("no secular torque" if v == float("inf") else f"{v / 3600.0:.4g} h" for v in dumps))
    needed = sizing.dipole_needed_a_m2()
    if needed is not None:
        print(f"    torque rods: {needed:.4g} A*m^2 cancel the secular torque at the weakest field, "
              f"{sizing.field_min_t:.4g} T")


def _print_thermal(name: str, done) -> None:
    """Print one spacecraft's thermal analysis: the environment, each case
    and the worst case per node over the cases."""
    env = done.prepared.environment
    print(f"{name}: thermal analysis, {env.central_body}, inclination {env.inclination_deg:.1f} deg "
          f"({env.band}), beta {env.beta_deg.min():.1f} to {env.beta_deg.max():.1f} deg, "
          f"period {env.period_s / 60:.1f} min")
    if done.prepared.beta_year is not None:
        print(f"  beta over the year after the epoch: {done.prepared.beta_year[0]:.1f} to "
              f"{done.prepared.beta_year[1]:.1f} deg")
    for case in done.cases:
        sol = case.solution
        start = (f"periodic after {sol.periodic.orbits} orbits ({sol.periodic.residual_k:.2g} K)"
                 if sol.periodic is not None else sol.start)
        print(f"  case {case.name}: {start}; energy balance {sol.energy_residual_j:.3g} J of "
              f"{sol.energy_throughput_j:.3g} J; step check {sol.step_check_k or 0.0:.3g} K")
        if case.flight.get("own_pass"):
            print(f"    flown on its own pass at {case.flight['epoch_utc']}, attitude "
                  f"{case.flight['attitude'] or 'as run'}, beta {case.flight['beta_min_deg']:.1f} to "
                  f"{case.flight['beta_max_deg']:.1f} deg")
        for node in case.summary:
            limits = "" if node.operating_c is None else \
                f"  operating {node.operating_c[0]:g} to {node.operating_c[1]:g} degC"
            print(f"    {node.name}: {node.min_c:.1f} to {node.max_c:.1f} degC{limits}")
        for heater in case.heaters:
            sized = "" if heater.sized_w is None else f", sized {heater.sized_w:.1f} W"
            print(f"    heater {heater.name}: duty {heater.duty:.0%}, {heater.energy_wh:.1f} W*h, "
                  f"orbit average {heater.orbit_average_w:.1f} W{sized}")
        for radiator in case.radiators:
            print(f"    radiator {radiator.node}: {radiator.area_m2:.3f} m^2 rejects {radiator.rejected_w:.1f} W "
                  "(orbit average)")
    worst = done.worst_cases()
    margin = worst[0].uncertainty_k if worst else 0.0
    print("  worst case over the cases" + (f", uncertainty margin {margin:g} K:" if margin else ":"))
    for item in worst:
        low, high = item.predicted_c
        print(f"    {item.name}: {item.min_c:.1f} degC ({item.cold_case}) to {item.max_c:.1f} degC "
              f"({item.hot_case})" + (f", predicted {low:.1f} to {high:.1f} degC" if margin else "")
              + f"; {item.status.replace('within', 'within limits').replace('none', 'no limits')}")


def _generate_thermal(args: argparse.Namespace, scenario, base_dir: Path) -> int:
    """``thermal --generate``: give each chosen spacecraft a thermal model
    built from its 3D model (always meshed, TM-09) and write the
    scenario."""
    from ..schema.scenario import scenario_text
    from ..thermal import generate

    chosen = [sc for sc in scenario.spacecraft if args.spacecraft is None or sc.name == args.spacecraft]
    made = 0
    for sc in chosen:
        if sc.model is None or (sc.thermal is not None and not args.replace):
            print(f"{sc.name}: " + ("has no 3D model" if sc.model is None else
                                     "has a thermal model already (--replace to overwrite)"))
            continue
        size = args.element_size if args.element_size is not None else "auto"
        try:
            built = generate.generate(sc, base_dir, element_size_m=size)
        except ValueError as exc:
            print(f"ERROR: {sc.name}: {exc}", file=sys.stderr)
            return 2
        sc.thermal = built.thermal
        made += 1
        print(f"{sc.name}: {len(built.thermal.nodes)} nodes, {len(built.thermal.conductors)} conductors")
        for note in built.notes:
            print(f"    {note}")
    if not made:
        print("ERROR: no thermal model was generated", file=sys.stderr)
        return 1
    try:
        scenario.validate()
        args.generate.write_text(scenario_text(scenario), encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"ERROR: could not write {args.generate}: {exc}", file=sys.stderr)
        return 3
    print(f"wrote {args.generate}")
    return 0


def cmd_thermal(args: argparse.Namespace) -> int:
    """The thermal analysis (thermal.analysis): with ``--generate``, write
    the scenario with a starting thermal model built from each chosen
    spacecraft's 3D model; otherwise run the scenario and solve each
    spacecraft's thermal cases on the run."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    base_dir = args.scenario.resolve().parent
    if args.generate is not None:
        return _generate_thermal(args, scenario, base_dir)
    chosen = [sc for sc in scenario.spacecraft if sc.thermal is not None
              and (args.spacecraft is None or sc.name == args.spacecraft)]
    if not chosen:
        print("ERROR: no spacecraft " + (f"{args.spacecraft!r} " if args.spacecraft else "")
              + "with a thermal model (make one with --generate OUT.json)", file=sys.stderr)
        return 1
    if args.out is not None and len(chosen) > 1:
        print("ERROR: --out writes one spacecraft's record; name it with --spacecraft", file=sys.stderr)
        return 2
    try:
        from .. import api
        from ..thermal import analysis as thermal_analysis
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    print(f"Running {scenario.name!r}...")
    try:
        result = api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3
    for sc in chosen:
        try:
            done = thermal_analysis.analyse(scenario, result, sc.name, base_dir, args.case or None,
                                            size_heaters=not args.no_sizing,
                                            progress=lambda text: print(f"  {text}..."))
        except thermal_analysis.ThermalAnalysisError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        _print_thermal(sc.name, done)
        for finding in done.findings():
            print(f"FINDING: {finding}")
        code = _thermal_studies(args, done, sc.name) or _thermal_outputs(args, sc.name, len(chosen) > 1, done,
                                                                         scenario, result, file_record)
        if code:
            return code
    return 0


def _thermal_outputs(args: argparse.Namespace, sc_name: str, several: bool, done, scenario, result,
                     file_record: dict) -> int:
    """``thermal --network / --tables / --out`` for one spacecraft's
    analysis ``done``: 0, or the exit code of a failed write."""
    from ..thermal import records

    if args.network is not None:
        from ..thermal import exchange

        folder = args.network / sc_name if several else args.network
        try:
            paths = [p for case in done.cases for p in exchange.write_network(case, folder, spacecraft=sc_name)]
        except OSError as exc:
            print(f"ERROR: could not write {folder}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote the thermal network of {len(done.cases)} case(s) as {len(paths)} file(s) to {folder}")
    if args.tables is None and args.out is None:
        return 0
    record = records.record(scenario, done, result)
    record["provenance"].update(file_record)
    if args.tables is not None:
        folder = args.tables / sc_name if several else args.tables
        try:
            paths = records.write_tables(done, folder, record)
            paths += records.write_plots(done, folder, record)
        except OSError as exc:
            print(f"ERROR: could not write {folder}: {exc}", file=sys.stderr)
            return 3
        print(f"wrote {len(paths)} file(s) to {folder}")
    return _write_record(args, record, {}) if args.out is not None else 0


def _goal_seek(args: argparse.Namespace, prepared, case) -> None:
    """``thermal --seek PATH=LOW,HIGH --goal NODE:QUANTITY=DEGC``
    (thermal.goal_seek, R12). Raises ValueError for a flag that does not
    read, ``sweeps.SweepError`` for a goal that cannot be sought."""
    from ..thermal import goal_seek

    path, _sep, bracket = args.seek.partition("=")
    goal, _sep, target = args.goal.partition("=")
    node, _sep, quantity = goal.rpartition(":")
    try:
        low, high = (float(v) for v in bracket.split(","))
        target_c = float(target)
    except ValueError as exc:
        raise ValueError("--seek takes PATH=LOW,HIGH and --goal NODE:max|min|mean=DEGC") from exc
    found = goal_seek.seek(prepared, case, path.strip(), node.strip(), quantity.strip(), target_c, low, high)
    state = "found" if found.converged else f"not converged in {len(found.solves)} solves; the closest"
    print(f"  goal seek in case {case.name}: {found.node} {found.quantity} {found.target_c:g} degC")
    for value, reached in found.solves:
        print(f"    {path.strip()} = {value:.6g}: {reached:.2f} degC")
    print(f"    {state}: {path.strip()} = {found.value:.6g} gives {found.achieved_c:.2f} degC "
          f"({found.error_k:+.2f} K)")


def _print_comparison(found, label: str) -> None:
    print(f"  {label}: RMS {found.rms_k:.2f} K over {found.count} samples")
    for row in found.rows:
        print(f"    {row.name} ({row.node}): mean {row.mean_k:+.2f} K, std {row.std_k:.2f} K, largest "
              f"{row.max_abs_k:.2f} K, RMS {row.rms_k:.2f} K, {row.count} samples")
    for note in found.left_out:
        print(f"    left out: {note}")


def _correlate(args: argparse.Namespace, prepared, case) -> None:
    """``thermal --measured CSV [--fit PATH=LOW,HIGH ...]``
    (thermal.correlation, R13). Raises ValueError (``CorrelationError``)
    for a file or flag that does not read."""
    from ..thermal import correlation, sweeps

    measured = correlation.read_measurements(args.measured)
    parameters = []
    for item in args.fit or []:
        path, _sep, bracket = item.partition("=")
        try:
            low, high = (float(v) for v in bracket.split(","))
        except ValueError as exc:
            raise ValueError("--fit takes PATH=LOW,HIGH") from exc
        parameters.append(correlation.FitParameter(path.strip(), low, high))
    if not parameters:
        solved = sweeps._solve(prepared, case, {})
        found = correlation.compare(solved, measured, sweeps._resolved(prepared, case))
        _print_comparison(found, f"case {case.name} against {measured.source}")
        return
    fitted = correlation.fit(prepared, case, measured, parameters)
    _print_comparison(fitted.before, f"case {case.name} against {measured.source}, before the fit")
    _print_comparison(fitted.after, "after the fit")
    state = "converged" if fitted.converged else f"not converged in {len(fitted.solves)} solves; the best"
    print(f"  fit {state} (proposed values, no file changed):")
    for parameter, start, value in zip(fitted.parameters, fitted.start, fitted.values):
        print(f"    {parameter.path}: {start:.6g} -> {value:.6g}")


def _sweeps_and_sensitivity(args: argparse.Namespace, prepared, case) -> None:
    """``thermal --sweep`` and ``--sensitivity``, printed (thermal.sweeps)."""
    from ..thermal import sweeps

    for item in args.sweep or []:
        path, _sep, text = item.partition("=")
        values = [float(v) for v in text.split(",") if v.strip()]
        print(f"  sweep of {path} in case {case.name}:")
        for point in sweeps.sweep(prepared, case, path, values):
            extremes = ", ".join(f"{n.name} {n.min_c:.1f} to {n.max_c:.1f}" for n in point.summary)
            print(f"    {point.value:g}: {extremes} degC")
    if args.sensitivity is not None:
        paths = [p for p in args.sensitivity.split(",") if p.strip()] or None
        rows, notes = sweeps.sensitivity(prepared, case, paths, args.relative)
        print(f"  sensitivity in case {case.name} (each parameter +-{args.relative:.0%}), largest first:")
        for row in rows:
            worst = max(row.changes, key=lambda n: max(abs(v) for v in row.changes[n]))
            d_min, d_max, _d_mean = row.changes[worst]
            print(f"    {row.path} = {row.value:g} +- {row.step:.3g}: up to {row.largest_k:.2f} K "
                  f"({worst}: min {d_min:+.2f} K, max {d_max:+.2f} K)")
        for note in notes:
            print(f"    left out: {note}")


def _thermal_studies(args: argparse.Namespace, done, sc_name: str) -> int:
    """``thermal --sweep / --sensitivity / --monte-carlo`` on the prepared
    fluxes of ``done`` (thermal.sweeps): nothing is rerun in Basilisk."""
    if (args.seek is None) != (args.goal is None):
        print("ERROR: --seek and --goal go together", file=sys.stderr)
        return 2
    if args.fit and args.measured is None:
        print("ERROR: --fit needs --measured", file=sys.stderr)
        return 2
    if not (args.sweep or args.sensitivity is not None or args.monte_carlo is not None or args.seek is not None
            or args.measured is not None):
        return 0
    from ..engine import monte_carlo_results
    from ..thermal import cases as thermal_cases
    from ..thermal import sweeps

    prepared = done.prepared
    cases = {c.name: c for c in thermal_cases.cases_of(prepared.spacecraft.thermal)}
    case_name = args.case[0] if args.case else "nominal" if "nominal" in cases else next(iter(cases), "")
    case = cases.get(case_name)
    if case is None:
        print(f"ERROR: {sc_name}: no thermal case named {case_name!r} (cases: {', '.join(cases)})", file=sys.stderr)
        return 1
    try:
        _sweeps_and_sensitivity(args, prepared, case)
        if args.seek is not None:
            _goal_seek(args, prepared, case)
        if args.measured is not None:
            _correlate(args, prepared, case)
        if args.monte_carlo is not None:
            config = prepared.spacecraft.thermal.monte_carlo
            if config is None:
                print(f"ERROR: {sc_name}: the thermal model has no monte_carlo section", file=sys.stderr)
                return 1
            batch = sweeps.monte_carlo(prepared, config, progress=lambda text: None)
            monte_carlo_results.save(batch, args.monte_carlo)
            for line in monte_carlo_results.summary_lines(batch):
                print(f"  {line}")
            _print_node_limits(batch)
            print(f"wrote the thermal Monte Carlo to {args.monte_carlo}")
    except (sweeps.SweepError, ValueError) as exc:
        print(f"ERROR: {sc_name}: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"ERROR: could not write {args.monte_carlo}: {exc}", file=sys.stderr)
        return 3
    return 0
