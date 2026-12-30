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
"""Tests for spacemissionstudio.engine.monte_carlo.run_monte_carlo(). Needs a
Basilisk build to import (Basilisk.utilities.MonteCarlo.* at module level);
see tests/conftest.py for the auto-skip behavior in this development
sandbox, which does not have one.
"""

import math
import os

import pytest

from spacemissionstudio.schema import GravityConfig, MonteCarloConfig, OrbitIC, Scenario, SpacecraftConfig
from spacemissionstudio.schema.command import Command
from spacemissionstudio.schema.scenario import (ConstantThrustConfig, DispersionConfig, ScenarioValidationError,
                                               StationKeepingConfig)

pytestmark = pytest.mark.requires_basilisk


def _scenario(**spacecraft_overrides):
    return Scenario(
        name="mc test scenario",
        epoch_utc="2030-01-01T00:00:00",
        gravity=GravityConfig(central_body="earth", central_body_degree=0),
        spacecraft=[SpacecraftConfig(
            name="sat-1", dry_mass_kg=100.0,
            orbit=OrbitIC(type="cartesian", position_km=[7000.0, 0.0, 0.0], velocity_km_s=[0.0, 7.5, 0.0]),
            **spacecraft_overrides,
        )],
        monte_carlo=MonteCarloConfig(enabled=True, num_runs=1),
    )


def test_run_monte_carlo_reports_a_clean_error_when_archive_dir_is_a_file(tmp_path):
    """Regression test for an audit finding: archive_dir.mkdir(...) used to
    sit outside run_monte_carlo()'s own try/except (which only wrapped
    controller.executeSimulations()), so pointing --archive-dir at a path
    that already exists as a plain file raised a bare FileExistsError
    instead of this module's usual MonteCarloError.
    """
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, run_monte_carlo

    archive_dir = tmp_path / "already_a_file"
    archive_dir.write_text("not a directory")

    with pytest.raises(MonteCarloError, match="could not create Monte Carlo archive directory"):
        run_monte_carlo(_scenario(), MonteCarloConfig(enabled=True, num_runs=1), archive_dir)


def test_propellant_offset_kg_sums_station_keeping_and_constant_thrust():
    """The propellant added to the dry mass is station keeping's plus constant
    thrust's."""
    from spacemissionstudio.engine.monte_carlo import _propellant_offset_kg

    sc = SpacecraftConfig(
        name="s", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0], velocity_km_s=[0, 7.5, 0]),
        station_keeping=StationKeepingConfig(
            target_altitude_km=500, deadband_km=1, thrust_n=0.1, isp_s=200, propellant_kg=10.0),
        constant_thrust=ConstantThrustConfig(propellant_kg=2.0),
    )
    assert _propellant_offset_kg(sc) == 12.0


def test_propellant_offset_kg_is_zero_with_neither_configured():
    """Without either, no propellant is added."""
    from spacemissionstudio.engine.monte_carlo import _propellant_offset_kg

    sc = SpacecraftConfig(name="s", orbit=OrbitIC(type="cartesian", position_km=[7000, 0, 0],
                                                    velocity_km_s=[0, 7.5, 0]))
    assert _propellant_offset_kg(sc) == 0.0


def test_dry_mass_dispersion_adds_propellant_offset_on_top():
    """Regression test for an audit finding: Basilisk's dispersion classes
    write their generated value ABSOLUTELY to hub.mHub, with no way to add
    anything on top -- but hub.mHub is dry_mass_kg + propellant for a
    spacecraft with station_keeping/constant_thrust configured (see
    service.py's own initial_mass_kg computation), not just dry_mass_kg.
    A plain dispersion on "dry_mass_kg" would therefore silently disperse
    the TOTAL mass under that name instead of just the dry mass.
    """
    from spacemissionstudio.engine.monte_carlo import _build_dispersion

    scenario = _scenario(station_keeping=StationKeepingConfig(
        target_altitude_km=500, deadband_km=1, thrust_n=0.1, isp_s=200, propellant_kg=10.0))
    dispersion = DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform", bounds=[90.0, 110.0])

    disp = _build_dispersion(dispersion, scenario)
    for _ in range(50):
        value = disp.generate(sim=None)
        assert 100.0 <= value <= 120.0  # [90, 110] dry-mass bounds + 10 kg propellant offset


def test_dry_mass_dispersion_with_no_propellant_is_unshifted():
    """Without propellant, a uniform dry-mass dispersion stays within its
    bounds."""
    from spacemissionstudio.engine.monte_carlo import _build_dispersion

    scenario = _scenario()  # no station_keeping/constant_thrust
    dispersion = DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform", bounds=[90.0, 110.0])

    disp = _build_dispersion(dispersion, scenario)
    for _ in range(50):
        value = disp.generate(sim=None)
        assert 90.0 <= value <= 110.0


def test_dry_mass_normal_dispersion_adds_propellant_offset_on_top():
    """A normal dry-mass dispersion adds the 5 kg of propellant to its mean."""
    from spacemissionstudio.engine.monte_carlo import _build_dispersion

    scenario = _scenario(constant_thrust=ConstantThrustConfig(propellant_kg=5.0))
    dispersion = DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="normal",
                                   mean=100.0, std_deviation=0.001)

    disp = _build_dispersion(dispersion, scenario)
    value = disp.generate(sim=None)
    assert value == pytest.approx(105.0, abs=0.1)  # mean 100 + 5 kg propellant offset


def test_build_dispersion_unknown_spacecraft_raises_clear_error():
    """A dispersion on a spacecraft the scenario does not have is refused,
    naming it."""
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, _build_dispersion

    scenario = _scenario()
    dispersion = DispersionConfig(spacecraft="does-not-exist", quantity="dry_mass_kg", kind="uniform",
                                   bounds=[90.0, 110.0])

    with pytest.raises(MonteCarloError, match="does-not-exist"):
        _build_dispersion(dispersion, scenario)


# -- The orbit, inertia, body-rate and coefficient dispersions -----------------

_TEMPLATE_07 = "07_attitude_pointing_with_adcs_hardware.json"


def _template_07_with(dispersions, num_runs=3, duration_s=120.0):
    """Template 07 (full attitude, sphere drag and SRP), shortened. Its 3D
    model's facets are left off (decision MDL-2), so that the drag and SRP
    coefficients can be dispersed."""
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates" / _TEMPLATE_07
    data = json.loads(path.read_text(encoding="utf-8"))
    name = data["spacecraft"][0]["name"]
    data["spacecraft"][0].update(facets=[])
    data["spacecraft"][0]["model"]["apply_facets"] = False
    data["sim_settings"]["duration_days"] = duration_s / 86400.0
    data["monte_carlo"].update(enabled=True, num_runs=num_runs,
                               dispersions=[dict(d, spacecraft=name) for d in dispersions])
    scenario = Scenario.from_dict(data)
    scenario.validate()
    return scenario


def _draw(dispersion, scenario):
    """One draw of ``dispersion``, as the Controller makes it: {path: value}."""
    import ast

    from spacemissionstudio.engine.monte_carlo import _build_dispersion, _create_sim

    sim = _create_sim(scenario)
    disp = _build_dispersion(dispersion, scenario)
    try:
        return {disp.getName(): ast.literal_eval(disp.generateString(sim))}
    except TypeError:  # OrbitalElementDispersion: two co-dependent paths
        disp.generate()
        return {disp.getName(i): ast.literal_eval(disp.generateString(i, sim)) for i in (1, 2)}


def test_an_orbit_dispersion_moves_only_the_elements_it_spreads():
    """OrbitalElementDispersion around the nominal orbit: a 1 km spread on the
    semi-major axis changes a, while inclination and RAAN stay nominal (the
    Basilisk class would set an element with no entry to zero)."""
    import numpy as np
    from Basilisk.utilities import orbitalMotion

    from spacemissionstudio.engine.monte_carlo import _central_body_mu, nominal_elements

    scenario = _template_07_with([{"quantity": "orbit_elements", "kind": "uniform",
                                   "element_spread": {"semi_major_axis_km": 1.0}}])
    nominal = nominal_elements(scenario, scenario.spacecraft[0])
    values = list(_draw(scenario.monte_carlo.dispersions[0], scenario).values())
    oe = orbitalMotion.rv2elem(_central_body_mu(scenario), np.array(values[0]), np.array(values[1]))
    assert 0.0 < abs(oe.a - nominal.a) <= 1000.0 + 1e-6  # [m]
    assert oe.i == pytest.approx(nominal.i, abs=1e-12)
    assert oe.Omega == pytest.approx(nominal.Omega, abs=1e-12)


def test_the_body_rate_spread_is_added_to_the_nominal_rate():
    """The vector Cartesian classes draw an absolute vector; the rate is
    dispersed around template 07's own nominal rate instead (deg/s spread)."""
    import math

    import numpy as np

    scenario = _template_07_with([{"quantity": "angular_rate_bn_b", "kind": "uniform", "bounds": [-0.1, 0.1]}])
    nominal = np.array(scenario.spacecraft[0].omega_bn_b_init_rad_s)  # [rad/s]
    for _ in range(5):
        (rate,) = _draw(scenario.monte_carlo.dispersions[0], scenario).values()
        assert np.all(np.abs(np.array(rate) - nominal) <= math.radians(0.1) + 1e-12)


def test_an_inertia_dispersion_is_not_clipped_to_one_kg_m2_by_default():
    """InertiaTensorDispersion clips each diagonal offset to [-1, 1] kg*m^2
    unless given bounds; with no bounds set here, a 5 kg*m^2 spread is kept."""
    import numpy as np

    scenario = _template_07_with([{"quantity": "inertia_kg_m2", "kind": "normal", "std_deviation": 5.0}])
    nominal = np.array(scenario.spacecraft[0].inertia_kg_m2).reshape(3, 3)
    offsets = []
    for _ in range(10):
        (inertia,) = _draw(scenario.monte_carlo.dispersions[0], scenario).values()
        offsets += list(np.diag(np.array(inertia) - nominal))
    assert max(abs(o) for o in offsets) > 1.0  # [kg*m^2]


def test_a_batch_disperses_every_new_quantity_in_every_run(tmp_path):
    """Three runs through Basilisk's Controller: each run's archived
    parameters hold its own orbit, inertia, rate, Cd and Cr, within bounds."""
    import json

    scenario = _template_07_with([
        {"quantity": "orbit_elements", "kind": "normal", "element_spread": {"semi_major_axis_km": 0.5}},
        {"quantity": "inertia_kg_m2", "kind": "normal", "std_deviation": 0.5, "angle_std_deg": 1.0},
        {"quantity": "angular_rate_bn_b", "kind": "normal", "std_deviation": 0.05},
        {"quantity": "drag_coeff", "kind": "uniform", "bounds": [2.0, 3.0]},
        {"quantity": "srp_coeff", "kind": "uniform", "bounds": [1.2, 1.5]},
    ])
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    runs = [json.loads((tmp_path / f"run{i}.json").read_text()) for i in range(3)]
    drag = [float(next(v for k, v in run.items() if k.endswith("dragCoeff"))) for run in runs]
    srp = [float(next(v for k, v in run.items() if k.endswith("coefficientReflection"))) for run in runs]
    assert len(set(drag)) == 3 and all(2.0 <= cd <= 3.0 for cd in drag)
    assert all(1.2 <= cr <= 1.5 for cr in srp)
    for suffix in ("r_CN_NInit", "v_CN_NInit", "IHubPntBc_B", "omega_BN_BInit"):
        assert len({next(v for k, v in run.items() if k.endswith(suffix)) for run in runs}) == 3, suffix


def test_a_batch_leaves_a_pickle_free_summary_of_every_run(tmp_path):
    """After the batch, run_monte_carlo reads back the run files it just
    wrote and saves batch_results.npz/.json (security analysis S-04): every
    run's trajectory and its drawn values under readable labels, matching
    what the Controller recorded in runN.json."""
    import json

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _template_07_with([
        {"quantity": "orbit_elements", "kind": "normal",
         "element_spread": {"semi_major_axis_km": 0.5, "true_anomaly_deg": 0.1}},
        {"quantity": "drag_coeff", "kind": "uniform", "bounds": [2.0, 3.0]},
        {"quantity": "inertia_kg_m2", "kind": "normal", "std_deviation": 0.5},
    ])
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    name = scenario.spacecraft[0].name
    assert batch.runs == [0, 1, 2] and batch.failed == []
    assert batch.positions[name].shape == (3, batch.time_s.size, 3)
    assert batch.time_s[-1] == pytest.approx(120.0)  # [s] the shortened run
    for k, drawn in enumerate(batch.drawn):
        params = json.loads((tmp_path / f"run{k}.json").read_text())
        cd = float(next(v for key, v in params.items() if key.endswith("dragCoeff")))
        assert drawn[f"{name} drag coefficient [-]"] == pytest.approx(cd)
        assert set(drawn) >= {f"{name} semi-major axis [km]", f"{name} true anomaly [deg]", f"{name} Ixx [kg m^2]"}
        assert drawn[f"{name} semi-major axis [km]"] == pytest.approx(6928.0, abs=5.0)  # [km] nominal +/- 10 sigma
        assert abs(drawn[f"{name} true anomaly [deg]"]) < 1.0  # [deg] near the nominal 0, not 359.9
    assert len({drawn[f"{name} drag coefficient [-]"] for drawn in batch.drawn}) == 3
    # the starting positions differ along track, as the true-anomaly spread says
    assert mcr.offsets(batch.positions[name], batch.velocities[name])[:, 0, 1].std() > 100.0  # [m]


# -- Every run flies what `run` flies (audit H1, M10) -------------------------


def _short(scenario, duration_s=60.0, **monte_carlo):
    scenario.sim_settings.duration_days = duration_s / 86400.0  # [day]
    scenario.sim_settings.dynamics_task_rate_s = 10.0  # [s]
    for key, value in monte_carlo.items():
        setattr(scenario.monte_carlo, key, value)
    return scenario


def test_each_run_starts_like_a_plain_run_and_flies_the_mission_sequence(monkeypatch):
    """_execute_sim used to call InitializeSimulation() and propagate the set
    duration only: no start-up of the app's own (SimulationService.initialize)
    and no Mission Sequence. It now does both, as `spacemissionstudio run`."""
    from spacemissionstudio.engine import mission_engine, monte_carlo

    calls = []

    class FakeService:
        def __init__(self, scenario):
            self.scenario = scenario

        def initialize(self):
            calls.append("initialize")

        def run(self):
            calls.append("run")

    class FakeEngine:
        def __init__(self, scenario, service, allow_scripts):
            calls.append(("engine", allow_scripts))

        def run(self):
            calls.append("sequence")

    monkeypatch.setattr(mission_engine, "MissionEngine", FakeEngine)
    plain = type("Sim", (), {})()
    plain._spacemissionstudio_service = FakeService(_scenario())
    monte_carlo._execute_sim(plain)
    assert calls == ["initialize", "run"]

    calls.clear()
    scenario = _scenario()
    scenario.mission_sequence = [Command(kind="propagate", params={"duration_days": 0.001})]
    sequenced = type("Sim", (), {})()
    sequenced._spacemissionstudio_service = FakeService(scenario)
    monte_carlo._execute_sim(sequenced, allow_scripts=True)
    assert calls == ["initialize", ("engine", True), "sequence"]


