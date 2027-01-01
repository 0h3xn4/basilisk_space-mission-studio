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

r"""
Reference-integrity utilities for a :class:`~spacemissionstudio.schema.scenario.Scenario`
-- "what refers to this spacecraft/ground station by name", used to back
two GMAT/FreeFlyer-style GUI behaviors neither this schema nor the GUI
layer has today:

* **Delete is refused** with a specific message listing every referencing
  item, instead of silently leaving a dangling name that only surfaces as
  a generic validation error much later (or not at all, if nothing ever
  re-validates). Before this module, ``gui.spacecraft_editor.
  SpacecraftListWidget._on_remove()``/``gui.ground_station_editor.
  GroundStationListWidget._on_remove()`` deleted unconditionally with NO
  reference check at all -- confirmed by reading both, this is a real,
  not hypothetical, gap.
* **Rename updates every reference** atomically (FreeFlyer's "rename
  symbol"), instead of leaving them pointing at a name that no longer
  exists.

Deliberately explicit, not a generic dataclass-field walker
-------------------------------------------------------------
Every reference site below is hand-listed, the same way
``Scenario.validate()`` already hand-lists every cross-reference check
(``phasing_keeping.chief_spacecraft in names``, ``dispersion.spacecraft in
names``, ``fsw_params['target_ground_station'] in gs_names``) rather than
reflecting over dataclass fields generically -- matching this schema's own
established style (explicit and easy to audit over generic and easy to
get subtly wrong), at the cost of needing a new entry here whenever a new
reference site is added elsewhere (e.g. a future ``Command`` kind that
targets a ground station). Kept in one place specifically so that's a
one-file change, the same discipline ``engine.monte_carlo``'s
``_QUANTITY_PATHS`` dict already documents for itself for the same reason.

``assignment`` and ``report`` commands are a deliberate, narrower
exception: ``assignment.target`` and each entry of ``report.series`` are
dotted path STRINGS (``"sat-1.station_keeping.thrust_n"``,
``"sat-1.position_N"``), not a clean dict key, so the reference is the
string's first path segment -- see :func:`_command_references` for
exactly how that's parsed, and its v1 limitation (these dotted targets
are assumed spacecraft-scoped; nothing else parses a dotted target yet).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .command import Command
    from .scenario import Scenario


@dataclass(frozen=True)
class Reference:
    """One place a resource's name is referenced from."""

    path: str  # human-readable location, e.g. "spacecraft[1] ('sat-2').phasing_keeping.chief_spacecraft"
    resource_kind: str  # "spacecraft" | "ground_station"
    name: str  # the name being referenced


class ReferenceError(ValueError):
    """Raised by :func:`rename_spacecraft`/:func:`rename_ground_station`
    when the requested rename itself is invalid (old name not found, new
    name collides) -- distinct from finding references TO a name, which
    never raises (see :func:`find_spacecraft_references`).
    """


def _command_references(commands: list[Command], path_prefix: str) -> list[Reference]:
    """Recursively scans a command list (and every ``if``/``while``
    subtree) for spacecraft- and ground-station-name references (a
    propagate that stops at a pass names its station).
    """
    refs: list[Reference] = []
    for i, command in enumerate(commands):
        label_suffix = f" ({command.label!r})" if command.label else ""
        path = f"{path_prefix}[{i}]{label_suffix}"

        if (command.kind in ("maneuver", "propagate", "lambert_transfer")
                and isinstance(command.params.get("spacecraft"), str)):
            name = command.params["spacecraft"]
            if name:
                refs.append(Reference(path=f"{path}.params['spacecraft']", resource_kind="spacecraft", name=name))
            station = command.params.get("ground_station")
            if command.kind == "propagate" and isinstance(station, str) and station:
                refs.append(Reference(path=f"{path}.params['ground_station']", resource_kind="ground_station",
                                      name=station))
        elif command.kind == "assignment" and isinstance(command.params.get("target"), str):
            # "sat-1.station_keeping.thrust_n" -- the first dotted segment
            # is the spacecraft this assignment targets. See module
            # docstring for why this is parsed rather than a clean key.
            target = command.params["target"]
            if "." in target:
                name = target.split(".", 1)[0]
                if name:
                    refs.append(Reference(path=f"{path}.params['target']", resource_kind="spacecraft", name=name))
        elif command.kind == "report" and isinstance(command.params.get("series"), list):
            # Same dotted-first-segment parsing as "assignment" above: each
            # "series" entry is a string like "sat-1.position_N", where the
            # leading segment is the spacecraft that series belongs to.
            # Unlike "assignment"/"maneuver", a single report can reference
            # several spacecraft at once (one per series entry).
            # A ground-station access series, "berlin-gs.access_to_sat-1.azimuth",
            # belongs to a station and names the spacecraft in its second
            # segment (engine.service); names cannot contain '.' (audit M6).
            for j, series in enumerate(command.params["series"]):
                if not (isinstance(series, str) and "." in series):
                    continue
                where = f"{path}.params['series'][{j}]"
                owner, rest = series.split(".", 1)
                if rest.startswith("access_to_"):
                    station_side = rest[len("access_to_"):].split(".", 1)[0]
                    if owner:
                        refs.append(Reference(path=where, resource_kind="ground_station", name=owner))
                    if station_side:
                        refs.append(Reference(path=where, resource_kind="spacecraft", name=station_side))
                elif owner:
                    refs.append(Reference(path=where, resource_kind="spacecraft", name=owner))

        if command.kind in ("if", "while"):
            refs.extend(_command_references(command.children, f"{path}.children"))

    return refs


