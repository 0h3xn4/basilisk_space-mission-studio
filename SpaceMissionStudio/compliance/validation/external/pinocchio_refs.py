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
"""The motion of a spacecraft with moving parts, from Pinocchio (BSD-2-Clause,
INRIA and CNRS): a free body that carries hinges and sliders, its
accelerations from the articulated body algorithm. SciPy's DOP853 integrates
them to a relative error of 1e-11.

    python pinocchio_refs.py [--only moving_parts ...]"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pinocchio as pin
import reference_file
import scipy
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

PROGRAM = f"Pinocchio {pin.__version__}"
MADE_WITH = "pinocchio_refs.py"
LATCH_RAD = math.radians(0.05)  # [rad] the app's latch closes within this angle of the target


def rotation_from_mrp(sigma) -> np.ndarray:
    """The rotation from the body's axes to the inertial axes."""
    s = np.asarray(sigma, dtype=float)
    n2 = float(s @ s)
    return pin.Quaternion(np.array([*(2.0 * s), 1.0 - n2]) / (1.0 + n2)).toRotationMatrix()


def body_inertia(mass, centre, about_centre) -> pin.Inertia:
    return pin.Inertia(mass, np.asarray(centre, dtype=float), np.asarray(about_centre, dtype=float).reshape(3, 3))


class Joint:
    """One joint with a spring and a damper that hold it at ``plan(t)``: ``k`` and ``c`` from the frequency and the
    damping ratio that the app's manual defines, with the inertia ``carried`` by the joint when the body is held."""

    def __init__(self, parent, sliding, point, axis, body, start, frequency, damping, carried, plan, locked_until=0.0,
                 start_rate=0.0, latch=None):
        w = 2.0 * math.pi * frequency
        self.parent, self.sliding, self.point, self.axis, self.body = parent, sliding, point, axis, body
        self.start, self.start_rate, self.plan, self.locked_until = start, start_rate, plan, locked_until
        self.k, self.c, self.latch, self.carried = carried * w * w, 2.0 * damping * carried * w, latch, carried


def still(_t):
    return 0.0, 0.0


def profile(start, moves, rate, acceleration):
    """The plan of a motor: each move speeds up at ``acceleration``, keeps ``rate`` and slows down."""
    def plan(t):
        at = start
        for when, goal in moves:
            way = goal - at
            size, sign = abs(way), math.copysign(1.0, way)
            if t <= when:
                return at, 0.0
            top = min(rate, math.sqrt(size * acceleration))
            ramp, total = top / acceleration, size / top + top / acceleration
            s = t - when
            if s < total:
                if s < ramp:
                    return at + sign * 0.5 * acceleration * s * s, sign * acceleration * s
                if s < total - ramp:
                    return at + sign * top * (s - 0.5 * ramp), sign * top
                left = total - s
                return goal - sign * 0.5 * acceleration * left * left, sign * acceleration * left
            at = goal
        return at, 0.0
    return plan


def about_axis(body: pin.Inertia, point, axis) -> float:
    """The moment of inertia about the line through ``point`` along ``axis``."""
    arm = body.lever - np.asarray(point, dtype=float)
    a = np.asarray(axis, dtype=float)
    a = a / np.linalg.norm(a)
    return float(a @ body.inertia @ a + body.mass * (arm @ arm - (arm @ a) ** 2))


