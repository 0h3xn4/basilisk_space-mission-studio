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
Propellant slosh (``SpacecraftConfig.slosh``, schema 20; 42 review
I42-10, decisions SL-1 to SL-6).

The liquid that moves in a tank is modelled by the usual equivalent
mechanical models (Abramson, *The Dynamic Behavior of Liquids in Moving
Containers*, NASA SP-106; Dodge's 2000 update): a mass that sloshes,
coupled to the hub, while the rest of the liquid moves with the tank and
is part of the hub. SMS builds Basilisk's own state effectors, unchanged:

* ``"spring_mass"``: ``linearSpringMassDamper``, a mass that moves along
  ``axis_b`` from its rest point ``position_b_m`` on a spring and damper.
  ``frequency_hz`` and ``damping_ratio`` give them (with the hub held)::

      k = m (2 pi f)^2,  c = 2 zeta m (2 pi f)

  The frequency of a real slosh mode grows with the acceleration that
  settles the liquid, so a spring-mass model holds for one acceleration
  (thrusting, or a spin).
* ``"pendulum"``: ``sphericalPendulum``, a mass on a rod of
  ``length_m`` from the tank's centre ``position_b_m``, resting along
  ``axis_b`` (the way the liquid settles: against the thrust), with a
  viscous damping ``damping_n_s_m`` on its motion. Its frequency follows
  the acceleration by itself, ``sqrt(a / L)``; without thrust it has no
  restoring force, as liquid in free fall.

The slosh mass is part of ``dry_mass_kg`` (the hub gets the rest, as
for the flexible solar arrays), and the flight software's inertia counts
it at its rest point. Each mode's motion is logged at the record
interval: ``<sc>.slosh.<name>.displacement`` [m] (spring-mass) or
``<sc>.slosh.<name>.angles`` [deg] (the pendulum's two angles from rest).

Everything above :func:`build` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

import numpy as np

MODELS = ("spring_mass", "pendulum")


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    return v / float(np.linalg.norm(v))


def spring_damper(mode) -> tuple[float, float]:
    """(k [N/m], c [N*s/m]) of a spring-mass mode."""
    w = 2.0 * math.pi * float(mode.frequency_hz)
    return float(mode.mass_kg) * w * w, 2.0 * float(mode.damping_ratio) * float(mode.mass_kg) * w


def rest_point_b(mode) -> np.ndarray:
    """[m] Where the slosh mass rests, from the body origin."""
    p = np.asarray(mode.position_b_m, dtype=float)
    if mode.model == "pendulum":
        return p + float(mode.length_m) * unit(mode.axis_b)
    return p


def pendulum_frame(axis_b) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The pendulum's P0 axes in the body frame: the first along the rest
    direction, the others any right-handed pair across it."""
    p1 = unit(axis_b)
    helper = np.array([0.0, 0.0, 1.0]) if abs(p1[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    p2 = np.cross(helper, p1)
    p2 = p2 / np.linalg.norm(p2)
    return p1, p2, np.cross(p1, p2)


def mass_kg(sc_config) -> float:
    return float(sum(mode.mass_kg for mode in getattr(sc_config, "slosh", []) or []))


def inertia_kg_m2(sc_config) -> np.ndarray:
    """The slosh masses at rest as point masses about the body origin."""
    total = np.zeros((3, 3))
    for mode in getattr(sc_config, "slosh", []) or []:
        r = rest_point_b(mode)
        total += float(mode.mass_kg) * (float(r @ r) * np.eye(3) - np.outer(r, r))
    return total


def state_names(tag: str, mode) -> dict:
    """Unique names of the mode's states in the spacecraft's dynamics manager."""
    base = f"{tag}_slosh_{mode.name}"
    if mode.model == "pendulum":
        return {"phi": f"{base}_phi", "theta": f"{base}_theta", "phiDot": f"{base}_phiDot",
                "thetaDot": f"{base}_thetaDot", "mass": f"{base}_mass"}
    return {"rho": f"{base}_rho", "rhoDot": f"{base}_rhoDot", "mass": f"{base}_mass"}


def _logged_states(tag: str, mode) -> tuple[str, ...]:
    names = state_names(tag, mode)
    return (names["phi"], names["theta"]) if mode.model == "pendulum" else (names["rho"],)


def build(scSim, task_name: str, tag: str, sc_config, sc_object, record_interval_s: float = 0.0):
    """Adds every slosh mode of ``sc_config`` to ``sc_object`` and a logger
    of their motion. Returns ``(effectors, logger)``."""
    from Basilisk.architecture import sysModel
    from Basilisk.simulation import linearSpringMassDamper, sphericalPendulum
    from Basilisk.utilities import macros

    from . import native_modules
    from .orbit_maintenance import LogThinner

    effectors = []
    for mode in sc_config.slosh:
        names = state_names(tag, mode)
        if mode.model == "pendulum":
            effector = sphericalPendulum.SphericalPendulum()
            effector.pendulumRadius = float(mode.length_m)
            effector.d = [[float(v)] for v in mode.position_b_m]
            effector.D = (float(mode.damping_n_s_m) * np.eye(3)).tolist()
            p1, p2, p3 = pendulum_frame(mode.axis_b)
            effector.pHat_01 = [[float(v)] for v in p1]
            effector.pHat_02 = [[float(v)] for v in p2]
            effector.pHat_03 = [[float(v)] for v in p3]
            effector.phiDotInit = 0.0
            effector.thetaDotInit = 0.0
            effector.massInit = float(mode.mass_kg)
            effector.nameOfPhiState = names["phi"]
            effector.nameOfThetaState = names["theta"]
            effector.nameOfPhiDotState = names["phiDot"]
            effector.nameOfThetaDotState = names["thetaDot"]
            effector.nameOfMassState = names["mass"]
        else:
            effector = linearSpringMassDamper.LinearSpringMassDamper()
            effector.k, effector.c = spring_damper(mode)
            effector.r_PB_B = [[float(v)] for v in mode.position_b_m]
            effector.pHat_B = [[float(v)] for v in unit(mode.axis_b)]
            effector.rhoInit = float(mode.initial_displacement_m)
            effector.rhoDotInit = 0.0
            effector.massInit = float(mode.mass_kg)
            effector.nameOfRhoState = names["rho"]
            effector.nameOfRhoDotState = names["rhoDot"]
            effector.nameOfMassState = names["mass"]
        effector.ModelTag = f"{tag}_slosh_{mode.name}"
        sc_object.addStateEffector(effector)
        effectors.append(effector)

    class SloshLogger(sysModel.SysModel):
        """Reads each mode's state from the spacecraft's dynamics manager
        at the record interval."""

        def __init__(self):
            super().__init__()
            self.ModelTag = f"{tag}_sloshLogger"
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.modes = list(sc_config.slosh)
            self.spacecraft = sc_object
            self.states = {mode.name: _logged_states(tag, mode) for mode in sc_config.slosh}
            self.values: dict = {mode.name: [] for mode in sc_config.slosh}

        def Reset(self, CurrentSimNanos):
            self.logThinner = LogThinner(self.logThinner.intervalS)
            self.tLog.clear()
            for log in self.values.values():
                log.clear()

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC
            if not self.logThinner.due(t):
                return
            self.tLog.append(t)
            manager = self.spacecraft.dynManager
            for mode, names in self.states.items():
                values = tuple(float(manager.getStateObject(name).getState()[0][0]) for name in names)
                self.values[mode].append(values if len(values) > 1 else values[0])

    logger = native_modules.of(SloshLogger)()
    scSim.AddModelToTask(task_name, logger)
    return effectors, logger


def series(name: str, logger) -> list:
    """``<name>.slosh.<mode>.displacement`` [m] or ``.angles`` [deg], from
    the logger :func:`build` returned."""
    from .results import TimeSeries

    t = np.asarray(logger.tLog, dtype=float)
    out = []
    for mode in logger.modes:
        values = np.asarray(logger.values[mode.name], dtype=float)
        if mode.model == "pendulum":
            out.append(TimeSeries(f"{name}.slosh.{mode.name}.angles", t, ("phi", "theta"),
                                  np.degrees(values.reshape(-1, 2)), units="deg"))
        else:
            out.append(TimeSeries(f"{name}.slosh.{mode.name}.displacement", t, ("rho",), values.reshape(-1, 1),
                                  units="m"))
    return out


def series_names(name: str, sc_config) -> list[str]:
    return [f"{name}.slosh.{mode.name}.{'angles' if mode.model == 'pendulum' else 'displacement'}"
            for mode in getattr(sc_config, "slosh", []) or []]
