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
"""Series lineage (engine.lineage, engine.pipeline; slices TR-R1a-03 to
TR-R1a-07 and TR-R2-21, decisions TR-14 to TR-17 and TR-99): every series
of every template has a lineage whose references resolve, in a real run
each Basilisk module and message it names is in the simulation's
connection graph, and ``configured_by`` comes from the build journal."""

import re
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.config import registry
from spacemissionstudio.engine import build_journal, lineage, pipeline
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.engine.series_names import expected_series_names
from spacemissionstudio.engine.trace import Ref, field_known
from spacemissionstudio.schema import fields, load_scenario

_TOOL = Path(__file__).resolve().parent.parent
_TEMPLATES = sorted((_TOOL / "spacemissionstudio" / "scenarios" / "templates").glob("*.json"))


def _resolves(ref: Ref, scenario) -> bool:
    """A field ref names a field of the schema and, through its selectors,
    a spacecraft or a ground station of ``scenario``; a parameter ref a
    registered parameter."""
    if ref.kind == "parameter":
        try:
            registry.parameter(ref.name)
        except (KeyError, registry.ConfigError):
            return False
        return True
    if ref.kind != "field":
        return False
    names = {"spacecraft": [sc.name for sc in scenario.spacecraft],
             "ground_stations": [gs.name for gs in scenario.ground_stations]}
    for record, selector in re.findall(r"(\w+)\[([^\]]+)\]", ref.name):
        if selector not in names.get(record, [selector]) and not selector.isdigit():
            return False
    if field_known(ref.name):
        return True
    # A path into a field that holds a dictionary (an actuator's params), as the journal's coverage test reads it.
    indexed = re.sub(r"\b(spacecraft|ground_stations)\[([^\]]+)\]",
                     lambda m: f"{m.group(1)}[{names[m.group(1)].index(m.group(2))}]", ref.name)
    return fields.field_at(indexed) is not None


@pytest.mark.parametrize("path", _TEMPLATES, ids=lambda p: p.name[:2])
def test_every_series_of_every_template_has_a_lineage(path):
    """Each series that a template's run gives (``series_names``, checked
    against real runs) matches a rule; each lineage names its producer, a
    model page that exists, and references that resolve; a Basilisk series
    names its module, message and field; a computed series names its
    function."""
    scenario = load_scenario(path)
    for name in expected_series_names(scenario):
        found = lineage.lineage_of(name, scenario)
        assert found is not None, name
        assert found.producer in lineage.PRODUCERS, name
        assert (_TOOL / found.docs).is_file(), (name, found.docs)
        for ref in found.configured_by:
            assert _resolves(ref, scenario), (name, ref)
        if found.producer == "basilisk_message":
            assert found.module_class and found.model_tag and found.message and found.field, (name, found)
            assert found.recorder_interval_s == float(scenario.sim_settings.record_interval_s or 0.0)
        else:
            assert found.function.startswith("spacemissionstudio."), (name, found)
            assert found.recorder_interval_s is None
        if found.producer == "python_post":
            assert found.derived_from, name


def _hub_journal() -> build_journal.BuildJournal:
    """A journal by hand, as the build of template 01 records its hub."""
    journal = build_journal.BuildJournal()
    journal.record("sat-1", "hub.mHub", 10.0, build_journal.FIELD, "spacecraft[0].dry_mass_kg", unit="kg")
    journal.record("sat-1", "integrator.relTol", 1e-10, build_journal.PARAMETER,
                   "dynamics.integrator_relative_tolerance")
    return journal


def test_a_lineage_is_plain_data():
    """``to_dict`` is JSON and ``from_dict`` gives the lineage back."""
    scenario = load_scenario(_TEMPLATES[0])
    found = lineage.lineage_of("sat-1.position_N", scenario, units="m", frame="N", journal=_hub_journal())
    assert (found.producer, found.module_class, found.model_tag, found.message, found.field) == (
        "basilisk_message", "spacecraft.Spacecraft", "sat-1", "scStateOutMsg", "r_BN_N")
    assert Ref("field", "spacecraft[sat-1].dry_mass_kg") in found.configured_by
    assert lineage.SeriesLineage.from_dict(found.to_dict()) == found