def joints_of(case) -> list[Joint]:
    made, kind, parts = [], case["kind"], case["parts"]
    for index, part in enumerate(parts):
        if kind == "panel":
            out, normal = np.array(part["deploy_direction_b"]), np.array(part["normal_b"])
            line = np.cross(normal, -out)
            span, width, mass = part["span_m"], part["width_m"], part["mass_kg"]
            plate = mass / 12.0 * (width ** 2 * np.outer(out, out) + span ** 2 * np.outer(line, line)
                                   + (span ** 2 + width ** 2) * np.outer(normal, normal))
            hinge = np.array(part["hinge_position_b"])
            body = body_inertia(mass, hinge + 0.5 * span * out, plate)
            made.append(Joint(0, False, hinge, line, body, math.radians(part["initial_deflection_deg"]),
                              part["first_mode_hz"], part["damping_ratio"], about_axis(body, hinge, line), still,
                              start_rate=math.radians(part["initial_rate_deg_s"])))
        elif kind == "slosh" and part["model"] == "spring_mass":
            body = body_inertia(part["mass_kg"], part["position_b_m"], np.zeros((3, 3)))
            made.append(Joint(0, True, np.zeros(3), np.array(part["axis_b"]), body, part["initial_displacement_m"],
                              part["frequency_hz"], part["damping_ratio"], part["mass_kg"], still))
        elif kind == "slosh":  # two hinges through the centre of the tank, across the rod
            centre, rod = np.array(part["position_b_m"]), np.array(part["axis_b"])
            first = np.cross(rod, [1.0, 0.0, 0.0])
            first /= np.linalg.norm(first)
            none = body_inertia(0.0, np.zeros(3), np.zeros((3, 3)))
            point = body_inertia(part["mass_kg"], centre + part["length_m"] * rod, np.zeros((3, 3)))
            made.append(Joint(0, False, centre, first, none, 0.0, 0.0, 0.0, 1.0, still))
            made.append(Joint(1, False, centre, np.cross(rod, first), point, 0.0, 0.0, 0.0, 1.0, still))
        else:
            sliding = kind == "sliding"
            unit = (lambda x: x) if sliding else math.radians
            point = np.zeros(3) if sliding else np.array(part["joint_position_b_m"])
            axis = np.array(part["joint_axis_b"], dtype=float)
            axis /= np.linalg.norm(axis)
            bodies = [body_inertia(p["mass_kg"], p["center_of_mass_b_m"], p["inertia_kg_m2"]) for p in parts]
            on = [p.get("attached_to", "") for p in parts]
            names = [p["name"] for p in parts]
            outboard = [index]  # the part and every part that it carries
            for other in range(index + 1, len(parts)):
                if on[other] in [names[k] for k in outboard]:
                    outboard.append(other)
            parent = names.index(on[index]) + 1 if on[index] else 0
            carried = sum(bodies[k].mass if sliding else about_axis(bodies[k], point, axis) for k in outboard)
            start = unit(part.get("initial_extension_m" if sliding else "initial_angle_deg", 0.0))
            moves = [(when, unit(goal)) for when, goal in part["moves"]]
            if part.get("drive") == "spring":
                made.append(Joint(parent, sliding, point, axis, bodies[index], start, part["drive_frequency_hz"],
                                  part["drive_damping_ratio"], carried, lambda _t, goal=moves[0][1]: (goal, 0.0),
                                  locked_until=moves[0][0],
                                  latch=(part["latch_frequency_hz"], part["latch_damping_ratio"])))
                continue
            plan = profile(start, moves, unit(part["max_speed_m_s" if sliding else "max_rate_deg_s"]),
                           unit(part["max_acceleration_m_s2" if sliding else "max_acceleration_deg_s2"]))
            made.append(Joint(parent, sliding, point, axis, bodies[index], start, part["drive_frequency_hz"],
                              part["drive_damping_ratio"], carried, plan))
    return made


def vehicle(joints, tumble) -> pin.Model:
    """The body and its joints, every joint frame along the body's axes when the joint is at zero."""
    model = pin.Model()
    model.gravity = pin.Motion.Zero()
    body = model.addJoint(0, pin.JointModelFreeFlyer(), pin.SE3.Identity(), "body")
    model.appendBodyToJoint(body, body_inertia(tumble["hub_mass_kg"], tumble["hub_center_of_mass_b_m"],
                                               tumble["hub_inertia_kg_m2"]), pin.SE3.Identity())
    ids, places = [body], [np.zeros(3)]
    for number, joint in enumerate(joints):
        kind = pin.JointModelPrismaticUnaligned if joint.sliding else pin.JointModelRevoluteUnaligned
        place = pin.SE3(np.eye(3), joint.point - places[joint.parent])
        ids.append(model.addJoint(ids[joint.parent], kind(np.asarray(joint.axis, dtype=float)), place, f"j{number}"))
        places.append(joint.point)
        model.appendBodyToJoint(ids[-1], joint.body, pin.SE3(np.eye(3), -joint.point))
    return model


