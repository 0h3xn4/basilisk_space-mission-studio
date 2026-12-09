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
"""The simulation's modules and their connections, as plain data
(``docs/developer/transparency-design.md`` section 5.3 item 2; slices
TR-R1a-06, TR-R2-01 and TR-R2-02, decisions TR-16, TR-86 and TR-87).

:func:`snapshot` reads Basilisk's own ``GetMessageConnectionGraph`` (public
API since Basilisk 2.11; the framework is not changed) once and keeps, for
each module: its ModelTag, class, process, task, task period and rate,
priorities, execution index, and the names and payload types of its input
and output messages; and each connection between an output and an input.
The series lineage (``engine.lineage``) takes the task and priority of a
series' module from it; release R2's pipeline page reads the same data.
:func:`in_order` gives the modules in execution order. :func:`with_owners`
adds each module's spacecraft and device, and marks flight software;
:func:`by_spacecraft` groups the modules.

The cost is a few milliseconds for the templates (about 15 ms for 38
modules); the service makes it once per run, when the results are first
read, not at each step.
"""

from __future__ import annotations


def snapshot(sim) -> dict:
    """``{"modules": {key: module}, "connections": [...], "unresolved":
    [...]}`` of the built simulation ``sim`` (a ``SimBaseClass``).

    Each module: ``key`` (its tag; a second module with the same tag is
    kept under ``tag#2``), ``tag``, ``class`` and ``class_module`` (the
    Python class of the module object, ``""`` when it is not found),
    ``process``, ``process_priority``, ``task``, ``task_priority``,
    ``task_period_s``, ``rate_hz`` (0 for a period of 0), ``priority``,
    ``index`` (the execution index), ``inputs`` and ``outputs`` (message
    names) and ``payloads`` (message name to payload type). Each
    connection: ``source`` and ``target`` (``[key, message]``) and
    ``payload``. ``unresolved``: the ``[key, message]`` of each linked
    input whose source is not a module of the graph. Recorders are left
    out."""
    graph = sim.GetMessageConnectionGraph(includeRecorders=False)
    classes = _classes_by_task(sim)
    seen: dict[tuple[str, str], int] = {}  # (task, tag) -> modules found so far
    modules: dict[str, dict] = {}
    owners: dict[str, tuple[str, str]] = {}  # endpoint id -> (key, message)
    for record in graph.get("modules", ()):
        tag, task = record["tag"], record.get("taskName", "")
        key, n = tag, 1
        while key in modules:
            n += 1
            key = f"{tag}#{n}"
        nth = seen.get((task, tag), 0)
        seen[(task, tag)] = nth + 1
        found = classes.get((task, tag), [])
        class_name, class_module = found[nth] if nth < len(found) else ("", "")
        period_s = float(record.get("taskPeriod", 0.0))  # [s]
        inputs, outputs = tuple(record.get("inputs", ())), tuple(record.get("outputs", ()))
        modules[key] = {"key": key, "tag": tag, "class": class_name, "class_module": class_module,
                        "process": record.get("processName", ""),
                        "process_priority": int(record.get("processPriority", 0)),
                        "task": task, "task_priority": int(record.get("taskPriority", 0)),
                        "task_period_s": period_s, "rate_hz": 1.0 / period_s if period_s > 0.0 else 0.0,  # [Hz]
                        "priority": int(record.get("modelPriority", 0)), "index": int(record.get("executionIndex", 0)),
                        "inputs": sorted({endpoint.get("name", "") for endpoint in inputs}),
                        "outputs": sorted({endpoint.get("name", "") for endpoint in outputs}),
                        "payloads": {endpoint.get("name", ""): endpoint.get("payloadType", "")
                                     for endpoint in inputs + outputs}}
        for endpoint in outputs + inputs:
            owners[endpoint.get("id", "")] = (key, endpoint.get("name", ""))
    connections = []
    for edge in graph.get("edges", ()):
        source, target = owners.get(edge.get("source", "")), owners.get(edge.get("target", ""))
        if source is not None and target is not None:
            connections.append({"source": list(source), "target": list(target),
                                "payload": edge.get("payloadType", "")})
    unresolved = [list(owners[endpoint["id"]]) for endpoint in graph.get("unresolvedInputs", ())
                  if endpoint.get("id", "") in owners]
    return {"modules": modules, "connections": connections, "unresolved": unresolved}


def _classes_by_task(sim) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """``(task, tag) -> [(class name, class module), ...]`` of the module
    objects that ``AddModelToTask`` keeps in ``sim.TaskList``, in the
    task's execution order (higher priority first; the order of addition
    for the same priority, as Basilisk runs them). Empty when the
    simulation keeps no task list."""
    found: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for task in getattr(sim, "TaskList", ()):
        models = list(getattr(task, "TaskModels", ()))
        priorities = list(getattr(task, "TaskModelPriorities", ()))
        if len(priorities) == len(models):
            models = [model for _, model in sorted(enumerate(models), key=lambda pair: -priorities[pair[0]])]
        for model in models:
            tag = getattr(model, "ModelTag", "")
            kind = type(model)
            found.setdefault((getattr(task, "Name", ""), tag), []).append((kind.__name__, kind.__module__))
    return found