# How messages name several of each kind ("spacecraft" has no plural "s").
_PLURAL = {"spacecraft": "spacecraft", "ground_station": "ground stations"}


def find_spacecraft_references(scenario: Scenario, name: str) -> list[Reference]:
    """Every place ``name`` is referenced from, EXCLUDING the
    ``SpacecraftConfig`` itself (i.e. this never reports a spacecraft as
    referencing its own name) -- an empty list means it's safe to delete.
    """
    refs: list[Reference] = []
    for i, sc in enumerate(scenario.spacecraft):
        if sc.phasing_keeping is not None and sc.phasing_keeping.chief_spacecraft == name:
            refs.append(Reference(
                path=f"spacecraft[{i}] ({sc.name!r}).phasing_keeping.chief_spacecraft",
                resource_kind="spacecraft", name=name,
            ))
        if sc.roe_formation is not None and sc.roe_formation.chief_spacecraft == name:
            refs.append(Reference(
                path=f"spacecraft[{i}] ({sc.name!r}).roe_formation.chief_spacecraft",
                resource_kind="spacecraft", name=name,
            ))
        refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                    for path in _timeline_paths(sc, i, "spacecraft", name))
    for i, dispersion in enumerate(scenario.monte_carlo.dispersions):
        if dispersion.spacecraft == name:
            refs.append(Reference(
                path=f"monte_carlo.dispersions[{i}]", resource_kind="spacecraft", name=name,
            ))
    for group in ("requirements", "outcomes"):
        refs.extend(Reference(path=f"monte_carlo.{group}[{i}]", resource_kind="spacecraft", name=name)
                    for i, item in enumerate(getattr(scenario.monte_carlo, group)) if item.spacecraft == name)
    for i, record in enumerate(scenario.fsw_exports):
        if record.spacecraft == name:
            refs.append(Reference(path=f"fsw_exports[{i}].spacecraft", resource_kind="spacecraft", name=name))
    refs.extend(r for r in _command_references(scenario.mission_sequence, "mission_sequence")
                if r.resource_kind == "spacecraft" and r.name == name)
    from . import operations  # local, as schema.scenario below

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in operations.references(getattr(scenario, "operations", None), "spacecraft", name))
    from . import links  # a link's ends (schema 12)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in links.references(getattr(scenario, "links", None), name))
    from . import docking  # the two spacecraft of a docking (schema 41)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in docking.references(getattr(scenario, "dockings", None), name))
    from . import contact  # the spacecraft of a contact study over ground (schema 42)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in contact.references(getattr(scenario, "contact_studies", None), name))
    from . import payloads  # the carriers of a payload (schema 45)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in payloads.references(getattr(scenario, "payloads", None), name))
    from . import firmware  # a firmware project's spacecraft (schema 23)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in firmware.references(getattr(scenario, "firmware", None), name))

    from . import overrides  # an override's module (schema 32)

    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)
                for path in overrides.references(getattr(scenario, "overrides", None), "spacecraft", name,
                                                 [sc.name for sc in scenario.spacecraft]))
    refs.extend(Reference(path=path, resource_kind="spacecraft", name=name)  # an attribute draw's module (schema 33)
                for path in overrides.dispersion_references(scenario.monte_carlo.dispersions, "spacecraft", name,
                                                            [sc.name for sc in scenario.spacecraft]))
    return refs


