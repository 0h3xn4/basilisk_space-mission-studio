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

"""Complete detailed satellites the app itself starts with: the model of a
new spacecraft (:func:`survey_satellite`) and of the spacecraft presets in
Sun-safe pointing (:func:`sun_pointing_satellite`), and the equipment every
satellite shares (:func:`services`). The bundled templates' other
satellites are in ``scripts/_template_models.py``; all are built from the
units of :mod:`.kit` and :mod:`.payloads`."""

from __future__ import annotations

import math
from types import SimpleNamespace

from ..engine.facets import DRAG_COEFF
from ..schema.model import SpacecraftModelConfig
from . import payloads
from .kit import Satellite
from .stock import DEFAULT_BUS_SIZE_M, DEFAULT_DRY_MASS_KG

_S = 0.57735
PYRAMID = ((_S, _S, _S), (-_S, _S, _S), (-_S, -_S, _S), (_S, -_S, _S))  # four wheels, any three of which suffice


def corner(m: Satellite, face: str, sides: tuple, inset_m: float = 0.045) -> tuple[float, float]:
    """An offset near a corner of ``face``: ``sides`` are the signs along
    the face's two axes."""
    a, b = (m.size_m[i] for i in range(3) if i != "xyz".index(face[1]))
    return sides[0] * (0.5 * a - inset_m), sides[1] * (0.5 * b - inset_m)


def six_sun_sensors(m: Satellite, first: str = "+z", inset_m: float = 0.045) -> None:
    """Coarse sun sensors css-1 to css-6, one on each face, css-1 on
    ``first``, each in a corner of its face."""
    order = [first, *(f for f in ("-z", "+x", "-x", "+y", "-y", "+z") if f != first)]
    signs = {"+z": (-1, 1), "-z": (-1, -1), "+x": (-1, 1), "-x": (1, 1), "+y": (1, -1), "-y": (-1, -1)}
    m.sun_sensors([(f"css-{k}", face, corner(m, face, signs[face], inset_m)) for k, face in enumerate(order, start=1)])


def services(m: Satellite, wheel_axes=PYRAMID, *, tracker, patch, gnss, connectors=None, magnetometer=None,
             ring: tuple = ("+z", 0.40), radiators=(("+x", "top"), ("+x", "bottom"), ("-x", "top"), ("-x", "bottom")),
             bare=(), openings=None, wheels: str = "medium", batteries: int = 2, large_batteries: bool = False,
             pcdu_kg: float = 4.0, x_band: bool = False, harness: float = 0.065, sun_sensors: str | None = "+z",
             radiator_share: float = 0.75, sensor_inset_m: float = 0.045, rods: int = 3) -> None:
    """What every satellite carries: structure, insulation, harness, power
    and data units, attitude control. ``tracker`` is (face, offset,
    boresight), ``patch`` and ``gnss`` (face, offset), ``magnetometer``
    (face, offset, the axis its boom folds about). Far from the Earth
    ``gnss`` is None (no GPS signal) and ``rods`` 0 (no magnetic field for
    torque rods to push against)."""
    m.structure(*ring)
    m.insulation(radiators, bare, openings, radiator_share)
    m.power_and_data(batteries=batteries, large=large_batteries, pcdu_kg=pcdu_kg, x_band=x_band, gnss=gnss is not None)
    m.attitude_units(wheel_axes, wheels=wheels, rods=rods)
    m.tracker(*tracker)
    if sun_sensors:
        six_sun_sensors(m, sun_sensors, sensor_inset_m)
    if magnetometer is not None:
        m.magnetometer(*magnetometer)
    m.s_band_patch(*patch)
    if gnss is not None:
        m.gnss_antenna(*gnss)
    if connectors is not None:
        m.connectors(*connectors)
    m.harness(harness)


def survey_satellite(dry_mass_kg: float, size_m: float):
    """The satellite a new spacecraft starts with: a cube-shaped bus with a
    survey camera to the nadir (-z), two wings along y with their cells to
    +z, and a small propulsion system. Its units' masses scale with
    ``dry_mass_kg`` away from the 100 kg it is designed at."""
    scale = dry_mass_kg / 100.0
    m = Satellite((size_m,) * 3, 100.0, shelf_m=0.12)
    services(m, tracker=("-x", (0.20, 0.0), (-0.6, 0.0, 0.8)), patch=("-z", (0.24, 0.26)), gnss=("+z", (0.0, -0.30)),
             connectors=("-x", (-0.17, 0.0)), magnetometer=("+x", (-0.33, 0.0), (0, 0, 1)), ring=("+z", 0.32),
             radiators=(("+x", "top"), ("+x", "bottom")), openings={("-z", "bottom"): 0.06}, wheels="small")
    for side in ("+y", "-y"):
        m.wing(side, "+z", panels=2, width_m=0.66, length_m=0.50, cells=(5, 2))
    payloads.telescope(m, "-z", diameter_m=0.26, out_m=0.14, inside_m=0.18, mass_kg=16.0, offset=(-0.06, -0.06),
                       name="camera", electronics=(0.20, 0.16, 0.12))
    m.tank(0.21, mass_kg=1.5)  # [m], [kg] a small tank: estimate
    m.feed_system(1.6)
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)), start=1):
        m.thruster_1n(f"thruster {k}", m.on_face("+z", (sx * 0.24, sy * 0.24)), (0.0, 0.0, -1.0))
    built = m.finish()
    if scale != 1.0:
        for part in built.parts:
            part.mass_kg = round(part.mass_kg * scale, 9)
    return built


