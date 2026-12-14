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

"""``plan``: mission operations planning from the command line.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import sys

from .support import _load_hashed


def _plan_scenario(args: argparse.Namespace):
    """The scenario of a ``plan`` command, with its overrides; or an exit
    status."""
    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    if scenario.operations is None:
        print("ERROR: the scenario has no 'operations' section to plan from", file=sys.stderr)
        return 1
    if getattr(args, "geometry", None):
        scenario.operations.geometry.source = args.geometry
    if getattr(args, "seed", None) is not None:
        scenario.operations.scheduler.seed = args.seed
    if getattr(args, "iterations", None) is not None:
        scenario.operations.scheduler.improvement_iterations = args.iterations
    return scenario, file_record


def _plan_result(args, scenario):
    """A full run first when ``--from-run`` asks for it (the geometry then
    comes from it), else None; or an exit status."""
    if not getattr(args, "from_run", False):
        return None
    from .. import api

    print(f"Running {scenario.name!r} for its geometry...")
    try:
        return api.run(scenario)
    except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
        print(f"ERROR: run failed: {exc}", file=sys.stderr)
        return 3


def cmd_plan(args: argparse.Namespace) -> int:
    """Mission operations planning (operations/): opportunities, a plan,
    the plan flown and verified, its products."""
    loaded = _plan_scenario(args)
    if isinstance(loaded, int):
        return loaded
    scenario, file_record = loaded
    try:
        from ..operations import analysis, exports
        from ..operations.plan import Plan
    except ImportError as exc:  # pragma: no cover - depends on the install
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    result = _plan_result(args, scenario)
    if isinstance(result, int):
        return result
    try:
        planning = analysis.prepare(scenario, result)
    except analysis.PlanningError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- the planning propagation is a run
        print(f"ERROR: the planning geometry could not be built: {exc}", file=sys.stderr)
        return 3
    base = planning.timebase
    found = planning.opportunities
    if args.action == "opportunities":
        print(f"{scenario.name}: geometry {planning.geometry.source}, {len(planning.geometry.time_s)} samples every "
              f"{planning.geometry.step_s:g} s ({planning.seconds['geometry']:.2f} s)")
        for target in scenario.operations.targets:
            windows = found.windows_of(target.name)
            best = min((w.min_off_nadir_deg for w in windows), default=None)
            print(f"  target {target.name}: {len(windows)} window(s)"
                  + (f", best off-nadir {best:.1f} deg" if best is not None else ""))
        for item in found.passes:
            print(f"  pass {item.station} {item.spacecraft}: AOS {base.text(item.aos_s)}, {item.duration_s / 60:.1f} "
                  f"min, max elevation {item.max_elevation_deg:.1f} deg")
        if args.csv is not None:
            plan = Plan(scenario.epoch_utc, float(planning.geometry.time_s[0]), float(planning.geometry.time_s[-1]))
            plan.provenance = analysis.provenance(planning)
            try:
                path = exports.write_passes_csv(args.csv / "passes.csv", plan, found, base)
                rows = [[w.target, w.spacecraft, base.text(w.start_s), base.text(w.end_s),
                         f"{w.end_s - w.start_s:.1f}", f"{w.min_off_nadir_deg:.3f}",
                         f"{w.at(w.best_s, 'sun_elevation_deg'):.3f}"] for w in found.windows]
                exports._write_csv(args.csv / "windows.csv", ["target", "spacecraft", "start_utc", "end_utc",
                                                               "duration_s", "min_off_nadir_deg",
                                                               "sun_elevation_deg"], rows,
                                   exports.record(plan, "target windows") | file_record)
            except OSError as exc:
                print(f"ERROR: could not write {args.csv}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote {path.parent}")
        return 0
    if args.action == "schedule":
        plan = analysis.schedule(planning)
        plan.provenance.update(file_record)
        _print_plan(plan)
        return _write_plan_outputs(args, planning, plan, None)
    try:
        plan = Plan.load(args.plan)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: cannot read the plan {args.plan}: {exc}", file=sys.stderr)
        return 1
    planning.plan = plan
    if args.action == "export":
        return _write_plan_outputs(args, planning, plan, None)
    if args.action == "replan":
        from ..operations import whatif

        try:
            moment = args.from_utc
            replanned = whatif.replan(scenario, plan, moment, planning=planning)
        except (ValueError, KeyError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        new = replanned.plan
        new.provenance.update(file_record)
        print(f"replanned from {new.provenance['replanned_from_utc']} with "
              f"{len(scenario.operations.what_if)} what-if event(s); kept {len(new.provenance['kept'])} activities")
        _print_plan(new)
        return _write_plan_outputs(args, replanned, new, None)
    if args.action == "robustness":
        from ..engine import monte_carlo_results
        from ..operations import robustness

        settings = {"lost_pass_probability": args.lost_pass_probability, "margin_sigma_db": args.margin_sigma_db,
                    "slew_spread": args.slew_spread, "replan": args.replan}
        if args.soc_range:
            settings["soc_range"] = tuple(args.soc_range)
        draws = robustness.run(planning, plan, args.runs, args.seed, **settings)
        batch = robustness.to_batch(planning, plan, draws, args.seed, settings)
        for line in monte_carlo_results.summary_lines(batch):
            print(line)
        acquisitions = [d.acquisitions for d in draws]
        print(f"acquisitions per draw: {min(acquisitions)} to {max(acquisitions)}, mean "
              f"{sum(acquisitions) / len(acquisitions):.2f}; lowest state of charge "
              f"{100 * min(d.min_soc for d in draws):.1f} %")
        if args.out is not None:
            try:
                monte_carlo_results.save(batch, args.out)
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote the batch to {args.out} (the Monte Carlo view opens it)")
        return 0
    if args.action == "compare":
        from ..operations import robustness

        try:
            other = Plan.load(args.other)
        except (OSError, ValueError, TypeError) as exc:
            print(f"ERROR: cannot read the plan {args.other}: {exc}", file=sys.stderr)
            return 1
        compared = robustness.compare(plan, other)
        print(f"score: {compared['score']['a']} against {compared['score']['b']}")
        for row in compared["spacecraft"]:
            a, b = row["a"], row["b"]
            print(f"{row['spacecraft']}: activities {a['activities']} / {b['activities']}, acquisitions "
                  f"{a['acquisitions']} / {b['acquisitions']}, contact {a['contact_s'] / 60:.1f} / "
                  f"{b['contact_s'] / 60:.1f} min")
        for row in compared["only_in_a"]:
            print(f"only in the first: {row['request']} ({row['spacecraft']})")
        for row in compared["only_in_b"]:
            print(f"only in the second: {row['request']} ({row['spacecraft']})")
        if args.out is not None:
            import json as _json

            try:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(_json.dumps(compared, indent=1, default=str) + "\n", encoding="utf-8")
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
            print(f"wrote {args.out}")
        return 0
    if args.action == "verify":
        from ..operations import verify

        print(f"Flying the plan ({len(plan.activities)} activities)...")
        try:
            flown = analysis.fly(scenario, plan)
        except Exception as exc:  # noqa: BLE001 -- report ANY run failure with a specific message
            print(f"ERROR: run failed: {exc}", file=sys.stderr)
            return 3
        checked = verify.check(scenario, plan, flown)
        for line in checked.markdown():
            print(line)
        for flag in checked.flags:
            print(f"FLAG: {flag}")
        code = _write_plan_outputs(args, planning, plan, checked)
        if code:
            return code
        if args.out is not None:
            try:
                verify.write_csv(args.out / "verification.csv", checked, plan.provenance | file_record)
            except OSError as exc:
                print(f"ERROR: could not write {args.out}: {exc}", file=sys.stderr)
                return 3
        return 1 if checked.flags and args.strict else 0
    return 2  # pragma: no cover - argparse limits the actions


def _print_plan(plan) -> None:
    for name, resources in plan.resources.items():
        mine = plan.of(name)
        print(f"{name}: {len(mine)} activities, lowest state of charge {100 * resources['min_soc']:.1f} %, most "
              f"memory {resources['max_memory_bit'] / 1e9:.3f} Gbit, lost {resources['lost_bit'] / 1e9:.3f} Gbit")
    for activity in plan.activities:
        print(f"  {activity.id} {activity.spacecraft} {activity.type} {activity.start_utc} "
              f"{activity.duration_s:.0f} s {activity.target or activity.station}")
    for item in plan.unscheduled:
        print(f"NOT SCHEDULED: {item.request} ({item.spacecraft}, priority {item.priority}): {item.text}")
    print(f"score ({plan.score.get('objective')}): {plan.score.get('value')}")


def _write_plan_outputs(args, planning, plan, verification) -> int:
    from ..operations import exports

    try:
        if getattr(args, "plan_out", None) is not None:
            plan.save(args.plan_out)
            print(f"wrote {args.plan_out}")
        if args.out is not None:
            paths = exports.write_all(args.out, planning, plan, verification)
            print(f"wrote {len(paths)} file(s) to {args.out}")
    except OSError as exc:
        print(f"ERROR: could not write: {exc}", file=sys.stderr)
        return 3
    return 0