def _timeline_paths(sc, index: int, kind: str, name: str) -> list[str]:
    """The fields of ``sc``'s attitude timeline that name the ``kind``
    (``"ground_station"`` or ``"spacecraft"``) ``name``: target names and,
    for a station, pass starts (decision AT-1)."""
    paths = []
    for j, entry in enumerate(getattr(sc, "attitude_timeline", [])):
        at = f"spacecraft[{index}] ({sc.name!r}).attitude_timeline[{j}]"
        if kind == "ground_station" and entry.ground_station == name:
            paths.append(f"{at}.ground_station")
        for role in ("primary_target", "secondary_target"):
            target = getattr(entry, role)
            if target.kind == kind and target.name == name:
                paths.append(f"{at}.{role}.name")
    return paths


def _rename_in_timeline(sc, kind: str, old_name: str, new_name: str) -> int:
    """Renames ``old_name`` in ``sc``'s attitude timeline; returns how many fields changed."""
    updated = 0
    for entry in getattr(sc, "attitude_timeline", []):
        if kind == "ground_station" and entry.ground_station == old_name:
            entry.ground_station = new_name
            updated += 1
        for target in (entry.primary_target, entry.secondary_target):
            if target.kind == kind and target.name == old_name:
                target.name = new_name
                updated += 1
    return updated


def _mode_params(sc) -> list[tuple[str, dict]]:
    """The settings of each further pointing mode that points at a location (slice SW-22), with its path."""
    section = getattr(sc, "flight_software", None)
    return [(f"flight_software.modes[{j}].fsw_params['target_ground_station']", mode.fsw_params)
            for j, mode in enumerate(section.modes if section is not None else [])
            if mode.fsw_mode == "locationPointing"]


def find_ground_station_references(scenario: Scenario, name: str) -> list[Reference]:
    """Every place ``name`` is referenced from -- an empty list means it's
    safe to delete.
    """
    refs: list[Reference] = []
    for i, sc in enumerate(scenario.spacecraft):
        if sc.fsw_mode == "locationPointing" and sc.fsw_params.get("target_ground_station") == name:
            refs.append(Reference(
                path=f"spacecraft[{i}] ({sc.name!r}).fsw_params['target_ground_station']",
                resource_kind="ground_station", name=name,
            ))
        if sc.comms_pointing is not None and sc.comms_pointing.target_ground_station == name:
            refs.append(Reference(
                path=f"spacecraft[{i}] ({sc.name!r}).comms_pointing.target_ground_station",
                resource_kind="ground_station", name=name,
            ))
        refs.extend(Reference(path=path, resource_kind="ground_station", name=name)
                    for path in _timeline_paths(sc, i, "ground_station", name))
        refs.extend(Reference(path=f"spacecraft[{i}] ({sc.name!r}).{path}", resource_kind="ground_station", name=name)
                    for path, params in _mode_params(sc) if params.get("target_ground_station") == name)
    refs.extend(r for r in _command_references(scenario.mission_sequence, "mission_sequence")
                if r.resource_kind == "ground_station" and r.name == name)
    from . import operations  # local, as schema.scenario below

    refs.extend(Reference(path=path, resource_kind="ground_station", name=name)
                for path in operations.references(getattr(scenario, "operations", None), "ground_station", name))
    from . import links  # a link's ends (schema 12)

    refs.extend(Reference(path=path, resource_kind="ground_station", name=name)
                for path in links.references(getattr(scenario, "links", None), name))
    from . import overrides  # an override's module (schema 32)

    refs.extend(Reference(path=path, resource_kind="ground_station", name=name)
                for path in overrides.references(getattr(scenario, "overrides", None), "ground_station", name))
    refs.extend(Reference(path=path, resource_kind="ground_station", name=name)
                for path in overrides.dispersion_references(scenario.monte_carlo.dispersions, "ground_station", name))
    return refs


