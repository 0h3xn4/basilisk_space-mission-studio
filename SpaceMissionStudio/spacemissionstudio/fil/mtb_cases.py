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
scales have no meaning here and are refused. A case with dispersions runs
the Monte Carlo of :mod:`.monte_carlo` on the rods' bench
(:class:`RodsBench`).
"""

from __future__ import annotations

import re
from pathlib import Path

from ..schema.firmware import ROD_FAULT_KINDS, CaseConfig, CoilParameters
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
                         limits=limits or Limits(), run_dir=run_dir, deadline_s=deadline, faults=tuple(case.faults))


class RodsBench:
    """The rods' bench as the Monte Carlo's adapter (``fil.monte_carlo``)."""

    refused = "the rods' bench refused the case"

    def __init__(self, program, interface, rods: Rods, device: str, rate_ns: int):
        self.program, self.interface, self.rods, self.device = Path(program), interface, rods, device
        self.rate_ns = int(rate_ns)

    def setup(self, case, plant, seed: int, run_dir: Path | None, limits):
        return bench_setup(case, self.program, self.interface, self.rods, self.device, self.rate_ns, plant, seed=seed,
                           run_dir=run_dir, limits=limits)

    @staticmethod
    def run(setup):
        return run_mtb_bench(setup)

    def judge(self, case, result, plant) -> list:
        return [judge_scaled(c, result.series, scale_of(c.scale, c.signal, self.rods, plant)) for c in case.criteria]


def run_mtb_case(case: CaseConfig, program: Path, interface, rods: Rods, device: str, rate_ns: int,
                 coil: CoilParameters, *, seed: int = 0, run_dir: Path | None = None, reference: dict | None = None,
                 limits=None) -> CaseResult:
    """Runs ``case`` on the magnetorquer bench and judges it; a case with
    dispersions or more than one run as its Monte Carlo."""
    if case.kind != "bench":
        return CaseResult(case, None, error="the magnetorquer has bench cases only")
    wrong = [f.kind for f in case.faults if f.kind not in ROD_FAULT_KINDS]
    if wrong:
        return CaseResult(case, None, error=f"{', '.join(wrong)} is not a fault of the rods ({', '.join(ROD_FAULT_KINDS)})")
    if case.runs > 1 or case.dispersions:
        from .monte_carlo import monte_carlo, summary_case

        try:
            for criterion in case.criteria:  # a wrong scale is an error before any run
                scale_of(criterion.scale, criterion.signal, rods, coil)
            return summary_case(monte_carlo(case, RodsBench(program, interface, rods, device, rate_ns), coil,
                                            seed=seed, run_dir=run_dir, limits=limits))
        except ValueError as exc:
            return CaseResult(case, None, error=str(exc))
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