def in_order(found: dict) -> list[dict]:
    """The modules of a snapshot in execution order."""
    return sorted(found.get("modules", {}).values(), key=lambda module: module.get("index", 0))


#: The modules that belong to no spacecraft: the environment, the
#: ephemerides and the ground stations. An exact tag, or a prefix that
#: ends with ``_`` (slice TR-R2-02, decision TR-87).
SHARED_TAGS = ("SpiceInterfaceData", "eclipse", "magneticFieldWMM", "msisAtmosphere", "spaceWeatherData",
               "tabularAtmosphere", "zeroWind", "midStepOrientation_", "groundStation_")

#: Tag prefixes that come before the spacecraft's name, and the device
#: that they name.
PREFIXED_DEVICES = {"geodeticProxy_": "geodeticProxy"}

#: SpaceMissionStudio's own module classes that do the work of flight
#: software (guidance and control); every ``Basilisk.fswAlgorithms``
#: module is flight software too.
SMS_FLIGHT_SOFTWARE = frozenset({
    "StationKeepingController", "ConstantFrameThrustController", "PhasingKeepingController",
    "GeoStationKeepingController", "RoeFormationController", "FormationControlBridge", "_CommsPointingArbitrator"})


def owner_of(tag: str, spacecraft: list[str] | tuple[str, ...]) -> dict:
    """``{"spacecraft": name, "device": device, "shared": bool}`` of the
    module ``tag``, from the tag's form (decision TR-87):

    - the spacecraft's name alone is its hub (device ``hub``);
    - ``<name>_<device>`` and ``<name><Device>`` (an upper-case letter
      after the name) are its devices; the longest name that fits wins;
    - a prefix of ``PREFIXED_DEVICES`` and then the name is that device;
    - a tag of ``SHARED_TAGS`` is shared (no spacecraft; the device is
      the tag).

    Any other tag has no owner: ``spacecraft`` and ``device`` are empty
    and ``shared`` is false."""
    for prefix, device in PREFIXED_DEVICES.items():
        if tag.startswith(prefix) and tag[len(prefix):] in spacecraft:
            return {"spacecraft": tag[len(prefix):], "device": device, "shared": False}
    for name in sorted(spacecraft, key=len, reverse=True):
        if tag == name:
            return {"spacecraft": name, "device": "hub", "shared": False}
        rest = tag[len(name):]
        if tag.startswith(name) and rest[:1] == "_" and len(rest) > 1:
            return {"spacecraft": name, "device": rest[1:], "shared": False}
        if tag.startswith(name) and rest[:1].isupper():
            return {"spacecraft": name, "device": rest, "shared": False}
    if any(tag == shared or (shared.endswith("_") and tag.startswith(shared)) for shared in SHARED_TAGS):
        return {"spacecraft": "", "device": tag, "shared": True}
    return {"spacecraft": "", "device": "", "shared": False}


def is_flight_software(module: dict) -> bool:
    """True for a module of Basilisk's ``fswAlgorithms`` and for one of
    SpaceMissionStudio's own flight software classes."""
    return (module.get("class_module", "").startswith("Basilisk.fswAlgorithms")
            or module.get("class", "") in SMS_FLIGHT_SOFTWARE)


def with_owners(found: dict, spacecraft: list[str] | tuple[str, ...]) -> dict:
    """A copy of the snapshot ``found`` in which each module also has
    ``spacecraft``, ``device``, ``shared`` (:func:`owner_of`) and
    ``flight_software`` (:func:`is_flight_software`)."""
    modules = {key: {**module, **owner_of(module.get("tag", key), spacecraft),
                     "flight_software": is_flight_software(module)}
               for key, module in found.get("modules", {}).items()}
    return {**found, "modules": modules}


def by_spacecraft(found: dict) -> dict[str, list[dict]]:
    """The modules of a snapshot made by :func:`with_owners`, in groups by
    spacecraft and in execution order. Shared modules, and modules
    without an owner, are under ``""``."""
    groups: dict[str, list[dict]] = {}
    for module in in_order(found):
        groups.setdefault(module.get("spacecraft", ""), []).append(module)
    return groups


def has_output(found: dict, tag: str, message: str) -> bool:
    """True when the module ``tag`` of a snapshot writes ``message`` (a list
    message such as ``envOutMsgs`` matches each of its items)."""
    module = found.get("modules", {}).get(tag)
    if module is None:
        return False
    return any(name == message or name.startswith(message + "[") for name in module["outputs"])
