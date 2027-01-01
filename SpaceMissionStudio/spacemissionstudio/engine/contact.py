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
Contact studies (``schema.contact``, schema 42, decisions MB-19 to MB-24):
two spacecraft that touch at the ports of a docking, or a spacecraft that
touches flat ground, in Basilisk's ``MJScene``, whose dynamics and contacts
are those of the MuJoCo library. The set-up follows Basilisk's examples
``examples/mujoco/scenarioSimpleDocking.py`` (two free bodies, their ports
as sites, and an ``equality`` that joins them) and
``scenarioAsteroidLanding.py`` (contact, and gravity as a force at a site).

A study is not a run. Each spacecraft is one rigid body with its dry mass
and its inertia, and has no wheels, thrusters, propellant, flight software
or orbit. The shapes are the parts of its 3D model, each as its convex
hull.

**The contact.** MuJoCo holds two shapes that overlap by ``r`` apart with
the acceleration ``-(k r + b r')``. With the masses of the study,

.. math::
    k = K / m, \quad b = 2 \zeta \sqrt{k}

``K`` is ``stiffness_n_m`` and ``m`` the reduced mass of the two, or the
mass over ground. ``zeta`` is the one that gives back ``restitution`` of
the speed in a central touch (:func:`restitution`).

**The latch.** When the ports are within the capture distance and angle of
the docking, an ``equality`` holds them, and the shapes no longer touch, as
in Basilisk's example. It is a constraint on the acceleration of the ports,
``-(k r + b r')`` with the frequency and the damping of the docking. With
the contacts still on, the two constraints work against each other and add
energy: a tilted box went from 0.14 J to 3.4 J.

Everything above :func:`simulate` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any
from xml.sax.saxutils import quoteattr

import numpy as np

from ..number_locale import use_decimal_point
from ..schema.contact import ContactStudyConfig
from . import docking as docking_engine

#: [-] The steps of the study: the frequency of the contact [rad/s] times the step.
CONTACT_PER_STEP = 0.04
LONGEST_STEP_S = 0.002  # [s]
MOST_STEPS = 2_000_000
#: [-] MuJoCo's impedance: near 1, a contact is the spring and the damper that the study asks for, however many
#: points touch at once. With 0.95, four points gave 2 % less speed back.
IMPEDANCE = 0.999
#: [m] A part that is flatter than this gets this thickness: a hull needs a volume.
THINNEST_M = 1.0e-3
#: [-] A force above this part of the largest one counts as a touch.
TOUCH_SHARE = 1.0e-6


class ContactError(ValueError):
    """A study that cannot run, with the reason."""


def restitution(damping_ratio: float) -> float:
    """The part of the speed that a body has after a touch on a spring and
    a damper that push but never pull (Schwager and Poeschel 2007): the
    touch ends when the force is zero."""
    z = damping_ratio
    if z < 1.0:
        s = math.sqrt(1.0 - z * z)
        return math.exp(-z / s * (math.pi - math.atan2(2.0 * z * s, 1.0 - 2.0 * z * z)))
    if z == 1.0:
        return math.exp(-2.0)
    s = math.sqrt(z * z - 1.0)
    return math.exp(-z / s * math.log((z + s) / (z - s)))


def damping_ratio(restituted: float) -> float:
    """The damping ratio whose :func:`restitution` is ``restituted``."""
    low, high = 0.0, 100.0
    for _ in range(80):
        middle = 0.5 * (low + high)
        low, high = (middle, high) if restitution(middle) > restituted else (low, middle)
    return 0.5 * (low + high)


@dataclass
class Craft:
    """One spacecraft of a study."""

    name: str
    body: docking_engine.Body
    hulls: list  # (name, (N, 3) corners [m] in the body frame)


def hulls(sc_config, base_dir=None, parts: list | None = None) -> list:
    """``(name, corners)`` of each part of the 3D model of ``sc_config``
    that can touch, in the body frame; ``parts``: only these."""
    from ..model3d import model as model3d

    if sc_config.model is None:
        raise ContactError(f"{sc_config.name} has no 3D model, which gives the shapes that touch")
    derived = model3d.derive(sc_config.model, base_dir)
    known = {part.name: part for part in derived.parts}
    missing = [name for name in parts or [] if name not in known]
    if missing:
        raise ContactError(f"{sc_config.name} has no part {', '.join(map(repr, missing))} in its 3D model")
    chosen = [known[name] for name in parts] if parts else derived.parts
    found = [(part.name, _thick(np.unique(part.mesh.vertices, axis=0))) for part in chosen
             if part.mesh is not None and len(part.mesh.vertices) > 2]
    if not found:
        raise ContactError(f"the 3D model of {sc_config.name} has no part with a shape")
    return found


def _thick(corners: np.ndarray) -> np.ndarray:
    """``corners``, with a thickness where they are in one plane."""
    center = corners.mean(axis=0)
    _u, _s, axes = np.linalg.svd(corners - center, full_matrices=False)
    normal = axes[-1]
    if float(np.ptp((corners - center) @ normal)) >= THINNEST_M:
        return corners
    return np.vstack([corners - 0.5 * THINNEST_M * normal, corners + 0.5 * THINNEST_M * normal])


@dataclass
class Start:
    """Where a study starts: the origin [m], the speed [m/s], the attitude
    (from the study's frame to the body) and the rate [rad/s] of each body."""

    r: list
    v: list
    dcm: list
    omega: list


def _turned(vector_deg) -> np.ndarray:
    """The matrix that turns by the rotation vector ``vector_deg`` [deg]."""
    vector = np.radians(np.asarray(vector_deg, dtype=float))
    angle = float(np.linalg.norm(vector))
    if angle == 0.0:
        return np.eye(3)
    cross = docking_engine._skew(vector / angle)
    return np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * cross @ cross


def docking_start(study: ContactStudyConfig, docking, one: docking_engine.Body, two: docking_engine.Body) -> Start:
    """Two spacecraft at the ports of ``docking``. The frame of the study is
    the body frame of spacecraft 1 at the start, and moves with the common
    center of mass."""
    axes = docking_engine._port_axes(docking.axis_1_b, docking.up_1_b)  # the port's directions as columns
    spin = axes @ np.radians(np.asarray(study.rate_deg_s, dtype=float))
    dcm_2 = docking_engine.joined_attitude(docking) @ (axes @ _turned(study.tilt_deg) @ axes.T).T
    port = np.asarray(docking.port_1_b_m, dtype=float) + axes @ [study.distance_m, *study.offset_m]
    speed = axes @ [-study.closing_speed_m_s, *study.lateral_speed_m_s]
    to_port_2 = dcm_2.T @ np.asarray(docking.port_2_b_m, dtype=float)
    to_center_2 = dcm_2.T @ np.asarray(two.center_of_mass_b_m, dtype=float)
    r_2 = port - to_port_2
    v_2 = speed - np.cross(spin, to_port_2)
    drift = two.mass_kg / (one.mass_kg + two.mass_kg) * (v_2 + np.cross(spin, to_center_2))
    return Start([np.zeros(3), r_2], [-drift, v_2 - drift], [np.eye(3), dcm_2], [np.zeros(3), dcm_2 @ spin])


def ground_start(study: ContactStudyConfig, craft: Craft) -> Start:
    """A spacecraft over the ground, whose surface is the plane z = 0 of
    the study's frame."""
    down = docking_engine._unit(study.down_b)
    helper = np.eye(3)[int(np.argmin(np.abs(down)))]
    level = docking_engine._port_axes(-down, helper).T  # rows: up, and two directions along the ground
    order = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])  # up is z
    tilt, spin = order @ study.tilt_deg, np.radians(order @ study.rate_deg_s)
    attitude = _turned(tilt) @ order @ level  # from the body to the study's frame
    lowest = min(float((corners @ attitude.T)[:, 2].min()) for _name, corners in craft.hulls)
    r = np.array([study.offset_m[0], study.offset_m[1], study.distance_m - lowest])
    v_center = np.array([*study.lateral_speed_m_s, -study.closing_speed_m_s])
    v = v_center - np.cross(spin, attitude @ np.asarray(craft.body.center_of_mass_b_m, dtype=float))
    return Start([r], [v], [attitude.T], [attitude.T @ spin])


