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
"""The thruster valve interface, its valve plant, its bench on Basilisk's
``thrusterDynamicEffector`` and the cases THR-01 to THR-11 (slice FIL-31,
decisions TV-1 to TV-10)."""

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.fil import codegen
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.plants.valve import STUCK_CLOSED, STUCK_OPEN, ValveDrive, schedule
from spacemissionstudio.schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig, ValveParameters
from spacemissionstudio.schema.scenario import ActuatorConfig

THR = get("thruster_valve", 1)
_WINDOWS = sys.platform == "win32"
_RATE_NS = 100_000_000  # [ns] 10 Hz
_REFERENCE = Path(__file__).resolve().parent / "data" / "fil" / "thr_reference" / "thr_firmware.c"
_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"

# A naive valve driver: the driver open for just the on-time, no checks and no status.
_NAIVE = r"""
#include <string.h>
#include "fil_thruster_valve_v1.h"

static FilThrConfig cfg;

void fil_thr_init(void)
{
}

void fil_thr_reset(const FilThrConfig *config, const FilThrInputs *inputs)
{
    (void)inputs;
    cfg = *config;
}

void fil_thr_step(const FilThrInputs *inputs, FilThrOutputs *outputs, FilThrTelemetry *telemetry)
{
    uint32_t i;
    memset(outputs, 0, sizeof *outputs);
    memset(telemetry, 0, sizeof *telemetry);
    for (i = 0u; i < FIL_THR_THRUSTERS_MAX; ++i) {
        float on = i < cfg.num_thrusters ? inputs->on_time_cmd_s[i] : 0.0f;
        int fire = on > 0.0f && on < 1.0f;
        outputs->open_at_ns[i] = fire ? 0u : FIL_THR_NEVER;
        outputs->close_at_ns[i] = fire ? (uint32_t)(on * 1e9f) : FIL_THR_NEVER;
    }
}
"""


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    built = {}
    for name, text in (("reference", _REFERENCE.read_text(encoding="utf-8")), ("naive", _NAIVE)):
        root = Path(tempfile.mkdtemp(prefix="smst")) if _WINDOWS else tmp_path_factory.mktemp(name)
        source = root / "src"
        source.mkdir()
        (source / "fw.c").write_text(text, encoding="utf-8")
        options = FlagOptions(warnings="embedded", warnings_as_errors=True)
        result = build(device_spec(source, THR, ("fw.c",), options=options, device="thr1", rate_ns=_RATE_NS),
                       finding.selected, root / "builds")
        assert result.succeeded, result.error + "\n" + "\n".join(f.text for f in result.findings)
        built[name] = result.programs["fil_host"]
    return built


def _thruster(name: str, place: list, direction: list, thrust: float = 1.0) -> ActuatorConfig:
    return ActuatorConfig(kind="thruster", name=name, params={"r_B": place, "tHat_B": direction, "MaxThrust": thrust})


def _thrusters():
    from spacemissionstudio.fil.thr_bench import thrusters_of

    return thrusters_of([_thruster("a", [0.5, 0.0, 0.0], [0.0, 1.0, 0.0]), _thruster("b", [0.0, 0.5, 0.0], [2.0, 0.0, 0.0], 2.0),
                         _thruster("c", [0.0, 0.0, 0.5], [0.0, 0.0, -1.0])])


def _run(program: Path, case: CaseConfig, tmp_path: Path, valve: ValveParameters | None = None):
    from spacemissionstudio.fil.thr_cases import run_thr_case

    return run_thr_case(case, program, THR, _thrusters(), "thr1", _RATE_NS, valve or ValveParameters(),
                        run_dir=tmp_path / case.id)


def test_the_interface_has_the_signals_of_the_design_and_no_padding():
    """Design section 15.1 P2b: the on-time command and the valve state
    in; each valve's open and close times within the step out; the
    structs are free of padding and the header names the status bits."""
    assert (THR.size("config"), THR.size("inputs"), THR.size("outputs"), THR.size("telemetry")) == (72, 80, 68, 64)
    assert [s.name for s in THR.outputs] == ["open_at_ns", "close_at_ns", "status_flags"]
    assert [s.name for s in THR.inputs] == ["time_ns", "cmd_seq", "on_time_cmd_s", "valve_state", "bus_voltage_V"]
    header = codegen.header(THR)
    for macro in ("FIL_THR_NEVER 0xFFFFFFFFu", "FIL_THR_STATUS_VALVE_MISMATCH (1u << 3)", "FIL_THR_THRUSTERS_MAX 8u"):
        assert f"#define {macro}" in header
    assert "float on_time_cmd_s[8];" in header and "uint32_t valve_state[8];" in header