def test_a_batch_flies_the_mission_sequence_burns(tmp_path):
    """Template 08 raises its orbit with a maneuver. Every Monte Carlo run used
    to stay on the starting orbit (max radius 6778.7 km) while `run` reached
    6957.6 km; now every run reaches the raised orbit."""
    import json
    from pathlib import Path

    import numpy as np

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    path = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates" / \
        "08_mission_sequence_orbit_raise.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    name = data["spacecraft"][0]["name"]
    data["monte_carlo"] = {"enabled": True, "num_runs": 2, "dispersions": [
        {"spacecraft": name, "quantity": "dry_mass_kg", "kind": "uniform",
         "bounds": [data["spacecraft"][0]["dry_mass_kg"] * 0.999, data["spacecraft"][0]["dry_mass_kg"] * 1.001]}]}
    scenario = Scenario.from_dict(data)
    scenario.validate()
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch") == []
    batch = mcr.load(tmp_path / "batch")
    radius_km = np.linalg.norm(batch.positions[name], axis=2).max(axis=1) / 1e3  # [km] per run
    assert radius_km.min() > 6900.0  # [km] the maneuver was flown in every run


def test_a_batch_records_what_its_runs_share_and_where_their_seeds_are(tmp_path):
    """Transparency audit, Phase 2g: a batch's provenance had the versions
    and the scenario's hash only. It now names the file the scenario came
    from and, as ``nominal_run``, what every run shares (integrator,
    tolerances, data files); the seeds are each run's own, in its
    run<N>.json, so the nominal run's are not given."""
    import json

    from spacemissionstudio.engine.monte_carlo import ARCHIVE_SEEDS_NOTE, run_monte_carlo

    scenario = _short(_scenario())
    file_record = {"scenario_file": "s.json", "scenario_file_sha256": "cd" * 32, "scenario_file_migrations": []}
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path, scenario_file=file_record) == []
    record = json.loads((tmp_path / "archive.provenance.json").read_text(encoding="utf-8"))
    assert (record["scenario_file"], record["scenario_file_sha256"]) == ("s.json", "cd" * 32)
    nominal = record["nominal_run"]
    assert nominal["integrator"] and nominal["integrator_relative_tolerance"] > 0.0
    assert "spice:naif0012.tls" in nominal["data_files"]
    assert not {"rng_seeds", "rng_seed", "run_started_utc", "scenario_sha256"} & set(nominal)
    assert record["rng_seeds"] == ARCHIVE_SEEDS_NOTE
    assert "RNGSeed" in next(iter(json.loads((tmp_path / "run0.json").read_text())))


def test_script_blocks_in_a_batch_need_consent(tmp_path):
    """A batch with script blocks is refused without explicit consent and
    creates no folder."""
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, run_monte_carlo

    scenario = _scenario()
    scenario.mission_sequence = [Command(kind="script_block", params={"code": "pass"})]
    with pytest.raises(MonteCarloError, match="explicit consent"):
        run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch")
    assert not (tmp_path / "batch").exists()


def test_a_folder_holding_other_files_is_refused(tmp_path):
    """A folder holding files other than an earlier batch is refused, even with
    overwrite, and left unchanged."""
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, run_monte_carlo

    (tmp_path / "notes.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(MonteCarloError, match="holds no earlier Monte Carlo batch"):
        run_monte_carlo(_short(_scenario()), MonteCarloConfig(enabled=True, num_runs=1), tmp_path, overwrite=True)
    assert (tmp_path / "notes.txt").read_text(encoding="utf-8") == "mine"


def test_an_earlier_batch_is_replaced_only_with_overwrite(tmp_path):
    """A reused folder used to keep the earlier summary when every new run
    failed, so the GUI showed the old batch as the new one."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, run_monte_carlo

    scenario = _short(_scenario(), num_runs=2)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    assert mcr.folder_state(tmp_path) == "batch"
    with pytest.raises(MonteCarloError, match="holds an earlier Monte Carlo batch"):
        run_monte_carlo(scenario, scenario.monte_carlo, tmp_path)
    smaller = _short(_scenario(), num_runs=1)
    assert run_monte_carlo(smaller, smaller.monte_carlo, tmp_path, overwrite=True) == []
    assert not (tmp_path / "run1.data").exists()  # nothing of the larger earlier batch is left
    assert mcr.load(tmp_path).runs == [0]


def test_a_batch_runs_in_several_processes(tmp_path):
    """thread_count > 1 pickles the creation and execution functions into a
    process pool (Controller.setThreadCount)."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _short(_scenario(), num_runs=2, thread_count=2)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    assert mcr.load(tmp_path).runs == [0, 1]


def test_an_earlier_simulation_left_as_garbage_is_collected_before_the_batch_forks(tmp_path, monkeypatch):
    """Audit H5: a Basilisk simulation left in a reference cycle by an earlier run hung
    the batch: the Controller's forked data writer collected it, and
    SimModel's destructor waited forever on thread state copied from the
    parent. run_monte_carlo now collects such garbage before the Controller
    forks."""
    import gc
    import weakref

    from Basilisk.utilities.MonteCarlo.Controller import Controller

    from spacemissionstudio.engine.monte_carlo import run_monte_carlo
    from spacemissionstudio.engine.service import SimulationService

    scenario = _short(_scenario(), num_runs=1)
    alive_at_fork = []
    monkeypatch.setattr(Controller, "executeSimulations", lambda self: alive_at_fork.append(earlier() is not None) or [])
    gc.disable()
    try:
        service = SimulationService(scenario)
        service.build()
        cycle = [service]
        cycle.append(cycle)
        earlier = weakref.ref(service)
        del service, cycle
        assert earlier() is not None  # garbage, not yet collected
        run_monte_carlo(scenario, scenario.monte_carlo, tmp_path)
    finally:
        gc.enable()
    assert alive_at_fork == [False]


def test_a_batch_uses_and_records_the_statistic_its_configuration_chooses(tmp_path):
    """Transparency plan, Phase 6a: a project configuration that chooses
    the sample standard deviation gives a batch that keeps it, and the
    batch's provenance names the model (``models``)."""
    import json

    from spacemissionstudio.config.registry import Configuration
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _short(_scenario(), num_runs=2)
    scenario.configuration = Configuration(overrides={"monte_carlo.spread_statistic": "sample"})
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.spread_statistic == "sample"
    rel = mcr.offsets(batch.positions["sat-1"], batch.velocities["sat-1"])[:, -1, :]
    assert mcr.final_spread(batch, "sat-1").radial_m == pytest.approx(rel.std(axis=0, ddof=1)[0], abs=1e-12)
    record = json.loads((tmp_path / "archive.provenance.json").read_text(encoding="utf-8"))
    assert record["models"]["monte_carlo.spread_statistic"]["model"] == "sample"
    assert record["models"]["monte_carlo.spread_statistic"]["title"] == "Sample standard deviation"


# -- Outcomes per run (Monte Carlo plan A1) and the draws of crashed runs (A4) --


_TEMPLATE_25 = "25_monte_carlo_orbit_and_drag_dispersions.json"


def _template_25(num_runs=2, duration_days=0.05, **monte_carlo):
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    templates = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
    scenario = load_scenario(templates / _TEMPLATE_25)
    scenario.sim_settings.duration_days = duration_days  # [day]
    scenario.monte_carlo.num_runs = num_runs
    scenario.monte_carlo.thread_count = 1
    for key, value in monte_carlo.items():
        setattr(scenario.monte_carlo, key, value)
    return scenario


def _plain_run_of_case(scenario, archive_dir, case):
    """A plain run of ``case``'s draws, made here for the test: the run the
    batch's creation function builds, each entry of run<case>.json applied in
    the file's order with Basilisk's own setter (SimulationExecutor), then
    the same start-up and run (Monte Carlo plan A3 makes this a feature)."""
    import json

    from Basilisk.utilities.MonteCarlo.Controller import SimulationExecutor

    from spacemissionstudio.engine import monte_carlo

    sim = monte_carlo._create_sim(scenario)
    for name, value in json.loads((archive_dir / f"run{case}.json").read_text()).items():
        SimulationExecutor.applyModification(sim, name, value)
    service = sim._spacemissionstudio_service
    service.initialize()
    return service.run()


def test_each_run_keeps_the_overview_figures_of_a_plain_run_of_its_draws(tmp_path):
    """A1's acceptance: a 2-run batch of template 25 (0.05 days) keeps, per
    run, the figures run_summary.overview_figures gives a plain run of that
    case's draws: the same keys, values and units ("altitude" as the lowest
    and the highest altitude)."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine import run_summary
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _template_25()
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.runs == [0, 1] and len(batch.outcomes) == 2
    for k, run in enumerate(batch.runs):
        figures = run_summary.overview_figures(_plain_run_of_case(scenario, tmp_path, run))
        expected = {}
        for figure in figures:
            owner, _, name = figure.key.rpartition(".")
            for key in ([f"{owner}.lowest_altitude", f"{owner}.highest_altitude"] if name == "altitude"
                        else [figure.key]):
                expected[key] = (figure.value, figure.unit)
        assert set(batch.outcomes[k]) == set(expected)
        for key, (value, unit) in expected.items():
            assert batch.outcomes[k][key] == pytest.approx(value, rel=1e-9), key
            assert batch.outcome_units[key] == unit
    assert {"run_length", "sat-1.lowest_altitude", "sat-1.highest_altitude", "sat-1.orbital_period"} \
        <= set(batch.outcomes[0])
    assert batch.outcomes[0]["sat-1.lowest_altitude"] != batch.outcomes[1]["sat-1.lowest_altitude"]  # draws differ
    labels, rows = mcr.run_table(batch, outcomes=True)
    assert "sat-1 lowest altitude [km]" in labels and len(rows) == 2
    assert mcr.run_table(batch)[0] == labels[:len(mcr.run_table(batch)[0])]  # the default: as before


def test_a_runs_outcomes_reach_the_summary_from_several_processes(tmp_path):
    """The retention function pickles into the process pool
    (thread_count > 1) and every run's outcomes come back."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _short(_scenario(), num_runs=2, thread_count=2)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert [row["run_length"] for row in batch.outcomes] == [pytest.approx(60.0 / 3600.0)] * 2  # [h]
    assert batch.outcome_units["sat-1.lowest_altitude"] == "km"


def test_a_steady_altitude_is_kept_as_the_lowest_and_the_highest(monkeypatch):
    """When the altitude does not vary, Overview shows one figure,
    "altitude"; the run keeps it as both its lowest and its highest
    altitude, so every run has the same keys. A run without a result keeps
    none, and one whose figures cannot be read keeps none (logged): the run
    itself succeeded."""
    from spacemissionstudio.engine import monte_carlo, run_summary
    from spacemissionstudio.engine.run_summary import Figure

    figures = [Figure("run_length", "Run length", "h", 2.0, 2), Figure("sat-1.altitude", "Altitude", "km", 500.0, 1)]
    monkeypatch.setattr(run_summary, "overview_figures", lambda result: figures)
    values, units = monte_carlo.run_outcomes(object())
    assert values == {"run_length": 2.0, "sat-1.lowest_altitude": 500.0, "sat-1.highest_altitude": 500.0}
    assert units == {"run_length": "h", "sat-1.lowest_altitude": "km", "sat-1.highest_altitude": "km"}
    assert monte_carlo._outcomes_or_none(None) == ({}, {})

    def broken(result):
        raise ValueError("no figures")

    monkeypatch.setattr(run_summary, "overview_figures", broken)
    assert monte_carlo._outcomes_or_none(object()) == ({}, {})


def _second_run_crashes(monkeypatch):
    """Makes the batch's second run raise: thread_count 1 runs each case in
    this process, so the execution function is this module's."""
    from spacemissionstudio.engine import monte_carlo

    real = monte_carlo._execute_sim
    calls = []

    def execute(sim, allow_scripts=False):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("forced crash of the second run")
        return real(sim, allow_scripts=allow_scripts)

    monkeypatch.setattr(monte_carlo, "_execute_sim", execute)


def test_a_crashed_run_keeps_what_it_drew(tmp_path, monkeypatch):
    """A4: a crashed run's draws are read from its run<N>.json (JSON, not
    the pickles) and kept as failed_drawn; the Runs table lists it with its
    draws and the status "crashed", no outcomes; run_table's default is as
    before; and it counts as not meeting a requirement (decision MC-6)."""
    import json

    from spacemissionstudio.engine import monte_carlo_requirements as req
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo
    from spacemissionstudio.schema import MonteCarloRequirementConfig

    scenario = _template_25(duration_days=0.01)
    scenario.monte_carlo.requirements = [MonteCarloRequirementConfig(
        "R-ALT", "sat-1", "lowest_altitude", at_least=0.0, confidence=0.9, max_probability=0.5)]
    _second_run_crashes(monkeypatch)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == [1]
    batch = mcr.load(tmp_path)
    assert batch.runs == [0] and batch.failed == [1] and list(batch.failed_drawn) == [1]
    params = json.loads((tmp_path / "run1.json").read_text())
    cd = float(next(value for key, value in params.items() if key.endswith("dragCoeff")))
    assert batch.failed_drawn[1]["sat-1 drag coefficient [-]"] == pytest.approx(cd)
    assert set(batch.failed_drawn[1]) == set(batch.drawn[0])

    default_labels, default_rows = mcr.run_table(batch)
    assert [row[0] for row in default_rows] == [0.0] and mcr.STATUS_LABEL not in default_labels
    labels, rows = mcr.run_table(batch, outcomes=True)
    assert [row[0] for row in rows] == [0.0, 1.0]
    status = labels.index(mcr.STATUS_LABEL)
    assert [row[status] for row in rows] == ["succeeded", "crashed"]
    crashed = rows[1]
    assert crashed[labels.index("sat-1 drag coefficient [-]")] == pytest.approx(cd)
    assert all(math.isnan(crashed[labels.index(label)]) for label in labels
               if label.endswith(("offset [km]", "altitude [km]")))

    (result,) = req.evaluate(batch)
    assert (result.evaluated, result.not_met, result.crashed) == (2, 1, 1)
    assert result.verdict == req.NOT_SHOWN  # bound(1 of 2 at 90 %) = 0.95 > 0.5


def test_a_cancelled_batch_does_not_show_its_unfinished_cases_as_crashed(tmp_path):
    """A cancelled batch's unfinished cases did not fail (A4): its summary,
    written by the GUI's summary child, has no failed runs and no draws of
    crashed runs."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo
    from spacemissionstudio.gui import monte_carlo_process

    scenario = _short(_scenario(), num_runs=2)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    (tmp_path / "run1.data").unlink()  # as if case 1 had not finished when the batch was cancelled
    monte_carlo_process._summary_child(scenario, str(tmp_path), 2)
    batch = mcr.load(tmp_path)
    assert batch.runs == [0] and batch.failed == [] and batch.failed_drawn == {}


# -- One case again (Monte Carlo plan A3) -------------------------------------


def _position_at_kept_samples(result, name, time_s):
    """The run's position at the batch summary's kept samples (its times)."""
    import numpy as np

    series = result.series[f"{name}.position_N"]
    index = np.searchsorted(series.time_s, time_s)
    assert np.allclose(series.time_s[index], time_s, rtol=0.0, atol=1e-6)  # [s] the same samples
    return np.asarray(series.data)[index]


@pytest.mark.parametrize("thread_count", [1, 2])
def test_a_case_run_again_is_the_batchs_case(tmp_path, thread_count):
    """A3's acceptance: each case of a 2-run batch of template 25 (0.05
    days), run again from its run<N>.json, agrees with the batch summary's
    position at every kept sample to 1e-6 m and has the batch's outcomes,
    with one process and with two. Its provenance names the batch, the case
    and the batch's scenario hash, and its seeds are the case's."""
    import json

    import numpy as np

    from spacemissionstudio import output_provenance
    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template_25(thread_count=thread_count)
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.runs == [0, 1]
    for k, case in enumerate(batch.runs):
        result, summary = monte_carlo.replay_case(scenario, tmp_path, case)
        assert summary is None  # template 25 has no Mission Sequence
        position = _position_at_kept_samples(result, "sat-1", batch.time_s)
        assert np.max(np.abs(position - batch.positions["sat-1"][k])) <= 1e-6  # [m]
        values, units = monte_carlo.run_outcomes(result)
        assert set(values) == set(batch.outcomes[k])
        for key, value in values.items():
            assert value == pytest.approx(batch.outcomes[k][key], rel=1e-9, abs=1e-12), key
            assert units[key] == batch.outcome_units[key]
        record = result.provenance.monte_carlo_case
        params = json.loads((tmp_path / f"run{case}.json").read_text())
        assert record["case"] == case and record["archive_dir"] == str(tmp_path.resolve())
        assert record["scenario_sha256"] == output_provenance.scenario_sha256(scenario)
        assert record["rng_seeds"] == {key: int(value) for key, value in params.items() if key.endswith(".RNGSeed")}
        assert record["rng_seeds"] and result.provenance.rng_seed_note == monte_carlo.CASE_SEEDS_NOTE
        assert result.provenance.to_dict()["monte_carlo_case"] == record
    assert batch.positions["sat-1"][0, -1, 1] != batch.positions["sat-1"][1, -1, 1]  # two different cases


def test_a_case_flown_in_chunks_is_the_batchs_case_too(tmp_path):
    """The GUI's run worker flies a case in chunks (run_live, for its
    progress and Cancel): the same positions as the batch, to 1e-6 m."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template_25()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    service, record = monte_carlo.prepare_case(scenario, tmp_path, 1)
    fractions = []
    result = monte_carlo.mark_case(service.run_live(lambda partial, fraction: fractions.append(fraction)), record)
    assert len(fractions) > 2 and fractions[-1] == 1.0
    position = _position_at_kept_samples(result, "sat-1", batch.time_s)
    assert np.max(np.abs(position - batch.positions["sat-1"][1])) <= 1e-6  # [m]
    assert result.provenance.monte_carlo_case["case"] == 1


