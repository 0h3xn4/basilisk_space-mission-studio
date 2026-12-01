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
(``docs/developer/transparency-design.md`` section 5.3 item 2, slice
TR-R1a-06, decision TR-16).

:func:`snapshot` reads Basilisk's own ``GetMessageConnectionGraph`` (public
API since Basilisk 2.11; the framework is not changed) once and keeps, for
each module: its ModelTag, process, task, task period, priority, execution
index and the names of its output messages; and each connection between
an output and an input. The series lineage (``engine.lineage``) takes the
task and priority of a series' module from it; release R2's pipeline page
reads the same data.

The cost is a few milliseconds for the templates (about 15 ms for 38
modules); the service makes it once per run, when the results are first
read, not at each step.
"""

from __future__ import annotations


def snapshot(sim) -> dict:
    """``{"modules": {tag: module}, "connections": [...]}`` of the built
    simulation ``sim`` (a ``SimBaseClass``). Each module: ``tag``,
    ``process``, ``task``, ``task_period_s``, ``priority``, ``index`` and
    ``outputs`` (message names); each connection: ``source`` and ``target``
    (``(tag, message)``). Recorders are left out. A second module with the
    same tag is kept under ``tag#2``."""
    graph = sim.GetMessageConnectionGraph(includeRecorders=False)
    modules: dict[str, dict] = {}
    owners: dict[str, tuple[str, str]] = {}  # endpoint id -> (tag, message)
    for record in graph.get("modules", ()):
        tag = record["tag"]
        key, n = tag, 1
        while key in modules:
            n += 1
            key = f"{tag}#{n}"
        modules[key] = {"tag": tag, "process": record.get("processName", ""), "task": record.get("taskName", ""),
                        "task_period_s": float(record.get("taskPeriod", 0.0)),  # [s]
                        "priority": int(record.get("modelPriority", 0)), "index": int(record.get("executionIndex", 0)),
                        "outputs": sorted({endpoint.get("name", "") for endpoint in record.get("outputs", ())})}
        for endpoint in tuple(record.get("outputs", ())) + tuple(record.get("inputs", ())):
            owners[endpoint.get("id", "")] = (key, endpoint.get("name", ""))
    connections = []
    for edge in graph.get("edges", ()):
        source, target = owners.get(edge.get("source", "")), owners.get(edge.get("target", ""))
        if source is not None and target is not None:
            connections.append({"source": list(source), "target": list(target)})
    return {"modules": modules, "connections": connections}


def has_output(found: dict, tag: str, message: str) -> bool:
    """True when the module ``tag`` of a snapshot writes ``message`` (a list
    message such as ``envOutMsgs`` matches each of its items)."""
    module = found.get("modules", {}).get(tag)
    if module is None:
        return False
    return any(name == message or name.startswith(message + "[") for name in module["outputs"])
