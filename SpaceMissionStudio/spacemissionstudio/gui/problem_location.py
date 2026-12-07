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

"""Where a validation error or plausibility warning is fixed (docs/ux-audit.md
U-12). The messages come from ``Scenario.validate()`` and
``engine.scenario_checks``; they start with what they are about:

- ``scenario.<field> ...``: the Scenario Editor's own fields;
- ``sim_settings.<field>``, ``gravity.<field>``, ``space_weather.<field>``:
  the propagation setup;
- ``<spacecraft>: <field path> ...``: that spacecraft, its field when the
  message names one (``my-sat: dry_mass_kg must be ...``,
  ``my-sat: orbit: ... eccentricity ...``);
- ``<ground station>: <field> ...``: that ground station;
- ``operations: ...``: the operations section (Scenario › Operations):
  ``operations: activity type 'image': duration_s ...`` is about the field
  ``operations.activity_types[image].duration_s``.

:func:`locate` turns a message into a :class:`ProblemLocation`;
:func:`locate_field` turns a field path, as a trace's ``field`` ref names
it (``engine.trace.Ref``), into one (the Trace panel's **Go to**, slice
TR-R1a-12). No Qt here; the windows decide what to open for a location.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass
from collections.abc import Iterable

from ..schema.scenario import GroundStationConfig, OrbitIC, Scenario, SpacecraftConfig

SCENARIO = "scenario"
PROPAGATION = "propagation"
SPACECRAFT = "spacecraft"
GROUND_STATION = "ground_station"
MISSION_SEQUENCE = "mission_sequence"
JSON_VIEW = "json_view"  # the Scenario Editor's JSON page (gui/json_view.py)
OPERATIONS = "operations"  # the operations section (gui/operations_editor.py)

_PROPAGATION_SECTIONS = ("sim_settings", "gravity", "space_weather")
_SPACECRAFT_FIELDS = {f.name for f in dataclasses.fields(SpacecraftConfig)}
_STATION_FIELDS = {f.name for f in dataclasses.fields(GroundStationConfig)}
_SCENARIO_FIELDS = {f.name for f in dataclasses.fields(Scenario)}
# "spacecraft[sat-1].dry_mass_kg", "ground_stations[1].min_elevation_deg": an object of a list, by name or index.
_ITEM = re.compile(r"^(spacecraft|ground_stations)\[([^\]]+)\](?:\.(.+))?$")
_ORBIT_FIELDS = [f.name for f in dataclasses.fields(OrbitIC) if f.name != "type"]
# A field path at the start of a message: "dry_mass_kg", "power.bus_idle_power_w",
# "fsw_params['target_ground_station']".
_PATH = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?(?:\.[A-Za-z_]\w*(?:\[[^\]]*\])?)*")
# A Mission Sequence step, "mission_sequence[2].children[0]", or the whole sequence.
_STEP = re.compile(r"mission_sequence(?:\[\d+\](?:\.children\[\d+\])*)?(?=[\s:(]|$)")
# Plausibility warnings name no field; these words say which part they are about.
_WORDS = (("solar array", "solar_arrays"), ("instrument", "data_handling"), ("perigee", "orbit"), ("position", "orbit"), ("escape", "orbit"), ("TLE", "orbit"),
          ("facets", "facets"), ("sun sensor", "sensors"),
          ("navigation error", "navigation_error"), ("hill_pd", "phasing_keeping"), ("drag", "drag_coeff"))


@dataclass(frozen=True)
class ProblemLocation:
    """``area`` is one of the module's constants; ``name`` the spacecraft
    or ground station; ``path`` the dotted field path in that area ("" when
    the message names no field)."""

    area: str
    name: str = ""
    path: str = ""

    @property
    def field(self) -> str:
        """The path's top-level field: "power" for "power.bus_idle_power_w"."""
        return re.split(r"[.\[]", self.path, maxsplit=1)[0] if self.path else ""

    def describe(self) -> str:
        """Where to look, for a tooltip: "my-sat, orbit.eccentricity"."""
        where = {SCENARIO: "the scenario", PROPAGATION: "the propagation setup",
                 MISSION_SEQUENCE: "the mission sequence", JSON_VIEW: "the JSON page",
                 OPERATIONS: "the operations section"}.get(self.area, self.name)
        return f"{where}, {self.path}" if self.path else where


