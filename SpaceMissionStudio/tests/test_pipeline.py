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
and output messages, and each connection, as plain data. The reader of
attributes and payloads (slices TR-R2-10 and TR-R2-11), with the C types
and units of the vendored headers."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from spacemissionstudio.engine import pipeline
from spacemissionstudio.fsw_export import cdecl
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


def test_a_tag_names_its_spacecraft_and_device():
    """The hub, ``<name>_<device>``, ``<name><Device>`` and a prefixed
    device have an owner; the longest name wins; a shared tag has none
    and says so; any other tag has no owner (decision TR-87)."""
    names = ["sat-1", "sat-10", "chief-1"]
    assert pipeline.owner_of("sat-1", names) == {"spacecraft": "sat-1", "device": "hub", "shared": False}
    assert pipeline.owner_of("sat-10", names)["spacecraft"] == "sat-10"
    assert pipeline.owner_of("sat-10_css-1", names) == {"spacecraft": "sat-10", "device": "css-1", "shared": False}
    assert pipeline.owner_of("sat-1_mrpFeedback", names)["device"] == "mrpFeedback"
    assert pipeline.owner_of("chief-1StationKeepingThruster", names)["device"] == "StationKeepingThruster"
    assert pipeline.owner_of("geodeticProxy_chief-1", names) == {
        "spacecraft": "chief-1", "device": "geodeticProxy", "shared": False}
    for tag in ("SpiceInterfaceData", "eclipse", "midStepOrientation_earth", "groundStation_berlin-gs"):
        assert pipeline.owner_of(tag, names) == {"spacecraft": "", "device": tag, "shared": True}, tag
    for tag in ("sat-1x", "sat-1_", "geodeticProxy_other", "somethingElse"):
        assert pipeline.owner_of(tag, names) == {"spacecraft": "", "device": "", "shared": False}, tag