def motion(case, tumble) -> list:
    """Rows of time [s], attitude quaternion (x, y, z, w; body to inertial), body rate [rad/s] and the joints."""
    joints = joints_of(case)
    model = vehicle(joints, tumble)
    data, count = model.createData(), len(joints)
    q0 = np.concatenate([np.zeros(3), pin.Quaternion(rotation_from_mrp(tumble["sigma0"])).coeffs(),
                         [j.start for j in joints]])
    v0 = np.concatenate([np.zeros(3), tumble["omega0_rad_s"], [j.start_rate for j in joints]])
    state, held = np.concatenate([q0, v0]), {}

    def rates(t, y):
        q, v = y[:7 + count].copy(), y[7 + count:]
        q[3:7] /= np.linalg.norm(q[3:7])
        torque = np.zeros(6 + count)
        locked = []
        for n, joint in enumerate(joints):
            if t < joint.locked_until:
                locked.append(n)
                continue
            goal, goal_rate = joint.plan(t)
            k, c = joint.k, joint.c
            if n in held:
                w = 2.0 * math.pi * joint.latch[0]
                k, c, goal = joint.carried * w * w, 2.0 * joint.latch[1] * joint.carried * w, held[n]
            torque[6 + n] = k * (goal - q[7 + n]) + c * (goal_rate - v[6 + n])
        if locked:  # the locked joints move with the body: solve the rest of the equations of motion
            mass = pin.crba(model, data, q)
            mass = np.triu(mass) + np.triu(mass, 1).T
            force = torque - pin.nonLinearEffects(model, data, q, v)
            free = [i for i in range(6 + count) if i - 6 not in locked]
            change = np.zeros(6 + count)
            change[free] = np.linalg.solve(mass[np.ix_(free, free)], force[free])
        else:
            change = pin.aba(model, data, q, v, torque)
        x, y_, z, w = q[3:7]
        a, b, c_ = v[3:6]
        spin = 0.5 * np.array([w * a + y_ * c_ - z * b, w * b + z * a - x * c_, w * c_ + x * b - y_ * a,
                               -x * a - y_ * b - z * c_])
        return np.concatenate([pin.Quaternion(q[3:7]).toRotationMatrix() @ v[:3], spin, v[6:], change])

    stops = sorted({0.0, tumble["seconds"], *(j.locked_until for j in joints)})
    rows, times = [], np.arange(0.0, tumble["seconds"] + 1e-9, tumble["output_s"])
    for begin, end in zip(stops, stops[1:], strict=False):
        while begin < end:
            events = []
            for n, joint in enumerate(joints):
                if joint.latch and n not in held and begin >= joint.locked_until:
                    goal = joint.plan(begin)[0]

                    side = math.copysign(1.0, joint.start - goal)

                    def near(_t, y, n=n, goal=goal, side=side):  # it latches too when it goes past its target
                        return side * (y[7 + n] - goal) - LATCH_RAD
                    near.terminal, near.joint = True, n
                    events.append(near)
            wanted = times[(times >= begin) & (times < end if end < tumble["seconds"] else times <= end)]
            run = solve_ivp(rates, (begin, end), state, "DOP853", rtol=1e-11, atol=1e-13, t_eval=wanted, events=events,
                            max_step=0.5)
            rows += [[t, *y[3:7], *y[7 + count + 3:7 + count + 6], *y[7:7 + count]]
                     for t, y in zip(run.t, run.y.T, strict=True)]
            if run.status == 1:
                number = next(i for i, found in enumerate(run.t_events) if len(found))
                begin, state = float(run.t_events[number][0]), run.y_events[number][0]
                held[events[number].joint] = state[7 + events[number].joint]
            else:
                state = solve_ivp(rates, (begin, end), state, "DOP853", rtol=1e-11, atol=1e-13, max_step=0.5).y[:, -1] \
                    if end < tumble["seconds"] else state
                begin = end
    return rows


def moving_parts() -> None:
    reference_file.write("pinocchio_moving_parts", PROGRAM, MADE_WITH, {"tumble": cases.TUMBLE, "parts": cases.MOVING_PARTS},
                         {name: motion(case, cases.TUMBLE) for name, case in cases.MOVING_PARTS.items()},
                         "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s], joints [rad or m]")


def two_booms() -> None:
    reference_file.write("pinocchio_two_booms", PROGRAM, MADE_WITH, {"tumble": cases.TUMBLE, "parts": cases.TWO_BOOMS},
                         motion(cases.TWO_BOOMS, cases.TUMBLE),
                         "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s], joints [m]")


def to_mrp(rotation) -> np.ndarray:
    """The modified Rodrigues parameters, of the short turn, of a rotation from the body's axes."""
    x, y, z, w = pin.Quaternion(rotation).coeffs()
    return np.array([x, y, z]) / (w + 1.0) if w >= 0.0 else np.array([x, y, z]) / (w - 1.0)


