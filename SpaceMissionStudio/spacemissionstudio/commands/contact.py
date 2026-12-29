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
"""``contact``: a contact study of a scenario (``analyses.contact_study``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..schema import ScenarioValidationError, load_scenario
from .support import _print_table


def cmd_contact(args: argparse.Namespace) -> int:
    """Run one contact study of the scenario, or list them."""
    from ..analyses import contact_study

    try:
        scenario = load_scenario(args.scenario)
        if not scenario.contact_studies:
            raise contact_study.ContactError("the scenario has no contact study: add one in Scenario › Contact")
        if args.study is None and len(scenario.contact_studies) > 1:
            print("The scenario has these contact studies; choose one with --study NAME:")
            for study in scenario.contact_studies:
                print(f"  {study.name}")
            return 0
        result = contact_study.contact_study(scenario, args.study or scenario.contact_studies[0].name,
                                             Path(args.scenario).resolve().parent)
        print(f"Contact study {result.study.name}: {' and '.join(result.names)}, {len(result.t_s)} steps of "
              f"{result.step_s:.3g} s")
        _print_table(("What", "Value", "Unit"), contact_study.summary_rows(result))
        for note in [*result.notes, contact_study.LIMITS]:
            print(f"NOTE: {note}")
        if args.csv is not None:
            args.csv.write_text(contact_study.csv_text(result), encoding="utf-8")
            print(f"Wrote {args.csv}")
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed or built: {exc}", file=sys.stderr)
        return 1
    except (contact_study.ContactError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def add_contact_command(subparsers) -> None:
    """``contact``."""
    p_contact = subparsers.add_parser("contact", help="how two spacecraft touch at their ports, or how one touches "
                                      "ground: the force, the rebound and the capture")
    p_contact.add_argument("scenario", type=Path, help="scenario file with contact studies")
    p_contact.add_argument("--study", metavar="NAME", default=None,
                           help="which of its contact studies (without it: the only one, or their list)")
    p_contact.add_argument("--csv", type=Path, metavar="FILE.csv", default=None,
                           help="also write the course of every step as CSV")
    p_contact.set_defaults(func=cmd_contact)
