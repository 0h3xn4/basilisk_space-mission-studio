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

"""The scenario generators: ``generate-constellation``, ``generate-phasing-formation``,
``generate-roe-formation``.

Moved from ``cli.py``, which imports every command from here (audit CQ-08).
"""

from __future__ import annotations

import argparse
import math
import sys

from ..schema import ScenarioValidationError, load_scenario
from .support import _save


def cmd_generate_constellation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    if args.template_spacecraft is not None:
        template = next((sc for sc in scenario.spacecraft if sc.name == args.template_spacecraft), None)
        if template is None:
            print(f"ERROR: no spacecraft named {args.template_spacecraft!r} in {args.scenario} -- "
                  f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
            return 1
    elif len(scenario.spacecraft) == 1:
        template = scenario.spacecraft[0]
    else:
        print(f"ERROR: {args.scenario} has {len(scenario.spacecraft)} spacecraft -- pass "
              "--template-spacecraft NAME to say which one to clone into the constellation", file=sys.stderr)
        return 1

    from ..engine.constellation import WalkerConstellationRequest, generate_walker_constellation, simulated_j2

    # central_body always comes from the scenario itself, never an
    # independent flag -- see gui.constellation_dialog's docstring for why
    # a mismatch there would silently produce satellites at the wrong
    # altitude relative to whatever body actually gets simulated.
    request = WalkerConstellationRequest(
        total_satellites=args.total_satellites, num_planes=args.planes, phasing_factor=args.phasing_factor,
        altitude_km=args.altitude_km, inclination_deg=args.inclination_deg,
        central_body=scenario.gravity.central_body, eccentricity=args.eccentricity,
        arg_periapsis_deg=args.arg_periapsis_deg, pattern=args.pattern,
        raan_offset_deg=args.raan_offset_deg, name_prefix=args.name_prefix,
        phasing_keeping=args.phasing_keeping, phasing_control_law=args.phasing_control_law,
    )
    try:
        generated = generate_walker_constellation(
            request, template, j2=simulated_j2(scenario.gravity.central_body, scenario.gravity.central_body_degree))
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    scenario.spacecraft = (scenario.spacecraft + generated) if args.append else generated
    try:
        if not _save(scenario, args.out, "generate-constellation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    print(f"Generated {len(generated)} spacecraft ({args.planes} plane(s), {request.pattern} pattern) "
          f"from template {template.name!r}, wrote {len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
    if request.phasing_keeping:
        held = sum(1 for sc in generated if sc.phasing_keeping is not None)
        print(f"{held} of them hold their separation from their plane's first satellite "
              f"({request.phasing_control_law})")
    return 0


def cmd_generate_phasing_formation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    chief = next((sc for sc in scenario.spacecraft if sc.name == args.chief), None)
    if chief is None:
        print(f"ERROR: no spacecraft named {args.chief!r} in {args.scenario} -- "
              f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
        return 1
    if args.template_spacecraft is not None:
        template = next((sc for sc in scenario.spacecraft if sc.name == args.template_spacecraft), None)
        if template is None:
            print(f"ERROR: no spacecraft named {args.template_spacecraft!r} in {args.scenario} -- "
                  f"this scenario has: {[sc.name for sc in scenario.spacecraft]}", file=sys.stderr)
            return 1
    else:
        template = chief

    # engine.formation itself has no Basilisk import at module level (see
    # its own docstring) -- the real Basilisk import is lazy, INSIDE
    # generate_phasing_follower() below, so the ImportError this needs to
    # catch can only happen around that call, not this one.
    from ..engine.constellation import simulated_j2
    from ..engine.formation import PhasingFormationRequest, generate_phasing_follower

    request = PhasingFormationRequest(
        chief_name=chief.name, follower_name=args.follower_name,
        radial_km=args.radial_km, along_track_km=args.along_track_km, cross_track_km=args.cross_track_km,
        reconfiguration_interval_days=args.reconfiguration_interval_days,
        tolerance_fraction=args.tolerance_fraction, restore_tolerance_fraction=args.restore_tolerance_fraction,
        correction_window_days=args.correction_window_days, max_drift_days=args.max_drift_days,
        max_delta_semi_major_axis_km=args.max_delta_semi_major_axis_km,
        station_keeping_target_altitude_km=args.station_keeping_target_altitude_km,
        station_keeping_deadband_km=args.station_keeping_deadband_km,
        thrust_n=args.thrust_n, isp_s=args.isp_s, propellant_kg=args.propellant_kg,
        eclipse_sunlit_threshold=args.eclipse_sunlit_threshold,
        min_on_time_s=args.min_on_time_s,
        eccentricity_neutral_burns=args.eccentricity_neutral_burns,
        control_law=args.control_law,
    )
    try:
        follower = generate_phasing_follower(
            request, chief, template, scenario.gravity.central_body,
            j2=simulated_j2(scenario.gravity.central_body, scenario.gravity.central_body_degree))
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- generating a phasing formation needs a real "
              f"Basilisk build (it computes the follower's orbit via a real Hill-frame state-vector transform) "
              f"-- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    if follower.name in {sc.name for sc in scenario.spacecraft}:
        print(f"ERROR: a spacecraft named {follower.name!r} already exists in {args.scenario}", file=sys.stderr)
        return 1
    scenario.spacecraft = scenario.spacecraft + [follower]
    try:
        if not _save(scenario, args.out, "generate-phasing-formation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1

    print(f"Generated follower {follower.name!r} (target along-track separation "
          f"{follower.phasing_keeping.target_separation_km[0]:.3f} km from chief {chief.name!r}), wrote "
          f"{len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
    return 0


def _numbers(text: str, counts, what: str):
    try:
        values = [float(x) for x in text.split(",")]
    except ValueError:
        raise ValueError(f"{what} must be comma-separated numbers, got {text!r}") from None
    if len(values) not in counts:
        raise ValueError(f"{what} takes {' or '.join(str(c) for c in counts)} numbers, got {len(values)}")
    if not all(math.isfinite(x) for x in values):
        raise ValueError(f"{what} must be finite numbers, got {text!r}")
    return values


def cmd_generate_roe_formation(args: argparse.Namespace) -> int:
    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    names = [sc.name for sc in scenario.spacecraft]
    chief = next((sc for sc in scenario.spacecraft if sc.name == args.chief), None)
    template = next((sc for sc in scenario.spacecraft if sc.name == (args.template_spacecraft or args.chief)), None)
    if chief is None or template is None:
        missing = args.chief if chief is None else args.template_spacecraft
        print(f"ERROR: no spacecraft named {missing!r} in {args.scenario} -- this scenario has: {names}",
              file=sys.stderr)
        return 1
    if args.follower_name in names:
        print(f"ERROR: a spacecraft named {args.follower_name!r} already exists in {args.scenario}", file=sys.stderr)
        return 1
    from ..engine.roe import min_radial_normal_separation, safe_formation  # numpy only
    try:
        if args.roe is not None:
            roe_m = _numbers(args.roe, (6,), "--roe")
        else:
            along, radial, cross, *phase = _numbers(args.safe, (3, 4), "--safe")
            if radial < 0.0 or cross < 0.0:
                raise ValueError(f"--safe: the radial and cross-track sizes are half-sizes of the ellipse and "
                                 f"cannot be negative, got {radial:g} and {cross:g} m (the phase sets the direction)")
            roe_m = [round(float(x), 9) + 0.0  # cos(90 deg) as 0, not 6e-17; + 0.0 drops -0.0
                     for x in safe_formation(along, radial, cross, phase[0] if phase else 90.0, 1.0)]
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    try:
        from ..engine.roe_formation import generate_roe_follower
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- placing an ROE follower needs its mean/osculating "
              f"element mapping -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    try:
        follower = generate_roe_follower(chief, template, args.follower_name, roe_m, args.control_law)
        scenario.spacecraft = scenario.spacecraft + [follower]
        if not _save(scenario, args.out, "generate-roe-formation", source=args.scenario):
            return 1
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    margin = min_radial_normal_separation(roe_m, 1.0)  # [m] the ROE are in metres
    print(f"Generated follower {follower.name!r} at ROE {', '.join(f'{x:g}' for x in roe_m)} m from chief "
          f"{chief.name!r} ({args.control_law} law; closest radial/cross-track approach {margin:.1f} m), wrote "
          f"{len(scenario.spacecraft)}-spacecraft scenario to {args.out}")
    return 0