def wheels_law(case, axes, wanted):
    """The wheels share the torque on the body by the pseudo-inverse of their axes; each has its largest torque."""
    share = -np.linalg.pinv(axes) @ wanted
    most = np.array([w["most_torque"] for w in case["wheels"]])
    return np.clip(share, -most, most)


def controlled(case, control) -> list:
    """Rows of time, attitude quaternion, body rate, then the wheels' speeds or the gimbals' angles."""
    setting = {**control, **case}
    inertia = np.array(setting["inertia_kg_m2"]).reshape(3, 3)
    wheels, cmgs = case.get("wheels", []), case.get("cmgs", [])
    model = pin.Model()
    model.gravity = pin.Motion.Zero()
    body = model.addJoint(0, pin.JointModelFreeFlyer(), pin.SE3.Identity(), "body")
    # The app's inertia is the whole spacecraft's with its wheels locked: the body is what is left without them.
    own = inertia - sum((w["inertia"] * np.outer(w["axis"], w["axis"]) for w in wheels), np.zeros((3, 3)))
    model.appendBodyToJoint(body, body_inertia(setting["mass_kg"], np.zeros(3), own), pin.SE3.Identity())
    speeds = []
    for n, wheel in enumerate(wheels):
        axis = np.array(wheel["axis"])
        joint = model.addJoint(body, pin.JointModelRevoluteUnaligned(axis), pin.SE3.Identity(), f"w{n}")
        model.appendBodyToJoint(joint, body_inertia(0.0, np.zeros(3), wheel["inertia"] * np.outer(axis, axis)),
                                pin.SE3.Identity())
        speeds.append(wheel["speed_rpm"] * 2.0 * math.pi / 60.0)
    for n, device in enumerate(cmgs):
        gimbal, spin = np.array(device["gimbal"]), np.array(device["spin"])
        joint = model.addJoint(body, pin.JointModelRevoluteUnaligned(gimbal), pin.SE3.Identity(), f"g{n}")
        model.appendBodyToJoint(joint, body_inertia(0.0, np.zeros(3), device["gimbal_inertia"] * np.eye(3)),
                                pin.SE3.Identity())
        rotor = model.addJoint(joint, pin.JointModelRevoluteUnaligned(spin), pin.SE3.Identity(), f"r{n}")
        model.appendBodyToJoint(rotor, body_inertia(0.0, np.zeros(3), device["wheel_inertia"]
                                                    * (0.5 * np.eye(3) + 0.5 * np.outer(spin, spin))), pin.SE3.Identity())
        speeds += [0.0, device["speed_rpm"] * 2.0 * math.pi / 60.0]
    data, count = model.createData(), len(speeds)
    target = rotation_from_mrp(setting["target_sigma"])
    q = np.concatenate([np.zeros(3), pin.Quaternion(rotation_from_mrp(setting["sigma0"])).coeffs(), np.zeros(count)])
    v = np.concatenate([np.zeros(3), setting["omega0_rad_s"], speeds])
    axes = np.array([w["axis"] for w in wheels]).T
    step, integral, first = setting["step_s"], np.zeros(3), True
    rows = []

    def command(q, v):
        nonlocal integral, first
        turn = target.T @ pin.Quaternion(q[3:7]).toRotationMatrix()
        sigma, omega = to_mrp(turn), v[3:6]
        momentum = inertia @ omega
        for n, wheel in enumerate(wheels):
            axis = np.array(wheel["axis"])
            momentum = momentum + wheel["inertia"] * (axis @ omega + v[6 + n]) * axis
        # A fixed target, so the momentum's own term acts only through the integral (Basilisk's mrpFeedback writes the
        # same law out in its documentation, after Schaub and Junkins).
        gain, z = setting.get("Ki", 0.0), np.zeros(3)
        if gain > 0.0:
            if not first:
                integral = np.clip(integral + setting["K"] * step * sigma, -setting["integral_limit"],
                                   setting["integral_limit"])
            z = integral + inertia @ omega
        first = False
        wanted = -(setting["K"] * sigma + setting["P"] * omega + setting["P"] * gain * z) + np.cross(gain * z, momentum)
        return wheels_law(case, axes, wanted) if wheels else steering(wanted, q, v)

    def steering(wanted, q, v):
        """Schaub and Junkins 8.8.2: the rates of the gimbals and the changes of the wheels' speeds, of least weighted
        size, that give the torque; then the motors' torques that follow them, without the gyroscopic terms."""
        omega, count = v[3:6], len(cmgs)
        spin_part, turn_part, motor = np.zeros((3, count)), np.zeros((3, count)), []
        for n, device in enumerate(cmgs):
            gg, gs0 = np.array(device["gimbal"]), np.array(device["spin"])
            angle, speed, rate = q[7 + 2 * n], v[7 + 2 * n], v[6 + 2 * n]
            gs = math.cos(angle) * gs0 + math.sin(angle) * np.cross(gg, gs0)
            gt = np.cross(gg, gs)
            iw, across = device["wheel_inertia"], device["gimbal_inertia"] + 0.5 * device["wheel_inertia"]
            js, ws, wt = device["gimbal_inertia"] + iw, gs @ omega, gt @ omega
            spin_part[:, n] = iw * gs
            turn_part[:, n] = ((iw * speed + 0.5 * js * ws) * gt + 0.5 * js * wt * gs - 0.5 * across * (wt * gs + ws * gt)
                               + across * (wt * gs - ws * gt))
            motor.append((iw, across, js, ws, wt, speed, rate))
        both = np.hstack([spin_part, turn_part])
        weights = np.diag([200.0] * count + [1.0] * count)
        wish = weights @ both.T @ np.linalg.solve(both @ weights @ both.T, -wanted)
        out = []
        for n, (iw, across, js, ws, wt, speed, rate) in enumerate(motor):
            gimbal = across * (wish[count + n] - rate) - (js - across) * ws * wt - iw * speed * wt  # servo gain: 1 /s
            out += [gimbal, iw * (wish[n] + rate * wt)]
        return np.array(out)

    for k in range(round(setting["seconds"] / step) + 1):
        if k % round(setting["output_s"] / step) == 0:
            rows.append([k * step, *q[3:7], *v[3:6], *(v[6:] if wheels else np.concatenate([q[7::2], v[7::2]]))])
        motors = command(q, v)
        torque = np.concatenate([np.zeros(6), motors])

        def rates(_t, y, torque=torque):
            q, v = y[:7 + count].copy(), y[7 + count:]
            q[3:7] /= np.linalg.norm(q[3:7])
            x, y_, z, w = q[3:7]
            a, b, c = v[3:6]
            spin = 0.5 * np.array([w * a + y_ * c - z * b, w * b + z * a - x * c, w * c + x * b - y_ * a,
                                   -x * a - y_ * b - z * c])
            return np.concatenate([pin.Quaternion(q[3:7]).toRotationMatrix() @ v[:3], spin, v[6:],
                                   pin.aba(model, data, q, v, torque)])

        y = solve_ivp(rates, (0.0, step), np.concatenate([q, v]), "DOP853", rtol=1e-10, atol=1e-12).y[:, -1]
        q, v = y[:7 + count], y[7 + count:]
        q[3:7] /= np.linalg.norm(q[3:7])
    return rows


