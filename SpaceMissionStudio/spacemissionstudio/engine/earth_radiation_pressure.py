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
"""Earth radiation pressure: the push of the sunlight that the Earth
reflects (albedo) and of the infrared that it emits (decisions ERP-1 to
ERP-8).

**What Basilisk gives.** Basilisk's ``earthRadiationModel`` (Knocke, Ries
and Tapley 1988) splits the Earth into 180 x 360 patches. For the patches
that the spacecraft sees, it adds up the albedo flux (only from the sunlit
patches) and the infrared flux, and it gives for each a flux-weighted
direction, from the Earth toward the spacecraft (``EarthRadiationMsgPayload``).
Its documentation names ``facetERPDynamicEffector`` as the module that turns
this into a force. That module is not in Basilisk 2.13 (nor in the 2.14
development documentation), so this module does it, with the force law of
Basilisk's solar radiation pressure, and writes the force into an
``extForceTorque`` effector of its own, as ``engine.facet_shadowing`` does.

**The net flux (decision ERP-3).** The flux that the module gives is the
plain sum of the patch fluxes. The patches lie in a cone around the
direction to the Earth, so their pushes partly cancel: the momentum that
reaches the spacecraft is the length of the vector sum, which is smaller.
For a uniform Lambertian sphere seen from a distance ``r`` (radius ``R``,
``sin(rho) = R / r``), the infrared sum is ``2 F (1 - cos(rho))`` and the
vector sum ``F sin(rho)^2``; their ratio is :func:`net_flux_factor`,
``(1 + cos(rho)) / 2`` (0.67 at 400 km). The force uses that factor times
Basilisk's flux, along Basilisk's direction. For the infrared this is
exact; for the albedo it is within 1 % wherever the albedo is large (it
departs only near the terminator, where the flux is small).
``tests/test_earth_radiation_pressure.py`` checks both against the patch
sum itself.

**The force.** Without facets, a sphere-like area: ``Cr A (k F) / c``
along the direction, with the spacecraft's ``srp_area_m2`` and
``srp_coeff`` (read from its ``radiationPressure`` effector when the run
starts, so a Monte Carlo draw of the coefficient applies here too). With
facets, the equations of ``facetSRPDynamicEffector`` for a source in the
opposite direction (:func:`facet_shadowing.radiation_force_torque`), with
the same optical coefficients, and the facets' lit parts when the 3D model
shades them.

**What it leaves out (docs/reference/limitations.md).** Basilisk's
constant albedo (0.3) and infrared flux (237 W/m^2), its defaults: no
albedo map, clouds or seasons. The infrared pushes with the visible-light
coefficients of the surfaces. The facets see the two sources from one
direction each, not from the whole visible cap. The force is held over
each dynamics step, as the facet shadowing's is.
"""

from __future__ import annotations

import math

import numpy as np

from .. import constants
from . import facet_shadowing

#: Task priority of Basilisk's ``earthRadiationModel``: after the Sun's and
#: the Earth's ephemeris (500), before the force (100) and the spacecraft (10).
MODEL_PRIORITY = 360
#: Task priority of the force: after the model, before the spacecraft
#: integrates, as Basilisk's effectors (100).
PRIORITY = 100
SPEED_LIGHT = constants.SPEED_OF_LIGHT_M_S  # [m/s]
#: The two sources, as the series' columns name them.
SOURCES = ("albedo", "infrared")