@dataclass
class Setup:
    """All that :func:`simulate` needs."""

    study: ContactStudyConfig
    crafts: list
    start: Start
    docking: Any
    mass_kg: float  # that the contact moves
    frequency: float  # [rad/s] of the contact
    damping: float  # [-]
    step_s: float


def set_up(study: ContactStudyConfig, scenario, base_dir=None) -> Setup:
    """The bodies, the start and the scene of ``study``. Raises
    :class:`ContactError` with the reason when it cannot run."""
    configs = {sc.name: sc for sc in scenario.spacecraft}
    docking = next((d for d in scenario.dockings if d.name == study.docking), None) if study.docking else None
    if study.docking and docking is None:
        raise ContactError(f"the scenario has no docking {study.docking!r}")
    if docking is not None:  # a port on an arm: the arm as it is at the start of the run, held stiff
        docking = docking_engine.at_start(docking, configs[docking.spacecraft_1])
    names = [docking.spacecraft_1, docking.spacecraft_2] if docking is not None else [study.spacecraft]
    crafts = [Craft(name, docking_engine.body_of(configs[name]), hulls(configs[name], base_dir, parts))
              for name, parts in zip(names, (study.parts_1, study.parts_2))]
    masses = [craft.body.mass_kg for craft in crafts]
    mass = masses[0] * masses[1] / sum(masses) if docking is not None else masses[0]
    frequency = math.sqrt(study.stiffness_n_m / mass)
    step_s = min(CONTACT_PER_STEP / frequency, LONGEST_STEP_S)
    if study.duration_s / step_s > MOST_STEPS:
        raise ContactError(f"{study.duration_s:g} s with a stiffness of {study.stiffness_n_m:g} N/m takes more than "
                           f"{MOST_STEPS} steps of {step_s:.3g} s -- shorten the study or lower the stiffness")
    start = (docking_start(study, docking, crafts[0].body, crafts[1].body) if docking is not None
             else ground_start(study, crafts[0]))
    damping = damping_ratio(study.restitution)
    return Setup(study, crafts, start, docking, mass, frequency, damping, step_s)


