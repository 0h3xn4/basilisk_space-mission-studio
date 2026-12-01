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
TR-R1a-07, decisions TR-14 to TR-17): every series of every template has
a lineage whose references resolve, and in a real run each Basilisk
module and message it names is in the simulation's connection graph."""

import re
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.config import registry
from spacemissionstudio.engine import lineage, pipeline
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.engine.series_names import expected_series_names
from spacemissionstudio.engine.trace import Ref, field_known
from spacemissionstudio.schema import load_scenario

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
    if ref.kind != "field" or not field_known(ref.name):
        return False
    names = {"spacecraft": {sc.name for sc in scenario.spacecraft},
             "ground_stations": {gs.name for gs in scenario.ground_stations}}
    for record, selector in re.findall(r"(\w+)\[([^\]]+)\]", ref.name):
        if selector not in names.get(record, {selector}):
            return False
    return True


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


def test_a_lineage_is_plain_data():
    """``to_dict`` is JSON and ``from_dict`` gives the lineage back."""
    scenario = load_scenario(_TEMPLATES[0])
    found = lineage.lineage_of("sat-1.position_N", scenario, units="m", frame="N")
    assert (found.producer, found.module_class, found.model_tag, found.message, found.field) == (
        "basilisk_message", "spacecraft.Spacecraft", "sat-1", "scStateOutMsg", "r_BN_N")
    assert Ref("field", "spacecraft[sat-1].dry_mass_kg") in found.configured_by
    assert lineage.SeriesLineage.from_dict(found.to_dict()) == found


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
