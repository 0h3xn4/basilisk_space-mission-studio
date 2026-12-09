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
"""The pipeline model (engine.pipeline; slice TR-R2-01, decision TR-86):
each module's class, tag, task, rate, priorities, execution index, input
and output messages, and each connection, as plain data."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from spacemissionstudio.engine import pipeline
from spacemissionstudio.schema import load_scenario

_TOOL = Path(__file__).resolve().parent.parent
_TEMPLATES = sorted((_TOOL / "spacemissionstudio" / "scenarios" / "templates").glob("*.json"))


class _Spice:
    ModelTag = "spice"


class _Hub:
    ModelTag = "sat"


class _Twin:
    ModelTag = "twin"


class _Sim:
    """A simulation double: two tasks, two modules with the same tag, and
    a graph as Basilisk's ``GetMessageConnectionGraph`` gives it."""

    def __init__(self):
        twin_a, twin_b = _Twin(), _Spice()
        twin_b.ModelTag = "twin"
        # Added in the order hub, spice; spice has the higher priority and runs first.
        self.TaskList = [SimpleNamespace(Name="dyn", TaskModels=[_Hub(), _Spice()], TaskModelPriorities=[10, 500]),
                         SimpleNamespace(Name="fsw", TaskModels=[twin_a, twin_b], TaskModelPriorities=[5, 5])]

    @staticmethod
    def _endpoint(module, direction, n, name, payload):
        return {"id": f"module:{module}:{direction}:{n}", "name": name, "payloadType": payload}

    def GetMessageConnectionGraph(self, includeRecorders=True):  # noqa: N802 - Basilisk's name
        assert includeRecorders is False
        e = self._endpoint
        spice_out = e(0, "output", 0, "planetStateOutMsgs[0]", "SpicePlanetStateMsgPayload")
        spice_in = e(0, "input", 0, "epochInMsg", "EpochMsgPayload")
        hub_in = e(1, "input", 0, "gravField.gravBodies[0].planetBodyInMsg", "SpicePlanetStateMsgPayload")
        hub_out = e(1, "output", 0, "scStateOutMsg", "SCStatesMsgPayload")
        twin_in = e(3, "input", 0, "stateInMsg", "SCStatesMsgPayload")
        modules = [
            {"tag": "spice", "processName": "dynProcess", "processPriority": 100, "taskName": "dyn",
             "taskPriority": -1, "taskPeriod": 30.0, "modelPriority": 500, "executionIndex": 0,
             "inputs": [spice_in], "outputs": [spice_out]},
            {"tag": "sat", "processName": "dynProcess", "processPriority": 100, "taskName": "dyn",
             "taskPriority": -1, "taskPeriod": 30.0, "modelPriority": 10, "executionIndex": 1,
             "inputs": [hub_in], "outputs": [hub_out]},
            {"tag": "twin", "processName": "fswProcess", "processPriority": 90, "taskName": "fsw",
             "taskPriority": 3, "taskPeriod": 0.5, "modelPriority": 5, "executionIndex": 2,
             "inputs": [], "outputs": []},
            {"tag": "twin", "processName": "fswProcess", "processPriority": 90, "taskName": "fsw",
             "taskPriority": 3, "taskPeriod": 0.0, "modelPriority": 5, "executionIndex": 3,
             "inputs": [twin_in], "outputs": []},
        ]
        edges = [{"source": spice_out["id"], "target": hub_in["id"], "payloadType": "SpicePlanetStateMsgPayload"},
                 {"source": hub_out["id"], "target": twin_in["id"], "payloadType": "SCStatesMsgPayload"},
                 {"source": "standalone:0:0:output:0", "target": twin_in["id"], "payloadType": "SCStatesMsgPayload"}]
        return {"modules": modules, "edges": edges, "unresolvedInputs": [spice_in]}