def _numbers(values) -> str:
    return " ".join(f"{float(v):.12g}" for v in np.ravel(values))


def _quaternion(axes: np.ndarray) -> np.ndarray:
    """``(w, x, y, z)`` of the frame whose axes are the columns of ``axes``."""
    k = np.array([[axes[0, 0] - axes[1, 1] - axes[2, 2], 0.0, 0.0, 0.0],
                  [axes[0, 1] + axes[1, 0], axes[1, 1] - axes[0, 0] - axes[2, 2], 0.0, 0.0],
                  [axes[0, 2] + axes[2, 0], axes[1, 2] + axes[2, 1], axes[2, 2] - axes[0, 0] - axes[1, 1], 0.0],
                  [axes[2, 1] - axes[1, 2], axes[0, 2] - axes[2, 0], axes[1, 0] - axes[0, 1], np.trace(axes)]])
    _values, vectors = np.linalg.eigh(k / 3.0)
    x, y, z, w = vectors[:, -1]
    return np.array([w, x, y, z])


def port_frames(docking) -> tuple[np.ndarray, np.ndarray]:
    """The frames of the two ports as columns in their body frames, which
    agree when the ports are joined."""
    first = docking_engine._port_axes(docking.axis_1_b, docking.up_1_b)
    return first, docking_engine.joined_attitude(docking) @ first