def rename_spacecraft(scenario: Scenario, old_name: str, new_name: str) -> int:
    """Renames a spacecraft AND updates every reference to it, atomically
    -- either the whole rename succeeds (including every reference), or
    nothing changes (raises :class:`ReferenceError` first). Returns the
    number of REFERENCES updated (not counting the ``SpacecraftConfig``
    itself, which is always exactly one more if this doesn't raise).
    """
    if not new_name:
        raise ReferenceError("new spacecraft name must not be empty")
    target = next((sc for sc in scenario.spacecraft if sc.name == old_name), None)
    if target is None:
        raise ReferenceError(f"no spacecraft named {old_name!r} in this scenario")
    if new_name != old_name and any(sc.name == new_name for sc in scenario.spacecraft):
        raise ReferenceError(f"a spacecraft named {new_name!r} already exists in this scenario")

    updated = 0
    for sc in scenario.spacecraft:
        if sc.phasing_keeping is not None and sc.phasing_keeping.chief_spacecraft == old_name:
            sc.phasing_keeping.chief_spacecraft = new_name
            updated += 1
        if sc.roe_formation is not None and sc.roe_formation.chief_spacecraft == old_name:
            sc.roe_formation.chief_spacecraft = new_name
            updated += 1
        updated += _rename_in_timeline(sc, "spacecraft", old_name, new_name)
    for item in (*scenario.monte_carlo.dispersions, *scenario.monte_carlo.requirements,
                 *scenario.monte_carlo.outcomes):
        if item.spacecraft == old_name:
            item.spacecraft = new_name
            updated += 1
    for record in scenario.fsw_exports:  # an export record names its spacecraft (audit L14)
        if record.spacecraft == old_name:
            record.spacecraft = new_name
            updated += 1
    updated += _rename_in_commands(scenario.mission_sequence, "spacecraft", old_name, new_name)
    updated += rename_in_value_marks(scenario.value_marks, "spacecraft", old_name, new_name)
    for record in scenario.presets:  # a preset record names its spacecraft (Phase 5b)
        if record.spacecraft == old_name:
            record.spacecraft = new_name
            updated += 1
    for record in scenario.imports:  # so does an import record (Phase 8c)
        if record.spacecraft == old_name:
            record.spacecraft = new_name
            updated += 1
    from . import operations

    updated += operations.rename(getattr(scenario, "operations", None), "spacecraft", old_name, new_name)
    from . import links

    updated += links.rename(getattr(scenario, "links", None), old_name, new_name)
    from . import docking

    updated += docking.rename(getattr(scenario, "dockings", None), old_name, new_name)
    from . import contact

    updated += contact.rename(getattr(scenario, "contact_studies", None), "spacecraft", old_name, new_name)
    from . import payloads

    updated += payloads.rename(getattr(scenario, "payloads", None), old_name, new_name)
    from . import firmware

    updated += firmware.rename(getattr(scenario, "firmware", None), old_name, new_name)

    from . import overrides

    updated += overrides.rename(getattr(scenario, "overrides", None), "spacecraft", old_name, new_name,
                                [sc.name for sc in scenario.spacecraft])
    updated += overrides.rename_dispersions(scenario.monte_carlo.dispersions, "spacecraft", old_name, new_name,
                                            [sc.name for sc in scenario.spacecraft])

    from . import solve, sweep  # the variables and goals of the two studies (schemas 29 and 31)

    updated += sweep.rename(getattr(scenario, "sweep", None), "spacecraft", old_name, new_name)
    updated += solve.rename(getattr(scenario, "solve", None), "spacecraft", old_name, new_name)

    target.name = new_name
    return updated