def test_the_valve_opens_and_shuts_after_its_delays():
    """The valve is open ``open_delay`` ticks after the driver's open
    edge and shut ``close_delay`` ticks after its close edge; each open
    edge is a cycle; the time to the close is known once the driver
    closes."""
    valve = ValveDrive(open_delay=10, close_delay=4)
    states = []
    for k in range(40):
        valve.tick(k, 2 <= k < 30, pull_in=True)
        states.append(valve.open)
        if k == 20:
            assert valve.on_ticks(k, horizon=100) == 80  # the driver is still open: to the horizon
        if k == 30:
            assert valve.on_ticks(k, horizon=100) == 4
    assert states.index(True) == 12 and states.index(False, 12) == 34 and valve.cycles == 1
    assert valve.on_ticks(39, horizon=100) == 0


def test_a_short_pulse_or_a_low_bus_does_not_open_the_valve():
    """A driver pulse shorter than the open delay moves the armature too
    little; a bus below the pull-in voltage cannot open it. Both still
    count a cycle."""
    short = ValveDrive(open_delay=10, close_delay=4)
    low = ValveDrive(open_delay=10, close_delay=4)
    for k in range(30):
        short.tick(k, 0 <= k < 8, pull_in=True)
        low.tick(k, 0 <= k < 25, pull_in=False)
        assert not short.open and not low.open
    assert (short.cycles, low.cycles) == (1, 1)


def test_a_stuck_valve_ignores_its_driver_and_follows_it_again_when_freed():
    """Stuck shut, the valve shuts at once; stuck open, it opens at once.
    Freed, it follows the driver with its delays."""
    valve = ValveDrive(open_delay=2, close_delay=3)
    for k in range(5):
        valve.tick(k, True, True)
    assert valve.open and valve.tick(5, True, True, STUCK_CLOSED) and not valve.open
    valve.tick(6, True, True)  # freed with the driver open: opens after the open delay
    valve.tick(7, True, True)
    assert not valve.open and valve.tick(8, True, True) and valve.open
    valve.tick(9, False, True, STUCK_OPEN)
    assert valve.open
    for k in range(10, 13):  # freed with the driver shut: shuts after the close delay
        valve.tick(k, False, True)
        assert valve.open
    valve.tick(13, False, True)
    assert not valve.open


def test_the_drivers_times_round_to_the_tick_and_never_is_no_edge():
    """Each edge rounds to the nearest tick; an open time at or past the
    step's end is no pulse; a close at or past it keeps the driver open
    to the end."""
    period, tick = 100_000_000, 500_000
    assert schedule(0, 52_400_000, period, tick) == (0, 105)
    assert schedule(1_000_000, 0xFFFFFFFF, period, tick) == (2, 200)
    assert schedule(0xFFFFFFFF, 0xFFFFFFFF, period, tick) == (200, 200)
    assert schedule(30_000_000, 30_000_000, period, tick) == (200, 200)


def test_the_thrusters_come_from_the_scenario_and_their_number_is_checked():
    """One to eight ``thruster`` actuators, each direction a unit vector;
    none or a ninth is refused."""
    from spacemissionstudio.fil.thr_bench import thrusters_of

    thrusters = _thrusters()
    assert thrusters.count == 3 and thrusters.directions[1] == (1.0, 0.0, 0.0)
    assert thrusters.thrust_max_N == (1.0, 2.0, 1.0)
    with pytest.raises(ValueError, match="1 to 8 thrusters, not 0"):
        thrusters_of([ActuatorConfig(kind="reaction_wheel", name="rw", params={})])
    with pytest.raises(ValueError, match="not 9"):
        thrusters_of([_thruster(str(i), [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]) for i in range(9)])