@pytest.mark.requires_basilisk
def test_a_case_replayed_in_a_debug_run_stops_and_is_the_batchs_case(tmp_path):
    """Slice TR-R5-20: a case run again in a debug run stops at its start
    and at a time breakpoint, is stepped, and still gives the batch's
    positions to 1e-6 m."""
    import queue
    import threading

    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine import run_control as rc

    scenario = _template_25()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    stops = queue.Queue()
    session = rc.DebugSession(stop_at_start=True, on_stop=stops.put, on_end=lambda: stops.put(None),
                              breakpoints=[rc.Breakpoint(kind="time", time_s=600.0)])  # [s]
    outcome = {}

    def work():
        try:
            service, record = monte_carlo.prepare_case(scenario, tmp_path, 1, debug=session)
            result = service.run_live(lambda _p, _f: None, should_cancel=session.should_cancel)
            outcome["result"] = monte_carlo.mark_case(result, record)
        except BaseException as error:  # noqa: BLE001 - the test reads it
            outcome["error"] = error
        finally:
            session.ended()

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    first = stops.get(timeout=120)  # [s]
    assert first.reason == rc.START and first.t_s == 0.0
    session.step()
    stepped = stops.get(timeout=60)  # [s]
    assert stepped.reason == rc.STEP and stepped.t_s > 0.0
    session.continue_()
    hit = stops.get(timeout=60)  # [s]
    assert hit.reason == rc.BREAKPOINT and hit.t_s == pytest.approx(600.0, abs=scenario.sim_settings.dynamics_task_rate_s)
    session.continue_()
    assert stops.get(timeout=120) is None  # [s]
    thread.join(timeout=60)  # [s]
    assert "error" not in outcome, outcome.get("error")
    result = outcome["result"]
    position = _position_at_kept_samples(result, "sat-1", batch.time_s)
    assert np.max(np.abs(position - batch.positions["sat-1"][1])) <= 1e-6  # [m]
    assert result.provenance.monte_carlo_case["case"] == 1


def _batch_folder(tmp_path, scenario, digest=None, cases=(0,)):
    """A batch folder as run_monte_carlo leaves it, for the checks made
    before anything is built: archive.provenance.json and run<N>.json."""
    import json

    from spacemissionstudio import output_provenance

    record = {"scenario_sha256": output_provenance.scenario_sha256(scenario) if digest is None else digest,
              "scenario_file": "orbit_batch.json"}
    (tmp_path / "archive.provenance.json").write_text(json.dumps(record))
    for case in cases:
        (tmp_path / f"run{case}.json").write_text(json.dumps({"TaskList[0].TaskModels[0].RNGSeed": "7"}))
    return tmp_path


def test_a_case_of_a_changed_scenario_is_refused_with_both_hashes(tmp_path):
    """Decision MC-17 (the owner's answer to Q3, confirmed): a case is not
    run again when the scenario changed since the batch. The message names
    the scenario's hash now and the batch's, says why, and says how to make
    it work: open the batch's own scenario (its file named)."""
    from spacemissionstudio import output_provenance
    from spacemissionstudio.engine.monte_carlo import MonteCarloCaseRefused, MonteCarloError, replay_case

    scenario = _short(_scenario(), num_runs=2)
    folder = _batch_folder(tmp_path, scenario)
    batch_digest = output_provenance.scenario_sha256(scenario)
    scenario.spacecraft[0].dry_mass_kg = 101.0  # [kg] edited since the batch
    with pytest.raises(MonteCarloCaseRefused) as refused:
        replay_case(scenario, folder, 0)
    message = str(refused.value)
    assert batch_digest in message and output_provenance.scenario_sha256(scenario) in message
    assert "the scenario changed since the batch" in message
    assert "Open the batch's own scenario (orbit_batch.json)" in message
    assert isinstance(refused.value, MonteCarloError)  # the CLI and the GUI catch it as the batch's errors


def test_a_case_the_batch_does_not_have_is_refused(tmp_path):
    """No run<N>.json (a cancelled batch's unstarted case), a case out of
    the batch's range, a folder without the batch's record, and script
    blocks without consent: each refused with what to do."""
    from spacemissionstudio.engine.monte_carlo import MonteCarloCaseRefused, MonteCarloError, replay_case

    scenario = _short(_scenario(), num_runs=2)
    folder = _batch_folder(tmp_path, scenario, cases=(0,))
    with pytest.raises(MonteCarloCaseRefused, match=r"has no run1\.json: case 1 did not start"):
        replay_case(scenario, folder, 1)
    with pytest.raises(MonteCarloCaseRefused, match="the batch has no case 2: its cases are 0 to 1"):
        replay_case(scenario, folder, 2)
    (folder / "archive.provenance.json").unlink()
    with pytest.raises(MonteCarloCaseRefused, match="has no archive.provenance.json"):
        replay_case(scenario, folder, 0)
    _batch_folder(tmp_path, scenario, digest="")
    with pytest.raises(MonteCarloCaseRefused, match="does not record the scenario's SHA-256"):
        replay_case(scenario, folder, 0)

    scripted = _short(_scenario(), num_runs=2)
    scripted.mission_sequence = [Command(kind="script_block", params={"code": "pass"})]
    with pytest.raises(MonteCarloError, match="explicit consent"):
        replay_case(scripted, _batch_folder(tmp_path, scripted), 0)


def test_a_crashed_case_run_again_raises_its_own_error(tmp_path, monkeypatch):
    """A3: a case that crashed in the batch raises its own error when it is
    run again; the other case runs. The crash is forced by the case's own
    draw: the drag coefficient case 1 drew (read from its run1.json, which
    the controller writes before the case runs)."""
    import json

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    real = monte_carlo._fly

    def crashes_on_case_1s_draw(service, allow_scripts=False):
        path = tmp_path / "run1.json"
        if path.is_file():
            params = json.loads(path.read_text())
            drawn = float(next(value for key, value in params.items() if key.endswith("dragCoeff")))
            flown = service.spacecraft_handles["sat-1"].drag_effector.coreParams.dragCoeff
            if flown == drawn:
                raise RuntimeError(f"forced crash at drag coefficient {flown!r}")
        return real(service, allow_scripts)

    monkeypatch.setattr(monte_carlo, "_fly", crashes_on_case_1s_draw)
    scenario = _template_25(duration_days=0.01)
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == [1]
    assert mcr.load(tmp_path).failed == [1]
    with pytest.raises(RuntimeError, match="forced crash at drag coefficient"):
        monte_carlo.replay_case(scenario, tmp_path, 1)
    result, _summary = monte_carlo.replay_case(scenario, tmp_path, 0)
    assert result.provenance.monte_carlo_case["case"] == 0


# -- The batch's data files in the workers and in a case run again (MC-19) ------


def _template_25_in_observed_days(**monte_carlo):
    """Template 25 (NRLMSISE-00, bundled space weather) at an epoch in the
    observed days of the shipped SW-All, so a different SW-All changes the
    drag of the run."""
    scenario = _template_25(**monte_carlo)
    scenario.epoch_utc = "2024-06-01T00:00:00"
    return scenario


def _newer_space_weather(scenario):
    """A downloaded SW-All.csv in the space-weather cache of this process
    (tests/conftest.py puts it in the test's tmp_path), as
    spaceweather.real_data_path("bundled") picks it: the shipped file's
    days from 2024, each one observed, so its last observed day is later
    than the shipped file's, with F10.7 30 sfu higher around the run."""
    import dataclasses
    from datetime import date, timedelta

    from spacemissionstudio.engine import spaceweather

    start = date.fromisoformat(scenario.epoch_utc[:10])
    shipped = spaceweather.load_celestrak(spaceweather.BUNDLED_DATA_PATH)
    days = {}
    for day, record in shipped.days.items():
        if day < date(2024, 1, 1) or record.kind == "monthly_forecast":
            continue
        if abs(day - start) <= timedelta(days=30):
            record = dataclasses.replace(record, f107_obs=record.f107_obs + 30.0,
                                         f107_center81=record.f107_center81 + 30.0)  # [sfu]
        days[day] = record
    path = spaceweather._write_basilisk_csv(days, spaceweather.DEFAULT_CACHE_DIR / "SW-All.csv")
    assert spaceweather.real_data_path("bundled") == path
    return path