def test_flight_software_is_marked_and_modules_group_by_spacecraft():
    """``with_owners`` adds the owner and the flight software mark to
    each module; ``by_spacecraft`` groups them in execution order."""
    assert pipeline.is_flight_software({"class": "mrpFeedback", "class_module": "Basilisk.fswAlgorithms.mrpFeedback"})
    assert pipeline.is_flight_software({"class": "StationKeepingController",
                                        "class_module": "spacemissionstudio.engine.orbit_maintenance"})
    assert not pipeline.is_flight_software({"class": "Spacecraft", "class_module": "Basilisk.simulation.spacecraft"})
    assert not pipeline.is_flight_software({})
    found = pipeline.with_owners(pipeline.snapshot(_Sim()), ["sat"])
    assert found["modules"]["sat"]["spacecraft"] == "sat" and found["modules"]["sat"]["device"] == "hub"
    assert found["modules"]["spice"]["shared"] is False  # "spice" is not a shared tag of the app
    assert {m["flight_software"] for m in found["modules"].values()} == {False}
    groups = pipeline.by_spacecraft(found)
    assert [m["key"] for m in groups["sat"]] == ["sat"]
    assert [m["key"] for m in groups[""]] == ["spice", "twin", "twin#2"]
    assert "spacecraft" not in pipeline.snapshot(_Sim())["modules"]["sat"]  # the snapshot itself is not changed


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("prefix", ["01_", "04_", "05_", "14_", "22_"])
def test_every_module_of_a_template_has_an_owner_or_is_shared(prefix):
    """Every module of templates 01, 04, 05, 14 and 22 belongs to one of
    the scenario's spacecraft or is listed as shared; each spacecraft has
    its hub; the flight software modules of template 14 are marked."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith(prefix)))
    service = SimulationService(scenario)
    service.build()
    names = [sc.name for sc in scenario.spacecraft]
    found = pipeline.with_owners(pipeline.snapshot(service.scSim), names)
    for module in found["modules"].values():
        assert module["spacecraft"] in names or module["shared"], (prefix, module["tag"])
    groups = pipeline.by_spacecraft(found)
    for name in names:
        assert [m["device"] for m in groups[name]].count("hub") == 1, (prefix, name)
    flight_software = {m["device"] for m in found["modules"].values() if m["flight_software"]}
    if prefix == "14_":
        assert {"mrpFeedback", "rwMotorTorque", "cssWlsEst"} <= flight_software
    assert not any(m["flight_software"] for m in found["modules"].values() if m["device"] == "hub")


@pytest.mark.requires_basilisk
def test_the_snapshot_keeps_every_connection_when_freed_objects_share_an_id(monkeypatch):
    """Basilisk's message walk marks the objects it has seen by ``id()``.
    A freed SWIG proxy can share its id with the next one, which then
    counts as seen: here every id is the same. The snapshot keeps each
    object alive while the graph is made, so template 01 still has both
    connections and only the epoch input is unresolved (decision PG-1;
    CI once lost the SPICE output vector this way)."""
    from Basilisk.utilities import SimulationBaseClass

    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(load_scenario(next(p for p in _TEMPLATES if p.name.startswith("01_"))))
    service.build()
    monkeypatch.setattr(SimulationBaseClass, "id", lambda obj: 0, raising=False)
    found = pipeline.snapshot(service.scSim)
    assert [(c["source"], c["target"]) for c in found["connections"]] == [
        (["SpiceInterfaceData", "planetStateOutMsgs[0]"], ["midStepOrientation_earth", "planetInMsg"]),
        (["midStepOrientation_earth", "planetOutMsg"], ["sat-1", "gravField.gravBodies[0].planetBodyInMsg"])]
    assert found["unresolved"] == [["SpiceInterfaceData", "epochInMsg"]]
    assert SimulationBaseClass.id(object()) == 0  # the module's own id is back after the snapshot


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


# --- The attribute and payload reader (slice TR-R2-10) ---------------------


class _Vector:
    """A SWIG std::vector double: a length, items and iteration, no list."""

    def __init__(self, items):
        self._items = list(items)

    def __len__(self):
        return len(self._items)

    def __getitem__(self, n):
        return self._items[n]

    def __iter__(self):
        return iter(self._items)


class _Slotted:
    """An uncommon type: no ``__dict__``, so the reader shows its repr."""

    __slots__ = ()

    def __repr__(self):
        return "<slotted>"


class SCStatesMsg:  # noqa: N801 - the name of a Basilisk message class
    """An output message double. ``read`` is recorded, so a test sees
    that an unlinked message is not read."""

    def __init__(self, payload, linked):
        self.payload, self.linked, self.reads = payload, linked, 0

    def isLinked(self):  # noqa: N802 - Basilisk's name
        return self.linked

    def read(self):
        self.reads += 1
        return self.payload


class SCStatesMsgReader(SCStatesMsg):  # noqa: N801 - the name of a Basilisk message class
    """An input message double: a call reads it."""

    def __call__(self):
        return self.read()


class _Payload:
    """A payload double with Basilisk's ``__fields__`` (declaration order)."""

    def __init__(self):
        self.r_BN_N = [7.0e6, 0.0, 0.0]  # [m]
        self.MRPSwitchCount = 2
        self.unlisted = "not a field"

    @classmethod
    def __fields__(cls):
        return ("r_BN_N", "MRPSwitchCount")


class _Module:
    """A module double with a value of each kind."""

    ModelTag = "sat"

    def __init__(self):
        import numpy as np

        self.mass = 500.0  # [kg]
        self.count = np.int64(3)
        self.enabled = True
        self.name = "hub"
        self.nothing = None
        self.position = np.array([1.0, 2.0, 3.0])  # [m]
        self.column = [[1.0], [2.0], [3.0]]  # [m], an Eigen vector as SWIG gives it
        self.inertia = ((1.0, 0.0), (0.0, 2.0))  # [kg m^2]
        self.speeds = _Vector([0.5, 0.25])  # [rad/s]
        self.gain = 1 + 2j
        self.table = {"a": 1}
        self.odd = _Slotted()
        self.scStateOutMsg = SCStatesMsg(_Payload(), linked=True)
        self.epochInMsg = SCStatesMsgReader(_Payload(), linked=True)
        self._private = 1.0
        self.thisown = True

    def Reset(self, time):  # noqa: N802 - Basilisk's name
        raise AssertionError("the reader must not call a method")