def test_configured_by_comes_from_the_journal_not_from_a_table():
    """TR-R2-21: the rules hold no scenario field. ``configured_by`` is the
    sources of the module's ``FIELD`` and ``PARAMETER`` entries, in the
    order of the build, each once: the paths before a note, an index of a
    spacecraft or a ground station as its name, a part of the module (a
    gravity body) and its task with it, a path inside another one left
    out. Defaults name nothing. A shared module leaves out the other
    spacecraft, any module the other ground stations. Without a journal
    (or with the journal that is off) it is empty."""
    assert not hasattr(lineage.Rule, "fields") and not hasattr(lineage.Rule, "parameters")
    assert all("fields" not in rule.__dataclass_fields__ for rule in lineage.RULES)
    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith("05_")))
    chief, follower = (sc.name for sc in scenario.spacecraft)
    journal = build_journal.BuildJournal()
    record = journal.record
    record("dynTask", "TaskData.TaskPeriod", 10**9, build_journal.FIELD, "sim_settings.dynamics_task_rate_s (s to ns)")
    record("gravBody.earth", "planetName", "earth_planet_data", build_journal.FIELD, "gravity.central_body")
    record("gravBody.earth", "mu", 3.986e14, build_journal.BASILISK_DEFAULT, "simIncludeGravBody.gravBodyFactory")
    record("gravBody.moon", "planetName", "moon_planet_data", build_journal.FIELD, "gravity.third_body_perturbers[0]")
    record(follower, "hub.mHub", 400.0, build_journal.FIELD,
           "spacecraft[1].dry_mass_kg, spacecraft[1].station_keeping.propellant_kg (dry mass plus propellant)")
    record(follower, "hub.r_CN_NInit", [7e6, 0.0, 0.0], build_journal.FIELD,
           "spacecraft[1].orbit, gravity.central_body (classical elements to r and v)")
    record(follower, "integrator.relTol", 1e-10, build_journal.PARAMETER, "dynamics.integrator_relative_tolerance")
    record(follower, "gravField.gravBodies", ["gravBody.earth", "gravBody.moon"], build_journal.FIELD,
           "gravity.central_body, gravity.third_body_perturbers")
    record(follower, "hub.r_BcB_B", [0.0, 0.0, 0.0], build_journal.ENGINE_DEFAULT, "engine.service: the origin")
    record("msisAtmosphere", "scStateInMsgs[0]", f"{chief}.scStateOutMsg", build_journal.FIELD,
           "spacecraft[0].enable_drag")
    record("msisAtmosphere", "scStateInMsgs[1]", f"{follower}.scStateOutMsg", build_journal.FIELD,
           "spacecraft[1].enable_drag")

    found = lineage.lineage_of(f"{follower}.position_N", scenario, journal=journal, task="dynTask")
    assert found.configured_by == (
        Ref("field", f"spacecraft[{follower}].dry_mass_kg"),
        Ref("field", f"spacecraft[{follower}].station_keeping.propellant_kg"),
        Ref("field", f"spacecraft[{follower}].orbit"), Ref("field", "gravity.central_body"),
        Ref("parameter", "dynamics.integrator_relative_tolerance"), Ref("field", "gravity.third_body_perturbers"),
        Ref("field", "sim_settings.dynamics_task_rate_s"))
    for ref in found.configured_by:
        assert _resolves(ref, scenario), ref
    density = lineage.lineage_of(f"{follower}.atmosphere.density", scenario, journal=journal)
    assert density.configured_by == (Ref("field", f"spacecraft[{follower}].enable_drag"),)
    elements = lineage.lineage_of(f"{follower}.orbit_elements.inclination", scenario, journal=journal)
    assert elements.configured_by == (Ref("field", "gravity.central_body"),)  # the central body only, by its tag
    assert lineage.lineage_of(f"{follower}.position_N", scenario).configured_by == ()
    assert lineage.lineage_of(f"{follower}.position_N", scenario, journal=build_journal.OFF).configured_by == ()