def test_the_workers_resolve_reference_data_as_the_process_that_starts_the_batch(tmp_path):
    """Decision MC-19, the CI failure of PR #307: the worker processes of a
    batch (thread_count 2) import the engine again, so their data folders
    were computed from the HOME of the worker, not taken from the process
    that starts the batch. Here a newer SW-All sits only in the space-weather
    cache of this process (in the test's tmp_path, so no worker without the
    fix can see it, whatever the real HOME holds). Each case run again in
    this process must still agree with the batch to 1e-6 m."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template_25_in_observed_days(thread_count=2, duration_days=0.02)
    newer = _newer_space_weather(scenario)
    batch_dir = tmp_path / "batch"
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, batch_dir) == []
    batch = mcr.load(batch_dir)
    assert batch.runs == [0, 1]
    for k, case in enumerate(batch.runs):
        result, _summary = monte_carlo.replay_case(scenario, batch_dir, case)
        position = _position_at_kept_samples(result, "sat-1", batch.time_s)
        assert np.max(np.abs(position - batch.positions["sat-1"][k])) <= 1e-6  # [m]
        assert batch.data_files[k]["space_weather"]["path"] == str(newer)


def test_the_data_folders_are_kept_and_given_back(tmp_path, monkeypatch):
    """The snapshot of the data folders (monte_carlo.data_folders) names each
    folder the engine reads reference data from, pickles with the creation
    function, and apply_data_folders sets them again; None changes nothing."""
    import functools
    import pickle

    from spacemissionstudio.engine import (earth_orientation, gaseous_attenuation, monte_carlo, small_bodies,
                                           spaceweather)

    settings = [(spaceweather, "DEFAULT_CACHE_DIR"), (earth_orientation, "DEFAULT_DIR"),
                (earth_orientation, "SYSTEM_DIR"), (small_bodies, "DEFAULT_DIR"), (small_bodies, "SYSTEM_DIR"),
                (gaseous_attenuation, "DEFAULT_DIR"), (gaseous_attenuation, "SYSTEM_DIR")]
    folders = monte_carlo.data_folders()
    assert folders == {f"{module.__name__.rpartition('.')[2]}.{name}": str(getattr(module, name))
                       for module, name in settings}
    creation = functools.partial(monte_carlo._create_sim, _scenario(), folders)
    assert pickle.loads(pickle.dumps(creation)).args[1] == folders
    for module, name in settings:
        monkeypatch.setattr(module, name, tmp_path / "elsewhere")
    monte_carlo.apply_data_folders(None)
    assert all(getattr(module, name) == tmp_path / "elsewhere" for module, name in settings)
    monte_carlo.apply_data_folders(folders)
    assert monte_carlo.data_folders() == folders
    assert all(isinstance(getattr(module, name), type(tmp_path)) for module, name in settings)


def test_the_refusal_names_each_data_file_that_is_not_the_batchs():
    """data_file_refusal (MC-19): "" when every file has the batch's
    SHA-256 (the paths may differ); else each changed, missing, added or
    left-out file by its kind, with its hashes, and what to do."""
    from spacemissionstudio.engine.monte_carlo import data_file_hashes, data_file_refusal

    then = data_file_hashes({"space_weather": {"path": "/a/SW-All.txt", "size_bytes": 3, "sha256": "1" * 64},
                             "earth_orientation:earth_latest_high_prec.bpc": {"path": "/a/e.bpc", "sha256": "2" * 64},
                             "gravity_field": {"path": "/a/GGM03S.txt", "sha256": "3" * 64}})
    assert then["space_weather"] == {"path": "/a/SW-All.txt", "sha256": "1" * 64}
    moved = {kind: dict(record, path="/b/" + record["path"][3:]) for kind, record in then.items()}
    assert data_file_refusal(then, moved, "/batch", 4) == ""
    now = dict(then, space_weather={"path": "/a/SW-All.csv", "sha256": "9" * 64},
               gravity_field={"path": "/a/GGM03S.txt"}, **{"spice:pck00011.tpc": {"path": "/a/p", "sha256": "4" * 64}})
    del now["earth_orientation:earth_latest_high_prec.bpc"]
    message = data_file_refusal(then, now, "/batch", 4)
    assert message.startswith("Case 4 was not run again: ")
    assert f"the space weather changed since the batch (a newer download, or another file): SHA-256 {'9' * 64} " \
           f"now, {'1' * 64} at the batch" in message
    assert f"the Earth orientation file earth_latest_high_prec.bpc is not used now and was used in the batch " \
           f"(SHA-256 {'2' * 64}" in message
    assert f"the gravity field is missing now (/a/GGM03S.txt; SHA-256 {'3' * 64} at the batch)" in message
    assert f"the SPICE kernel pck00011.tpc is used now (SHA-256 {'4' * 64}) and was not used in the batch" in message
    assert message.endswith("use the batch's data files (put them back, or roll back the download in Reference "
                            "data), or run the batch again.")


def test_a_case_whose_data_changed_since_the_batch_is_refused_with_both_hashes(tmp_path):
    """Decision MC-19: a case runs again only with the batch's data files.
    A newer SW-All downloaded after the batch would fly the case with other
    space weather: refused, with the kind of file, both SHA-256 and what to
    do. Without the newer file the case runs. A summary written before the
    batch kept its data files (no data_files key) is not refused for this."""
    import json

    from spacemissionstudio import dependencies
    from spacemissionstudio.engine import monte_carlo, spaceweather
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template_25_in_observed_days(duration_days=0.01)
    batch_dir = tmp_path / "batch"
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, batch_dir) == []
    batch = mcr.load(batch_dir)
    used = batch.data_files[0]["space_weather"]
    assert used["path"] == str(spaceweather.BUNDLED_DATA_PATH)
    assert used["sha256"] == dependencies.file_record(spaceweather.BUNDLED_DATA_PATH)["sha256"]
    assert mcr.case_data_files(batch_dir, 1) == batch.data_files[1]

    newer = _newer_space_weather(scenario)
    now = dependencies.file_record(newer)["sha256"]
    with pytest.raises(monte_carlo.MonteCarloCaseRefused) as refused:
        monte_carlo.replay_case(scenario, batch_dir, 0)
    message = str(refused.value)
    assert used["sha256"] in message and now in message
    assert "the space weather changed since the batch (a newer download" in message
    assert "use the batch's data files" in message and "run the batch again" in message

    summary = batch_dir / mcr.SUMMARY_JSON
    meta = json.loads(summary.read_text(encoding="utf-8"))
    del meta["data_files"]  # as a batch made before MC-19 wrote it
    summary.write_text(json.dumps(meta), encoding="utf-8")
    assert mcr.case_data_files(batch_dir, 0) is None
    result, _summary = monte_carlo.replay_case(scenario, batch_dir, 0)
    assert result.provenance.data_files["space_weather"]["path"] == str(newer)

    newer.unlink()
    summary.write_text(json.dumps(dict(meta, data_files=batch.data_files)), encoding="utf-8")
    result, _summary = monte_carlo.replay_case(scenario, batch_dir, 0)
    assert result.provenance.monte_carlo_case["case"] == 0


def test_the_case_check_imports_no_basilisk():
    """The window checks a case on the GUI thread before it clears the shown
    run (plan A3): ``engine.monte_carlo_case`` must not import Basilisk, a
    heavy first import (SRelD K-44)."""
    import subprocess
    import sys

    code = ("import sys; import spacemissionstudio.engine.monte_carlo_case as m; "
            "print(sorted(n for n in sys.modules if n.split('.')[0] == 'Basilisk'))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=600).stdout
    assert out.strip() == "[]"


# -- The batch seed (Monte Carlo plan B1, decision MC-20; SRelD K-24) --------------------------


def _draws(archive_dir, runs=2) -> list[dict]:
    """Each run's run<N>.json: its drawn values and every model's RNG seed."""
    import json

    return [json.loads((archive_dir / f"run{run}.json").read_text()) for run in range(runs)]


def test_without_a_seed_the_creation_function_leaves_basilisks_seeding_alone():
    """No seed: the creation function draws nothing from NumPy's or Python's
    global generator and does not reseed them, so the Controller draws from
    the state its own seeding (the run index times 10) left: today's draws.
    With a seed, it reads the run index back from that state and reseeds
    both from the seed and the index (Basilisk 2.13.0's order: seed,
    create, disperse, Controller.py SimulationExecutor.__call__)."""
    import random

    import numpy as np

    from spacemissionstudio.engine import monte_carlo

    scenario = _template_25()
    np.random.seed(70)
    random.seed(70)
    numpy_state, python_state = np.random.get_state(), random.getstate()
    sim = monte_carlo._create_sim(scenario)
    after = np.random.get_state()
    assert after[2] == numpy_state[2] and np.array_equal(after[1], numpy_state[1])
    assert random.getstate() == python_state
    del sim
    np.random.seed(70)
    random.seed(70)
    assert monte_carlo.basilisk_run_index() == 7
    sim = monte_carlo._create_sim(scenario, seed=5)
    expected = monte_carlo._seed_words(5, 7)
    assert not np.array_equal(np.random.get_state()[1], numpy_state[1])
    probe = np.random.get_state()
    np.random.seed(expected)
    assert np.array_equal(np.random.get_state()[1], probe[1])
    del sim
    np.random.rand()  # a state already drawn from: its run index cannot be named
    with pytest.raises(monte_carlo.MonteCarloError, match="the run index is not known"):
        monte_carlo._reseed(5)


def test_a_batch_seed_gives_other_draws_and_the_same_draws_again(tmp_path):
    """B1's acceptance: two seeds give different draws, one seed gives the
    same draws twice (with one process and with two), and no seed gives the
    draws Basilisk's own seeding gives (a batch without a seed draws the
    same twice, and the golden files of templates 09 and 25 are unchanged).
    The summary keeps the seed (optional key ``seed``) and the batch's
    provenance records it (``monte_carlo_seed``) and says how the seeds
    were drawn."""
    import json

    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def batch(folder, seed, thread_count=1):
        scenario = _template_25(duration_days=0.01, seed=seed, thread_count=thread_count)
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / folder) == []
        return _draws(tmp_path / folder)

    plain, plain_again = batch("plain", None), batch("plain_again", None)
    five, five_again, five_two = batch("five", 5), batch("five_again", 5), batch("five_two", 5, thread_count=2)
    six = batch("six", 6)
    assert plain == plain_again
    assert five == five_again == five_two
    for run in range(2):
        assert five[run] != plain[run] and five[run] != six[run]
        assert {key for key in five[run]} == {key for key in plain[run]}  # the same draws, other values
    assert five[0] != five[1]  # each run its own stream
    assert np.array_equal(mcr.load(tmp_path / "five").positions["sat-1"],
                          mcr.load(tmp_path / "five_two").positions["sat-1"])
    assert mcr.load(tmp_path / "five").seed == 5 and mcr.load(tmp_path / "plain").seed is None
    assert "seed" not in json.loads((tmp_path / "plain" / mcr.SUMMARY_JSON).read_text())
    record = json.loads((tmp_path / "five" / "archive.provenance.json").read_text(encoding="utf-8"))
    assert record["monte_carlo_seed"] == 5 and record["rng_seeds"] == monte_carlo.ARCHIVE_SEEDED_NOTE
    record = json.loads((tmp_path / "plain" / "archive.provenance.json").read_text(encoding="utf-8"))
    assert record["monte_carlo_seed"] is None and record["rng_seeds"] == monte_carlo.ARCHIVE_SEEDS_NOTE


def test_a_case_of_a_seeded_batch_runs_again_as_the_batch_ran(tmp_path):
    """Run this case (A3) on a seeded batch: each case, run again from its
    run<N>.json, agrees with the batch summary's position at every kept
    sample to 1e-6 m and has the batch's outcomes; its provenance names the
    batch seed. The global generators are not reseeded for it (MC-18)."""
    import random

    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template_25(seed=2026)
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.runs == [0, 1] and batch.seed == 2026
    for k, case in enumerate(batch.runs):
        numpy_state, python_state = np.random.get_state(), random.getstate()
        result, _summary = monte_carlo.replay_case(scenario, tmp_path, case)
        assert np.array_equal(np.random.get_state()[1], numpy_state[1]) and random.getstate() == python_state
        position = _position_at_kept_samples(result, "sat-1", batch.time_s)
        assert np.max(np.abs(position - batch.positions["sat-1"][k])) <= 1e-6  # [m]
        values, _units = monte_carlo.run_outcomes(result)
        for key, value in values.items():
            assert value == pytest.approx(batch.outcomes[k][key], rel=1e-9, abs=1e-12), key
        assert result.provenance.monte_carlo_case["batch_seed"] == 2026
    other = _template_25(seed=2027)  # another seed is another scenario: its cases are not this batch's
    with pytest.raises(monte_carlo.MonteCarloCaseRefused, match="the scenario changed since the batch"):
        monte_carlo.replay_case(other, tmp_path, 0)


# -- The atmospheric density scale (Monte Carlo plan C1, decision MC-37) -----------------------


def _density_scaled(kind="uniform", model="nrlmsise00", duration_days=0.02, num_runs=1, **fields):
    """Template 25 on a 300 km orbit (a short low-orbit case), with one
    density scale and no other dispersion."""
    scenario = _template_25(num_runs=num_runs, duration_days=duration_days)
    scenario.spacecraft[0].orbit.semi_major_axis_km = 6678.0  # [km] 300 km above the equator
    scenario.space_weather.atmosphere_model = model
    if model == "tabular":
        scenario.space_weather.atmosphere_table = "nrlmsise00_nominal"  # the profile that reaches 300 km
    if kind == "uniform":
        fields.setdefault("bounds", [1.0, 1.0])
    scenario.monte_carlo.dispersions = [DispersionConfig(spacecraft="", quantity="density_scale", kind=kind,
                                                         **fields)]
    scenario.validate()
    return scenario


def test_a_drawn_density_scale_reaches_the_drag_of_the_run(tmp_path):
    """The Controller's draw reaches the simulation: three 1-run batches
    whose scale can only be 0, 1 or 2. Against the run without drag (0),
    the run at 2 has twice the drag decay of the run at 1: its semi-major
    axis falls twice as far and it is twice as far behind. The summary keeps
    each run's drawn scale under its label."""
    import numpy as np
    from Basilisk.utilities import orbitalMotion

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    final_a, final_r = {}, {}
    for scale in (0.0, 1.0, 2.0):
        scenario = _density_scaled(bounds=[scale, scale])
        folder = tmp_path / f"scale_{scale:g}"
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, folder) == []
        batch = mcr.load(folder)
        assert batch.drawn == [{monte_carlo.DENSITY_SCALE_LABEL: scale}]
        r, v = batch.positions["sat-1"][0, -1], batch.velocities["sat-1"][0, -1]
        final_a[scale] = orbitalMotion.rv2elem(monte_carlo._central_body_mu(scenario), r, v).a  # [m]
        final_r[scale] = r
    decay_1, decay_2 = final_a[0.0] - final_a[1.0], final_a[0.0] - final_a[2.0]  # [m]
    assert decay_1 > 5.0  # [m] in 0.02 day at 300 km: measurable
    assert decay_2 / decay_1 == pytest.approx(2.0, rel=1e-2)
    behind_1 = np.linalg.norm(final_r[1.0] - final_r[0.0])
    behind_2 = np.linalg.norm(final_r[2.0] - final_r[0.0])
    assert behind_1 > 1.0 and behind_2 / behind_1 == pytest.approx(2.0, rel=1e-2)  # [m]


@pytest.mark.parametrize("model", ["nrlmsise00", "exponential", "tabular"])
def test_the_density_that_drag_reads_is_the_models_times_the_scale(model):
    """Each atmosphere model: the density the drag effector reads is the
    model's own times the scale, to the last bit, at every step; the scale
    1 run flies exactly as a run built without the scale (no side
    effect)."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine.service import SimulationService

    def fly(scale):
        scenario = _density_scaled(model=model, duration_days=0.002)
        sim = monte_carlo._create_sim(scenario)
        service = sim._spacemissionstudio_service
        sim.get_density_scale().scale = scale
        given = service._record(service.atmosphere_module.envOutMsgs[0])
        read = service._record(service.density_scale.atmoOutMsgs[0])
        for recorder in (given, read):
            sim.AddModelToTask(service.dyn_task_name, recorder)
        service.initialize()
        result = service.run()
        return np.asarray(given.neutralDensity), np.asarray(read.neutralDensity), result

    for scale in (0.5, 2.0):
        given, read, _result = fly(scale)
        assert given.size >= 5 and np.all(given > 0.0)  # [kg/m^3] drag acts at 300 km in every model
        assert np.array_equal(read, given * scale)
    _given, _read, scaled_once = fly(1.0)
    plain = SimulationService(_density_scaled(model=model, duration_days=0.002)).run()
    assert np.array_equal(np.asarray(scaled_once.series["sat-1.position_N"].data),
                          np.asarray(plain.series["sat-1.position_N"].data))


def test_a_negative_density_scale_fails_the_run_with_a_message(capfd):
    """The module refuses a scale it cannot apply (a negative or not finite
    number) when the run starts; a normal draw without bounds is held at 0
    or above by the dispersion (bounds [0, inf])."""
    import math

    from spacemissionstudio.engine import monte_carlo

    scenario = _density_scaled(duration_days=0.001)
    sim = monte_carlo._create_sim(scenario)
    sim.get_density_scale().scale = -0.5
    with pytest.raises((RuntimeError, ValueError)) as failure:
        sim._spacemissionstudio_service.initialize()
    # Basilisk wraps the error of the module in Python, and prints it; that in C++ gives its own.
    assert "density scale must be a finite number >= 0, got -0.5" in capfd.readouterr().err + str(failure.value)
    normal = monte_carlo._build_dispersion(
        DispersionConfig(spacecraft="", quantity="density_scale", kind="normal", mean=0.1, std_deviation=5.0),
        scenario)
    assert normal.bounds == [0.0, math.inf]
    assert min(normal.generate(None) for _ in range(200)) == 0.0


def test_a_uniform_density_scale_with_equal_bounds_gives_that_scale():
    """Basilisk's UniformDispersion divides by the half-width, so equal
    bounds (a new scale starts at [1, 1]) would fail every run; the scale's
    own class gives the value and takes the same one number from random."""
    import random

    from spacemissionstudio.engine import monte_carlo

    scenario = _density_scaled(bounds=[1.0, 1.0])
    dispersion = monte_carlo._build_dispersion(scenario.monte_carlo.dispersions[0], scenario)
    random.seed(4)
    assert dispersion.generate(None) == 1.0
    after = random.random()
    random.seed(4)
    random.uniform(0.6, 1.6)
    assert random.random() == after


def test_a_density_scale_without_an_atmosphere_is_refused_by_the_engine_too():
    """A scenario that skipped validation (no spacecraft with drag) is
    refused when the batch builds the dispersion and when a run is built,
    never drawn and ignored."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _density_scaled()
    scenario.spacecraft[0].enable_drag = False
    with pytest.raises(monte_carlo.MonteCarloError, match="no spacecraft has enable_drag"):
        monte_carlo._build_dispersion(scenario.monte_carlo.dispersions[0], scenario)
    with pytest.raises(ScenarioValidationError, match="no spacecraft has enable_drag"):
        monte_carlo._create_sim(scenario)  # the service validates the scenario it builds