def locate(text: str, spacecraft_names: Iterable[str] = (), station_names: Iterable[str] = ()) -> ProblemLocation | None:
    """The location ``text`` is about, or None when it names none of the
    above. The longest matching name wins, so "sat-10" is not taken for
    "sat-1"."""
    if text.startswith("scenario."):
        match = _PATH.match(text, len("scenario."))
        return ProblemLocation(SCENARIO, path=match.group(0) if match else "")
    if text.startswith("JSON view: "):
        return ProblemLocation(JSON_VIEW)
    if text.startswith("operations: ") or text.startswith("operations must"):
        return ProblemLocation(OPERATIONS, path=operations_path(text))
    step = _STEP.match(text)
    if step:
        return ProblemLocation(MISSION_SEQUENCE, path=step.group(0))
    for section in _PROPAGATION_SECTIONS:
        if text.startswith(section + "."):
            match = _PATH.match(text)
            return ProblemLocation(PROPAGATION, path=match.group(0))
    named = [(name, SPACECRAFT) for name in spacecraft_names] + [(name, GROUND_STATION) for name in station_names]
    for name, area in sorted(named, key=lambda item: len(item[0]), reverse=True):
        if text.startswith(f"{name}: "):
            rest = text[len(name) + 2:]
            return ProblemLocation(area, name, _spacecraft_path(rest) if area == SPACECRAFT else _station_path(rest))
    return None


def _spacecraft_path(rest: str) -> str:
    if "3D model" in rest:  # its own messages, and fields that "differ from the 3D model"
        return "model"
    if rest.startswith("orbit: "):
        words = set(re.findall(r"\w+", rest))
        return next((f"orbit.{name}" for name in _ORBIT_FIELDS if name in words), "orbit")
    match = _PATH.match(rest)
    if match and re.split(r"[.\[]", match.group(0), maxsplit=1)[0] in _SPACECRAFT_FIELDS:
        return match.group(0)
    return next((field for word, field in _WORDS if word in rest), "")


def _station_path(rest: str) -> str:
    match = _PATH.match(rest)
    return match.group(0) if match and match.group(0) in _STATION_FIELDS else ""


# The operations section's messages (schema/operations.py): "operations: <what> '<name>': <field> ...".
_OPERATIONS_ITEMS = (("activity type", "activity_types"), ("locked activity", "locked"), ("target", "targets"),
                     ("request", "requests"), ("station", "stations"), ("spacecraft", "spacecraft"))
_QUOTED = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
_SECTIONS = ("horizon", "geometry", "scheduler", "verification")
_NESTED = ("agility", "contingency", "detector")


def _first_field(rest: str, record) -> str:
    """The first field of ``record`` that ``rest`` names, or ""."""
    names = {f.name for f in dataclasses.fields(record)}
    for word in re.findall(r"[a-z_][a-z0-9_]*", rest):
        if word in names:
            return word
    return ""