def scene_xml(setup: Setup, joined: bool = False) -> str:
    """The scene in MuJoCo's format (MJCF); ``joined``: the latch holds
    the ports, and nothing else touches."""
    study, crafts, docking, frequency, damping = setup.study, setup.crafts, setup.docking, setup.frequency, setup.damping
    spring = f'solref="{-frequency ** 2 * IMPEDANCE:.12g} {-2.0 * damping * frequency:.12g}"'
    stiff = f'solimp="{IMPEDANCE} {IMPEDANCE} 0.001"'
    contact = f'{spring} {stiff} friction="{study.friction:.12g} 0 0"'
    assets, bodies = [], []
    ports = zip((docking.port_1_b_m, docking.port_2_b_m), port_frames(docking)) if docking is not None else ()
    sites = [f'<site name="port_{i}" pos="{_numbers(place)}" quat="{_numbers(_quaternion(axes))}"/>'
             for i, (place, axes) in enumerate(ports)] or [""]
    for i, craft in enumerate(crafts):
        shapes = []
        for j, (_name, corners) in enumerate(craft.hulls):
            assets.append(f'<mesh name="m{i}_{j}" vertex="{_numbers(corners)}"/>')
            shapes.append(f'<geom type="mesh" mesh="m{i}_{j}"/>')
        inertia = np.asarray(craft.body.inertia_kg_m2, dtype=float).reshape(3, 3)
        full = [inertia[0, 0], inertia[1, 1], inertia[2, 2], inertia[0, 1], inertia[0, 2], inertia[1, 2]]
        bodies.append(f'<body name="body_{i}"><freejoint/><inertial pos="{_numbers(craft.body.center_of_mass_b_m)}" '
                      f'mass="{craft.body.mass_kg:.12g}" fullinertia="{_numbers(full)}"/>{"".join(shapes)}{sites[i]}'
                      f'<site name="center_{i}" pos="{_numbers(craft.body.center_of_mass_b_m)}"/></body>')
    ground = '<geom type="plane" size="0 0 1"/>' if docking is None else ""
    latch = ""
    if joined:
        w = 2.0 * math.pi * docking.frequency_hz  # [rad/s]
        latch = (f'<equality><weld name="latch" site1="port_0" site2="port_1" {stiff} '
                 f'solref="{-w * w * IMPEDANCE:.12g} {-2.0 * docking.damping_ratio * w:.12g}"/></equality>')
    return (f'<mujoco model={quoteattr(study.name)}><compiler inertiafromgeom="false"/>'
            f'<option gravity="0 0 0" cone="elliptic"><flag contact="{"disable" if joined else "enable"}"/></option><default><geom {contact}/></default>'
            f'<asset>{"".join(assets)}</asset><worldbody>{ground}{"".join(bodies)}</worldbody>{latch}</mujoco>')


@dataclass
class ContactResult:
    """A study's course: arrays over ``t_s``, and what it comes to."""

    study: ContactStudyConfig
    names: list
    step_s: float
    t_s: np.ndarray
    r: list  # [m] each body's origin in the study's frame, (N, 3)
    v: list  # [m/s] each body's center of mass, (N, 3)
    dcm: list  # each body's attitude, (N, 3, 3), from the study's frame to the body
    omega_deg_s: list  # [deg/s] each body's rate, (N, 3)
    force_n: np.ndarray  # [N] on body 2 (or the spacecraft over ground), without gravity, (N, 3)
    gap_m: np.ndarray  # [m] between the ports; over ground, the height of the lowest point
    misalignment_deg: np.ndarray  # [deg] from the joined attitude; over ground, from the start
    speed_m_s: np.ndarray  # [m/s] between the centers of mass, or that of the spacecraft
    joined_at_s: float | None = None  # [s] when the ports joined
    touches: int = 0
    first_touch_s: float | None = None
    impulse_n_s: float = 0.0  # [N*s] the force of the touches summed over the time, its size
    peak_force_n: float = 0.0  # [N] the largest force while the shapes can touch: until the ports join
    peak_latch_n: float = 0.0  # [N] the largest force of the latch
    notes: list = field(default_factory=list)  # what a reader of the numbers must know