def test_a_seeded_batch_draws_the_same_density_scales_again_and_its_cases_run_again(tmp_path):
    """Reproducibility with the batch seed: one seed gives the same scales
    and trajectories twice, another seed other scales; the scales reach the
    Runs table, its CSV and the report like every drawn value; and each
    case, run again from its run<N>.json, flies as the batch flew it."""
    import csv
    import json

    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_report as report
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def batch(folder, seed):
        scenario = _density_scaled(kind="normal", mean=1.0, std_deviation=0.3, num_runs=3, duration_days=0.01)
        scenario.monte_carlo.seed = seed
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / folder) == []
        return scenario, mcr.load(tmp_path / folder)

    scenario, first = batch("first", 37)
    _, again = batch("again", 37)
    _, other = batch("other", 38)
    label = monte_carlo.DENSITY_SCALE_LABEL
    scales = [drawn[label] for drawn in first.drawn]
    assert len(set(scales)) == 3 and all(scale >= 0.0 for scale in scales)
    assert [drawn[label] for drawn in again.drawn] == scales
    assert np.array_equal(first.positions["sat-1"], again.positions["sat-1"])
    assert all(a != b for a, b in zip(scales, (drawn[label] for drawn in other.drawn)))

    labels, rows = mcr.run_table(first, outcomes=True)
    column = labels.index(label)
    assert [row[column] for row in rows] == scales
    path = tmp_path / "runs.csv"
    report.write_runs_csv(first, path, "sat-1", tmp_path / "first")
    with path.open(encoding="utf-8") as handle:
        written = list(csv.reader(handle))
    assert [float(row[written[0].index(label)]) for row in written[1:]] == pytest.approx(scales, rel=1e-8)
    record = report.build(first, tmp_path / "first")
    assert record["dispersions"][0]["quantity"] == "density_scale" and record["dispersions"][0]["unit"] == "-"
    assert "| atmosphere | density_scale |" in report.markdown(record, first)
    json.dumps(record, allow_nan=False)

    for k, case in enumerate(first.runs):
        result, _summary = monte_carlo.replay_case(scenario, tmp_path / "first", case)
        position = _position_at_kept_samples(result, "sat-1", first.time_s)
        assert np.max(np.abs(position - first.positions["sat-1"][k])) <= 1e-6  # [m]


@pytest.mark.parametrize("quantity, bounds, expected", [
    ("dry_mass_kg", [150.0, 150.0], 150.0),  # [kg]
    ("drag_coeff", [2.2, 2.2], 2.2),  # [-]
    ("srp_coeff", [1.3, 1.3], 1.3),  # [-]
    ("angular_rate_bn_b", [0.5, 0.5], 0.5),  # [deg/s] added to the nominal rate on each axis
])
def test_a_uniform_dispersion_with_equal_bounds_gives_that_value(quantity, bounds, expected):
    """Basilisk 2.13.0's uniform classes divide by the half-width, so equal
    bounds (the form starts a new dispersion at [nominal, nominal]) failed
    every run of the batch with a ZeroDivisionError. Now the draw is that
    value, and it takes the same numbers from random as before, so the draws
    after it do not change."""
    import math
    import random

    import numpy as np

    from spacemissionstudio.engine import monte_carlo

    scenario = _template_25(num_runs=1)
    name = scenario.spacecraft[0].name
    # Only the draw is tested here: template 25 simulates no attitude or SRP, which a run of the
    # rate or SRP dispersion needs; the batch test below runs one end to end.
    config = DispersionConfig(spacecraft=name, quantity=quantity, kind="uniform", bounds=bounds)
    config.validate()
    scenario.monte_carlo.dispersions = [config]
    dispersion = monte_carlo._build_dispersion(scenario.monte_carlo.dispersions[0], scenario)
    draws = 3 if quantity == "angular_rate_bn_b" else 1
    random.seed(4)
    value = dispersion.generate(None)
    after = random.random()
    random.seed(4)
    for _ in range(draws):
        random.uniform(0.0, 1.0)
    assert random.random() == after
    if quantity == "angular_rate_bn_b":
        nominal = np.asarray(scenario.spacecraft[0].omega_bn_b_init_rad_s, dtype=float)  # [rad/s]
        np.testing.assert_allclose(value, nominal + math.radians(expected), rtol=0, atol=1e-15)
        assert dispersion.getDispersionMag() == ["0.0 %"] * 9
    else:
        offset = monte_carlo._propellant_offset_kg(scenario.spacecraft[0]) if quantity == "dry_mass_kg" else 0.0
        assert value == pytest.approx(expected + offset, rel=0, abs=1e-12)
        assert dispersion.getDispersionMag() == ["0.0 %"]


def test_a_batch_with_an_untouched_new_dry_mass_dispersion_runs(tmp_path):
    """The case found while building the density scale: template 25, one
    run, its dry mass uniform in [150, 150] (a dispersion as the form starts
    it). Run 0 failed before; now it runs and draws 150 kg."""
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _template_25(num_runs=1, duration_days=0.001)
    name = scenario.spacecraft[0].name
    scenario.monte_carlo.dispersions = [DispersionConfig(spacecraft=name, quantity="dry_mass_kg", kind="uniform",
                                                         bounds=[150.0, 150.0])]
    scenario.validate()
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.drawn[0][f"{name} dry mass [kg]"] == pytest.approx(150.0)


# -- Maneuver execution errors (Monte Carlo plan C1, decisions MC-42 to MC-44) --


def _with_burns(num_runs=1, burns=1, **monte_carlo):
    """A 3-minute run of sat-1 with ``burns`` maneuvers of 10 m/s along the
    velocity, each after a minute of flight, and the given batch settings."""
    scenario = _short(_scenario(), duration_s=60.0 * (burns + 1), num_runs=num_runs, **monte_carlo)
    sequence = [Command(kind="propagate", params={"duration_days": 60.0 / 86400.0})]  # [day]
    for _ in range(burns):
        sequence += [Command(kind="maneuver", params={"spacecraft": "sat-1", "delta_v_m_s": [10.0, 0.0, 0.0],
                                                      "frame": "vnb"}),
                     Command(kind="propagate", params={"duration_days": 60.0 / 86400.0})]  # [day]
    scenario.mission_sequence = sequence
    return scenario


def test_the_burn_errors_turn_and_scale_the_commanded_delta_v():
    """engine.burn_errors: a magnitude error of +10 % makes a burn 10 %
    larger; a direction error turns it by the angle it records and keeps
    its size; one seed draws the same errors again; a zero burn stays zero
    and still takes its draws, so the next burn keeps its own."""
    import numpy as np

    from spacemissionstudio.engine.burn_errors import BurnErrors

    magnitude = DispersionConfig("sat-1", "burn_magnitude_error", "uniform", bounds=[10.0, 10.0])
    direction = DispersionConfig("sat-1", "burn_direction_error", "normal", std_deviation=2.0)

    def errors(seed):
        made = BurnErrors("sat-1", magnitude, direction)
        made.magnitude_seed, made.direction_seed = seed, seed + 1
        return made

    first = errors(7)
    commanded = np.array([3.0, -4.0, 12.0])  # [m/s]
    executed = first.apply(commanded, "mission_sequence[1]")
    assert np.linalg.norm(executed) == pytest.approx(1.1 * 13.0, rel=1e-12)  # [m/s]
    angle = math.degrees(math.acos(np.dot(executed, commanded) / np.linalg.norm(executed) / 13.0))
    entry = first.applied[0]
    assert entry["direction_error_deg"] == pytest.approx(angle, abs=1e-9) and 0.0 < angle < 10.0
    assert entry["magnitude_error_pct"] == 10.0 and entry["command"] == "mission_sequence[1]"
    assert entry["commanded_m_s"] == commanded.tolist() and entry["executed_m_s"] == executed.tolist()

    again = errors(7)
    assert again.apply(commanded).tolist() == executed.tolist()
    skipped = errors(7)
    assert skipped.apply(np.zeros(3)).tolist() == [0.0, 0.0, 0.0]
    second = first.apply(commanded)
    assert skipped.apply(commanded).tolist() == second.tolist()  # the second burn's draws are the same
    assert first.drawn() == {"sat-1 burn 1 magnitude error [%]": 10.0,
                             "sat-1 burn 1 direction error [deg]": entry["direction_error_deg"],
                             "sat-1 burn 2 magnitude error [%]": 10.0,
                             "sat-1 burn 2 direction error [deg]": first.applied[1]["direction_error_deg"]}
    only_magnitude = BurnErrors("sat-1", magnitude)
    only_magnitude.magnitude_seed = 3
    assert only_magnitude.apply(commanded).tolist() == (commanded * 1.1).tolist()
    assert list(only_magnitude.drawn()) == ["sat-1 burn 1 magnitude error [%]"]


def test_a_normal_magnitude_error_does_not_turn_a_burn_round():
    """Without bounds, a normal magnitude error is held at -100 % or above:
    a mean of -90 % with a 1-sigma of 50 % would otherwise reverse many
    burns. With bounds, the draw stays inside them."""
    import numpy as np

    from spacemissionstudio.engine.burn_errors import BurnErrors

    errors = BurnErrors("sat-1", DispersionConfig("sat-1", "burn_magnitude_error", "normal", mean=-90.0,
                                                  std_deviation=50.0))
    errors.magnitude_seed = 11
    for _ in range(200):
        assert np.dot(errors.apply([1.0, 0.0, 0.0]), [1.0, 0.0, 0.0]) >= 0.0
    assert min(entry["magnitude_error_pct"] for entry in errors.applied) == -100.0
    bounded = BurnErrors("sat-1", DispersionConfig("sat-1", "burn_magnitude_error", "normal", mean=0.0,
                                                   std_deviation=5.0, bounds=[-1.0, 1.0]))
    bounded.magnitude_seed = 11
    for _ in range(50):
        bounded.apply([1.0, 0.0, 0.0])
    values = [entry["magnitude_error_pct"] for entry in bounded.applied]
    assert min(values) == -1.0 and max(values) == 1.0


def test_a_drawn_magnitude_error_reaches_the_burn_of_the_run(tmp_path):
    """The Controller's draw reaches the Mission Sequence's burn: a 1-run
    batch whose magnitude error can only be +10 % flies what a plain run
    with an 11 m/s burn flies, to 1e-6 m at every kept sample. The summary
    keeps the burn's drawn error under its label."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.mission_engine import MissionEngine

    scenario = _with_burns()
    scenario.monte_carlo.dispersions = [DispersionConfig("sat-1", "burn_magnitude_error", "uniform",
                                                         bounds=[10.0, 10.0])]
    scenario.validate()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch") == []
    batch = mcr.load(tmp_path / "batch")
    assert batch.drawn == [{"sat-1 burn 1 magnitude error [%]": 10.0}]

    plain = _with_burns()
    plain.mission_sequence[1].params["delta_v_m_s"] = [11.0, 0.0, 0.0]  # [m/s]
    result, _summary = MissionEngine(plain).run()
    position = _position_at_kept_samples(result, "sat-1", batch.time_s)
    assert np.max(np.abs(position - batch.positions["sat-1"][0])) <= 1e-6  # [m]
    nominal, _summary = MissionEngine(_with_burns()).run()
    assert np.max(np.abs(_position_at_kept_samples(nominal, "sat-1", batch.time_s) - position)) > 50.0  # [m] 1 m/s for 60 s


def test_the_burn_errors_reach_a_lambert_transfer():
    """A lambert_transfer executes its solved delta-V with the errors: +10 %
    on its size and turned by the recorded angle. Without errors it
    executes the solution as before."""
    from types import SimpleNamespace

    import numpy as np
    from Basilisk.utilities import orbitalMotion

    from spacemissionstudio.engine.burn_errors import BurnErrors
    from spacemissionstudio.engine.mission_engine import MissionEngine

    from test_lambert_transfer import _MU, _R_EARTH, _build_spacecraft_with_state

    oe = orbitalMotion.ClassicElements()
    oe.a, oe.e, oe.i = 10000.0e3, 0.001, math.radians(5.0)  # [m], [-], [rad]
    oe.Omega, oe.omega, oe.f = math.radians(10.0), math.radians(10.0), math.radians(10.0)  # [rad]
    r_bn_n, v_bn_n = orbitalMotion.elem2rv(_MU, oe)
    command = Command(kind="lambert_transfer", params={"spacecraft": "sat-1", "time_of_flight_s": 2490.0,
                                                       "target_position_m": [-(_R_EARTH + 200.0e3), 0.0, 0.0]})

    def burn(errors):
        _sim, sc_object = _build_spacecraft_with_state(r_bn_n, v_bn_n)
        service = SimpleNamespace(mu=_MU, spacecraft_handles={"sat-1": SimpleNamespace(sc_object=sc_object)},
                                  burn_errors=errors)
        MissionEngine._run_lambert_transfer(SimpleNamespace(service=service), command, summary=None, path="test")
        velocity = sc_object.dynManager.getStateObject(sc_object.hub.nameOfHubVelocity).getState()
        return np.asarray(velocity, dtype=float).ravel() - np.asarray(v_bn_n, dtype=float)

    solved = burn({})
    errors = BurnErrors("sat-1", DispersionConfig("sat-1", "burn_magnitude_error", "uniform", bounds=[10.0, 10.0]),
                        DispersionConfig("sat-1", "burn_direction_error", "normal", std_deviation=1.0))
    errors.magnitude_seed, errors.direction_seed = 1, 2
    executed = burn({"sat-1": errors})
    assert errors.applied[0]["commanded_m_s"] == pytest.approx(solved.tolist(), rel=1e-12)
    assert np.linalg.norm(executed) == pytest.approx(1.1 * np.linalg.norm(solved), rel=1e-9)
    angle = math.degrees(math.acos(np.dot(executed, solved) / np.linalg.norm(executed) / np.linalg.norm(solved)))
    assert angle == pytest.approx(errors.applied[0]["direction_error_deg"], abs=1e-6) and angle > 0.0


def test_a_seeded_batch_draws_the_same_burn_errors_again_and_its_cases_run_again(tmp_path):
    """Reproducibility with the batch seed: one seed gives the same burn
    errors and trajectories twice, another seed other errors; each run draws
    the errors of each of its two burns; the run<N>.json holds the seeds; and
    each case, run again, flies as the batch flew it."""
    import json

    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def batch(folder, seed):
        scenario = _with_burns(num_runs=3, burns=2, seed=seed)
        scenario.monte_carlo.dispersions = [
            DispersionConfig("sat-1", "burn_magnitude_error", "normal", mean=0.0, std_deviation=2.0),
            DispersionConfig("sat-1", "burn_direction_error", "normal", std_deviation=1.0)]
        scenario.validate()
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / folder) == []
        return scenario, mcr.load(tmp_path / folder)

    scenario, first = batch("first", 37)
    _, again = batch("again", 37)
    _, other = batch("other", 38)
    assert mcr.folder_state(tmp_path / "first") == "batch"  # the burn errors' file is a batch file
    labels = [f"sat-1 burn {n} {what}" for n in (1, 2) for what in ("magnitude error [%]", "direction error [deg]")]
    assert all(sorted(drawn) == sorted(labels) for drawn in first.drawn)
    values = [[drawn[label] for label in labels] for drawn in first.drawn]
    assert len({tuple(row) for row in values}) == 3 and all(len(set(row)) == 4 for row in values)
    assert [[drawn[label] for label in labels] for drawn in again.drawn] == values
    assert np.array_equal(first.positions["sat-1"], again.positions["sat-1"])
    assert all(a != b for a, b in zip(values, ([drawn[label] for label in labels] for drawn in other.drawn)))
    params = json.loads((tmp_path / "first" / "run0.json").read_text())
    assert {key for key in params if "get_burn_errors_" in key} == {"get_burn_errors_sat_1().magnitude_seed",
                                                                   "get_burn_errors_sat_1().direction_seed"}

    from spacemissionstudio.engine import monte_carlo_report as report

    columns, rows = mcr.run_table(first, outcomes=True)
    assert [[row[columns.index(label)] for label in labels] for row in rows] == values
    record = report.build(first, tmp_path / "first")
    assert [(d["quantity"], d["unit"]) for d in record["dispersions"]] == [("burn_magnitude_error", "%"),
                                                                         ("burn_direction_error", "deg")]
    json.dumps(record, allow_nan=False)

    for k, case in enumerate(first.runs):
        result, _summary = monte_carlo.replay_case(scenario, tmp_path / "first", case)
        position = _position_at_kept_samples(result, "sat-1", first.time_s)
        assert np.max(np.abs(position - first.positions["sat-1"][k])) <= 1e-6  # [m]


def test_a_burn_error_without_a_burn_is_refused_by_the_engine_too():
    """The engine checks again what Scenario.validate refuses: the error of
    a spacecraft that has no burn in the Mission Sequence."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _with_burns(burns=0)
    dispersion = DispersionConfig("sat-1", "burn_direction_error", "normal", std_deviation=1.0)
    scenario.monte_carlo.dispersions = [dispersion]
    with pytest.raises(monte_carlo.MonteCarloError, match="has no enabled maneuver or lambert_transfer"):
        monte_carlo._build_dispersion(dispersion, scenario)