def rename_ground_station(scenario: Scenario, old_name: str, new_name: str) -> int:
    """Same contract as :func:`rename_spacecraft`, for ground stations."""
    if not new_name:
        raise ReferenceError("new ground station name must not be empty")
    target = next((gs for gs in scenario.ground_stations if gs.name == old_name), None)
    if target is None:
        raise ReferenceError(f"no ground station named {old_name!r} in this scenario")
    if new_name != old_name and any(gs.name == new_name for gs in scenario.ground_stations):
        raise ReferenceError(f"a ground station named {new_name!r} already exists in this scenario")

    updated = 0
    for sc in scenario.spacecraft:
        if sc.fsw_mode == "locationPointing" and sc.fsw_params.get("target_ground_station") == old_name:
            sc.fsw_params["target_ground_station"] = new_name
            updated += 1
        if sc.comms_pointing is not None and sc.comms_pointing.target_ground_station == old_name:
            sc.comms_pointing.target_ground_station = new_name
            updated += 1
        updated += _rename_in_timeline(sc, "ground_station", old_name, new_name)
        for _path, params in _mode_params(sc):
            if params.get("target_ground_station") == old_name:
                params["target_ground_station"] = new_name
                updated += 1
    updated += _rename_in_commands(scenario.mission_sequence, "ground_station", old_name, new_name)
    updated += rename_in_value_marks(scenario.value_marks, "ground_stations", old_name, new_name)
    from . import operations

    updated += operations.rename(getattr(scenario, "operations", None), "ground_station", old_name, new_name)
    from . import links

    updated += links.rename(getattr(scenario, "links", None), old_name, new_name)
    from . import overrides

    updated += overrides.rename(getattr(scenario, "overrides", None), "ground_station", old_name, new_name)
    updated += overrides.rename_dispersions(scenario.monte_carlo.dispersions, "ground_station", old_name, new_name)

    from . import solve, sweep  # the variables and goals of the two studies (schemas 29 and 31)

    updated += sweep.rename(getattr(scenario, "sweep", None), "ground_station", old_name, new_name)
    updated += solve.rename(getattr(scenario, "solve", None), "ground_station", old_name, new_name)

    target.name = new_name
    return updated


def _rename_in_commands(commands: list[Command], resource_kind: str, old_name: str, new_name: str) -> int:
    updated = 0
    for command in commands:
        if resource_kind == "spacecraft":
            if (command.kind in ("maneuver", "propagate", "lambert_transfer")
                    and command.params.get("spacecraft") == old_name):
                command.params["spacecraft"] = new_name
                updated += 1
            elif command.kind == "assignment" and isinstance(command.params.get("target"), str):
                target = command.params["target"]
                if "." in target and target.split(".", 1)[0] == old_name:
                    command.params["target"] = new_name + target[len(old_name):]
                    updated += 1
            elif command.kind == "report" and isinstance(command.params.get("series"), list):
                series_list = command.params["series"]
                for j, series in enumerate(series_list):
                    if not (isinstance(series, str) and "." in series):
                        continue
                    owner, rest = series.split(".", 1)
                    if owner == old_name:
                        series_list[j] = new_name + series[len(old_name):]
                        updated += 1
                    elif rest.split(".", 1)[0] == f"access_to_{old_name}":  # a station's access to it (L14)
                        series_list[j] = f"{owner}.access_to_{new_name}" + rest[len(f"access_to_{old_name}"):]
                        updated += 1
            if command.kind in ("if", "while") and isinstance(command.params.get("condition"), str):
                # spacecraft['sat-1'][...] in a condition (audit L14)
                condition = command.params["condition"]
                for quote in ("'", '"'):
                    condition = condition.replace(f"spacecraft[{quote}{old_name}{quote}]",
                                                  f"spacecraft[{quote}{new_name}{quote}]")
                if condition != command.params["condition"]:
                    command.params["condition"] = condition
                    updated += 1
        elif resource_kind == "ground_station":
            if command.kind == "propagate" and command.params.get("ground_station") == old_name:
                command.params["ground_station"] = new_name
                updated += 1
            elif command.kind == "report" and isinstance(command.params.get("series"), list):
                series_list = command.params["series"]  # "<station>.access_to_<spacecraft>.<field>" (L14)
                for j, series in enumerate(series_list):
                    if isinstance(series, str) and series.startswith(f"{old_name}.access_to_"):
                        series_list[j] = new_name + series[len(old_name):]
                        updated += 1
        if command.kind in ("if", "while"):
            updated += _rename_in_commands(command.children, resource_kind, old_name, new_name)
    return updated


def _part_reference_sites(sc):
    """``(path, holder, attribute)`` for every place a spacecraft's data
    names a part of its 3D model (the analyses built on the model): the
    mounts of sensors, actuators, the RF antenna and the model's
    equipment, the stowed poses and the face properties."""
    sites = []
    for kind in ("sensors", "actuators"):
        for item in getattr(sc, kind):
            if getattr(item, "mount", None) is not None and item.mount.part:
                sites.append((f"{kind} {item.name!r}.mount.part", item.mount, "part"))
    if sc.rf_link is not None and sc.rf_link.antenna_mount is not None and sc.rf_link.antenna_mount.part:
        sites.append(("rf_link.antenna_mount.part", sc.rf_link.antenna_mount, "part"))
    if sc.model is not None:
        sites += _model_part_sites(sc.model)
    return sites + _thermal_part_sites(sc)