def test_a_thrust_scale_is_the_named_thrusters_and_the_others_are_refused():
    """``thrust_max`` is the full thrust of the thruster the index names,
    or of the strongest; ``period`` is the device period; the wheel's and
    the rods' scales have no meaning for the thrusters."""
    from spacemissionstudio.fil.thr_cases import scale_of

    thrusters = _thrusters()
    assert scale_of("thrust_max", "impulse_Ns[1]", thrusters, _RATE_NS) == 2.0
    assert scale_of("thrust_max", "force_N[0]", thrusters, _RATE_NS) == 2.0
    assert scale_of("period", "on_time_cmd_s[0]", thrusters, _RATE_NS) == pytest.approx(0.1)
    with pytest.raises(ValueError, match="names thruster 3, but the spacecraft has 3 thruster"):
        scale_of("thrust_max", "impulse_Ns[3]", thrusters, _RATE_NS)
    with pytest.raises(ValueError, match="have no dipole max"):
        scale_of("dipole_max", "impulse_Ns[0]", thrusters, _RATE_NS)


def test_the_reference_firmware_passes_every_standard_case(programs, tmp_path):
    """THR-01 to THR-11 pass with their default limits on the default
    valve (the reference firmware's promise)."""
    from spacemissionstudio.fil.library import standard_cases

    cases = standard_cases(THR, None)
    assert [c.id for c in cases] == [f"THR-{k:02d}" for k in range(1, 12)]
    for case in cases:
        result = _run(programs["reference"], case, tmp_path)
        # dropped_steps is judged on the host's timing (a deadline on a busy CI runner), as RW-11's is
        failed = [(c.criterion.metric, c.criterion.signal, c.value, c.limit, c.note) for c in result.criteria
                  if c.verdict != "passed" and c.criterion.metric != "dropped_steps"]
        assert result.error is None and failed == [], (case.id, result.error, failed)


def test_a_driver_that_opens_for_just_the_on_time_fails_the_cases_that_say_so(programs, tmp_path):
    """The naive driver makes 5 % too little impulse on 50 ms pulses
    (the open delay and the ramps), cycles its valve for pulses under the
    minimum and on a low bus, keeps firing on a lost command and never
    sees a stuck valve."""
    from spacemissionstudio.fil.library.thruster_valve import standard_cases

    cases = {c.id: c for c in standard_cases()}
    train = _run(programs["naive"], cases["THR-01"], tmp_path)
    assert train.criteria[0].verdict == "failed" and train.criteria[0].value == pytest.approx(5.0, abs=0.1)
    short = _run(programs["naive"], cases["THR-02"], tmp_path)
    assert [c.verdict for c in short.criteria] == ["failed", "no value"] and short.criteria[0].value == 10.0
    assert _run(programs["naive"], cases["THR-06"], tmp_path).criteria[0].verdict == "failed"
    assert [c.verdict for c in _run(programs["naive"], cases["THR-07"], tmp_path).criteria][:2] == ["no value", "failed"]
    for case_id in ("THR-09", "THR-10"):
        assert _run(programs["naive"], cases[case_id], tmp_path).criteria[0].verdict == "no value"


def test_the_impulse_force_and_torque_come_from_basilisks_thrust(programs, tmp_path):
    """Each thruster's impulse is what the reference firmware was asked
    to within 0.2 %; the force and torque on the hub
    are each thruster's mean thrust along its direction and about B."""
    from spacemissionstudio.fil.thr_bench import ThrBenchSetup, run_thr_bench

    def commands(t):
        return {"on_time_cmd_s[0]": 0.05 if 0.5 <= t < 1.0 else 0.0, "on_time_cmd_s[1]": 0.03 if t >= 0.8 else 0.0}

    thrusters = _thrusters()
    result = run_thr_bench(ThrBenchSetup(programs["reference"], THR, thrusters, "thr1", _RATE_NS, 2.0,
                                         commands=commands, run_dir=tmp_path / "run"))
    assert result.ok and result.steps == 20
    s = result.series
    assert s["impulse_cmd_total_Ns[0]"][-1] == pytest.approx(5 * 0.05)
    assert s["impulse_total_Ns[0]"][-1] == pytest.approx(5 * 0.05, rel=2e-3)
    assert s["impulse_total_Ns[1]"][-1] == pytest.approx(s["impulse_cmd_total_Ns[1]"][-1], rel=2e-3)
    mean = np.column_stack([s[f"impulse_Ns[{i}]"] / (thrusters.thrust_max_N[i] * 0.1) for i in range(3)])
    force = np.asarray(thrusters.thrust_max_N)[:, None] * np.asarray(thrusters.directions)
    assert np.allclose(np.column_stack([s[f"force_N[{i}]"] for i in range(3)]), mean @ force)
    torque = np.cross(np.asarray(thrusters.places_m), force)
    assert np.allclose(np.column_stack([s[f"torque_Nm[{i}]"] for i in range(3)]), mean @ torque)
    assert s["valve_cycles[0]"][-1] == 5 and np.nanmax(s["impulse_total_Ns[2]"]) == 0.0