# -- Thruster force and misalignment (Monte Carlo plan C1, decision MC-45) ------------------------


_TEMPLATE_11 = "11_thruster_attitude_control.json"


def _template_11(num_runs=1, duration_s=60.0, **monte_carlo):
    """Template 11 (eight thrusters control the attitude), shortened."""
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
                             / _TEMPLATE_11)
    scenario.sim_settings.duration_days = duration_s / 86400.0  # [day]
    scenario.monte_carlo = MonteCarloConfig(enabled=True, num_runs=num_runs, **monte_carlo)
    return scenario


def test_the_drawn_thruster_errors_reach_the_thrusters_that_fly():
    """Each thruster draws its own force error and misalignment; the values
    the Controller sets reach the ThrusterDynamicEffector of the run: its
    MaxThrust is the nominal times 1 + e/100 and its direction is turned by
    the angle the summary shows. The flight software keeps the nominal
    thrust (its configuration message was built before the draw)."""
    import json

    import numpy as np
    from Basilisk.utilities.MonteCarlo.Controller import SimulationExecutor

    from spacemissionstudio.engine import monte_carlo

    scenario = _template_11()
    force = DispersionConfig("sat-1", "thruster_force_error", "uniform", bounds=[10.0, 10.0])
    turn = DispersionConfig("sat-1", "thruster_misalignment", "normal", std_deviation=2.0)
    scenario.monte_carlo.dispersions = [force, turn]
    scenario.validate()
    built = [d for dispersion in scenario.monte_carlo.dispersions
             for d in monte_carlo._build_dispersions(dispersion, scenario)]
    assert len(built) == 16  # eight thrusters, two quantities
    sim = monte_carlo._create_sim(scenario)
    params = {d.getName(): d.generateString(sim) for d in built}
    for name, value in params.items():
        SimulationExecutor.applyModification(sim, name, value)
    effector = sim._spacemissionstudio_service.spacecraft_handles["sat-1"].thruster_effector
    thrusters = [a for a in scenario.spacecraft[0].actuators if a.kind == "thruster"]
    drawn = monte_carlo._drawn_values(params, scenario, monte_carlo._central_body_mu(scenario))
    assert len(drawn) == 16
    angles = []
    for index, thruster in enumerate(thrusters):
        data = effector.thrusterData[index]
        assert data.MaxThrust == pytest.approx(1.1 * thruster.params["MaxThrust"], rel=1e-12)
        assert drawn[f"sat-1 thruster {thruster.name} force error [%]"] == pytest.approx(10.0, abs=1e-9)
        direction = np.asarray(data.thrDir_B, dtype=float).ravel()
        nominal = np.asarray(thruster.params["tHat_B"], dtype=float)
        assert np.linalg.norm(direction) == pytest.approx(np.linalg.norm(nominal), rel=1e-12)
        angle = math.degrees(math.acos(min(1.0, np.dot(direction, nominal) / np.linalg.norm(nominal) ** 2)))
        assert drawn[f"sat-1 thruster {thruster.name} misalignment [deg]"] == pytest.approx(angle, abs=1e-6)
        angles.append(angle)
    assert len(set(angles)) == 8 and 0.0 < max(angles) < 12.0  # each thruster its own draw
    json.dumps(params)  # run<N>.json holds them


def test_a_seeded_batch_draws_the_same_thruster_errors_again_and_they_change_the_attitude(tmp_path):
    """Two batches of one seed draw the same errors per thruster and fly the
    same; another seed draws others; a case runs again as the batch flew it;
    and the attitude of a case with errors is not the nominal attitude."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def batch(folder, seed):
        scenario = _template_11(num_runs=2, seed=seed)
        scenario.monte_carlo.dispersions = [
            DispersionConfig("sat-1", "thruster_force_error", "normal", mean=0.0, std_deviation=20.0),
            DispersionConfig("sat-1", "thruster_misalignment", "normal", std_deviation=5.0)]
        scenario.validate()
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / folder) == []
        return scenario, mcr.load(tmp_path / folder)

    scenario, first = batch("first", 41)
    _, again = batch("again", 41)
    _, other = batch("other", 42)
    assert all(len(drawn) == 16 for drawn in first.drawn) and first.drawn == again.drawn
    assert np.array_equal(first.positions["sat-1"], again.positions["sat-1"])
    assert all(a != b for a, b in zip(first.drawn[0].values(), other.drawn[0].values()))
    assert mcr.folder_state(tmp_path / "first") == "batch"

    replayed, _summary = monte_carlo.replay_case(scenario, tmp_path / "first", 0)
    position = _position_at_kept_samples(replayed, "sat-1", first.time_s)
    assert np.max(np.abs(position - first.positions["sat-1"][0])) <= 1e-6  # [m]
    plain = _template_11()
    nominal, _summary = monte_carlo._fly(_initialized(plain))
    sigma = np.asarray(replayed.series["sat-1.attitude_sigma_BN"].data)
    assert np.max(np.abs(sigma - np.asarray(nominal.series["sat-1.attitude_sigma_BN"].data))) > 1e-6


def _initialized(scenario):
    """An initialized SimulationService of ``scenario``, as a batch's run starts."""
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(scenario)
    service.build(initialize=False)
    service.initialize()
    return service


def test_a_thruster_error_without_thrusters_that_fly_is_refused_by_the_engine_too():
    """The engine checks again what Scenario.validate refuses: a spacecraft
    whose run builds no thrusters."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _scenario()
    dispersion = DispersionConfig("sat-1", "thruster_misalignment", "normal", std_deviation=1.0)
    scenario.monte_carlo.dispersions = [dispersion]
    with pytest.raises(monte_carlo.MonteCarloError, match="has no thrusters that the run builds"):
        monte_carlo._build_dispersions(dispersion, scenario)


# -- Reaction-wheel friction and torque bias (Monte Carlo plan C1, decision MC-46) -----------------


def _template_07_wheels(num_runs=1, duration_s=120.0, **monte_carlo):
    """Template 07 (four reaction wheels in Sun-safe pointing), shortened."""
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
                             / _TEMPLATE_07)
    scenario.sim_settings.duration_days = duration_s / 86400.0  # [day]
    scenario.monte_carlo = MonteCarloConfig(enabled=True, num_runs=num_runs, **monte_carlo)
    return scenario


def test_the_drawn_wheel_friction_and_bias_reach_the_wheels():
    """Each wheel draws its own friction and torque bias. The friction is the
    fCoulomb the wheel effector flies; the bias is added to each wheel's
    commanded torque between the flight software and the wheels, and the
    wheels apply the sum."""
    import numpy as np
    from Basilisk.utilities.MonteCarlo.Controller import SimulationExecutor

    from spacemissionstudio.engine import monte_carlo

    scenario = _template_07_wheels()
    scenario.monte_carlo.dispersions = [
        DispersionConfig("sat-1", "wheel_coulomb_friction", "uniform", bounds=[0.001, 0.003]),
        DispersionConfig("sat-1", "wheel_torque_bias", "normal", mean=0.0, std_deviation=0.002)]
    scenario.validate()
    built = [d for dispersion in scenario.monte_carlo.dispersions
             for d in monte_carlo._build_dispersions(dispersion, scenario)]
    assert len(built) == 8  # two values for each of the four wheels
    sim = monte_carlo._create_sim(scenario)
    params = {d.getName(): d.generateString(sim) for d in built}
    for name, value in params.items():
        SimulationExecutor.applyModification(sim, name, value)
    drawn = monte_carlo._drawn_values(params, scenario, monte_carlo._central_body_mu(scenario))
    handle = sim._spacemissionstudio_service.spacecraft_handles["sat-1"]
    biases = []
    for index, wheel in enumerate(("rw-1", "rw-2", "rw-3", "rw-4")):
        friction = drawn[f"sat-1 wheel {wheel} Coulomb friction [N*m]"]
        assert 0.001 <= friction <= 0.003
        assert handle.rw_state_effector.ReactionWheelData[index].fCoulomb == friction
        biases.append(drawn[f"sat-1 wheel {wheel} torque bias [N*m]"])
        assert handle.wheel_torque_bias.wheels[index].torque == biases[-1]
    assert len(set(biases)) == 4

    service = sim._spacemissionstudio_service
    service.initialize()
    service.scSim.ConfigureStopTime(int(30e9))  # [ns]
    service.scSim.ExecuteSimulation()
    module = handle.wheel_torque_bias
    # The wheels apply what the module wrote at the start of the last step (biased command).
    applied = np.asarray(module.cmdOutMsg.read().motorTorque[:4])  # [N*m]
    u_current = [handle.rw_state_effector.rwOutMsgs[i].read().u_current for i in range(4)]  # [N*m]
    assert u_current == pytest.approx(applied.tolist(), abs=1e-12)
    # The flight software has written its next command since; the module adds the bias to it.
    module.UpdateState(int(31e9))  # [ns]
    commanded = np.asarray(module.cmdInMsg().motorTorque[:4])  # [N*m]
    biased = np.asarray(module.cmdOutMsg.read().motorTorque[:4])  # [N*m]
    assert biased - commanded == pytest.approx(biases, abs=1e-15)


def test_a_seeded_batch_draws_the_same_wheel_errors_again_and_they_change_the_wheels(tmp_path):
    """One seed draws the same eight wheel values twice, another seed others; a
    case runs again as the batch flew it; and its wheel speeds are not the
    nominal run's."""
    import numpy as np

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def batch(folder, seed):
        scenario = _template_07_wheels(num_runs=2, seed=seed)
        scenario.monte_carlo.dispersions = [
            DispersionConfig("sat-1", "wheel_coulomb_friction", "normal", mean=0.002, std_deviation=0.001),
            DispersionConfig("sat-1", "wheel_torque_bias", "uniform", bounds=[-0.005, 0.005])]
        scenario.validate()
        assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / folder) == []
        return scenario, mcr.load(tmp_path / folder)

    scenario, first = batch("first", 5)
    _, again = batch("again", 5)
    _, other = batch("other", 6)
    assert all(len(drawn) == 8 for drawn in first.drawn) and first.drawn == again.drawn
    assert all(value >= 0.0 for drawn in first.drawn for label, value in drawn.items() if "friction" in label)
    assert all(a != b for a, b in zip(first.drawn[0].values(), other.drawn[0].values()))
    replayed, _summary = monte_carlo.replay_case(scenario, tmp_path / "first", 1)
    position = _position_at_kept_samples(replayed, "sat-1", first.time_s)
    assert np.max(np.abs(position - first.positions["sat-1"][1])) <= 1e-6  # [m]
    nominal, _summary = monte_carlo._fly(_initialized(_template_07_wheels()))
    speeds = np.asarray(replayed.series["sat-1.rw_speeds"].data)
    assert np.max(np.abs(speeds - np.asarray(nominal.series["sat-1.rw_speeds"].data))) > 1e-3  # [rad/s]