def _by_name(entries):
    return {entry["name"]: entry for entry in entries}


def test_the_reader_gives_each_attribute_as_plain_data():
    """Numbers, flags, text, arrays, SWIG vectors and matrices become plain
    Python; a column becomes a flat list; methods, messages, private names
    and ``thisown`` are left out."""
    entries = _by_name(pipeline.read_attributes(_Module()))
    assert set(entries) == {"ModelTag", "mass", "count", "enabled", "name", "nothing", "position", "column",
                            "inertia", "speeds", "gain", "table", "odd"}
    assert (entries["mass"]["value"], entries["mass"]["type"]) == (500.0, "float")
    assert (entries["count"]["value"], entries["count"]["type"]) == (3, "int64")
    assert type(entries["count"]["value"]) is int
    assert entries["enabled"]["value"] is True and entries["name"]["value"] == "hub"
    assert entries["nothing"]["value"] is None
    assert (entries["position"]["value"], entries["position"]["type"]) == ([1.0, 2.0, 3.0], "ndarray")
    assert all(type(x) is float for x in entries["position"]["value"])
    assert entries["column"]["value"] == [1.0, 2.0, 3.0]
    assert entries["inertia"]["value"] == [[1.0, 0.0], [0.0, 2.0]]
    assert (entries["speeds"]["value"], entries["speeds"]["type"]) == ([0.5, 0.25], "_Vector")
    for name in ("mass", "count", "position", "column", "inertia", "speeds"):
        assert (entries[name]["note"], entries[name]["fields"]) == ("", [])


def test_an_uncommon_type_is_shown_as_repr_with_a_note():
    """A complex number, a dict and an object without attributes are
    shown as their ``repr``, with a note that names the type."""
    entries = _by_name(pipeline.read_attributes(_Module()))
    assert (entries["gain"]["value"], entries["gain"]["note"]) == ("(1+2j)", "shown as repr: uncommon type complex")
    assert (entries["table"]["value"], entries["table"]["note"]) == ("{'a': 1}", "shown as repr: uncommon type dict")
    assert (entries["odd"]["value"], entries["odd"]["type"]) == ("<slotted>", "_Slotted")
    assert entries["odd"]["note"] == "shown as repr: uncommon type _Slotted"
    long_repr = pipeline.read_attributes(SimpleNamespace(text=b"x" * 500))[0]
    assert long_repr["value"].endswith("...") and len(long_repr["value"]) == 203


def test_nested_objects_lists_of_objects_and_the_limits():
    """A nested object gives fields; a list of objects gives fields
    ``[0]``, ``[1]``; below the depth limit an object is not read; a long
    list is shortened with a note."""
    leaf = SimpleNamespace(value=1.0)
    found = SimpleNamespace(hub=SimpleNamespace(mHub=750.0, inner=SimpleNamespace(deep=leaf)),
                            bodies=[SimpleNamespace(mu=3.986e14), SimpleNamespace(mu=4.9e12)],  # [m^3/s^2]
                            samples=list(range(10)))
    entries = _by_name(pipeline.read_attributes(found, depth=1, max_items=4))
    hub = _by_name(entries["hub"]["fields"])
    assert (entries["hub"]["value"], entries["hub"]["type"]) == (None, "SimpleNamespace")
    assert hub["mHub"]["value"] == 750.0
    assert hub["inner"]["note"] == "not read: nested deeper than the depth limit" and hub["inner"]["fields"] == []
    assert [(item["name"], item["fields"][0]["value"]) for item in entries["bodies"]["fields"]] == [
        ("[0]", 3.986e14), ("[1]", 4.9e12)]
    assert (entries["samples"]["value"], entries["samples"]["note"]) == ([0, 1, 2, 3], "first 4 of 10 items")


def test_an_attribute_that_fails_gives_a_note_and_the_read_continues():
    """A getter that raises gives an entry with the error; the other
    attributes are still read."""

    class Broken:
        @property
        def gravityModel(self):  # noqa: N802 - Basilisk's name
            raise AttributeError("no attribute '_pyGravityModel'\nsecond line")

        mu = 3.986e14  # [m^3/s^2]

    entries = _by_name(pipeline.read_attributes(Broken()))
    assert entries["gravityModel"]["value"] is None
    assert entries["gravityModel"]["note"] == "not read: AttributeError: no attribute '_pyGravityModel'"
    assert entries["mu"]["value"] == 3.986e14