def control() -> None:
    chosen = cases.CONTROLLED
    reference_file.write("pinocchio_control", PROGRAM, MADE_WITH, {"control": cases.CONTROL, "cases": chosen},
                         {name: controlled(case, cases.CONTROL) for name, case in chosen.items()},
                         "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s], "
                         "then the wheels' speeds [rad/s], or the gimbals' angles [rad] and the wheels' speeds [rad/s]")


def rigid(case, inertia, law, sigma0, omega0, seconds, step, output, spin=None):
    """A body of one piece, or with one wheel (``spin``: axis, inertia, speed), under a law of (time, rotation, body
    rate, wheel speed) that gives the torque on the body and on the wheel, held for a step."""
    model = pin.Model()
    model.gravity = pin.Motion.Zero()
    body = model.addJoint(0, pin.JointModelSpherical(), pin.SE3.Identity(), "body")
    own = np.array(inertia, dtype=float).reshape(3, 3)
    if spin:
        axis = np.array(spin[0])
        own = own - spin[1] * np.outer(axis, axis)
        joint = model.addJoint(body, pin.JointModelRevoluteUnaligned(axis), pin.SE3.Identity(), "wheel")
        model.appendBodyToJoint(joint, body_inertia(0.0, np.zeros(3), spin[1] * np.outer(axis, axis)), pin.SE3.Identity())
    model.appendBodyToJoint(body, body_inertia(case["mass_kg"], np.zeros(3), own), pin.SE3.Identity())
    data, extra = model.createData(), 1 if spin else 0
    q = np.concatenate([pin.Quaternion(rotation_from_mrp(sigma0)).coeffs(), np.zeros(extra)])
    v = np.concatenate([omega0, [spin[2]] if spin else []])
    rows = []
    for k in range(round(seconds / step) + 1):
        if k % round(output / step) == 0:
            rows.append([k * step, *q[:4], *v])
        on_body, on_wheel = law(k * step, pin.Quaternion(q[:4]).toRotationMatrix(), v[:3], v[3] if spin else 0.0)
        now = [k * step]

        def rates(t, y, now=now, on_body=on_body, on_wheel=on_wheel):
            q, v = y[:4 + extra].copy(), y[4 + extra:]
            q[:4] /= np.linalg.norm(q[:4])
            torque = on_body(now[0] + t, pin.Quaternion(q[:4]).toRotationMatrix()) if callable(on_body) else on_body
            x, y_, z, w = q[:4]
            a, b, c = v[:3]
            turn = 0.5 * np.array([w * a + y_ * c - z * b, w * b + z * a - x * c, w * c + x * b - y_ * a,
                                   -x * a - y_ * b - z * c])
            change = pin.aba(model, data, q, v, np.concatenate([torque, [on_wheel] if spin else []]))
            return np.concatenate([turn, v[3:], change])

        y = solve_ivp(rates, (0.0, step), np.concatenate([q, v]), "DOP853", rtol=1e-10, atol=1e-13).y[:, -1]
        q, v = y[:4 + extra], y[4 + extra:]
        q[:4] /= np.linalg.norm(q[:4])
    return rows