def test_a_batch_without_a_wheel_bias_builds_no_bias_module():
    """The torque bias module is built only for a batch with the bias: a
    friction alone, and a plain run, keep the wheels' command as before."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _template_07_wheels()
    scenario.monte_carlo.dispersions = [DispersionConfig("sat-1", "wheel_coulomb_friction", "uniform",
                                                         bounds=[0.001, 0.001])]
    sim = monte_carlo._create_sim(scenario)
    assert sim._spacemissionstudio_service.spacecraft_handles["sat-1"].wheel_torque_bias is None
    assert not hasattr(sim, "get_wheel_bias_sat_1")


# -- Propellant load and centre of mass (Monte Carlo plan C1, decision MC-47) ----------------------


def _template(name, num_runs=1, duration_s=60.0, **monte_carlo):
    """A template by file name, shortened, with the given batch settings."""
    from pathlib import Path

    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
                             / name)
    scenario.sim_settings.duration_days = duration_s / 86400.0  # [day]
    scenario.monte_carlo = MonteCarloConfig(enabled=True, num_runs=num_runs, **monte_carlo)
    return scenario


def test_a_drawn_propellant_load_is_the_tanks_starting_mass(tmp_path):
    """Template 17 (a fuel tank feeds the attitude thrusters): a batch whose
    load can only be 0.8 kg starts each run with 0.8 kg in the tank, not the
    configured 0.5 kg, and the tank drains from there. The summary keeps
    the drawn load under its label."""
    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    scenario = _template("17_fuel_tank_depletion.json", seed=3)
    scenario.monte_carlo.dispersions = [DispersionConfig("sat-1", "propellant_mass_kg", "uniform",
                                                         bounds=[0.8, 0.8])]
    scenario.validate()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.drawn == [{"sat-1 propellant mass [kg]": 0.8}]
    replayed, _summary = monte_carlo.replay_case(scenario, tmp_path, 0)
    fuel = replayed.series["sat-1.fuel_mass_remaining"].data
    assert float(fuel[0][0]) == pytest.approx(0.8, abs=1e-6)  # [kg]
    assert float(fuel[-1][0]) < 0.8  # [kg] the thrusters burned some
    nominal, _summary = monte_carlo._fly(_initialized(_template("17_fuel_tank_depletion.json")))
    assert float(nominal.series["sat-1.fuel_mass_remaining"].data[0][0]) == pytest.approx(0.5, abs=1e-6)


def test_a_drawn_centre_of_mass_is_added_to_the_configured_one_and_changes_the_attitude(tmp_path):
    """Template 11: the drawn offset on each axis is added to the configured
    centre of mass (here [0, 0, 0]) and reaches the hub; a seeded batch draws
    it again; its attitude is not the nominal one."""
    import numpy as np
    from Basilisk.utilities.MonteCarlo.Controller import SimulationExecutor

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr

    def scenario_with(**fields):
        scenario = _template("11_thruster_attitude_control.json", num_runs=2, seed=9)
        scenario.spacecraft[0].center_of_mass_b_m = [0.01, 0.0, -0.02]  # [m]
        scenario.monte_carlo.dispersions = [DispersionConfig("sat-1", "center_of_mass_b_m", **fields)]
        scenario.validate()
        return scenario

    scenario = scenario_with(kind="uniform", bounds=[0.05, 0.05])
    dispersion = monte_carlo._build_dispersions(scenario.monte_carlo.dispersions[0], scenario)[0]
    sim = monte_carlo._create_sim(scenario)
    SimulationExecutor.applyModification(sim, dispersion.getName(), dispersion.generateString(sim))
    hub = sim._spacemissionstudio_service.spacecraft_handles["sat-1"].sc_object.hub
    assert np.asarray(hub.r_BcB_B, dtype=float).ravel() == pytest.approx([0.06, 0.05, 0.03], abs=1e-12)  # [m]

    scenario = scenario_with(kind="normal", std_deviation=0.02)
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "first") == []
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "again") == []
    first, again = mcr.load(tmp_path / "first"), mcr.load(tmp_path / "again")
    labels = [f"sat-1 centre of mass {axis} [m]" for axis in "xyz"]
    assert all(sorted(drawn) == labels for drawn in first.drawn) and first.drawn == again.drawn
    assert first.drawn[0] != first.drawn[1]
    replayed, _summary = monte_carlo.replay_case(scenario, tmp_path / "first", 0)
    nominal_scenario = _template("11_thruster_attitude_control.json")
    nominal_scenario.spacecraft[0].center_of_mass_b_m = [0.01, 0.0, -0.02]  # [m]
    nominal, _summary = monte_carlo._fly(_initialized(nominal_scenario))
    sigma = np.asarray(replayed.series["sat-1.attitude_sigma_BN"].data)
    assert np.max(np.abs(sigma - np.asarray(nominal.series["sat-1.attitude_sigma_BN"].data))) > 1e-9


def test_a_propellant_draw_without_a_tank_is_refused_by_the_engine_too():
    """The engine checks again what Scenario.validate refuses: a spacecraft
    without a fuel tank that the run builds."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _scenario()
    dispersion = DispersionConfig("sat-1", "propellant_mass_kg", "uniform", bounds=[0.1, 0.2])
    scenario.monte_carlo.dispersions = [dispersion]
    with pytest.raises(monte_carlo.MonteCarloError, match="has no fuel tank that the run builds"):
        monte_carlo._build_dispersions(dispersion, scenario)


# -- Custom outcomes (Monte Carlo plan C2, decision MC-48) --------------------------------------------


def test_a_batch_keeps_its_custom_outcomes_and_judges_a_requirement_on_them(tmp_path):
    """Template 07 with two custom outcomes (the largest wheel speed vector
    and the final x body rate) and a requirement on the first: each run keeps
    both, equal to the same reductions of the case run again, with the
    series' units; the requirement is judged on them."""
    import math as _math

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_requirements as requirements
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.schema.scenario import MonteCarloOutcomeConfig, MonteCarloRequirementConfig

    scenario = _template_07_wheels(num_runs=2, seed=4)
    scenario.monte_carlo.dispersions = [DispersionConfig("sat-1", "wheel_torque_bias", "normal", mean=0.0,
                                                         std_deviation=0.002)]
    scenario.monte_carlo.outcomes = [
        MonteCarloOutcomeConfig("peak_wheel_speed", "sat-1", "rw_speeds", "maximum_magnitude"),
        MonteCarloOutcomeConfig("final_rate_x", "sat-1", "body_rate_omega_BN_B", "final", "x")]
    scenario.monte_carlo.requirements = [MonteCarloRequirementConfig("R-WHEEL", "sat-1", "peak_wheel_speed",
                                                                     at_most=1.0e6, confidence=0.9)]
    scenario.validate()
    assert monte_carlo.run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    assert batch.outcome_units["sat-1.peak_wheel_speed"] == "rad/s"
    for k, case in enumerate(batch.runs):
        replayed, _summary = monte_carlo.replay_case(scenario, tmp_path, case)
        values, _units = monte_carlo.run_outcomes(replayed, scenario.monte_carlo.outcomes)
        for key in ("sat-1.peak_wheel_speed", "sat-1.final_rate_x"):
            assert _math.isfinite(batch.outcomes[k][key])
            assert values[key] == pytest.approx(batch.outcomes[k][key], rel=1e-9, abs=1e-15)
    assert batch.outcomes[0]["sat-1.peak_wheel_speed"] != batch.outcomes[1]["sat-1.peak_wheel_speed"]
    [judged] = requirements.evaluate(batch)
    assert (judged.outcome, judged.unit, judged.evaluated, judged.not_met) == ("peak_wheel_speed", "rad/s", 2, 0)


def _mass_batch(seed=None):
    """A short batch of four cases with a dispersed dry mass and the given batch seed."""
    scenario = _short(_scenario(), num_runs=4, seed=seed)
    scenario.monte_carlo.dispersions = [DispersionConfig(spacecraft="sat-1", quantity="dry_mass_kg", kind="uniform",
                                                         bounds=[90.0, 110.0])]  # [kg]
    return scenario


@pytest.mark.parametrize("seed", [None, 7])
def test_added_cases_draw_what_a_bigger_batch_draws(tmp_path, seed):
    """Two cases, then two cases added (Monte Carlo plan C3, decision
    MC-49), give the batch that four cases in one go give: the same draws
    per case, the same summary; the added cases' message files beside the
    batch's (audit 2026-12 BLD-01), the provenance lists the addition and
    those files. With Basilisk's own seeding and with a batch seed."""
    import dataclasses
    import json

    import numpy as np
    import pandas as pd

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import ADDED_CASES_KEY, add_cases, run_monte_carlo

    scenario = _mass_batch(seed)
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "whole") == []
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), tmp_path / "grown") == []
    assert add_cases(scenario, tmp_path / "grown", 2) == []

    whole, grown = mcr.load(tmp_path / "whole"), mcr.load(tmp_path / "grown")
    assert grown.runs == whole.runs == [0, 1, 2, 3]
    assert grown.drawn == whole.drawn
    assert np.array_equal(grown.time_s, whole.time_s)
    assert np.array_equal(grown.positions["sat-1"], whole.positions["sat-1"])
    assert np.array_equal(grown.velocities["sat-1"], whole.velocities["sat-1"])
    assert grown.outcomes == whole.outcomes and grown.data_files == whole.data_files
    assert len({row["sat-1 dry mass [kg]"] for row in grown.drawn}) == 4
    for case in range(4):
        assert (json.loads((tmp_path / "grown" / f"run{case}.json").read_text())
                == json.loads((tmp_path / "whole" / f"run{case}.json").read_text()))
    batch_messages = pd.read_pickle(tmp_path / "grown" / "sat-1.scState.r_BN_N.data")  # noqa: S301 -- this test's
    added_messages = pd.read_pickle(tmp_path / "grown" / "sat-1.scState.r_BN_N.added-2.data")  # noqa: S301 -- own
    assert sorted({int(run) for run, _ in batch_messages.columns}) == [0, 1]
    assert sorted({int(run) for run, _ in added_messages.columns}) == [2, 3]
    record = json.loads((tmp_path / "grown" / "archive.provenance.json").read_text())
    assert record["monte_carlo_settings"]["num_runs"] == 4
    [addition] = record[ADDED_CASES_KEY]
    assert (addition["first_case"], addition["count"]) == (2, 2)
    assert "sat-1.scState.r_BN_N.added-2.data" in addition["message_files"]
    assert all((tmp_path / "grown" / name).is_file() for name in addition["message_files"])
    assert mcr.folder_state(tmp_path / "grown") == "batch"


def test_a_crashed_added_case_keeps_its_case_number(tmp_path, monkeypatch):
    """Two cases, then two cases added in one process, of which the second
    crashes: it is case 3 (Basilisk 2.13.0 reports the case's index there,
    2.12.0 its place in the loop)."""
    import dataclasses

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import add_cases, run_monte_carlo

    scenario = _mass_batch()
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), tmp_path / "b") == []
    _second_run_crashes(monkeypatch)
    assert add_cases(scenario, tmp_path / "b", 2) == [3]
    batch = mcr.load(tmp_path / "b")
    assert batch.runs == [0, 1, 2] and batch.failed == [3]


def test_cases_are_added_only_to_a_batch_of_the_same_scenario(tmp_path):
    """A changed scenario, a folder without a batch, or no case to add is
    refused, and nothing is run."""
    import dataclasses

    from spacemissionstudio.engine.monte_carlo import MonteCarloError, add_cases, run_monte_carlo

    scenario = _mass_batch()
    with pytest.raises(MonteCarloError, match="no Monte Carlo batch"):
        add_cases(scenario, tmp_path / "empty", 2)
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=1), tmp_path / "b") == []
    with pytest.raises(MonteCarloError, match="at least 1"):
        add_cases(scenario, tmp_path / "b", 0)
    changed = _mass_batch()
    changed.spacecraft[0].dry_mass_kg = 101.0  # [kg]
    with pytest.raises(MonteCarloError, match="another scenario"):
        add_cases(changed, tmp_path / "b", 1)
    assert sorted(p.name for p in (tmp_path / "b").glob("run*.data")) == ["run0.data"]


class _Payload:
    """A pickle that creates ``marker`` when it is loaded: what a batch
    folder from someone else can hold in place of a run or message file
    (audit 2026-12 BLD-01). ``open`` stands in for any call."""

    def __init__(self, marker):
        self.marker = str(marker)

    def __reduce__(self):
        return (open, (self.marker, "w"))


@pytest.mark.parametrize("poisoned", ["run0.data", "sat-1.scState.r_BN_N.data"])
def test_adding_cases_never_loads_a_pickle_of_the_received_batch(tmp_path, poisoned):
    """Audit 2026-12 BLD-01 (security analysis S-04): a batch folder is
    handed over with its scenario, so its scenario hash matches; its old
    run files and message files are not this call's output. With either
    replaced by a pickle that runs code, adding cases runs nothing, and the
    old cases come from the pickle-free summary unchanged."""
    import dataclasses
    import gzip
    import pickle

    import numpy as np

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import add_cases, run_monte_carlo

    scenario = _mass_batch()
    folder, marker = tmp_path / "received", tmp_path / "PAYLOAD_RAN"
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), folder) == []
    before = mcr.load(folder)
    payload = pickle.dumps(_Payload(marker))
    (folder / poisoned).write_bytes(gzip.compress(payload) if poisoned.startswith("run") else payload)

    assert add_cases(scenario, folder, 2) == []
    assert not marker.exists()
    grown = mcr.load(folder)
    assert grown.runs == [0, 1, 2, 3]
    assert grown.drawn[:2] == before.drawn and grown.outcomes[:2] == before.outcomes
    assert np.array_equal(grown.positions["sat-1"][:2], before.positions["sat-1"])
    assert mcr.folder_state(folder) == "batch"


def test_cases_are_added_only_to_a_batch_whose_summary_holds_its_cases(tmp_path):
    """Audit 2026-12 BLD-01: the summary is the only source of a batch's
    cases when cases are added. Without it, or with one that does not hold
    the cases the provenance records, the addition is refused and nothing
    runs. Replacing the batch (--overwrite) removes the added cases' files."""
    import dataclasses

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, add_cases, run_monte_carlo

    scenario = _mass_batch()
    folder = tmp_path / "b"
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), folder) == []
    whole = mcr.load(folder)  # a summary of case 0 only, for a batch whose provenance records two cases
    mcr.save(dataclasses.replace(whole, runs=[0], drawn=whole.drawn[:1], outcomes=whole.outcomes[:1],
                                 data_files=whole.data_files[:1],
                                 positions={k: v[:1] for k, v in whole.positions.items()},
                                 velocities={k: v[:1] for k, v in whole.velocities.items()}), folder)
    with pytest.raises(MonteCarloError, match="does not hold cases 0 to 1"):
        add_cases(scenario, folder, 1)
    (folder / mcr.SUMMARY_JSON).unlink()
    with pytest.raises(MonteCarloError, match="with its summary"):
        add_cases(scenario, folder, 1)
    assert sorted(p.name for p in folder.glob("run*.data")) == ["run0.data", "run1.data"]

    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=1), folder,
                           overwrite=True) == []
    assert add_cases(scenario, folder, 1) == []
    assert list(folder.glob("*.added-1.data"))
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=1), folder,
                           overwrite=True) == []
    assert not list(folder.glob("*.added-*.data"))


def test_the_windows_check_of_added_cases_agrees_with_add_cases_and_an_added_case_runs_again(tmp_path):
    """Backlog item MC-L2 (decision MC-55): the window's check before Add
    cases... (no Basilisk) passes for a batch of the scenario as it is and
    refuses a changed scenario, a Latin hypercube batch and too many cases,
    as add_cases does. A case added counts as a case of the batch for Run
    this case, although the scenario keeps its own number of runs (it was
    refused as "the batch has no case 2")."""
    import dataclasses
    import json

    from spacemissionstudio.engine import monte_carlo_case
    from spacemissionstudio.engine.monte_carlo import ADDING_FOLDER, add_cases, run_monte_carlo
    from spacemissionstudio.gui import monte_carlo_process
    from spacemissionstudio.schema.scenario import MAX_MONTE_CARLO_RUNS

    assert monte_carlo_process.ADDING_FOLDER == ADDING_FOLDER
    scenario = _mass_batch()
    scenario.monte_carlo.num_runs = 2
    folder = tmp_path / "b"
    assert run_monte_carlo(scenario, scenario.monte_carlo, folder) == []
    assert monte_carlo_case.add_cases_refusal(scenario, folder, 1) == ""
    assert "at most" in monte_carlo_case.add_cases_refusal(scenario, folder, MAX_MONTE_CARLO_RUNS)
    changed = dataclasses.replace(scenario, name="changed")
    assert "the scenario changed since the batch" in monte_carlo_case.add_cases_refusal(changed, folder, 1)
    assert "has no archive.provenance.json" in monte_carlo_case.add_cases_refusal(scenario, tmp_path / "none", 1)
    assert monte_carlo_case.case_refusal(scenario, folder, 2).startswith("the batch has no case 2")

    assert add_cases(scenario, folder, 1) == []
    assert monte_carlo_case.batch_case_count(folder) == 3 and scenario.monte_carlo.num_runs == 2
    assert monte_carlo_case.case_refusal(scenario, folder, 2) == ""
    assert monte_carlo_case.case_refusal(scenario, folder, 3).startswith("the batch has no case 3")

    record = json.loads((folder / "archive.provenance.json").read_text())
    record["monte_carlo_settings"]["sampling"] = "latin_hypercube"
    (folder / "archive.provenance.json").write_text(json.dumps(record))
    assert "Latin hypercube" in monte_carlo_case.add_cases_refusal(scenario, folder, 1)