def test_a_payload_is_read_from_a_linked_message_in_field_order():
    """An output message, an input message and a payload give the fields
    in the order of ``__fields__``."""
    expected = [("r_BN_N", [7.0e6, 0.0, 0.0]), ("MRPSwitchCount", 2)]
    for source in (SCStatesMsg(_Payload(), linked=True), SCStatesMsgReader(_Payload(), linked=True), _Payload()):
        assert [(entry["name"], entry["value"]) for entry in pipeline.read_payload(source)] == expected
    plain = SimpleNamespace(shadowFactor=0.5)
    assert [(entry["name"], entry["value"]) for entry in pipeline.read_payload(plain)] == [("shadowFactor", 0.5)]


def test_an_unlinked_message_is_not_read():
    """A read of an unlinked output would link it and change the run; a
    read of an unlinked input stops Basilisk. Both raise ``ValueError``
    and the message is not read."""
    for source in (SCStatesMsg(_Payload(), linked=False), SCStatesMsgReader(_Payload(), linked=False)):
        with pytest.raises(ValueError, match="is not linked"):
            pipeline.read_payload(source)
        assert source.reads == 0
    c_message = SimpleNamespace(payloadPointer=None)
    with pytest.raises(ValueError, match="is not linked"):
        pipeline.read_payload(c_message)
    c_message.payloadPointer = _Payload()
    assert [entry["name"] for entry in pipeline.read_payload(c_message)] == ["r_BN_N", "MRPSwitchCount"]