def modes() -> None:
    """ATT-14 and ATT-15: the spin and the bias momentum, with the laws of docs/models."""
    case = cases.SPIN
    inertia, axis = np.array(case["inertia_kg_m2"]).reshape(3, 3), np.array([0.0, 0.0, 1.0])
    along, across = inertia[2, 2], 0.5 * (inertia[0, 0] + inertia[1, 1])

    def spin_law(_t, rotation, omega, _speed):
        momentum = inertia @ omega
        size = np.linalg.norm(momentum)
        target = rotation.T @ np.array(case["target_n"])
        torque = -along / case["spin_s"] * (omega[2] - case["spin_rate_rpm"] * 2.0 * math.pi / 60.0) * axis \
            - across / case["nutation_s"] * np.array([omega[0], omega[1], 0.0]) \
            + size / case["precession_s"] * (target - (target @ momentum) * momentum / size ** 2)
        return torque, 0.0

    spun = rigid(case, case["inertia_kg_m2"], spin_law, case["sigma0"], case["omega0_rad_s"], case["seconds"],
                 case["step_s"], case["output_s"])
    bias = cases.BIAS
    r, v = np.array(bias["r_km"]), np.array(bias["v_km_s"])
    out, normal, rate = r / np.linalg.norm(r), np.cross(r, v) / np.linalg.norm(np.cross(r, v)), bias["orbit_rate_rad_s"]

    def orbit_axes(t):  # the body's axes in the inertial frame: x along the orbit, y against its normal, z to the Earth
        down = -pin.exp3(normal * rate * t) @ out
        return np.column_stack([np.cross(-normal, down), -normal, down])

    w = 1.0 / bias["pitch_time_s"]
    pitch = np.array(bias["inertia_kg_m2"]).reshape(3, 3)[1, 1]

    def pitch_law(t, rotation, omega, _speed):
        error = pin.log3(orbit_axes(t).T @ rotation)  # from the orbit's axes to the body's
        relative = omega - rotation.T @ (rate * normal)
        return np.zeros(3), pitch * (w * w * error[1] + 2.0 * math.sqrt(0.5) * w * relative[1])

    start = orbit_axes(0.0) @ pin.exp3(np.radians(bias["tilt_deg"]))
    biased = rigid(bias, bias["inertia_kg_m2"], pitch_law, to_mrp(start), start.T @ (rate * normal), bias["seconds"],
                   bias["step_s"], bias["output_s"],
                   (bias["wheel_axis"], bias["wheel_inertia"], bias["wheel_speed_rpm"] * 2.0 * math.pi / 60.0))
    reference_file.write("pinocchio_modes", PROGRAM, MADE_WITH, {"spin": case, "bias": bias},
                         {"spin": spun, "bias": biased, "bias_start_sigma": to_mrp(start),
                          "bias_start_rate": start.T @ (rate * normal)},
                         "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s], wheel [rad/s]")