def operations_path(text: str) -> str:
    """The place in the scenario an ``operations: ...`` message is about:
    ``operations.activity_types[image].duration_s``,
    ``operations.what_if[0].station``, ``operations.scheduler.seed``,
    ``operations.targets`` (the list), or ``operations``."""
    import ast

    from ..schema import operations as schema

    rest = text[len("operations: "):] if text.startswith("operations: ") else ""
    for section in _SECTIONS:
        if rest.startswith(section):
            record = {"horizon": schema.HorizonConfig, "geometry": schema.GeometryConfig,
                      "scheduler": schema.SchedulerConfig, "verification": schema.VerificationConfig}[section]
            field = _first_field(rest[len(section):], record) if section != "horizon" else ""
            return f"operations.{section}" + (f".{field}" if field else "")
    what_if = re.match(r"what_if\[(\d+)\]", rest)
    if what_if:
        field = _first_field(rest[what_if.end():].replace("what_if", ""), schema.WhatIfConfig)
        return f"operations.what_if[{what_if.group(1)}]" + (f".{field}" if field else "")
    for word, group in _OPERATIONS_ITEMS:
        if not rest.startswith(word + " "):
            continue
        quoted = _QUOTED.match(rest, len(word) + 1)
        if quoted is None:
            continue
        try:
            name = ast.literal_eval(quoted.group(0))
        except (ValueError, SyntaxError):
            continue
        after = rest[quoted.end():]
        record = {"activity_types": schema.ActivityTypeConfig, "locked": schema.LockedActivityConfig,
                  "targets": schema.TargetConfig, "requests": schema.RequestConfig,
                  "stations": schema.StationPlanningConfig, "spacecraft": schema.SpacecraftPlanningConfig}[group]
        path = f"operations.{group}[{name}]"
        if group == "spacecraft":
            nested = next((part for part in _NESTED if after.startswith(f": {part}")), "")
            if nested:
                sub = {"agility": schema.AgilityConfig, "contingency": schema.ContingencyConfig,
                       "detector": schema.DetectorConfig}[nested]
                field = _first_field(after[len(nested) + 2:], sub)
                return f"{path}.{nested}" + (f".{field}" if field else "")
        if group == "activity_types" and after.startswith(" on "):  # its devices on a spacecraft
            field = "instruments" if "instrument" in after else "equipment" if "equipment" in after else \
                "transmitter" if "transmitter" in after else ""
        else:
            field = _first_field(after, record)
            if not field and group == "activity_types" and "contact" in after:
                field = "kind"
        return path + (f".{field}" if field else "")
    for word, group in _OPERATIONS_ITEMS:  # "a request needs a name", "requests must be unique"
        if rest.startswith((f"a {word} ", f"{group} ")):
            return f"operations.{group}"
    if "spacecraft to plan" in rest:
        return "operations.spacecraft"
    return "operations"


def locate_field(path: str, spacecraft: list[str], stations: list[str], current: str = "") -> ProblemLocation:
    """Where the scenario field ``path`` is edited. ``path`` starts at the
    scenario ("epoch_utc", "sim_settings.duration_days",
    "spacecraft[sat-1].dry_mass_kg", "ground_stations[gs-1].min_elevation_deg")
    or, as a trace names it, at a spacecraft ("dry_mass_kg",
    "spacecraft.dry_mass_kg"): then the spacecraft is ``current`` (the one
    the trace is about), else the first of ``spacecraft``."""
    item = _ITEM.match(path)
    if item is not None:
        names = spacecraft if item.group(1) == "spacecraft" else stations
        name = item.group(2).strip("'\"")
        if name.isdigit() and int(name) < len(names):
            name = names[int(name)]
        return ProblemLocation(SPACECRAFT if item.group(1) == "spacecraft" else GROUND_STATION, name,
                               item.group(3) or "")
    top = path.split(".")[0].split("[")[0]
    if top in _PROPAGATION_SECTIONS:
        return ProblemLocation(PROPAGATION, "", path)
    if top == "operations":
        return ProblemLocation(OPERATIONS, "", path)
    if top == "mission_sequence":
        return ProblemLocation(MISSION_SEQUENCE, "", path)
    if top == "spacecraft":
        path = path.partition(".")[2]
    elif top in _SCENARIO_FIELDS:
        return ProblemLocation(SCENARIO, "", path)
    return ProblemLocation(SPACECRAFT, current or (spacecraft[0] if spacecraft else ""), path)

