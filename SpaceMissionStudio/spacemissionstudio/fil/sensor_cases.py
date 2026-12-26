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
"""Test cases on the sensor bench (slice FIL-32): a case's profile as the
bench's truth and inputs, its criteria judged with ``fil.metrics``, and
the verdicts, as :mod:`.thr_cases` does for the thrusters.

The one scale is ``period``, the device period in seconds; the
actuators' scales have no meaning here and are refused. A case with
dispersions runs the Monte Carlo of :mod:`.monte_carlo` on the sensor
bench (:class:`SensorsBench`).
"""

from __future__ import annotations

from pathlib import Path

from ..schema.firmware import SENSOR_FAULT_KINDS, CaseConfig
from .cases import CaseResult, judge_scaled, scaled_profile
from .sensor_bench import SensorBenchSetup, SensorSet, run_sensor_bench


def scale_of(name: str, rate_ns: int) -> float:
    """The limit a ``scale`` names; 1 for ""."""
    if name == "":
        return 1.0
    if name == "period":
        return rate_ns * 1e-9
    raise ValueError(f"the sensors have no {name.replace('_', ' ')}: a value scaled by it has no meaning")


def bench_setup(case: CaseConfig, program: Path, interface, sensors: SensorSet, device: str, rate_ns: int,
                parameters, *, seed: int = 0, run_dir: Path | None = None, limits=None) -> SensorBenchSetup:
    """The bench run of ``case``. A case that counts dropped steps gets
    the device period as its deadline (as RW-11)."""
    from .guard import Limits

    deadline = rate_ns * 1e-9 if any(c.metric == "dropped_steps" for c in case.criteria) else None
    commands = scaled_profile(case, lambda segment: scale_of(segment.scale, rate_ns))
    return SensorBenchSetup(program=Path(program), interface=interface, sensors=sensors, device=device,
                            rate_ns=int(rate_ns), duration_s=case.duration_s, parameters=parameters, commands=commands,
                            seed=seed, limits=limits or Limits(), run_dir=run_dir, deadline_s=deadline,
                            faults=tuple(case.faults))


class SensorsBench:
    """The sensor bench as the Monte Carlo's adapter (``fil.monte_carlo``)."""

    refused = "the sensor bench refused the case"

    def __init__(self, program, interface, sensors: SensorSet, device: str, rate_ns: int):
        self.program, self.interface, self.sensors, self.device = Path(program), interface, sensors, device
        self.rate_ns = int(rate_ns)

    def setup(self, case, plant, seed: int, run_dir: Path | None, limits):
        return bench_setup(case, self.program, self.interface, self.sensors, self.device, self.rate_ns, plant,
                           seed=seed, run_dir=run_dir, limits=limits)

    @staticmethod
    def run(setup):
        return run_sensor_bench(setup)

    def judge(self, case, result, plant) -> list:
        return [judge_scaled(c, result.series, scale_of(c.scale, self.rate_ns)) for c in case.criteria]


def run_sensor_case(case: CaseConfig, program: Path, interface, sensors: SensorSet, device: str, rate_ns: int,
                    parameters, *, seed: int = 0, run_dir: Path | None = None, reference: dict | None = None,
                    limits=None) -> CaseResult:
    """Runs ``case`` on the sensor bench and judges it; a case with
    dispersions or more than one run as its Monte Carlo."""
    if case.kind != "bench":
        return CaseResult(case, None, error="the sensors have bench cases only")
    wrong = [f.kind for f in case.faults if f.kind not in SENSOR_FAULT_KINDS]
    if wrong:
        return CaseResult(case, None, error=f"{', '.join(wrong)} is not a fault of the sensors "
                                            f"({', '.join(SENSOR_FAULT_KINDS)})")
    try:
        scales = [scale_of(c.scale, rate_ns) for c in case.criteria]
        if case.runs > 1 or case.dispersions:
            from .monte_carlo import monte_carlo, summary_case

            return summary_case(monte_carlo(case, SensorsBench(program, interface, sensors, device, rate_ns),
                                            parameters, seed=seed, run_dir=run_dir, limits=limits))
        setup = bench_setup(case, program, interface, sensors, device, rate_ns, parameters, seed=seed,
                            run_dir=run_dir, limits=limits)
    except ValueError as exc:
        return CaseResult(case, None, error=str(exc))
    result = run_sensor_bench(setup)
    if not result.ok:
        return CaseResult(case, result, error=result.error)
    judged = [judge_scaled(c, result.series, scale, reference) for c, scale in zip(case.criteria, scales)]
    return CaseResult(case, result, judged)
