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
"""A place on the map as a target of the operations section (decision FOV-8).

Clicking the map gives a place. The planner also needs an acquisition
activity, and the scenario may have no operations section yet: then this
adds both, with the example templates' values (35, 36), and says so. The
user sees and can change each of them on Scenario › Operations.
"""

from __future__ import annotations

import copy
import re

from ..schema import operations as schema

MAX_OFF_NADIR_DEG = 30.0  # [deg] as the targets of templates 35 and 36
LEAST_SUN_ELEVATION_DEG = 15.0  # [deg] as theirs
IMAGE_DURATION_S = 20.0  # [s] as their activity "image"


def unique_name(name: str, taken) -> str:
    """``name``, or with the first free number behind it ("target-2")."""
    taken = set(taken)
    if name not in taken:
        return name
    base, number = re.sub(r"-\d+$", "", name), 2
    while f"{base}-{number}" in taken:
        number += 1
    return f"{base}-{number}"


def new_target(section, latitude_deg: float, longitude_deg: float) -> schema.TargetConfig:
    """A target at the place [deg, geodetic], with the limits of the last
    target of ``section`` (None: no section), else the templates'."""
    others = list(section.targets) if section is not None else []
    names = {item.name for item in others} | ({item.name for item in section.requests} if section else set())
    last = others[-1] if others else None
    sun = last.sun_elevation_deg if last is not None else [LEAST_SUN_ELEVATION_DEG, 90.0]
    return schema.TargetConfig(
        name=unique_name("target", names), priority=1, activity=last.activity if last is not None else "",
        max_off_nadir_deg=last.max_off_nadir_deg if last is not None else MAX_OFF_NADIR_DEG,
        latitude_deg=round(latitude_deg, 4), longitude_deg=round(longitude_deg, 4),
        sun_elevation_deg=None if sun is None else list(sun))


def _cameras(spacecraft) -> list[str]:
    model = spacecraft.model
    pointed = schema.pointed_item_names(spacecraft)
    return [item.name for item in (model.equipment if model is not None else [])
            if item.kind == "camera" and item.name in pointed]


def _image_activity(scenario, section) -> schema.ActivityTypeConfig:
    """Pictures with the camera that every planned spacecraft has; without
    one, straight down."""
    planned = {item.spacecraft for item in section.spacecraft}
    cameras = [_cameras(sc) for sc in scenario.spacecraft if sc.name in planned]
    shared = [name for name in (cameras[0] if cameras else []) if all(name in names for names in cameras)]
    name = unique_name("image", {item.name for item in section.activity_types})
    return schema.ActivityTypeConfig(name=name, kind="acquisition", pointing="target" if shared else "nadir",
                                     duration_s=IMAGE_DURATION_S, equipment=shared[0] if shared else "")


def with_target(scenario, section, target: schema.TargetConfig) -> tuple[schema.OperationsConfig, list[str]]:
    """``section`` (the default one of the caller for a scenario without)
    with ``target`` added, and what else had to be added, for the user."""
    section, target, added = copy.deepcopy(section), copy.deepcopy(target), []
    acquisitions = [item.name for item in section.activity_types if item.kind == "acquisition"]
    if target.activity not in acquisitions:
        if not acquisitions:
            activity = _image_activity(scenario, section)
            section.activity_types.append(activity)
            acquisitions = [activity.name]
            how = f"with {activity.equipment!r}" if activity.equipment else "straight down"
            added.append(f"the activity {activity.name!r} ({activity.duration_s:g} s, {how})")
        target.activity = acquisitions[0]
    section.targets.append(target)
    return section, added