def authalic_radius_m() -> float:
    """The radius of the sphere over which Basilisk's ``earthRadiationModel``
    spreads its patches for the Earth: the authalic radius of its default
    ellipsoid (``REQ_EARTH``, ``RP_EARTH``), as its ``Reset`` computes it."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import astroConstants

    equatorial = astroConstants.REQ_EARTH * 1000.0  # [m]
    polar = astroConstants.RP_EARTH * 1000.0  # [m]
    e = math.sqrt(1.0 - (polar / equatorial) ** 2)
    return math.sqrt(equatorial ** 2 * 0.5 * (1.0 + (1.0 - e * e) / (2.0 * e) * math.log((1.0 + e) / (1.0 - e))))


def net_flux_factor(distance_m: float, radius_m: float) -> float:
    """The ratio of the net momentum flux to the summed flux of a uniform
    Lambertian sphere of radius ``radius_m`` seen from ``distance_m``:
    ``(1 + cos(rho)) / 2`` with ``sin(rho) = radius / distance`` (module
    docstring). 1/2 at the surface, toward 1 far away."""
    ratio = min(1.0, radius_m / distance_m) if distance_m > 0.0 else 1.0
    return 0.5 * (1.0 + math.sqrt(1.0 - ratio * ratio))


def cannonball_force(flux_w_m2: float, direction, area_m2: float, coeff: float) -> np.ndarray:
    """The force [N] of a flux ``flux_w_m2`` going along ``direction`` (any
    frame, unit length) on a sphere-like area: ``Cr A F / c``, the law of
    Basilisk's ``radiationPressure`` cannonball model."""
    return coeff * area_m2 * flux_w_m2 / SPEED_LIGHT * np.asarray(direction, dtype=float).reshape(3)