def test_the_snapshot_keeps_each_modules_class_task_rate_and_messages():
    """Each module has its class (found by task, tag and execution order),
    its task, rate, priorities, index and messages with payload types; a
    second module with the same tag is ``tag#2``."""
    found = pipeline.snapshot(_Sim())
    assert [m["key"] for m in pipeline.in_order(found)] == ["spice", "sat", "twin", "twin#2"]
    spice, hub = found["modules"]["spice"], found["modules"]["sat"]
    assert (spice["class"], spice["class_module"]) == ("_Spice", __name__)
    assert hub["class"] == "_Hub"
    assert (found["modules"]["twin"]["class"], found["modules"]["twin#2"]["class"]) == ("_Twin", "_Spice")
    assert (hub["process"], hub["process_priority"], hub["task"], hub["task_priority"]) == ("dynProcess", 100, "dyn", -1)
    assert (hub["task_period_s"], hub["priority"], hub["index"]) == (30.0, 10, 1)
    assert hub["rate_hz"] == pytest.approx(1.0 / 30.0)
    assert found["modules"]["twin"]["rate_hz"] == pytest.approx(2.0)
    assert found["modules"]["twin#2"]["rate_hz"] == 0.0  # no period, no rate
    assert hub["inputs"] == ["gravField.gravBodies[0].planetBodyInMsg"] and hub["outputs"] == ["scStateOutMsg"]
    assert hub["payloads"] == {"gravField.gravBodies[0].planetBodyInMsg": "SpicePlanetStateMsgPayload",
                               "scStateOutMsg": "SCStatesMsgPayload"}


def test_the_snapshot_keeps_connections_and_unresolved_inputs():
    """A connection names both ends and its payload; an edge from a
    message that is no module's is left out; a linked input without a
    module source is ``unresolved``."""
    found = pipeline.snapshot(_Sim())
    assert found["connections"] == [
        {"source": ["spice", "planetStateOutMsgs[0]"], "target": ["sat", "gravField.gravBodies[0].planetBodyInMsg"],
         "payload": "SpicePlanetStateMsgPayload"},
        {"source": ["sat", "scStateOutMsg"], "target": ["twin#2", "stateInMsg"], "payload": "SCStatesMsgPayload"}]
    assert found["unresolved"] == [["spice", "epochInMsg"]]


def test_a_simulation_without_a_task_list_gives_modules_without_a_class():
    """A simulation that keeps no Python task list still gives the graph;
    the class is empty."""
    sim = _Sim()
    del sim.TaskList
    found = pipeline.snapshot(sim)
    assert {m["class"] for m in found["modules"].values()} == {""}
    assert pipeline.in_order({}) == []


@pytest.mark.requires_basilisk
def test_template_01_modules_in_execution_order():
    """Template 01 builds three modules in one task, in execution order:
    the SPICE interface, the Earth's mid-step orientation and the
    spacecraft hub, with their classes and the two connections between
    them."""
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(load_scenario(next(p for p in _TEMPLATES if p.name.startswith("01_"))))
    service.build()
    found = pipeline.snapshot(service.scSim)
    ordered = pipeline.in_order(found)
    assert [(m["tag"], m["class"]) for m in ordered] == [
        ("SpiceInterfaceData", "SpiceInterface"), ("midStepOrientation_earth", "MidStepPlanetOrientation"),
        ("sat-1", "Spacecraft")]
    assert [m["index"] for m in ordered] == [0, 1, 2]
    assert [m["priority"] for m in ordered] == sorted((m["priority"] for m in ordered), reverse=True)
    assert {m["task"] for m in ordered} == {"dynTask"}
    for module in ordered:
        assert module["rate_hz"] == pytest.approx(1.0 / module["task_period_s"])
        assert set(module["payloads"]) == set(module["inputs"]) | set(module["outputs"])
    assert found["modules"]["sat-1"]["class_module"] == "Basilisk.simulation.spacecraft"
    assert [(c["source"][0], c["target"][0]) for c in found["connections"]] == [
        ("SpiceInterfaceData", "midStepOrientation_earth"), ("midStepOrientation_earth", "sat-1")]
    assert all(c["payload"] == "SpicePlanetStateMsgPayload" for c in found["connections"])