class _Latch:
    """Whether the ports are within the capture distance and angle."""

    def __init__(self, docking, first, second):
        self.docking, self.first, self.second = docking, first, second

    def catches(self) -> np.ndarray:
        """The steps of the course so far at which the ports would join."""
        gap = np.linalg.norm(np.array(self.second.r_BN_N) - np.array(self.first.r_BN_N), axis=1)
        near = np.flatnonzero(gap <= self.docking.capture_distance_m)
        angle = _angle_deg(np.array(self.first.sigma_BN)[near], np.array(self.second.sigma_BN)[near])
        return near[angle <= self.docking.capture_angle_deg]


def _matrices(sigma: np.ndarray) -> np.ndarray:
    """The attitude matrices of the MRPs ``sigma`` (N, 3), as Basilisk's ``MRP2C``."""
    s2 = np.einsum("ij,ij->i", sigma, sigma)
    cross = np.zeros((len(sigma), 3, 3))
    cross[:, 0, 1], cross[:, 0, 2], cross[:, 1, 2] = -sigma[:, 2], sigma[:, 1], -sigma[:, 0]
    cross -= np.transpose(cross, (0, 2, 1))
    scale = 1.0 / (1.0 + s2) ** 2
    return np.eye(3) + (8.0 * scale)[:, None, None] * cross @ cross - (4.0 * (1.0 - s2) * scale)[:, None, None] * cross


