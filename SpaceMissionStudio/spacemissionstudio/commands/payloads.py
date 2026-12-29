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
"""``payloads``: what the payloads of a scenario give (``payloads.design``, ``payloads.over_run``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyses import _run_or_saved
from .support import _load_hashed, _print_table


#: payloads.pass_on.PARTS, which the command line does not load until it is used
PARTS = ("instrument", "heat", "detector")


def cmd_payloads(args: argparse.Namespace) -> int:
    """Print each payload's design case; with ``--along-run`` or a saved
    run ``--run``, also what one payload saw along the run."""
    from ..payloads import design, over_run
    from ..schema import payloads as schema

    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    if args.pass_on and args.out is None:
        print("ERROR: --pass-on needs --out, the scenario file to write", file=sys.stderr)
        return 1
    try:
        names = [item.name for item in schema.of(scenario)]
        if not names:
            raise design.PayloadError("the scenario has no payload: add one in Scenario › Payloads")
        if args.payload is not None and args.payload not in names:
            raise design.PayloadError(f"the scenario has no payload {args.payload!r}, only {', '.join(names)}")
        for name in names if args.payload is None else [args.payload]:
            _print_case(design.design_case(scenario, name))
        if args.along_run or args.run is not None:
            payload = scenario.payloads.payload(args.payload or names[0])
            carriers = [sc.name for sc in payload.carriers(scenario)]
            if not carriers:
                raise design.PayloadError(f"no spacecraft carries {payload.name}")
            result = _run_or_saved(args, scenario)
            if isinstance(result, int):
                return result
            found = over_run.payload_over_run(result, scenario, payload.name, args.spacecraft or carriers[0])
            _print_values(f"{found.payload} on {found.spacecraft} along the run", over_run.summary(found))
            _print_numbers(found.payload, found.table)
            for note in found.notes:
                print(f"NOTE: {note}")
            if args.csv is not None:
                args.csv.write_text(over_run.csv_text(found), encoding="utf-8")
                print(f"Wrote {args.csv}")
        if args.pass_on:
            _pass_on(scenario, args, args.payload or names[0])
    except (design.PayloadError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def _pass_on(scenario, args: argparse.Namespace, name: str) -> None:
    """``--pass-on``: write the scenario with the payload's values in the parts asked for."""
    from ..payloads import design, pass_on

    carriers = [sc.name for sc in scenario.payloads.payload(name).carriers(scenario)]
    if not carriers:
        raise design.PayloadError(f"no spacecraft carries {name}")
    spacecraft = args.spacecraft or carriers[0]
    changed = pass_on.pass_on(scenario, name, spacecraft, args.pass_on, args.node)
    changed.validate()
    changed.save(args.out)
    for state in pass_on.states(changed, name, spacecraft):
        if state.part in args.pass_on:
            print(f"{spacecraft}: {state.part} {name}: {state.has}")
    print(f"Wrote {args.out}")


def _print_values(title: str, values: list) -> None:
    from ..payloads.design import number_text

    _print_table((title, "Value", "Unit"), [(value.label, number_text(value.value), value.unit) for value in values])
    print()


def _print_numbers(title: str, table) -> None:
    """The ``design.Table`` of a payload, if it has one."""
    from ..payloads.design import number_text

    if table is not None:
        heads = [f"{label} [{unit}]" if unit else label for label, unit, _help in table.heads]
        _print_table((title, *heads), [(name, *(number_text(value) for value in row))
                                       for name, row in zip(table.names, table.rows)])
        print()


def _print_case(case) -> None:
    _print_values(f"{case.payload}, design case", case.values)
    _print_numbers(case.payload, case.table)
    for note in case.notes:
        print(f"NOTE: {note}")


def add_payloads_command(subparsers) -> None:
    """``payloads``."""
    p_pay = subparsers.add_parser("payloads", help="what the payloads of a scenario give: resolution, swath, signal, data "
                                  "and power, in their design case and along a run")
    p_pay.add_argument("scenario", type=Path, help="scenario file")
    p_pay.add_argument("--payload", default=None, metavar="NAME", help="only this payload")
    p_pay.add_argument("--along-run", action="store_true", help="also run the scenario, and give what the payload (the "
                       "first one without --payload) sees along it")
    p_pay.add_argument("--run", type=int, default=None, help="the same, from saved run N instead of a new run")
    p_pay.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_pay.add_argument("--spacecraft", default=None, metavar="NAME", help="the carrier along the run (default: the "
                       "payload's first), and with --pass-on")
    p_pay.add_argument("--csv", type=Path, metavar="FILE.csv", default=None,
                       help="also write what it sees at every time of the run")
    p_pay.add_argument("--pass-on", nargs="+", choices=PARTS, default=None, metavar="PART", help="write a scenario in which "
                       "the carrier has the payload's values, for the next run: instrument (the data and the power), heat "
                       "(in the thermal model), detector (of the operations planner)")
    p_pay.add_argument("--node", default="", metavar="NAME", help="with --pass-on heat: the thermal node that takes the "
                       "heat (default: the one that has it)")
    p_pay.add_argument("--out", type=Path, default=None, metavar="FILE.json", help="with --pass-on: the scenario file to "
                       "write")
    p_pay.set_defaults(func=cmd_payloads)
