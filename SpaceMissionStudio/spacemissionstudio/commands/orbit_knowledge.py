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
"""``orbit-knowledge``: how well the orbit of a run can be known with the tracking given
(``analyses.orbit_knowledge``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyses import _run_or_saved
from .support import _finite_float_arg, _load_hashed, _print_table

_DAY_S = 86400.0  # [s]
_OFF = "none"


def _noise_arg(text: str) -> float | None:
    """A noise, or "none": not measured."""
    return None if text.lower() == _OFF else _finite_float_arg(text)


def cmd_orbit_knowledge(args: argparse.Namespace) -> int:
    """Run the scenario, or read saved run ``--run``, and print how well the
    orbit is known at the end of each part of it."""
    from ..analyses import orbit_knowledge as ok

    loaded = _load_hashed(args.scenario)
    if isinstance(loaded, int):
        return loaded
    scenario, _file_record = loaded
    stations = None if args.stations is None else tuple(args.stations)
    tracking = ok.Tracking(stations, args.range_m, args.range_bias_m, args.range_rate_m_s, args.angle_deg, args.gnss_m,
                           args.interval_s, args.until_day * _DAY_S if args.until_day is not None else None)
    model = ok.Model(args.start_position_m, args.start_velocity_m_s, args.drag_pct, args.acceleration_m_s2)
    try:
        ok.check(scenario, tracking, model)  # before a run that would be for nothing
        result = _run_or_saved(args, scenario)
        if isinstance(result, int):
            return result
        found = ok.knowledge(result, scenario, args.spacecraft or scenario.spacecraft[0].name, tracking, model)
        print(ok.summary(found))
        _print_table(("Measurements", ""), [(source.name, ok.count_text(source)) for source in found.sources], left=1)
        print(f"\n{ok.SIGMAS:g} standard deviations at the end of each part, and the largest in it")
        _print_table(ok.HEADERS, ok.rows(found), left=0)
        for note in [*found.notes, ok.LIMITS]:
            print(f"NOTE: {note}")
        if args.csv is not None:
            args.csv.write_text(ok.csv_text(found), encoding="utf-8")
            print(f"Wrote {args.csv}")
    except (ok.OrbitKnowledgeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


def add_orbit_knowledge_command(subparsers) -> None:
    """``orbit-knowledge``."""
    from ..analyses.orbit_knowledge import Model, Tracking

    tracking, model = Tracking(), Model()
    p_ok = subparsers.add_parser("orbit-knowledge", help="how well the orbit of a run can be known with ground stations "
                                 "or a GNSS receiver, and how fast it is lost without them")
    p_ok.add_argument("scenario", type=Path, help="scenario file")
    p_ok.add_argument("--run", type=int, default=None, help="read saved run N instead of running the scenario")
    p_ok.add_argument("--store", type=Path, default=None, help="the run store's folder (default: the app's)")
    p_ok.add_argument("--spacecraft", help="spacecraft name (default: the first)")
    p_ok.add_argument("--stations", nargs="*", default=None,
                      help="the ground stations that track (default: all; with no name: none)")
    for flag, default, what in (("--range-m", tracking.range_m, "range"),
                                ("--range-rate-m-s", tracking.range_rate_m_s, "range rate"),
                                ("--angle-deg", tracking.angle_deg, "two antenna angles"),
                                ("--gnss-m", tracking.gnss_m, "position on each axis, by a GNSS receiver")):
        p_ok.add_argument(flag, type=_noise_arg, default=default,
                          help=f"noise (1 sigma) of the {what}, or 'none' (default: "
                          f"{_OFF if default is None else format(default, 'g')})")
    for flag, default, what in (
            ("--range-bias-m", tracking.range_bias_m, "constant error of each station's range, estimated too"),
            ("--interval-s", tracking.interval_s, "time between two measurements"),
            ("--start-position-m", model.position_m, "error of the position on each axis at the start"),
            ("--start-velocity-m-s", model.velocity_m_s, "error of the velocity on each axis at the start"),
            ("--drag-pct", model.drag_pct, "error of the drag, in percent"),
            ("--acceleration-m-s2", model.acceleration_m_s2, "unmodelled acceleration on each axis")):
        p_ok.add_argument(flag, type=_finite_float_arg, default=default, help=f"{what} (default: {default:g})")
    p_ok.add_argument("--until-day", type=_finite_float_arg, default=None,
                      help="the last measurement, days after the run's epoch; then a prediction (default: the end)")
    p_ok.add_argument("--csv", type=Path, metavar="FILE.csv", default=None,
                      help="also write one standard deviation at each step")
    p_ok.set_defaults(func=cmd_orbit_knowledge)