def test_each_time_of_the_valve_reaches_the_firmware_the_valve_and_the_thrust(programs, tmp_path):
    """With values of their own: the firmware is told them, the valve shuts after its close delay, the thrust gains half the
    off ramp and loses half the on ramp, and a bus below the pull-in voltage opens no valve."""
    from spacemissionstudio.fil.thr_bench import ThrBenchSetup, _Basilisk, _config, run_thr_bench

    told = {"min_on_time_s": 0.015, "open_delay_s": 0.004, "close_delay_s": 0.003, "on_ramp_s": 0.006, "off_ramp_s": 0.001,
            "pull_in_voltage_V": 30.0}
    valve, thrusters = ValveParameters(**told), _thrusters()
    setup = ThrBenchSetup(programs["reference"], THR, thrusters, "thr1", _RATE_NS, 1.0, valve=valve,
                          commands=lambda t: {"on_time_cmd_s[0]": 0.05}, run_dir=tmp_path / "run")
    config = _config(setup, _RATE_NS, round(valve.tick_s * 1e9))
    assert {name: config[name] for name in told} == told
    drive = ValveDrive.of(valve, valve.tick_s)
    assert (drive.open_delay, drive.close_delay) == (8, 6)
    basilisk, tick_ns = _Basilisk(thrusters, valve, round(valve.tick_s * 1e9)), round(valve.tick_s * 1e9)
    basilisk.command([0.0] * 3, 0)
    basilisk.step_to(0)
    basilisk.command([100 * valve.tick_s, 0.0, 0.0], tick_ns)
    assert sum(basilisk.step_to(k * tick_ns)[0] for k in range(2, 200)) == pytest.approx(100.0 - 6.0 + 1.0, abs=0.6)
    result = run_thr_bench(setup)  # the bus has 28 V
    assert result.ok and result.series["impulse_total_Ns[0]"][-1] == 0.0


def test_every_pulse_of_the_same_length_gives_the_same_impulse():
    """Ten pulses of 100 ticks with ramps of 4 and 6 ticks each give the
    impulse of 101 ticks at full thrust, by Basilisk's output and by the
    hub's change of speed. Without the ramp's second point, some pulses
    lose up to 7 % (decision B213-8)."""
    from spacemissionstudio.fil.bench import HUB_MASS_KG
    from spacemissionstudio.fil.thr_bench import _Basilisk
    from spacemissionstudio.schema.firmware import ValveParameters

    valve, thrusters = ValveParameters(), _thrusters()
    tick_ns = round(valve.tick_s * 1e9)
    full_Ns = thrusters.thrust_max_N[0] * valve.tick_s  # [N*s] one tick at full thrust
    basilisk = _Basilisk(thrusters, valve, tick_ns)
    basilisk.command([0.0] * 3, 0)
    basilisk.step_to(0)
    told, given = [], []
    velocity = np.array(basilisk.hub.scStateOutMsg.read().v_BN_N)
    for pulse in range(10):
        factors = []
        for k in range(200 * pulse + 1, 200 * pulse + 201):
            if k == 200 * pulse + 10:
                basilisk.command([100 * valve.tick_s, 0.0, 0.0], k * tick_ns)
            factors.append(basilisk.step_to(k * tick_ns)[0])
        before, velocity = velocity, np.array(basilisk.hub.scStateOutMsg.read().v_BN_N)
        told.append(sum(factors))
        given.append(np.linalg.norm(velocity - before) * HUB_MASS_KG / full_Ns)
    assert told == pytest.approx([101.0] * 10, rel=1e-6)
    assert given == pytest.approx([101.0] * 10, rel=1e-4)