def detumble() -> None:
    """ATT-16: the B-dot law in the magnetic field that Orekit gives along the orbit (orekit_detumble_field)."""
    case = cases.DETUMBLE
    rows = np.array(json.loads((reference_file.DATA / "orekit_detumble_field.json").read_text())["results"]["field_nt"])
    field = CubicSpline(rows[:, 0], rows[:, 1:] * 1e-9)
    last = []

    def law(t, rotation, _omega, _speed):
        here, dipole = rotation.T @ field(t), np.zeros(3)
        if last:
            dipole = -case["gain"] / (here @ here) * (here - last[0]) / case["step_s"]
            dipole /= max(1.0, np.max(np.abs(dipole)) / case["most_dipole_a_m2"])
        last[:] = [here]
        return (lambda at, turned: np.cross(dipole, turned.T @ field(at))), 0.0

    reference_file.write("pinocchio_detumble", PROGRAM + " in the field of Orekit", MADE_WITH, case, {"rows": rigid(
        case, case["inertia_kg_m2"], law, np.zeros(3), case["omega0_rad_s"], case["seconds"], case["step_s"],
        case["output_s"])}, "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s]")


def jitter() -> None:
    """CTL-04: a wheel whose mass is off its axis (static) and whose principal axis is tilted (dynamic), on a free
    body. The swing is that of the body's axes about their mean over the last twenty turns."""
    case = cases.IMBALANCE
    axis, place = np.array(case["wheel_axis"]), np.array(case["wheel_position_m"])
    first = np.cross(axis, [1.0, 0.0, 0.0])
    first /= np.linalg.norm(first)
    second, mass = np.cross(axis, first), case["wheel_mass_kg"]
    rotor = 1e-3 * (np.outer(axis, axis) + 0.5 * np.outer(first, first) + 0.5 * np.outer(second, second)) \
        + case["dynamic_kg_m2"] * (np.outer(axis, first) + np.outer(first, axis))
    whole = np.array(case["inertia_kg_m2"]).reshape(3, 3)  # with the wheel, as the app's inertia is
    results = {}
    for name, off, product in (("static", case["static_kg_m"] / mass, False), ("dynamic", 0.0, True)):
        model = pin.Model()
        model.gravity = pin.Motion.Zero()
        body = model.addJoint(0, pin.JointModelFreeFlyer(), pin.SE3.Identity(), "body")
        wheel = model.addJoint(body, pin.JointModelRevoluteUnaligned(axis), pin.SE3(np.eye(3), place), "wheel")
        spun = rotor if product else rotor - case["dynamic_kg_m2"] * (np.outer(axis, first) + np.outer(first, axis))
        model.appendBodyToJoint(wheel, body_inertia(mass, off * first, spun), pin.SE3.Identity())
        rest = case["mass_kg"] - mass
        centre = -mass * place / rest  # the whole spacecraft's centre of mass is the origin
        steiner = lambda m, r: m * ((r @ r) * np.eye(3) - np.outer(r, r))  # noqa: E731
        model.appendBodyToJoint(body, body_inertia(rest, centre, whole - rotor - steiner(mass, place) - steiner(rest, centre)),
                                pin.SE3.Identity())
        data, speed = model.createData(), case["speed_rpm"] * 2.0 * math.pi / 60.0
        # Free of torque, the wheel's momentum would turn the body: the axis starts at the spin that keeps the body still.
        state = np.concatenate([np.zeros(6), [1.0, 0.0], np.zeros(6), [speed]])

        def rates(_t, y, model=model, data=data):
            q, v = y[:8].copy(), y[8:]
            q[3:7] /= np.linalg.norm(q[3:7])
            x, y_, z, w = q[3:7]
            a, b, c = v[3:6]
            spin = 0.5 * np.array([w * a + y_ * c - z * b, w * b + z * a - x * c, w * c + x * b - y_ * a,
                                   -x * a - y_ * b - z * c])
            return np.concatenate([pin.Quaternion(q[3:7]).toRotationMatrix() @ v[:3], spin, v[6:],
                                   pin.aba(model, data, q, v, np.zeros(7))])

        turn = 2.0 * math.pi / speed
        times = np.arange(0.0, 40.0 * turn, turn / 48.0)
        run = solve_ivp(rates, (0.0, times[-1]), state, "DOP853", rtol=1e-12, atol=1e-16, t_eval=times, max_step=turn / 20.0)
        angles = 2.0 * run.y[3:6].T
        phase = speed * run.t
        fit = np.column_stack([np.ones_like(run.t), run.t, run.t ** 2, run.t ** 3, np.cos(phase), np.sin(phase)])
        found = np.linalg.lstsq(fit, angles, rcond=None)[0]
        results[name] = np.hypot(found[4], found[5])
    reference_file.write("pinocchio_jitter", PROGRAM, MADE_WITH, case, results, "swing about each body axis [rad]")


