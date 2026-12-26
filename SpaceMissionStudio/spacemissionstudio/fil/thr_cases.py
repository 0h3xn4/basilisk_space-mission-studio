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
"""Test cases on the thrusters' bench (slice FIL-31): a case's profile
as the bench's commands, its criteria judged with ``fil.metrics``, and the
verdicts, as :mod:`.mtb_cases` does for the rods.

A ``thrust_max`` scale is the full thrust of the thruster that the
signal's index names (``impulse_Ns[1]``: thruster 1), or of the
strongest thruster for a signal without one or with an axis index
(``force_N[2]``); ``period`` is the device period in seconds, so an
on-time can follow the rate. The wheel's and the rods' scales have no
meaning here and are refused. A case with dispersions runs the Monte
Carlo of :mod:`.monte_carlo` on the thrusters' bench
(:class:`ThrustersBench`).
"""

from __future__ import annotations

import re
from pathlib import Path

from ..schema.firmware import THRUSTER_FAULT_KINDS, CaseConfig, ValveParameters
from .cases import CaseResult, judge_scaled, scaled_profile
from .thr_bench import ThrBenchSetup, Thrusters, run_thr_bench

_INDEX = re.compile(r"\[([0-9]+)\]$")
#: Series whose index is an axis of the body frame, not a thruster.
AXIS_SIGNALS = ("force_N", "torque_Nm")


def scale_of(name: str, signal: str, thrusters: Thrusters, rate_ns: int) -> float:
    """The limit a ``scale`` names for ``signal``; 1 for ""."""
    if name == "":
        return 1.0
    if name == "period":
        return rate_ns * 1e-9
    if name == "thrust_max":
        index = _INDEX.search(signal)
        if index is None or signal[:index.start()] in AXIS_SIGNALS:
            return max(thrusters.thrust_max_N)
        unit = int(index.group(1))
        if unit >= thrusters.count:
            raise ValueError(f"{signal} names thruster {unit}, but the spacecraft has {thrusters.count} thruster(s)")
        return thrusters.thrust_max_N[unit]
    raise ValueError(f"the thrusters have no {name.replace('_', ' ')}: a value scaled by it has no meaning")


def bench_setup(case: CaseConfig, program: Path, interface, thrusters: Thrusters, device: str, rate_ns: int,
                valve: ValveParameters, *, seed: int = 0, run_dir: Path | None = None, limits=None) -> ThrBenchSetup:
    """The bench run of ``case``. A case that counts dropped steps gets
    the device period as its deadline (as RW-11)."""
    from .guard import Limits

    deadline = rate_ns * 1e-9 if any(c.metric == "dropped_steps" for c in case.criteria) else None
    commands = scaled_profile(case, lambda segment: scale_of(segment.scale, segment.signal, thrusters, rate_ns))
    return ThrBenchSetup(program=Path(program), interface=interface, thrusters=thrusters, device=device,
                         rate_ns=int(rate_ns), duration_s=case.duration_s, valve=valve, commands=commands, seed=seed,
                         limits=limits or Limits(), run_dir=run_dir, deadline_s=deadline, faults=tuple(case.faults))


class ThrustersBench:
    """The thrusters' bench as the Monte Carlo's adapter (``fil.monte_carlo``)."""

    refused = "the thrusters' bench refused the case"

    def __init__(self, program, interface, thrusters: Thrusters, device: str, rate_ns: int):
        self.program, self.interface, self.thrusters, self.device = Path(program), interface, thrusters, device
        self.rate_ns = int(rate_ns)

    def setup(self, case, plant, seed: int, run_dir: Path | None, limits):
        return bench_setup(case, self.program, self.interface, self.thrusters, self.device, self.rate_ns, plant,
                           seed=seed, run_dir=run_dir, limits=limits)

    @staticmethod
    def run(setup):
        return run_thr_bench(setup)

    def judge(self, case, result, plant) -> list:
        return [judge_scaled(c, result.series, scale_of(c.scale, c.signal, self.thrusters, self.rate_ns))
                for c in case.criteria]


def run_thr_case(case: CaseConfig, program: Path, interface, thrusters: Thrusters, device: str, rate_ns: int,
                 valve: ValveParameters, *, seed: int = 0, run_dir: Path | None = None, reference: dict | None = None,
                 limits=None) -> CaseResult:
    """Runs ``case`` on the thrusters' bench and judges it; a case with
    dispersions or more than one run as its Monte Carlo."""
    if case.kind != "bench":
        return CaseResult(case, None, error="the thruster valves have bench cases only")
    wrong = [f.kind for f in case.faults if f.kind not in THRUSTER_FAULT_KINDS]
    if wrong:
        return CaseResult(case, None, error=f"{', '.join(wrong)} is not a fault of the thrusters "
                                            f"({', '.join(THRUSTER_FAULT_KINDS)})")
    try:
        scales = [scale_of(c.scale, c.signal, thrusters, rate_ns) for c in case.criteria]
        if case.runs > 1 or case.dispersions:
            from .monte_carlo import monte_carlo, summary_case

            return summary_case(monte_carlo(case, ThrustersBench(program, interface, thrusters, device, rate_ns),
                                            valve, seed=seed, run_dir=run_dir, limits=limits))
        setup = bench_setup(case, program, interface, thrusters, device, rate_ns, valve, seed=seed, run_dir=run_dir,
                            limits=limits)
    except ValueError as exc:
        return CaseResult(case, None, error=str(exc))
    result = run_thr_bench(setup)
    if not result.ok:
        return CaseResult(case, result, error=result.error)
    judged = [judge_scaled(c, result.series, scale, reference) for c, scale in zip(case.criteria, scales)]
    return CaseResult(case, result, judged)