def test_a_case_with_another_devices_scale_or_fault_is_an_error_not_a_verdict(programs, tmp_path):
    """A limit scaled by a rod's dipole, and a fault of the rods, end the
    case with an error before the program starts."""
    criterion = CriterionConfig("max", "impulse_Ns[0]", "<=", 1.0, "[N*s]", scale="dipole_max")
    scaled = _run(programs["reference"], CaseConfig("X-1", "bench", 1.0, criteria=[criterion]), tmp_path)
    assert scaled.verdict == "error" and "no dipole max" in scaled.error
    faulted = CaseConfig("X-2", "bench", 1.0, criteria=[CriterionConfig("max", "status_flags", "<=", 0.0)],
                         faults=[BenchFault("coil_open")])
    assert "coil_open is not a fault of the thrusters" in _run(programs["reference"], faulted, tmp_path).error


def test_a_stuck_valves_switch_tells_the_truth_and_the_rows_count_its_steps(programs, tmp_path):
    """A valve stuck open reads open on its position switch while its
    driver is shut; a bit flip hits one on-time for one step; the report
    rows count the steps each fault acted."""
    from spacemissionstudio.fil.thr_bench import ThrBenchSetup, run_thr_bench

    faults = (BenchFault("valve_stuck_open", start_s=0.5, end_s=1.0, unit=2),
              BenchFault("bit_flip", start_s=0.2, signal="on_time_cmd_s[1]", bit=31))
    result = run_thr_bench(ThrBenchSetup(programs["reference"], THR, _thrusters(), "thr1", _RATE_NS, 1.5,
                                         commands=lambda t: {"on_time_cmd_s[1]": 0.02}, run_dir=tmp_path / "run",
                                         faults=faults))
    assert result.ok
    s = result.series
    assert s["valve_state[2]"].tolist() == [0.0] * 6 + [1.0] * 5 + [0.0] * 4  # read at each step's start
    assert s["time_s"][np.flatnonzero(s["on_time_cmd_s[1]"] < 0.0)].tolist() == pytest.approx([0.2])
    assert s["impulse_total_Ns[2]"][-1] > 0.4 and [row["steps_applied"] for row in result.faults] == [5, 1]
    assert result.faults[0]["unit"] == 2


def test_a_dispersed_thruster_case_runs_its_monte_carlo(programs, tmp_path):
    """A case with a spread open delay runs each draw through the shared
    Monte Carlo: the reference firmware reads the delay from its
    configuration, so every run passes."""
    from spacemissionstudio.schema.firmware import DispersionSpec

    case = CaseConfig("D-1", "bench", 2.0, runs=4, seed=3,
                      profile=[SegmentConfig("on_time_cmd_s[0]", "hold", start_s=0.5, end_s=1.5, value=0.4,
                                             scale="period")],
                      dispersions=[DispersionSpec("open_delay_s", "uniform", bounds=[0.003, 0.008])],
                      criteria=[CriterionConfig("steady_state_error", "impulse_total_Ns[0]", "<=", 2.0, "[%]",
                                                options={"percent": 1})])
    result = _run(programs["reference"], case, tmp_path)
    mc = result.monte_carlo
    assert result.verdict == "passed" and len(mc.runs) == 4 and mc.passed_runs == 4 and mc.findings == []
    assert len({round(d["open_delay_s"], 9) for d in mc.draws}) == 4


# ---- the project, the wizard's choice and the command line (no compiler needed for the first four) ---------------

def _thr_data(prefix: str = "11", **project) -> dict:
    data = json.loads(next(_TEMPLATES.glob(f"{prefix}_*.json")).read_text(encoding="utf-8"))
    sc = next(s for s in data["spacecraft"] if any(a["kind"] == "thruster" for a in s["actuators"]))
    entry = {"id": "thr-fw", "name": "Valve driver", "interface": {"kind": "thruster_valve", "version": 1},
             "spacecraft": sc["name"], "source": {"folder": "fw"}}
    entry.update(project)
    data["firmware"] = {"version": 1, "projects": [entry]}
    return data


def _nine_thrusters() -> dict:
    data = _thr_data()
    actuators = data["spacecraft"][0]["actuators"]
    actuators.append({**actuators[-1], "name": "thr-9"})
    return data


def _check(data: dict):
    from spacemissionstudio.schema.scenario import parse_scenario_text

    scenario = parse_scenario_text(json.dumps(data), "test")
    scenario.validate()
    return scenario


def _case(**values) -> list:
    return [{"id": "C", "kind": "bench", "duration_s": 1.0, **values, "criteria": [
        {"metric": "max", "signal": "status_flags", "comparator": "<=", "limit": 0.0}]}]


