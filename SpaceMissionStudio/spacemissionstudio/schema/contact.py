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
"""Contact studies in the scenario file (schema 42, decisions MB-19 to
MB-24): two spacecraft that touch at the ports of a docking, or a
spacecraft that touches flat ground (:class:`ContactStudyConfig`). A study
is beside the run and changes nothing in it. ``schema.scenario``
re-exports every name (audit CQ-08); ``engine.contact`` simulates them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .base import _finite_vector, _is_direction_vector, _is_finite_number, _require, name_error


@dataclass
class ContactStudyConfig:
    """One contact (schema 42, ``engine.contact``).

    With ``docking`` set, spacecraft 2 of that docking comes to the port of
    spacecraft 1. With ``spacecraft`` set, that spacecraft comes down on
    flat ground. One of the two is set.

    The start is given at the ports. ``distance_m`` is the distance along
    the way out of port 1, ``offset_m`` the offset across it: along the up
    direction of the port, and along the way out crossed with it.
    ``closing_speed_m_s`` and ``lateral_speed_m_s`` are the speed of port 2
    relative to port 1 in the same directions. ``tilt_deg`` turns spacecraft
    2 from its joined attitude about the way out, the up direction and the
    third one, and ``rate_deg_s`` is its rate about the three. Over ground
    the way out is the way up from the ground, and ``distance_m`` is the
    clearance of the lowest point.

    ``stiffness_n_m`` is the stiffness of the two bodies against each
    other, ``restitution`` the part of the closing speed that a central
    touch gives back."""

    name: str
    docking: str = ""  # its name; empty: the spacecraft touches ground
    spacecraft: str = ""  # that touches flat ground; empty with a docking
    down_b: list = field(default_factory=lambda: [0.0, 0.0, -1.0])  # [-] the side to the ground
    gravity_m_s2: float = 0.0  # [m/s^2] over ground
    slope_deg: float = 0.0  # [deg] of the ground against gravity
    distance_m: float = 0.1  # [m]
    offset_m: list = field(default_factory=lambda: [0.0, 0.0])  # [m]
    closing_speed_m_s: float = 0.05  # [m/s]
    lateral_speed_m_s: list = field(default_factory=lambda: [0.0, 0.0])  # [m/s]
    tilt_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg]
    rate_deg_s: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg/s]
    parts_1: list = field(default_factory=list)  # names of the parts of spacecraft 1 that can touch; empty: all
    parts_2: list = field(default_factory=list)  # the same for spacecraft 2
    stiffness_n_m: float = 1.0e5  # [N/m]
    restitution: float = 0.3  # [-]
    friction: float = 0.2  # [-] Coulomb's coefficient
    latch: bool = True  # the ports join within the capture distance and angle of the docking
    duration_s: float = 30.0  # [s]

    def validate(self, docking_names, spacecraft_names) -> None:
        problem = name_error("contact study", self.name)
        _require(problem is None, problem or "")
        where = f"contact_studies[{self.name}]"
        _require(bool(self.docking) != bool(self.spacecraft),
                 f"{where} needs a docking, or a spacecraft that touches ground, and not both")
        if self.docking:
            _require(self.docking in docking_names, f"{where}.docking {self.docking!r} is not one of this scenario's "
                     f"dockings {sorted(docking_names)}")
        else:
            _require(self.spacecraft in spacecraft_names, f"{where}.spacecraft {self.spacecraft!r} is not one of this "
                     f"scenario's spacecraft {sorted(spacecraft_names)}")
            _require(not self.parts_2, f"{where}.parts_2 needs a docking: the ground has no parts")
        _require(_is_direction_vector(self.down_b), f"{where}.down_b must be a non-zero [x, y, z]")
        for key, size in (("offset_m", 2), ("lateral_speed_m_s", 2), ("tilt_deg", 3), ("rate_deg_s", 3)):
            value = getattr(self, key)
            _require(isinstance(value, list) and _finite_vector(value, size), f"{where}.{key} must be {size} finite numbers")
        for key, least, most, unit in (("gravity_m_s2", 0.0, 100.0, "m/s^2"), ("slope_deg", 0.0, 80.0, "deg"),
                                       ("distance_m", 0.0, 100.0, "m"), ("closing_speed_m_s", 0.0, 100.0, "m/s"),
                                       ("stiffness_n_m", 1.0, 1.0e10, "N/m"), ("restitution", 0.05, 0.99, "-"),
                                       ("friction", 0.0, 5.0, "-"), ("duration_s", 0.1, 3600.0, "s")):
            value = getattr(self, key)
            _require(_is_finite_number(value) and least <= value <= most,
                     f"{where}.{key} must be in [{least:g}, {most:g}] {unit}")
        for key in ("parts_1", "parts_2"):
            value = getattr(self, key)
            _require(isinstance(value, list) and all(isinstance(name, str) and name for name in value),
                     f"{where}.{key} must be a list of names of parts")
        _require(isinstance(self.latch, bool), f"{where}.latch must be true or false")
        _require(all(math.fabs(v) <= 3.6e4 for v in self.rate_deg_s), f"{where}.rate_deg_s must be at most 36000 deg/s")


def validate_contact_studies(studies, docking_names, spacecraft_names) -> None:
    """Every study, and names used once."""
    _require(isinstance(studies, list), "contact_studies must be a list")
    for study in studies:
        _require(isinstance(study, ContactStudyConfig), "each contact study must be an object")
        study.validate(docking_names, spacecraft_names)
    names = [study.name.casefold() for study in studies]  # they name output files
    _require(len(set(names)) == len(names), "the names of the contact studies must be unique, also without their case")


def rename(studies, key: str, old_name: str, new_name: str) -> int:
    """Follow the new name of a docking (``key`` "docking") or of a
    spacecraft ("spacecraft"); returns how many studies changed."""
    changed = [study for study in studies or [] if getattr(study, key) == old_name]
    for study in changed:
        setattr(study, key, new_name)
    return len(changed)


def follow_part_names(studies, dockings, spacecraft: str, names: dict) -> int:
    """The parts that can touch follow their new names in the 3D model of
    ``spacecraft`` (``names``: old to new); returns how many changed."""
    sides = {docking.name: (docking.spacecraft_1, docking.spacecraft_2) for docking in dockings or []}
    updated = 0
    for study in studies or []:
        first, second = sides.get(study.docking, (study.spacecraft, ""))
        for owner, key in ((first, "parts_1"), (second, "parts_2")):
            parts = getattr(study, key)
            if owner == spacecraft and any(part in names for part in parts):
                setattr(study, key, [names.get(part, part) for part in parts])
                updated += sum(part in names for part in parts)
    return updated


def references(studies, name: str) -> list[str]:
    """The paths of the studies that name the spacecraft ``name``."""
    return [f"contact_studies[{index}] ({study.name!r}).spacecraft" for index, study in enumerate(studies or [])
            if study.spacecraft == name]
