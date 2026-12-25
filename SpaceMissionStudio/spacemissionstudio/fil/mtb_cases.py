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
"""Test cases on the magnetorquer bench (slice FIL-30): a case's profile
as the bench's commands, its criteria judged with ``fil.metrics``, and the
verdicts, as :mod:`.cases` does for the wheel.

A ``dipole_max`` scale is the largest dipole of the rod that the signal's
index names (``dipole_cmd_Am2[1]``: rod 1), or of the largest rod for a
signal without one or with an axis index (``torque_Nm[2]``); ``current_max`` is the driver's limit. The wheel's
scales have no meaning here and are refused. Faults and dispersed runs are
the wheel bench's for now: a case with them is an error.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..schema.firmware import CaseConfig, CoilParameters
from .cases import CaseResult, judge_scaled, scaled_profile
from .mtb_bench import MtbBenchSetup, Rods, run_mtb_bench

_INDEX = re.compile(r"\[([0-9]+)\]$")
#: Series whose index is an axis of the body frame, not a rod.
AXIS_SIGNALS = ("torque_Nm", "field_meas_T")


def scale_of(name: str, signal: str, rods: Rods, coil: CoilParameters) -> float:
    """The limit a ``scale`` names for ``signal``; 1 for ""."""
    if name == "":
        return 1.0
    if name == "current_max":
        return coil.current_max_A
    if name == "dipole_max":
        index = _INDEX.search(signal)
        if index is None or signal[:index.start()] in AXIS_SIGNALS:
            return max(rods.dipole_max_Am2)
        rod = int(index.group(1))
        if rod >= rods.count:
            raise ValueError(f"{signal} names rod {rod}, but the spacecraft has {rods.count} rod(s)")
        return rods.dipole_max_Am2[rod]
    raise ValueError(f"the magnetorquer has no {name.replace('_', ' ')}: a value scaled by it has no meaning")


def bench_setup(case: CaseConfig, program: Path, interface, rods: Rods, device: str, rate_ns: int,
                coil: CoilParameters, *, seed: int = 0, run_dir: Path | None = None, limits=None) -> MtbBenchSetup:
    """The bench run of ``case``. A case that counts dropped steps gets
    the device period as its deadline (as RW-11)."""
    from .guard import Limits

    deadline = rate_ns * 1e-9 if any(c.metric == "dropped_steps" for c in case.criteria) else None
    commands = scaled_profile(case, lambda segment: scale_of(segment.scale, segment.signal, rods, coil))
    return MtbBenchSetup(program=Path(program), interface=interface, rods=rods, device=device, rate_ns=int(rate_ns),
                         duration_s=case.duration_s, coil=coil, commands=commands, seed=seed,
                         limits=limits or Limits(), run_dir=run_dir, deadline_s=deadline)


def run_mtb_case(case: CaseConfig, program: Path, interface, rods: Rods, device: str, rate_ns: int,
                 coil: CoilParameters, *, seed: int = 0, run_dir: Path | None = None, reference: dict | None = None,
                 limits=None) -> CaseResult:
    """Runs ``case`` on the magnetorquer bench and judges it."""
    if case.kind != "bench":
        return CaseResult(case, None, error="the magnetorquer has bench cases only")
    if case.faults or case.dispersions:
        return CaseResult(case, None, error="faults and dispersed runs are on the wheel bench only, for now")
    try:
        setup = bench_setup(case, program, interface, rods, device, rate_ns, coil, seed=seed, run_dir=run_dir,
                            limits=limits)
        scales = [scale_of(c.scale, c.signal, rods, coil) for c in case.criteria]
    except ValueError as exc:
        return CaseResult(case, None, error=str(exc))
    result = run_mtb_bench(setup)
    if not result.ok:
        return CaseResult(case, result, error=result.error)
    judged = [judge_scaled(c, result.series, scale, reference) for c, scale in zip(case.criteria, scales)]
    return CaseResult(case, result, judged)