def test_a_station_series_names_its_own_station_and_an_absent_module_its_alternate():
    """A ground station's series leaves out the fields of the other
    stations; without an entry of the navigation module the attitude is
    configured as the hub is (the producer that the note names)."""
    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith("26_")))
    sc = scenario.spacecraft[0].name
    stations = [gs.name for gs in scenario.ground_stations]
    journal = build_journal.BuildJournal()
    journal.record(f"{sc}DownlinkGate", "stations", [], build_journal.FIELD,
                   ", ".join(f"ground_stations[{k}]" for k in range(len(stations))) + ", spacecraft[0].rf_link")
    journal.record(sc, "hub.IHubPntBc_B", [[1.0, 0.0, 0.0]] * 3, build_journal.FIELD, "spacecraft[0].inertia_kg_m2")
    found = lineage.lineage_of(f"{stations[0]}.access_to_{sc}.link_margin_db", scenario, journal=journal)
    assert found.configured_by == (Ref("field", f"ground_stations[{stations[0]}]"),
                                   Ref("field", f"spacecraft[{sc}].rf_link"))
    attitude = lineage.lineage_of(f"{sc}.attitude_sigma_BN", scenario, journal=journal)
    assert attitude.model_tag == f"{sc}_simpleNav"  # the usual producer; the note names the hub
    assert attitude.configured_by == (Ref("field", f"spacecraft[{sc}].inertia_kg_m2"),)


def test_a_sensor_series_names_its_kinds_module():
    """A sensor's series names the module, message and field of its kind."""
    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith("07_")))
    sensors = {s.name: s.kind for s in scenario.spacecraft[0].sensors}
    for name, kind in sensors.items():
        if kind not in lineage.SENSOR_KINDS:
            continue
        found = lineage.lineage_of(f"{scenario.spacecraft[0].name}.sensor.{name}", scenario)
        assert (found.module_class, found.message, found.field) == lineage.SENSOR_KINDS[kind]


def test_an_older_or_hand_made_result_gets_its_lineage_from_the_names():
    """``for_result`` gives the lineage of any result, with the frame and
    the unit of each series, and leaves out a series no rule knows."""
    result = ResultSet("old")
    time_s = np.arange(3.0)
    result.add(TimeSeries("sat-1.position_N", time_s, ("x", "y", "z"), np.zeros((3, 3)), units="m"))
    result.add(TimeSeries("sat-1.orbit_elements.inclination", time_s, ("i",), np.zeros(3), units="rad"))
    result.add(TimeSeries("something.else", time_s, ("v",), np.zeros(3), units="-"))
    found = lineage.for_result(result)
    assert set(found) == {"sat-1.position_N", "sat-1.orbit_elements.inclination"}
    assert found["sat-1.position_N"].frame == "N" and found["sat-1.position_N"].units == "m"
    assert found["sat-1.orbit_elements.inclination"].derived_from == ("sat-1.position_N", "sat-1.velocity_N")
    assert found["sat-1.position_N"].task == ""  # no connection graph