@pytest.mark.requires_basilisk
def test_template_01_module_attributes_and_state_payload():
    """Template 01's hub has the scenario's mass and inertia; the SPICE
    module has its frame names; the spacecraft's state message after the
    build gives the start position as three floats. The read does not
    change the connection graph."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(next(p for p in _TEMPLATES if p.name.startswith("01_")))
    service = SimulationService(scenario)
    service.build()
    before = pipeline.snapshot(service.scSim)
    models = {getattr(model, "ModelTag", ""): model for task in service.scSim.TaskList for model in task.TaskModels}
    spacecraft = _by_name(pipeline.read_attributes(models["sat-1"]))
    hub = _by_name(spacecraft["hub"]["fields"])
    assert hub["mHub"]["value"] == pytest.approx(scenario.spacecraft[0].dry_mass_kg)  # [kg]
    inertia = hub["IHubPntBc_B"]["value"]  # [kg m^2], 3 x 3
    assert [x for row in inertia for x in row] == pytest.approx(list(scenario.spacecraft[0].inertia_kg_m2))
    assert len(hub["r_CN_NInit"]["value"]) == 3  # a column, given flat
    assert "scStateOutMsg" not in spacecraft and "bskLogger" not in spacecraft
    spice = _by_name(pipeline.read_attributes(models["SpiceInterfaceData"]))
    assert spice["planetFrames"]["value"] == ["IAU_earth"] and spice["zeroBase"]["value"] == "earth"
    state = _by_name(pipeline.read_payload(models["sat-1"].scStateOutMsg))
    position = state["r_BN_N"]["value"]  # [m]
    assert len(position) == 3 and all(type(x) is float for x in position)
    assert sum(x * x for x in position) ** 0.5 == pytest.approx(
        sum(x * x for x in hub["r_CN_NInit"]["value"]) ** 0.5, rel=1e-9)
    assert sum(x * x for x in position) ** 0.5 > 6.3e6
    assert (state["r_BN_N"]["c_type"], state["r_BN_N"]["unit"]) == ("", "")  # SCStatesMsgPayload.h is not vendored
    assert pipeline.snapshot(service.scSim) == before


# --- The C types and units of the vendored headers (slice TR-R2-11) -------

_HEADER = """
#define MAX_EFF_CNT 36
/*! @brief A test payload */
typedef struct {
    double r_BN_N[3];              //!< [m] Inertial position of B
    int    count;                  //!<     Number of items, no unit
    uint64_t timeTag;              /*!< [ns] Time tag */
    double torques[3*MAX_EFF_CNT]; //!< [N*m] Torques of the effectors */
    BSKLogger *bskLogger;          //!< BSK Logging
}TestMsgPayload;
"""


def test_the_header_parser_gives_the_c_type_unit_and_description():
    """A field gives its C type with pointer and dimensions as written, the
    unit without the brackets and the rest of the comment."""
    fields = {f.name: f for f in cdecl.parse_struct(_HEADER, "TestMsgPayload")}
    assert list(fields) == ["r_BN_N", "count", "timeTag", "torques", "bskLogger"]
    assert [(f.declared_type, f.unit, f.description) for f in fields.values()] == [
        ("double[3]", "m", "Inertial position of B"), ("int", "", "Number of items, no unit"),
        ("uint64_t", "ns", "Time tag"), ("double[3*MAX_EFF_CNT]", "N*m", "Torques of the effectors"),
        ("BSKLogger*", "", "BSK Logging")]


def test_vendored_headers_are_found_by_struct_name_and_parsed_once():
    """A payload and a module configuration struct have a vendored header;
    a struct without one gives no fields. A second lookup uses the cache."""
    assert cdecl.vendored_header("AttGuidMsgPayload") == "architecture/msgPayloadDefC/AttGuidMsgPayload.h"
    assert cdecl.vendored_header("mrpFeedbackConfig") == "fswAlgorithms/attControl/mrpFeedback/mrpFeedback.h"
    assert cdecl.vendored_header("SCStatesMsgPayload") is None
    assert cdecl.vendored_struct("SCStatesMsgPayload") == ()
    first = cdecl.vendored_struct("AttGuidMsgPayload")
    assert [f.name for f in first] == ["sigma_BR", "omega_BR_B", "omega_RN_B", "domega_RN_B"]
    assert cdecl.vendored_struct("AttGuidMsgPayload") is first


class AttGuidMsgPayload:  # noqa: N801 - the name of a Basilisk payload class
    """A payload double with a vendored header: the attributes are not in
    the order of the header, one field is missing and one is not in the
    header."""

    def __init__(self):
        self.omega_RN_B = [0.0, 0.0, 0.1]  # [r/s]
        self.extra = 1.0
        self.sigma_BR = [0.1, 0.0, 0.0]
        self.omega_BR_B = [0.0, 0.2, 0.0]  # [r/s]


class mrpFeedback:  # noqa: N801 - the name of a Basilisk module class
    """A flight software module double of the export catalog, with a
    nested payload and a C message."""

    __module__ = "Basilisk.fswAlgorithms.mrpFeedback"

    def __init__(self):
        self.ModelTag = "sat_mrpFeedback"
        self.K = 0.33  # [rad/s]
        self.rwConfigParams = SimpleNamespace(numRW=0)
        self.cmdTorqueOutMsg = SCStatesMsg(_Payload(), linked=True)  # a message: left out


def test_a_payload_with_a_vendored_header_is_read_in_header_order():
    """The fields come in the order of the header, with C type, unit and
    description; a field the payload does not have gives a note; an
    attribute the header does not declare follows, without header data."""
    entries = pipeline.read_payload(AttGuidMsgPayload())
    assert [(e["name"], e["c_type"], e["unit"]) for e in entries] == [
        ("sigma_BR", "double[3]", ""), ("omega_BR_B", "double[3]", "r/s"), ("omega_RN_B", "double[3]", "r/s"),
        ("domega_RN_B", "double[3]", "r/s2"), ("extra", "", "")]
    by_name = _by_name(entries)
    assert by_name["omega_BR_B"]["value"] == [0.0, 0.2, 0.0]
    assert by_name["omega_BR_B"]["doc"].startswith("Current body error estimate of B")
    missing = by_name["domega_RN_B"]
    assert (missing["value"], missing["type"], missing["fields"]) == (None, "", [])
    assert missing["note"] == "not on the object: only the C header declares it"
    assert (by_name["extra"]["doc"], by_name["extra"]["note"]) == ("", "")


def test_a_module_with_a_vendored_header_gives_its_configuration_in_header_order():
    """A flight software module of the export catalog gives the fields of
    its configuration struct first, then its other attributes; messages
    and pointers of the header are left out; a nested payload has its own
    header data. The same class name outside Basilisk gives no header
    data."""
    entries = pipeline.read_attributes(mrpFeedback())
    names = [e["name"] for e in entries]
    assert names[0] == "K" and names[-1] == "ModelTag"
    assert names.index("P") < names.index("rwConfigParams") < names.index("ModelTag")
    assert not {"cmdTorqueOutMsg", "guidInMsg", "bskLogger"} & set(names)
    by_name = _by_name(entries)
    assert (by_name["K"]["value"], by_name["K"]["c_type"], by_name["K"]["unit"]) == (0.33, "double", "rad/sec")
    assert by_name["P"]["note"] == "not on the object: only the C header declares it"
    assert (by_name["rwConfigParams"]["c_type"], by_name["rwConfigParams"]["unit"]) == ("RWArrayConfigMsgPayload", "-")
    assert by_name["ModelTag"]["c_type"] == ""

    class Plain(mrpFeedback):
        __module__ = "elsewhere"

    Plain.__name__ = "mrpFeedback"
    plain = pipeline.read_attributes(Plain())
    assert [e["name"] for e in plain] == ["K", "ModelTag", "rwConfigParams"]
    assert all(e["c_type"] == e["unit"] == e["doc"] == "" for e in plain)


def test_entries_without_a_header_have_empty_header_data():
    """An object without a vendored header keeps the order of ``dir`` and
    has empty C type, unit and description."""
    entries = pipeline.read_attributes(_Module())
    assert [e["name"] for e in entries] == sorted(e["name"] for e in entries)
    assert all((e["c_type"], e["unit"], e["doc"]) == ("", "", "") for e in entries)


@pytest.mark.requires_basilisk
def test_template_06_flight_software_has_the_c_types_and_units():
    """Template 06's attitude control (``mrpFeedback``) gives its gains in
    the order of its header, with units; its torque command and the
    navigation output give the header's C types and units. The read does
    not change the connection graph."""
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(load_scenario(next(p for p in _TEMPLATES if p.name.startswith("06_"))))
    service.build()
    # Basilisk's first graph of this build lists the eclipse input positionInMsgs[0], the later ones do not.
    pipeline.snapshot(service.scSim)
    before = pipeline.snapshot(service.scSim)
    models = {getattr(model, "ModelTag", ""): model for task in service.scSim.TaskList for model in task.TaskModels}
    feedback = models["sat-1_mrpFeedback"]
    entries = pipeline.read_attributes(feedback)
    header = [f.name for f in cdecl.vendored_struct("mrpFeedbackConfig") if not (f.is_message or f.pointer)]
    assert [e["name"] for e in entries[:len(header)]] == header
    assert all(e["note"] == "" for e in entries)
    by_name = _by_name(entries)
    assert (by_name["K"]["c_type"], by_name["K"]["unit"]) == ("double", "rad/sec")
    assert (by_name["ISCPntB_B"]["c_type"], by_name["ISCPntB_B"]["unit"]) == ("double[9]", "kg m^2")
    assert len(by_name["ISCPntB_B"]["value"]) == 9
    wheels = _by_name(by_name["rwConfigParams"]["fields"])
    assert (wheels["uMax"]["c_type"], wheels["uMax"]["unit"]) == ("double[MAX_EFF_CNT]", "Nm")
    torque = pipeline.read_payload(feedback.cmdTorqueOutMsg)
    assert [(e["name"], e["c_type"], e["unit"], e["doc"]) for e in torque] == [
        ("torqueRequestBody", "double[3]", "Nm", "Control torque requested")]
    navigation = pipeline.read_payload(models["sat-1_simpleNav"].attOutMsg)
    assert [(e["name"], e["c_type"], e["unit"]) for e in navigation] == [
        ("timeTag", "double", "s"), ("sigma_BN", "double[3]", ""), ("omega_BN_B", "double[3]", "r/s"),
        ("vehSunPntBdy", "double[3]", "")]
    assert pipeline.snapshot(service.scSim) == before