def _angle_deg(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """[deg] The angle between two courses of MRPs (N, 3)."""
    return _turn_deg(_matrices(second) @ np.transpose(_matrices(first), (0, 2, 1)))


def _turn_deg(error: np.ndarray) -> np.ndarray:
    sine = np.linalg.norm(np.stack([error[:, 1, 2] - error[:, 2, 1], error[:, 2, 0] - error[:, 0, 2],
                                    error[:, 0, 1] - error[:, 1, 0]], axis=1), axis=1) / 2.0
    return np.degrees(np.arctan2(sine, (np.trace(error, axis1=1, axis2=2) - 1.0) / 2.0))


def _gravity(scene, setup: Setup):
    """The weight at the center of mass, as a force in the study's frame."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging
    from Basilisk.simulation import MJCmdForceInertialToForceAtSite

    weight, slope = setup.mass_kg * setup.study.gravity_m_s2, math.radians(setup.study.slope_deg)
    message = messaging.CmdForceInertialMsg()
    message.write(messaging.CmdForceInertialMsgPayload(
        forceRequestInertial=[weight * math.sin(slope), 0.0, -weight * math.cos(slope)]))  # [N]
    module = MJCmdForceInertialToForceAtSite.CmdForceInertialToForceAtSite()
    module.ModelTag = "contactWeight"
    site = scene.getSite("center_0")
    module.cmdForceInertialInMsg.subscribeTo(message)
    module.siteFrameStateInMsg.subscribeTo(site.stateOutMsg)
    scene.AddFwdKinematicsToDynamicsTask(20)
    scene.AddModelToDynamicsTask(module, 10)
    scene.addForceActuator("weight", site).forceInMsg.subscribeTo(module.forceOutMsg)
    return message, module


@dataclass
class _Course:
    """The recorded states of one scene, from its start on."""

    t_s: np.ndarray
    centers: list  # for each body: (r, v, sigma, omega) of its center of mass, each (N, 3)
    ports: list  # for each port: (r, sigma)

    def until(self, end: int) -> _Course:
        return _Course(self.t_s[:end], [tuple(x[:end] for x in each) for each in self.centers],
                       [tuple(x[:end] for x in each) for each in self.ports])

    def then(self, other: _Course) -> _Course:
        """This course and ``other``, whose start is the end of this one."""
        def joined(first, second):
            return [tuple(np.concatenate([a, b[1:]]) for a, b in zip(one, two)) for one, two in zip(first, second)]

        return _Course(np.concatenate([self.t_s, self.t_s[-1] + other.t_s[1:]]), joined(self.centers, other.centers),
                       joined(self.ports, other.ports))


def _fly(setup: Setup, start: Start, steps: int, joined: bool, stop) -> tuple[_Course, int | None]:
    """``steps`` steps from ``start`` in Basilisk, and the step at which
    the ports joined, where the course then ends."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.simulation import mujoco, svIntegrators
    from Basilisk.utilities import RigidBodyKinematics, SimulationBaseClass, macros

    use_decimal_point()
    study, docking, count = setup.study, setup.docking, len(setup.crafts)
    sim = SimulationBaseClass.SimBaseClass()
    step = macros.sec2nano(setup.step_s)
    sim.CreateNewProcess("contact").addTask(sim.CreateNewTask("contact", step))
    scene = mujoco.MJScene(scene_xml(setup, joined))
    scene.ModelTag = "contactScene"
    scene.setIntegrator(svIntegrators.svIntegratorRK4(scene))
    sim.AddModelToTask("contact", scene, 10)
    kept = [_gravity(scene, setup)] if docking is None and study.gravity_m_s2 > 0.0 else []
    centers = [scene.getSite(f"center_{i}").stateOutMsg.recorder() for i in range(count)]
    ports = [scene.getSite(f"port_{i}").stateOutMsg.recorder() for i in range(2)] if docking is not None else []
    for recorder in [*centers, *ports]:
        sim.AddModelToTask("contact", recorder, 1)
    sim.InitializeSimulation()
    for i in range(count):
        body = scene.getBody(f"body_{i}")
        body.setPosition([float(v) for v in start.r[i]])
        body.setVelocity([float(v) for v in start.v[i]])
        body.setAttitude([float(v) for v in RigidBodyKinematics.C2MRP(start.dcm[i])])
        body.setAttitudeRate([float(v) for v in start.omega[i]])
    latch = _Latch(docking, *ports) if docking is not None and study.latch and not joined else None
    at = None
    for share in range(1, 101):  # in parts, so that a stop and the latch act soon
        if stop is not None and stop():
            raise ContactError("the study was stopped")
        sim.ConfigureStopTime(step * (steps * share // 100))
        sim.ExecuteSimulation()
        caught = latch.catches() if latch is not None else np.zeros(0, dtype=int)
        if len(caught):
            at = int(caught[0])
            break
    del kept
    course = _Course(np.asarray(centers[0].times(), dtype=float) * 1.0e-9,  # ns to s
                     [tuple(np.array(x) for x in (rec.r_BN_N, rec.v_BN_N, rec.sigma_BN, rec.omega_BN_B)) for rec in centers],
                     [(np.array(rec.r_BN_N), np.array(rec.sigma_BN)) for rec in ports])
    return (course, None) if at is None else (course.until(at + 1), at)


def _state_at_end(setup: Setup, course: _Course) -> Start:
    """The end of ``course`` as the start of another one."""
    found = Start([], [], [], [])
    for craft, (r, v, sigma, omega) in zip(setup.crafts, course.centers):
        dcm = _matrices(sigma[-1:])[0]
        lever = dcm.T @ np.asarray(craft.body.center_of_mass_b_m, dtype=float)
        found.r.append(r[-1] - lever)
        found.v.append(v[-1] - np.cross(dcm.T @ omega[-1], lever))
        found.dcm.append(dcm)
        found.omega.append(omega[-1])
    return found


def simulate(setup: Setup, stop=None) -> ContactResult:
    """Run the study in Basilisk. ``stop()`` True ends it early (the GUI);
    then :class:`ContactError`."""
    steps = math.ceil(setup.study.duration_s / setup.step_s)
    course, joined_at = _fly(setup, setup.start, steps, False, stop)
    if joined_at is None:
        return _result(setup, course, None)
    joined_at_s = float(course.t_s[-1])
    if joined_at < steps:
        held, _none = _fly(setup, _state_at_end(setup, course), steps - joined_at, True, stop)
        course = course.then(held)
    return _result(setup, course, joined_at_s)


def _result(setup: Setup, course: _Course, joined_at_s: float | None) -> ContactResult:
    """What ``course`` comes to."""
    study, count = setup.study, len(setup.crafts)
    t = course.t_s
    centers, speeds = [each[0] for each in course.centers], [each[1] for each in course.centers]
    dcm = [_matrices(each[2]) for each in course.centers]
    omega = [np.degrees(each[3]) for each in course.centers]
    places = [center - np.einsum("nji,j->ni", c, np.asarray(craft.body.center_of_mass_b_m, dtype=float))
              for center, c, craft in zip(centers, dcm, setup.crafts)]
    mass = setup.crafts[-1].body.mass_kg
    force = np.zeros_like(centers[0])
    force[1:] = mass * np.diff(speeds[-1], axis=0) / np.diff(t)[:, None]
    if count == 1:
        slope = math.radians(study.slope_deg)
        force[1:] -= mass * study.gravity_m_s2 * np.array([math.sin(slope), 0.0, -math.cos(slope)])
        gap = np.min([(places[0][:, 2:3] + np.einsum("nji,kj->nki", dcm[0], corners)[:, :, 2]).min(axis=1)
                      for _name, corners in setup.crafts[0].hulls], axis=0)
        misalignment, speed = _turn_deg(dcm[0] @ dcm[0][0].T), np.linalg.norm(speeds[0], axis=1)
    else:
        gap = np.linalg.norm(course.ports[1][0] - course.ports[0][0], axis=1)
        misalignment = _angle_deg(course.ports[0][1], course.ports[1][1])
        speed = np.linalg.norm(speeds[1] - speeds[0], axis=1)
    joined = np.zeros(len(t), dtype=bool) if joined_at_s is None else t > joined_at_s
    size = np.linalg.norm(force, axis=1)
    latch, size = np.where(joined, size, 0.0), np.where(joined, 0.0, size)
    touching = size > max(TOUCH_SHARE * float(size.max()), 1.0e-9 * mass)
    begins = np.flatnonzero(touching & ~np.roll(touching, 1))
    found = ContactResult(
        study, [craft.name for craft in setup.crafts], setup.step_s, t, places, speeds, dcm, omega, force, gap,
        misalignment, speed, joined_at_s, touches=len(begins), first_touch_s=float(t[begins[0]]) if len(begins) else None,
        impulse_n_s=float(np.sum(size[1:] * np.diff(t))), peak_force_n=float(size.max()),
        peak_latch_n=float(latch.max()))
    found.notes = _notes(setup, found)
    return found


def _notes(setup: Setup, found: ContactResult) -> list[str]:
    """What the course shows that the user can have missed in the set-up."""
    study, notes = setup.study, []
    if found.first_touch_s is None and found.joined_at_s is None:
        notes.append(f"The bodies did not touch in {study.duration_s:g} s. Lengthen the study, or start them nearer.")
    elif found.first_touch_s is not None and found.first_touch_s <= 3.0 * setup.step_s and study.distance_m > 0.0:
        notes.append("The shapes already overlap at the start, so the force pushes them apart at once. Start them "
                     "farther apart, or choose the parts that can touch.")
    if setup.docking is not None and study.latch and found.joined_at_s is None:
        nearest = int(np.argmin(found.gap_m))
        notes.append(f"The ports did not join. They were nearest at {found.t_s[nearest]:.3g} s, "
                     f"{found.gap_m[nearest]:.3g} m and {found.misalignment_deg[nearest]:.3g} deg apart; they join "
                     f"within {setup.docking.capture_distance_m:g} m and {setup.docking.capture_angle_deg:g} deg.")
    if found.joined_at_s is not None:
        widest = float(found.gap_m[found.t_s >= found.joined_at_s].max())
        if widest > setup.docking.capture_distance_m:
            notes.append(f"The latch is soft: once joined, the ports still move {widest:.3g} m apart, where a real port "
                         f"has a stop. A higher frequency of the docking holds them (now {setup.docking.frequency_hz:g} "
                         "Hz).")
    return notes