def _thermal_part_sites(sc) -> list:
    """The places in the thermal model that name a part of the 3D model:
    the parts of a node and the faces."""
    sites = []
    thermal = getattr(sc, "thermal", None)  # the model editor passes a stand-in with the model only
    if thermal is not None:
        for node in thermal.nodes:
            for k, part in enumerate(node.parts):
                sites.append((f"thermal.nodes {node.name!r}.parts", _ListSlot(node.parts, k), "value"))
        for entry in thermal.faces:
            sites.append((f"thermal.faces {entry.name!r}", entry, "part"))
    return sites


def _model_part_sites(model) -> list:
    """The places in a 3D model itself that name one of its parts: the
    equipment mounts, the stowed poses, the face properties and the joints
    (slice S13)."""
    sites = []
    for item in model.equipment:
        if item.mount.part:
            sites.append((f"model.equipment {item.name!r}.mount.part", item.mount, "part"))
    for pose in model.stowed:
        sites.append((f"model.stowed {pose.part!r}", pose, "part"))
    for face in model.face_properties:
        sites.append((f"model.face_properties {face.part!r}: {face.face}", face, "part"))
    for joint in getattr(model, "joints", []):
        for k, _part in enumerate(joint.parts):
            sites.append((f"model.joints {joint.name!r}.parts", _ListSlot(joint.parts, k), "value"))
    return sites


class _ListSlot:
    """One item of a list of names, read and set as ``.value`` (a node's
    parts), so a rename updates it like a field."""

    def __init__(self, items: list, index: int):
        self._items, self._index = items, index

    @property
    def value(self):
        return self._items[self._index]

    @value.setter
    def value(self, new):
        self._items[self._index] = new


def find_part_references(sc, part_name: str) -> list[Reference]:
    """Every place in spacecraft ``sc`` that names model part
    ``part_name``: what deleting the part would leave dangling."""
    return [Reference(f"{sc.name}: {path}", "part", part_name)
            for path, holder, attribute in _part_reference_sites(sc) if getattr(holder, attribute) == part_name]


def rename_part(sc, old_name: str, new_name: str) -> int:
    """Rename a part of ``sc``'s 3D model and every reference to it
    (mounts, stowed poses, face properties, joints), atomically; returns the
    number of references updated. Raises :class:`ReferenceError` when the
    part is not there or the new name is taken."""
    model = sc.model
    if model is None:
        raise ReferenceError(f"{sc.name} has no 3D model")
    if not new_name:
        raise ReferenceError("new part name must not be empty")
    target = next((part for part in model.parts if part.name == old_name), None)
    if target is None:
        raise ReferenceError(f"no part named {old_name!r} in {sc.name}'s model")
    if new_name != old_name and any(part.name == new_name for part in model.parts):
        raise ReferenceError(f"a part named {new_name!r} already exists in {sc.name}'s model")
    updated = 0
    for _path, holder, attribute in _part_reference_sites(sc):
        if getattr(holder, attribute) == old_name:
            setattr(holder, attribute, new_name)
            updated += 1
    target.name = new_name
    return updated


def follow_part_names(sc, names: dict) -> int:
    """The thermal model of ``sc`` names the parts of its 3D model:
    ``names`` gives the new name of each renamed part. Returns how many
    places changed. (The 3D model editor renames what is in the model.)"""
    updated = 0
    for _path, holder, attribute in _thermal_part_sites(sc):
        new_name = names.get(getattr(holder, attribute))
        if new_name is not None:
            setattr(holder, attribute, new_name)
            updated += 1
    return updated


def rename_in_value_marks(marks: list, collection: str, old_name: str, new_name: str) -> int:
    """Point the marks of ``collection[old_name]`` (``"spacecraft"`` or
    ``"ground_stations"``) at ``new_name``; returns how many changed."""
    old, new, renamed = f"{collection}[{old_name}].", f"{collection}[{new_name}].", 0
    for mark in marks:
        if mark.path.startswith(old):
            mark.path = new + mark.path[len(old):]
            renamed += 1
    return renamed