def sun_pointing_satellite(size_m, dry_mass_kg: float, array_area_m2: float, *, drag_coeff: float = DRAG_COEFF,
                           wheel_axes=PYRAMID):
    """A satellite in Sun-safe pointing (+z to the Sun; the spacecraft
    presets of ``engine.spacecraft_templates``): ``array_area_m2`` of
    panels in two wings hinged at the top edges, Sun instruments on +z, the
    separation ring and the ground antenna on -z."""
    x, y, z = size_m
    big = dry_mass_kg >= 220.0
    light = dry_mass_kg < 120.0
    m = Satellite(size_m, dry_mass_kg, drag_coeff=drag_coeff)
    services(m, wheel_axes, tracker=("+x", (0.24 * y, 0.0), (0.6, 0.0, -0.8)), patch=("-z", (0.36 * x, 0.36 * y)),
             gnss=("+z", (-0.36 * x, -0.36 * y)), connectors=("+x", (-0.22 * y, 0.0)),
             magnetometer=("-x", (-0.40 * y, 0.0), (0, 0, 1)), ring=("-z", 0.40 if x < 1.0 else 0.61), wheels="large" if big else "small" if light else "medium",
             radiators=(("-x", "top"), ("-x", "bottom"), ("+x", "bottom")), batteries=3 if big else 1 if light else 2,
             large_batteries=big, pcdu_kg=8.0 if big else 4.0, harness=0.065)
    reach = z - 0.20  # [m] the longest panel that folds onto the side
    width = round(x - 0.08, 3)
    panels = max(1, math.ceil(0.5 * array_area_m2 / (width * reach)))
    length = 0.5 * array_area_m2 / (width * panels)
    for side in ("+y", "-y"):
        m.wing(side, "+z", panels=panels, width_m=width, length_m=length, cells=(6, 2))
    return m


def preset_payload(m: Satellite) -> None:
    """What the presets' satellites carry: Sun instruments sized to the
    mass their buses can take, in shares of the dry mass."""
    light, heavy = m.dry_mass_kg < 120.0, m.dry_mass_kg > 400.0  # [kg]
    instruments, processor = (0.15, 0.05) if light else (0.30, 0.17) if heavy else (0.26, 0.09)
    payloads.sun_observatory(m, mass_kg=round(instruments * m.dry_mass_kg, 1))
    m.group("payload", "payload")
    m.unit("data processor", (0.26, 0.22, 0.14), round(processor * m.dry_mass_kg, 1), color=payloads.ANODISED, bays="b")


def default_model(dry_mass_kg: float = DEFAULT_DRY_MASS_KG) -> SpacecraftModelConfig:
    """The model a new spacecraft starts with: :func:`survey_satellite` of
    ``dry_mass_kg``. Applied, it gives the new spacecraft its centre of mass
    and inertia (about 18, 12 and 16 kg*m^2 for 100 kg). Its facets are not
    applied (decision MDL-3): a new spacecraft has drag and solar pressure
    off, and facets would only be unused; "Apply the facets" in the 3D
    model editor turns them on."""
    built = survey_satellite(dry_mass_kg, DEFAULT_BUS_SIZE_M)
    built.apply_facets = False
    return built


def default_spacecraft_values(orbit_only: bool = False) -> dict:
    """What a new spacecraft starts with (the spacecraft editor's fresh
    default): ``model``, :func:`default_model`, and the fields applying it
    writes (``dry_mass_kg``, ``center_of_mass_b_m`` and ``inertia_kg_m2``;
    ``facets`` too, unless ``orbit_only``, once its facets are applied)."""
    from . import model as model3d

    built = default_model()
    values = model3d.applied_values(SimpleNamespace(model=built, solar_arrays=[]), model3d.derive(built),
                                    orbit_only=orbit_only)
    values["model"] = built
    return values


def sun_safe_model(size_m, dry_mass_kg: float, array_area_m2: float, *,
                   drag_coeff: float = DRAG_COEFF, wheel_axes=PYRAMID) -> SpacecraftModelConfig:
    """:func:`sun_pointing_satellite` with :func:`preset_payload`, built:
    the 3D model of the spacecraft presets of
    ``engine.spacecraft_templates``."""
    satellite = sun_pointing_satellite(size_m, dry_mass_kg, array_area_m2, drag_coeff=drag_coeff, wheel_axes=wheel_axes)
    preset_payload(satellite)
    return satellite.build()