def test_the_snapshot_maps_tags_and_finds_list_messages():
    """``has_output`` matches a message and each item of a list message."""
    found = {"modules": {"eclipse": {"outputs": ["eclipseOutMsgs[0]", "eclipseOutMsgs[1]"]},
                         "sat": {"outputs": ["scStateOutMsg"]}}}
    assert pipeline.has_output(found, "eclipse", "eclipseOutMsgs")
    assert pipeline.has_output(found, "sat", "scStateOutMsg")
    assert not pipeline.has_output(found, "sat", "scMassOutMsg")
    assert not pipeline.has_output(found, "nobody", "scStateOutMsg")


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("prefix", ["05_", "07_", "21_", "26_"])
def test_a_real_run_names_modules_and_messages_of_its_graph(prefix):
    """A short run of templates 05, 07, 21 and 26 gives every series a
    lineage. Each Basilisk lineage names a module of the connection graph
    that writes its message (a state effector of the hub, which is not a
    module of the task, says so in its note), with the task and priority
    from the graph; each module of SpaceMissionStudio's own is in the graph."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith(prefix)))
    scenario.sim_settings.duration_days = min(scenario.sim_settings.duration_days, 0.02)  # [day]
    service = SimulationService(scenario)
    service.build()
    result = service.run()
    snapshot = service.pipeline_snapshot()
    assert snapshot["modules"] and snapshot["connections"]
    assert set(result.lineage) == set(result.series)
    for name, found in result.lineage.items():
        if "state effector" in found.note:
            continue
        if found.producer == "basilisk_message":
            assert pipeline.has_output(snapshot, found.model_tag, found.message), (name, found.model_tag)
            module = snapshot["modules"][found.model_tag]
            assert (found.task, found.priority, found.task_period_s) == (
                module["task"], module["priority"], module["task_period_s"]), name
        elif found.producer == "sms_module" and "computed after the run" not in found.note:
            assert found.model_tag in snapshot["modules"], (name, found.model_tag)


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("prefix", ["05_", "07_", "12_", "21_", "24_", "26_"])
def test_the_journal_of_a_build_configures_every_series(prefix):
    """TR-R2-21: with the journal of a real build, each series' references
    resolve and each one is the source of an entry of that journal; each
    series of a module with a field or parameter entry has some. The hub's
    state names its spacecraft's mass, its gravity bodies and the
    dynamics task's rate; the eclipse names the parameter
    ``dynamics.shadowing_bodies``."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith(prefix)))
    service = SimulationService(scenario, journal=True)
    service.build(initialize=False)
    journal, modules = service.journal, service.pipeline_snapshot()["modules"]
    sources = {ref for entry in journal.entries for ref in lineage._entry_refs(entry, scenario)}
    for name in expected_series_names(scenario):
        found = lineage.lineage_of(name, scenario, journal=journal)
        if found.model_tag in modules:
            found = lineage.lineage_of(name, scenario, journal=journal, task=modules[found.model_tag]["task"])
        for ref in found.configured_by:
            assert _resolves(ref, scenario), (name, ref)
            assert ref in sources or any(source.name.startswith(ref.name) for source in sources), (name, ref)
        configured = any(entry.source in (build_journal.FIELD, build_journal.PARAMETER)
                         for entry in journal.for_module(found.model_tag))
        if configured:
            assert found.configured_by, name
    sc = scenario.spacecraft[0].name
    hub = lineage.lineage_of(f"{sc}.position_N", scenario, journal=journal, task=modules[sc]["task"])
    assert {Ref("field", f"spacecraft[{sc}].dry_mass_kg"), Ref("field", "gravity.central_body"),
            Ref("field", "sim_settings.dynamics_task_rate_s")} <= set(hub.configured_by)
    if scenario.gravity.central_body_degree > 0:
        assert Ref("field", "gravity.central_body_degree") in hub.configured_by  # from the body, a part of the hub
    eclipse = f"{sc}.eclipse.illumination_factor"
    if eclipse in expected_series_names(scenario):  # the parameter that picks the shadowing bodies
        found = lineage.lineage_of(eclipse, scenario, journal=journal)
        assert Ref("parameter", "dynamics.shadowing_bodies") in found.configured_by


@pytest.mark.requires_basilisk
def test_a_run_with_the_journal_records_configured_by_and_one_without_has_none():
    """The service gives its journal to the lineage: a run with the journal
    has ``configured_by`` from it, a run without one has none (the old
    table is gone; the app and the command line run with the journal)."""
    from spacemissionstudio.engine.service import SimulationService

    for journal in (True, False):
        scenario = load_scenario(_TEMPLATES[0])
        scenario.sim_settings.duration_days = 0.01  # [day]
        result = SimulationService(scenario, journal=journal).run()
        made = result.lineage["sat-1.position_N"]
        if journal:
            assert Ref("field", "spacecraft[sat-1].dry_mass_kg") in made.configured_by
        else:
            assert made.configured_by == ()


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("prefix", ["07_", "11_"])
def test_the_journal_leaves_the_provenance_of_a_run_as_it_is(prefix):
    """The app runs with the journal (TR-R2-21), so the journal must not
    change what a run writes: its reads of a wheel's or a thruster's
    params note no default in ``effective_defaults`` (with
    ``params.get`` they noted the factory switches, which the build does
    not read). Templates 07 (wheels) and 11 (thrusters)."""
    from spacemissionstudio.engine.service import SimulationService

    found = {}
    for journal in (False, True):
        scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith(prefix)))
        scenario.sim_settings.duration_days = 0.001  # [day]
        provenance = SimulationService(scenario, journal=journal).run().provenance
        found[journal] = (provenance.effective_defaults, provenance.device_parameters)
    assert found[True] == found[False]