def test_added_cases_that_cannot_be_read_leave_the_batch_as_it_was(tmp_path, monkeypatch):
    """Audit 2026-12 BLD-01 review: the summary is the only source of a
    batch's cases when cases are added, so it and the provenance must count
    the same cases. When the added cases cannot be read for the summary,
    the addition is refused and the batch stays as it was (summary,
    provenance, files), so cases can still be added to it later."""
    import dataclasses
    import json

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import ADDING_FOLDER, MonteCarloError, add_cases, run_monte_carlo

    scenario = _mass_batch()
    folder = tmp_path / "b"
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), folder) == []
    names = sorted(p.name for p in folder.iterdir())
    provenance = (folder / "archive.provenance.json").read_text()

    def unreadable(*args, **kwargs):
        raise ValueError("a message file of the added cases is damaged")

    with monkeypatch.context() as patch:
        patch.setattr(monte_carlo, "collect_batch", unreadable)
        with pytest.raises(MonteCarloError, match="unchanged"):
            add_cases(scenario, folder, 2)
    assert sorted(p.name for p in folder.iterdir()) == names
    assert not (folder / ADDING_FOLDER).exists()
    assert (folder / "archive.provenance.json").read_text() == provenance
    assert json.loads(provenance)["monte_carlo_settings"]["num_runs"] == 2
    assert mcr.load(folder).runs == [0, 1]

    real_save, calls = mcr.save, []

    def full_disk_once(batch, where):
        calls.append(batch.runs)
        if len(calls) == 1:
            raise OSError(28, "No space left on device")
        return real_save(batch, where)

    with monkeypatch.context() as patch:  # the joined summary cannot be written: the batch's own is put back
        patch.setattr(mcr, "save", full_disk_once)
        with pytest.raises(MonteCarloError, match="No space left"):
            add_cases(scenario, folder, 2)
    assert calls == [[0, 1, 2, 3], [0, 1]]
    assert sorted(p.name for p in folder.iterdir()) == names
    assert (folder / "archive.provenance.json").read_text() == provenance
    assert mcr.load(folder).runs == [0, 1]

    assert add_cases(scenario, folder, 2) == []
    assert mcr.load(folder).runs == [0, 1, 2, 3]


# -- other sampling: a Latin hypercube design (plan C5, decision MC-51) ------------------------------------


def test_a_latin_hypercube_puts_one_run_in_each_stratum_of_each_dimension():
    """Each dimension of the design has one run in each of the N equal
    strata; the same seed gives the same design, another seed another."""
    import numpy as np

    from spacemissionstudio.engine.monte_carlo import latin_hypercube

    design = latin_hypercube(20, 3, 7)
    assert design.shape == (20, 3) and np.all((design >= 0.0) & (design < 1.0))
    for j in range(3):
        assert sorted(np.floor(design[:, j] * 20).astype(int)) == list(range(20))
    assert np.array_equal(latin_hypercube(20, 3, 7), design)
    assert not np.array_equal(latin_hypercube(20, 3, 8), design)
    assert latin_hypercube(1, 0, None).shape == (1, 0)


def test_only_one_number_uniform_and_normal_dispersions_are_designed():
    """The dry mass, a coefficient and the density scale take their values
    from the design; an attitude or a rate keeps Basilisk's draws. The
    dimensions follow the order of the dispersions."""
    from spacemissionstudio.engine.monte_carlo import _designed, _DesignedDispersion, _build_dispersions

    scenario = _template_07_with([
        {"quantity": "drag_coeff", "kind": "uniform", "bounds": [2.0, 3.0]},
        {"quantity": "angular_rate_bn_b", "kind": "normal", "std_deviation": 0.05},
        {"quantity": "srp_coeff", "kind": "normal", "mean": 1.3, "std_deviation": 0.05},
    ])
    built = [b for d in scenario.monte_carlo.dispersions for b in _build_dispersions(d, scenario)]
    designed = _designed(built, 5, 1)
    kinds = [isinstance(d, _DesignedDispersion) for d in designed]
    assert kinds == [True, False, True]
    assert [d.dimension for d in designed if isinstance(d, _DesignedDispersion)] == [0, 1]


@pytest.mark.parametrize("seed", [None, 11])
def test_a_latin_hypercube_batch_covers_each_stratum_once(tmp_path, seed):
    """Five runs with a uniform dry mass in [90, 110] kg: one run in each
    4 kg stratum.
    The provenance records the design, and cases cannot be added to it."""
    import json

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, add_cases, run_monte_carlo

    scenario = _mass_batch(seed)
    scenario.monte_carlo.num_runs = 5
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path, sampling="latin_hypercube") == []
    masses = [row["sat-1 dry mass [kg]"] for row in mcr.load(tmp_path).drawn]
    assert sorted(int((m - 90.0) // 4.0) for m in masses) == [0, 1, 2, 3, 4]  # [kg] 4 kg strata
    record = json.loads((tmp_path / "archive.provenance.json").read_text())
    assert record["monte_carlo_settings"]["sampling"] == "latin_hypercube"
    with pytest.raises(MonteCarloError, match="Latin hypercube"):
        add_cases(scenario, tmp_path, 1)


def test_a_designed_normal_dispersion_falls_once_in_each_fifth_of_its_distribution():
    """The normal value is mean + sigma Phi^-1(u), clipped to the bounds as
    Basilisk clips: with five runs, one value in each fifth of N(2.2, 0.1),
    and a note in sigma."""
    import statistics
    from types import SimpleNamespace

    from Basilisk.utilities.MonteCarlo.Dispersions import NormalDispersion

    from spacemissionstudio.engine.monte_carlo import CASE_INDEX_ATTRIBUTE, _DesignedDispersion

    inner = NormalDispersion("x", mean=2.2, stdDeviation=0.1, bounds=[0.0, 10.0])
    designed = _DesignedDispersion(inner, 0, 1, 5, 3)
    values = [designed.generate(SimpleNamespace(**{CASE_INDEX_ATTRIBUTE: k})) for k in range(5)]
    fifths = [statistics.NormalDist(2.2, 0.1).inv_cdf(q / 5) for q in range(1, 5)]
    assert sorted(sum(v > edge for edge in fifths) for v in values) == [0, 1, 2, 3, 4]
    assert all(note.endswith(" sigma") for note in designed.magnitude)
    with pytest.raises(Exception, match="no case of its design"):
        designed.generate(SimpleNamespace())


def test_the_scenarios_sampling_is_the_batchs(tmp_path):
    """monte_carlo.sampling (decision MC-52) is what a batch runs with when
    no sampling is given: a Latin hypercube scenario gives one run per
    stratum and records it."""
    import json

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import run_monte_carlo

    scenario = _mass_batch(5)
    scenario.monte_carlo.num_runs = 4
    scenario.monte_carlo.sampling = "latin_hypercube"
    scenario.validate()
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    masses = [row["sat-1 dry mass [kg]"] for row in mcr.load(tmp_path).drawn]
    assert sorted(int((m - 90.0) // 5.0) for m in masses) == [0, 1, 2, 3]  # [kg] 5 kg strata
    assert json.loads((tmp_path / "archive.provenance.json").read_text())[
        "monte_carlo_settings"]["sampling"] == "latin_hypercube"


@pytest.mark.skipif(os.name != "posix", reason="POSIX file owners and modes")
@pytest.mark.parametrize("tampering", ["another_owner", "writable_by_all", "a_link"])
def test_a_run_file_another_account_could_have_written_is_never_unpickled(tmp_path, monkeypatch, tampering):
    """Audit 2026-12 BLD-01, decision AR-7 (the deferred second layer): the
    batch's own run files are the only pickles the tool reads, but in a
    folder other accounts can write, a file could be swapped in while the
    batch runs. A run file owned by another account, writable by every
    account, or a link is not unpickled: its case counts as not finished,
    and the other case is read as before."""
    import dataclasses
    import gzip
    import pickle

    from spacemissionstudio.engine import monte_carlo
    from spacemissionstudio.engine.monte_carlo import collect_batch, run_monte_carlo

    scenario = _mass_batch()
    folder, marker = tmp_path / "batch", tmp_path / "PAYLOAD_RAN"
    assert run_monte_carlo(scenario, dataclasses.replace(scenario.monte_carlo, num_runs=2), folder) == []
    poisoned = folder / "run0.data"
    if tampering == "a_link":
        target = tmp_path / "elsewhere.data"
        target.write_bytes(gzip.compress(pickle.dumps(_Payload(marker))))
        poisoned.unlink()
        poisoned.symlink_to(target)
    else:
        poisoned.write_bytes(gzip.compress(pickle.dumps(_Payload(marker))))
    if tampering == "another_owner":
        owner = poisoned.stat().st_uid
        monkeypatch.setattr(monte_carlo.os, "getuid", lambda: owner + 1)
        (folder / "run1.data").unlink()  # it is this test's own; with the owner changed it would be refused too
    if tampering == "writable_by_all":
        poisoned.chmod(0o666)

    batch = collect_batch(scenario, folder, 2, [])
    assert not marker.exists()
    assert 0 in batch.failed
    if tampering != "another_owner":
        assert batch.runs == [1]


def test_a_batch_with_a_pointing_budget_keeps_each_runs_attitude_error_and_added_cases_join_it(tmp_path):
    """PEB-D (decision PE-38): a batch of a scenario with a pointing budget
    keeps each run's attitude error angle in its summary, on the strided
    times of the run's own series; added cases join it on the same times;
    the budget measures the indices over the runs (PE-39)."""
    import json
    from pathlib import Path

    import numpy as np

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine import pointing_budget
    from spacemissionstudio.engine.monte_carlo import add_cases, run_monte_carlo
    from spacemissionstudio.schema import load_scenario

    template = (Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
                / "19_sun_pointing_comms_link.json")
    data = json.loads(template.read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = 300.0 / 86400.0  # [day] 300 s
    data["monte_carlo"] = {"enabled": True, "num_runs": 2}
    sourced = {"value": 3600.0, "source": "test"}  # [arcsec]
    data["spacecraft"][0].setdefault("budgets", {})["pointing"] = {"requirements": [
        {"name": "APE", "limit_arcsec": sourced, "probability": {"value": 0.95, "source": "test"}}],
        "contributors": []}
    path = tmp_path / "pointing.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    scenario = load_scenario(path)
    name = scenario.spacecraft[0].name

    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path / "batch") == []
    batch = mcr.load(tmp_path / "batch")
    assert batch.pointing_series == {name: f"{name}.comms_pointing.pointing_error_deg"}
    errors, times = batch.pointing_errors_rad[name], batch.pointing_time_s[name]
    assert errors.shape == (2, times.size) and 0 < times.size <= mcr.MAX_SAMPLES
    assert np.isfinite(errors).all()

    assert add_cases(scenario, tmp_path / "batch", 1) == []
    grown = mcr.load(tmp_path / "batch")
    assert np.array_equal(grown.pointing_time_s[name], times)
    assert grown.pointing_errors_rad[name].shape == (3, times.size)
    assert np.array_equal(grown.pointing_errors_rad[name][:2], errors)
    assert np.array_equal(grown.pointing_errors_rad[name][2], errors[0])  # nothing is dispersed: the same run

    (measured,) = pointing_budget.batch_measured_indices(scenario.spacecraft[0], grown)
    assert measured.runs == 3 and measured.interpretation == "temporal" and measured.value_rad is not None


# -- Any module attribute (schema 33, transparency R6-19, decisions MCA-1 to MCA-4) ----------

def test_a_batch_draws_a_module_attribute_and_names_it_by_its_path(tmp_path):
    """An "attribute" dispersion draws one attribute of a module that Run ›
    Pipeline shows (here mrpFeedback's gain K) in Basilisk's unit; each run
    writes its draw there, and the batch's drawn values name it by its
    path. A target the build does not make, or an attribute that does not
    hold one number with a fraction, stops the run's sim with the reason."""
    import json

    from spacemissionstudio.engine import monte_carlo_results as mcr
    from spacemissionstudio.engine.monte_carlo import MonteCarloError, _create_sim, run_monte_carlo

    scenario = _template_07_with([], num_runs=3)
    scenario.monte_carlo.dispersions.append(DispersionConfig(spacecraft="", quantity="attribute", kind="uniform",
                                                             bounds=[0.05, 0.09], target="sat-1_mrpFeedback.K"))
    scenario.validate()
    assert run_monte_carlo(scenario, scenario.monte_carlo, tmp_path) == []
    batch = mcr.load(tmp_path)
    gains = [drawn["sat-1_mrpFeedback.K"] for drawn in batch.drawn]
    assert len(set(gains)) == 3 and all(0.05 <= k <= 0.09 for k in gains)
    for k, gain in enumerate(gains):
        params = json.loads((tmp_path / f"run{k}.json").read_text())
        assert float(params["get_module_sat_1_mrpFeedback().K"]) == pytest.approx(gain)
    for target, why in (("nowhere.K", "the build makes no module 'nowhere'"),
                        ("sat-1_mrpFeedback.controlLawType", "only an attribute that holds one number with a "
                                                             "fraction"),
                        ("sat-1_mrpFeedback.nothing", "has no attribute 'nothing'")):
        scenario.monte_carlo.dispersions[-1].target = target
        with pytest.raises(MonteCarloError, match=why):  # each run's sim is made so; the batch lists it as failed
            _create_sim(scenario)


# -- The paths each dispersion writes (transparency R6-20, decisions MCP-1 and MCP-2) -----------------


def test_the_written_paths_are_those_the_batch_builds_with_the_object_in_words():
    """written_paths lists one path per wheel, the attribute's own path, and
    the two orbit vectors; path_object says what each accessor gives. A
    dispersion the batch refuses raises its reason."""
    from spacemissionstudio.engine import monte_carlo

    scenario = _template_07_wheels()
    wheels = DispersionConfig("sat-1", "wheel_coulomb_friction", "uniform", bounds=[0.0, 1.0e-4])
    paths = monte_carlo.written_paths(wheels, scenario)
    assert paths == [f"get_wheels_sat_1().ReactionWheelData[{i}].fCoulomb" for i in range(4)]
    assert monte_carlo.path_object(paths[0], wheels) == "the reaction wheel effector of sat-1"
    attribute = DispersionConfig("", "attribute", "normal", mean=0.07, std_deviation=0.01,
                                 target="sat-1_mrpFeedback.K")
    assert monte_carlo.written_paths(attribute, scenario) == ["get_module_sat_1_mrpFeedback().K"]
    assert monte_carlo.path_object("get_module_sat_1_mrpFeedback().K", attribute) == "the module sat-1_mrpFeedback"
    orbit = DispersionConfig("sat-1", "orbit_elements", "normal", element_spread={"true_anomaly_deg": 0.1})
    assert monte_carlo.written_paths(orbit, scenario) == ["get_spacecraft_sat_1().hub.r_CN_NInit",
                                                          "get_spacecraft_sat_1().hub.v_CN_NInit"]
    thrusters = DispersionConfig("sat-1", "thruster_force_error", "normal", mean=0.0, std_deviation=1.0)
    with pytest.raises(monte_carlo.MonteCarloError, match="thruster"):
        monte_carlo.written_paths(thrusters, scenario)