def test_a_thruster_project_is_checked_against_the_spacecraft_and_the_valve():
    """A thruster valve project drives all of its spacecraft's 1 to 8
    thrusters: it names no devices, its plant holds valve values, the
    period is a whole number of ticks, and its cases run on the bench."""
    from spacemissionstudio.schema.base import ScenarioValidationError

    project = _check(_thr_data(plant={"open_delay_s": 0.004})).firmware.projects[0]
    assert project.devices_on(None) == ["thrusters"] and project.plant_parameters().open_delay_s == 0.004
    assert project.group().unit == "thruster"
    refused = [
        (_thr_data(devices=["thr-1"]), "drives all the thrusters: no devices"),
        (_thr_data(plant={"coil_resistance_ohm": 40.0}), "plant.coil_resistance_ohm is not a plant parameter"),
        (_thr_data(plant={"tick_s": 0.0}), "tick_s must be 1 us to 10 ms"),
        (_thr_data(rate_hz=3.0), "must be a whole number of plant.tick_s"),
        (_nine_thrusters(), "1 to 8 thrusters; spacecraft 'sat-1' has 9"),
        (_thr_data(cases=[{**_case()[0], "kind": "closed_loop"}]), "thruster valve firmware has bench cases only"),
        (_thr_data(cases=_case(faults=[{"kind": "seized"}])), "is not a fault of thruster_valve"),
        (_thr_data(cases=_case(faults=[{"kind": "valve_stuck_open", "unit": 8}])), "unit must be 0 to 7"),
    ]
    for data, reason in refused:
        with pytest.raises(ScenarioValidationError, match=re.escape(reason)):
            _check(data)
    stuck = _check(_thr_data(cases=_case(faults=[{"kind": "valve_stuck_closed", "unit": 7}])))
    assert stuck.firmware.projects[0].cases[0].faults[0].unit == 7


def test_the_saved_form_leaves_out_the_valves_defaults():
    """Plant values equal to the valve's defaults are not written; the
    others are (as for the coil and the drive)."""
    from spacemissionstudio.schema.scenario import scenario_text

    text = scenario_text(_check(_thr_data(plant={"open_delay_s": 0.005, "bus_voltage_V": 24.0})))
    assert '"bus_voltage_V": 24.0' in text and '"open_delay_s"' not in text


def test_the_wizard_offers_the_thrusters_and_names_their_project():
    """A spacecraft with eight thrusters gets the thruster valve choice;
    its new project is checked as the scenario checks it."""
    from spacemissionstudio.fil import starter

    scenario = _check(_thr_data())
    scenario.firmware = None
    found = [c for c in starter.choices(scenario) if c.kind == "thruster_valve"]
    assert [c.label for c in found] == ["sat-1: Thruster valves, version 1, 8 thrusters"]
    _, project = starter.new_project(scenario, None, found[0], Path("fw"))
    assert project.id == "sat-1-thrusters" and project.devices == []
    files = starter.starter_files(found[0])
    assert "fil_thruster_valve_v1.h" in files and "fil_thruster_valve_stub.c" in files


def test_fil_test_runs_the_thruster_cases_and_writes_their_evidence(programs, tmp_path, monkeypatch, capsys):
    """``fil test`` on a thruster valve project builds the firmware for
    the thrusters, runs two standard cases on template 11's eight
    thrusters and writes the report with the thrusters and their plots."""
    from spacemissionstudio import cli

    root = Path(tempfile.mkdtemp(prefix="smsr")) if _WINDOWS else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    (tmp_path / "fw").mkdir()
    (tmp_path / "fw" / "thr_firmware.c").write_text(_REFERENCE.read_text(encoding="utf-8"), encoding="utf-8")
    scenario = tmp_path / "thrusters.json"
    scenario.write_text(json.dumps(_thr_data()), encoding="utf-8")
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--case", "THR-01", "--case", "THR-03", "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built thr-fw for thrusters" in out and "THR-03   PASSED" in out
    report = json.loads((out_dir / "fil_report.json").read_text(encoding="utf-8"))
    case = report["cases"][1]
    assert case["thrusters"]["thrust_max_N"] == [1.0] * 8 and "wheel" not in case
    assert case["limits_applied"]["thruster 0 open all step"] >= 9
    page = (out_dir / "fil_report.html").read_text(encoding="utf-8")
    assert "Thruster 0: impulse asked and given" in page and "Thruster 1:" not in page
    assert "Torque on the hub, z" in page