def _make_module():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class EarthRadiationForce(sysModel.SysModel):
        """Writes the Earth radiation pressure of one spacecraft into its
        ``extForceTorque`` effector, once per step (module docstring)."""

        nearest = facet_shadowing.NEAREST
        lightSpeed = SPEED_LIGHT  # [m/s]

        def __init__(self, name: str, facets, table, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.facets = facets  # FacetArrays, or None for the sphere-like area
            self.table = table  # LitTable when the 3D model shades the facets, else None
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.planetInMsg = messaging.SpicePlanetStateMsgReader()  # the Earth (its centre)
            self.earthRadiationInMsg = messaging.EarthRadiationMsgReader()
            self.srpEffector = None  # the radiationPressure effector whose area and Cr it uses (no facets)
            self.radiusM = authalic_radius_m()  # [m]
            self.area = 0.0  # [m^2] sphere-like area, from srpEffector at Reset
            self.coefficientReflection = 0.0  # [-] from srpEffector at Reset
            self.effector = None  # the extForceTorque it writes (attach())
            self.forceExternal_B = [0.0, 0.0, 0.0]  # [N] what it applies this step
            self.torqueExternalPntB_B = [0.0, 0.0, 0.0]  # [N*m] about point B
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.fluxLog: list = []  # [W/m^2] (albedo, infrared) as Basilisk's module gives them
            self.forceLog: list = []  # [N] the force, inertial frame

        def Reset(self, CurrentSimNanos):
            if self.srpEffector is not None:
                self.area = float(self.srpEffector.area)
                self.coefficientReflection = float(self.srpEffector.coefficientReflection)
            self._apply(np.zeros(3), np.zeros(3))

        def _apply(self, force, torque):
            self.forceExternal_B = [float(v) for v in force]
            self.torqueExternalPntB_B = [float(v) for v in torque]
            if self.effector is not None:
                self.effector.extForce_B = self.forceExternal_B
                self.effector.extTorquePntB_B = self.torqueExternalPntB_B

        def _push(self, flux, direction_n, dcm_bn):
            """Force and torque, body frame, of one source."""
            direction_b = dcm_bn @ direction_n
            if self.facets is None:
                return cannonball_force(flux, direction_b, self.area, self.coefficientReflection), np.zeros(3)
            toward = -direction_b  # toward the source, as the Sun's direction in the solar pressure
            lit = (facet_shadowing.lit_fractions(self.table, toward) if self.table is not None
                   else np.ones(len(self.facets.areas)))
            return facet_shadowing.radiation_force_torque(self.facets, lit, toward, flux / SPEED_LIGHT)

        def UpdateState(self, CurrentSimNanos):
            state = self.scStateInMsg()
            radiation = self.earthRadiationInMsg()
            r_n = np.asarray(state.r_BN_N, dtype=float) - np.asarray(self.planetInMsg().PositionVector, dtype=float)
            k = net_flux_factor(float(np.linalg.norm(r_n)), self.radiusM)
            dcm_bn = np.asarray(rbk.MRP2C(np.asarray(state.sigma_BN, dtype=float)), dtype=float)
            force, torque = np.zeros(3), np.zeros(3)
            fluxes = (float(radiation.albedoFlux), float(radiation.irFlux))  # [W/m^2]
            for flux, direction in zip(fluxes, (radiation.albedoDir_N, radiation.irDir_N)):
                if flux > 0.0:
                    f, t = self._push(k * flux, np.asarray(direction, dtype=float), dcm_bn)
                    force, torque = force + f, torque + t
            self._apply(force, torque)
            # Stamped with the time of the state it read: it runs before the spacecraft (SIM-06).
            t_s = self.scStateInMsg.timeWritten() * macros.NANO2SEC  # [s]
            if self.logThinner.due(t_s):
                self.tLog.append(t_s)
                self.fluxLog.append(fluxes)
                self.forceLog.append(dcm_bn.T @ force)

    return EarthRadiationForce


_MODULE = None


def attach(sim, task_name: str, sc_object, earth_msg, sun_msg, *, facets=None, table=None, srp_effector=None,
           record_interval_s: float = 0.0):
    """Add Basilisk's ``earthRadiationModel`` for ``sc_object`` (reading the
    Earth's and the Sun's SPICE states ``earth_msg`` and ``sun_msg``), the
    force module that reads it and the module's own ``extForceTorque``.
    ``facets`` (``FacetConfig`` list) and ``table`` (their ``LitTable``, or
    None) when the spacecraft has facets; otherwise ``srp_effector``, its
    ``radiationPressure``. Returns ``(model, force module)``."""
    from Basilisk.simulation import earthRadiationModel, extForceTorque

    global _MODULE
    if _MODULE is None:
        from . import native_modules

        _MODULE = native_modules.of(_make_module())
    name = sc_object.ModelTag
    model = earthRadiationModel.EarthRadiationModel()
    model.ModelTag = f"{name}EarthRadiation"
    model.spacecraftStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    model.planetInMsg.subscribeTo(earth_msg)
    model.sunPositionInMsg.subscribeTo(sun_msg)
    sim.AddModelToTask(task_name, model, MODEL_PRIORITY)

    module = _MODULE(f"{name}EarthRadiationPressure", facet_shadowing.facet_arrays(facets) if facets else None,
                     table if facets else None, float(record_interval_s or 0.0))
    module.srpEffector = None if facets else srp_effector
    effector = extForceTorque.ExtForceTorque()
    effector.ModelTag = f"{module.ModelTag}Force"
    sc_object.addDynamicEffector(effector)
    sim.AddModelToTask(task_name, effector, facet_shadowing.EFFECTOR_PRIORITY)
    module.effector = effector
    module.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    module.planetInMsg.subscribeTo(earth_msg)
    module.earthRadiationInMsg.subscribeTo(model.earthRadiationOutMsg)
    sim.AddModelToTask(task_name, module, PRIORITY)
    return model, module


def series(name: str, module) -> list:
    """The fluxes Basilisk's model gave and the force applied to spacecraft
    ``name`` (``TimeSeries``)."""
    from .results import TimeSeries

    if module is None:
        return []
    t = np.asarray(module.tLog, dtype=float)
    return [TimeSeries(f"{name}.earth_radiation.flux", t, SOURCES,
                       np.asarray(module.fluxLog, dtype=float).reshape(len(t), 2), units="W/m^2"),
            TimeSeries(f"{name}.earth_radiation.force_N", t, ("x", "y", "z"),
                       np.asarray(module.forceLog, dtype=float).reshape(len(t), 3), units="N")]


def series_names(name: str, sc) -> list[str]:
    """The series :func:`series` makes for spacecraft ``sc`` (engine.series_names)."""
    if not (sc.earth_radiation_pressure and sc.enable_srp):
        return []
    return [f"{name}.earth_radiation.flux", f"{name}.earth_radiation.force_N"]