def joined() -> None:
    """DOC-01: two bodies as one rigid body, and the speed of each centre at the release."""
    case = cases.JOINED
    bodies = [pin.Inertia(m, np.array(place), np.diag(i)) for m, place, i in
              zip(case["mass_kg"], ((0.0, 0.0, 0.0), (case["apart_m"], 0.0, 0.0)), case["inertia"], strict=True)]
    pair = bodies[0] + bodies[1]
    inertia, inverse = pair.inertia, np.linalg.inv(pair.inertia)

    def rates(_t, y):
        x, y_, z, w = y[:4]
        a, b, c = y[4:]
        return np.concatenate([0.5 * np.array([w * a + y_ * c - z * b, w * b + z * a - x * c, w * c + x * b - y_ * a,
                                               -x * a - y_ * b - z * c]), inverse @ np.cross(inertia @ y[4:], y[4:])])

    times = np.arange(0.0, case["release_s"] + 1e-9, case["output_s"])
    run = solve_ivp(rates, (0.0, case["release_s"]), [0.0, 0.0, 0.0, 1.0, *case["omega_rad_s"]], "DOP853", rtol=1e-12, atol=1e-14,
                    t_eval=times)
    turn, omega = pin.Quaternion(run.y[:4, -1]).toRotationMatrix(), run.y[4:, -1]
    speeds = [turn @ np.cross(omega, body.lever - pair.lever) for body in bodies]
    reference_file.write("pinocchio_joined", PROGRAM, MADE_WITH, case, {"rows": np.column_stack([run.t, run.y.T]), "centre_m": pair.lever,
                                     "speeds_m_s": speeds, "released_rad_s": omega},
          "time [s], quaternion (x, y, z, w; body to inertial), rate [rad/s]; the joint centre of mass from the first body's; each "
          "centre's velocity in the inertial frame, relative to the joint one, when the port lets go")


def bounce() -> None:
    """CON-01: a mass on a spring and a damper that only push, from the equation of motion (SciPy). The damping gives
    the restitution back: the root is found by flying one touch."""
    from scipy.optimize import brentq

    case = cases.BOUNCE
    mass, stiffness, g = case["mass_kg"], case["stiffness_n_m"], case["gravity_m_s2"]

    def push(y, damping):
        return max(0.0, -stiffness * y[0] - damping * y[1]) if y[0] < 0.0 else 0.0

    def after_touch(damping):  # without gravity, as the restitution is defined
        def leaves(_t, y):
            return y[0] * stiffness + damping * y[1]
        leaves.terminal, leaves.direction = True, 1.0
        flown = solve_ivp(lambda _t, y: [y[1], push(y, damping) / mass], (0.0, 10.0), [-1e-12, -1.0], "DOP853", rtol=1e-11,
                          atol=1e-14, events=leaves, max_step=1e-3)
        return flown.y[1, -1]
    damping = brentq(lambda c: after_touch(c) - case["restitution"], 1.0, 2.0 * math.sqrt(mass * stiffness))
    times = np.arange(0.0, case["seconds"] + 1e-9, case["sample_s"])
    run = solve_ivp(lambda _t, y: [y[1], push(y, damping) / mass - g], (0.0, case["seconds"]), [case["fall_m"], -case["down_m_s"]],
                    "DOP853", rtol=1e-9, atol=1e-11, t_eval=times, max_step=1e-3)
    reference_file.write("scipy_bounce", f"SciPy {scipy.__version__}", MADE_WITH, case,
                         {"rows": np.column_stack([run.t, run.y[0]])}, "time [s], height of the lowest point [m]")


JOBS = {"joined": joined, "bounce": bounce, "control": control, "jitter": jitter, "detumble": detumble, "modes": modes, "moving_parts": moving_parts,
        "two_booms": two_booms}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
