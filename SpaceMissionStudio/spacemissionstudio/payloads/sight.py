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
"""Which places on the Earth a payload sees, for ``analyses.coverage``
(decisions CV-8 to CV-12).

**The field of view** (:class:`Limits`). A camera or an imaging radar sees a
rectangle: four planes through the spacecraft, turned with its axes along,
right and look (:mod:`.outline`). A receiver or a broadband antenna sees a
cone. An altimeter measures along a line, an occultation in the air and a
surveillance camera in space: they do not cover the ground.

**Its own limits** hold too: the Sun at the place for a camera that needs
daylight, the elevation for a radio link, the longest range of a receiver,
and the least angle to the side for a radar.

**The conditions** (:meth:`Sight.margins`) are kept apart, one number each.
Each side of a rectangle changes nearly in a straight line while a place
passes. So its moment is found also when a place comes and goes between two
samples, as it does in the one line of a pushbroom camera.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .design import KINDS, half_angles_deg
from .geometry import PayloadError
from .outline import axes

__all__ = ["Limits", "PayloadError", "Sight", "axes", "covering", "limits", "looking_down"]

_WIDEST_DEG = 89.0  # [deg] from the look direction, as in :mod:`.outline`
_BEND = 0.008  # [-] of the half width: how much the way of a place may bend in a step


@dataclass(frozen=True)
class Limits:
    """What a payload sees."""

    half_across_rad: float
    half_along_rad: float
    round: bool
    elevation_deg: float  # [deg] of the spacecraft above the horizon of the place
    sun_elevation_deg: float | None  # [deg] of the Sun there; None: day and night
    range_m: float | None  # [m] at most; None: no limit
    least_off_nadir_rad: float  # [rad] of the look direction
    scenes: bool  # it can choose scenes in the strip, and leaves gaps

    @property
    def narrowest_rad(self) -> float:
        """What a step follows: the half width of a rectangle across the flight. Along it, each place crosses."""
        return self.half_across_rad

    @property
    def corner_rad(self) -> float:
        """From the look direction to the farthest place in the field of view."""
        if self.round:
            return self.half_across_rad
        return math.atan(math.hypot(math.tan(self.half_across_rad), math.tan(self.half_along_rad)))

    def step_rad(self, half_width_rad: float) -> float:
        """How far to go in a step: a place at the edge of a cone must not pass it unseen (a quarter of its
        radius), and the way through a rectangle may bend by :data:`_BEND` of its half width."""
        return half_width_rad / 4.0 if self.round else math.sqrt(8.0 * _BEND * half_width_rad)

    def notes(self, name: str, elevation_deg: float, sun_elevation_deg: float | None) -> list[str]:
        """The limits that are stricter than what the person chose."""
        said = []
        if self.sun_elevation_deg is not None and (sun_elevation_deg is None or self.sun_elevation_deg > sun_elevation_deg):
            said.append(f"{name} needs the Sun at least {self.sun_elevation_deg:g} deg above the horizon of the place: "
                        "other times do not count.")
        if self.elevation_deg > elevation_deg:
            said.append(f"{name} needs an elevation of at least {self.elevation_deg:g} deg.")
        if self.scenes:
            said.append(f"{name} takes single scenes: a place counts when the radar could choose it.")
        return said


def covering(scenario) -> list:
    """The payloads of ``scenario`` that cover the ground, in its order."""
    from ..schema.payloads import of

    return [payload for payload in of(scenario) if KINDS[payload.kind].covers]


def limits(payload) -> Limits:
    """What ``payload`` sees, from its design."""
    kind, design = KINDS[payload.kind], payload.design
    across, along = (math.radians(min(angle, _WIDEST_DEG)) for angle in half_angles_deg(payload))
    return Limits(across, along, kind.covers == "round", kind.min_elevation_deg(design), kind.min_sun_elevation_deg(design),
                  kind.longest_range_m(design), math.radians(kind.least_off_nadir_deg(design)),
                  getattr(design, "mode", "") == "spotlight")


def looking_down(r: np.ndarray, v: np.ndarray, off_nadir_deg: float) -> list[np.ndarray]:
    """The directions along, right and look (each (n, 3), in the axes of ``r`` and ``v``) of a payload that looks
    down, turned by ``off_nadir_deg`` to the right of the flight."""
    down = -r / np.linalg.norm(r, axis=1)[:, None]
    side = np.cross(down, v)
    side /= np.linalg.norm(side, axis=1)[:, None]
    angle = math.radians(off_nadir_deg)
    look = math.cos(angle) * down + math.sin(angle) * side
    right = math.cos(angle) * side - math.sin(angle) * down
    return [np.cross(right, look), right, look]


class Sight:
    """What a payload with ``found`` sees of ``sites`` (n, 3) [m], whose
    verticals are ``up``, above ``elevation_deg`` and with the Sun above
    ``sun_elevation_deg`` (None: only as the payload needs it)."""

    def __init__(self, sites: np.ndarray, up: np.ndarray, found: Limits, elevation_deg: float,
                 sun_elevation_deg: float | None) -> None:
        self._sites, self._up, self._limits = sites, up, found
        self._elevation = math.sin(math.radians(elevation_deg))
        needed = [angle for angle in (sun_elevation_deg, found.sun_elevation_deg) if angle is not None]
        self.needs_sun = bool(needed)
        self._sun = math.sin(math.radians(max(needed))) if needed else 0.0

    def margins(self, cell: np.ndarray, r: np.ndarray, along: np.ndarray, right: np.ndarray, look: np.ndarray,
                sun: np.ndarray | None = None) -> np.ndarray:
        """``(conditions, n, k)``, each 0 or more where it holds: for the
        places ``cell`` (n,) and, each, k moments: the spacecraft (n, k, 3)
        [m], the payload's directions and the Sun's, Earth-fixed."""
        found, up = self._limits, self._up[cell]
        line = self._sites[cell][:, None, :] - r
        distance = np.sqrt(np.einsum("pkj,pkj->pk", line, line))
        ahead = np.einsum("pkj,pkj->pk", line, look)
        parts = [-np.einsum("pkj,pj->pk", line, up) / distance - self._elevation]
        if found.round:
            parts.append(ahead / distance - math.cos(found.half_across_rad))
        else:
            for side, half in ((right, found.half_across_rad), (along, found.half_along_rad)):
                reach, off = math.tan(half) * ahead, np.einsum("pkj,pkj->pk", line, side)
                parts += [reach - off, reach + off]
        if found.range_m is not None:
            parts.append(1.0 - distance / found.range_m)
        if found.least_off_nadir_rad > 0.0:
            down = -np.einsum("pkj,pkj->pk", r, look) / np.sqrt(np.einsum("pkj,pkj->pk", r, r))
            parts.append(math.cos(found.least_off_nadir_rad) - down)
        if sun is not None:
            parts.append(np.einsum("pkj,pj->pk", sun, up) - self._sun)
        return np.array(parts)
