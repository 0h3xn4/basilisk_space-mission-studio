# Docking and separation

Two spacecraft can be joined at their ports for a part of the run. They
then move as one body. A payload can start on its carrier and separate
with a push. Two satellites can also meet and join during the run, and one
of them can fly to the other by itself. An arm can catch a spacecraft, move
it and let it go. This page tells how the app simulates that. Code: `engine/docking.py` and
`schema/docking.py`, and `engine/approach.py` for the guided approach.
Decisions: MB-13 to MB-18 and MB-25 to MB-33, MB-41 and MB-42. Two templates show it: 53
has a guided approach to an arm that catches, and 54 a separation.

The motion comes from Basilisk's own `constraintDynamicEffector`, set up
as Basilisk's example `scenarioConstrainedDynamics.py` sets it up. The app
adds the logic that switches it, and the rule that gives its stiffness.

## The ports

Each spacecraft has one port for a docking. You give it in the body frame
of its spacecraft.

| Value | Unit | Meaning |
|---|---|---|
| `port_1_b_m`, `port_2_b_m` | m | Where the port is. |
| `axis_1_b`, `axis_2_b` | - | The direction out of the port. |
| `up_1_b`, `up_2_b` | - | A direction across the axis. |

Joined, the two ports are at one place, the two axes point at each other,
and the two up directions agree. That gives the attitude of spacecraft 2
relative to spacecraft 1.

## How they join

**From the start of the run** (`starts_docked`). Spacecraft 1 has its own
orbit and attitude. The app puts spacecraft 2 on the port of spacecraft 1,
with the speed and the rate that a rigid pair has there. The orbit, the
attitude and the rate in the settings of spacecraft 2 do not count.

**During the run.** The ports join at the first dynamics step at which both
of these are true:

- They are not farther apart than `capture_distance_m`.
- The attitude of spacecraft 2 is not farther than `capture_angle_deg`
  from its joined attitude.

They join once. After a separation they do not join again.

A spacecraft can be in more than one docking, so a stack of satellites is
possible. One that starts joined can be spacecraft 2 only once.

## A port on an arm

Port 1 can be on a segment of an [arm or a boom](arms-and-booms.md) of
spacecraft 1 (`port_1_segment`, the name of the segment). The port then
moves with the joints. Everything else on this page stays the same: the
pair can start joined, or join during the run, also with a guided approach.

You give `port_1_b_m`, `axis_1_b` and `up_1_b` in the body frame **with
every joint at zero**, as you give the segments. The app turns them to the
place that the joints have.

**The force.** Basilisk connects the springs of the port to the segment.
They push on the joints, and the joints push on the body. The app takes the
place of the port from the state of the segment that Basilisk computes.

**The stiffness.** `frequency_hz` is the lowest frequency of the pair with
the joints held where they start. The motors of the joints give way as
well, so the real pair swings slower than that.

**The motors.** The gains of a joint are those of the arm alone
([Arms and booms](arms-and-booms.md)). With a spacecraft on its end, the
same motor moves much more mass. The arm then swings slowly and follows
its moves late. The app computes the lowest frequency of the joints alone
and with spacecraft 2. When the second is less than half of the first, the
finding `docking.soft_arm` gives both. Raise `drive_frequency_hz`, or move
the joints slower.

**The step.** A light segment between two heavy spacecraft moves fast on
the springs of the port. The app includes that motion in the longest step
that works. A smaller `damping_ratio` often permits a longer step.

**Letting go.** The arm opens at `release_at_s` and gives no push, so
`separation_speed_m_s` must be 0. Spacecraft 2 keeps the speed that the
arm gave it.

## Guided approach

With an `approach`, spacecraft 2 flies to the port of spacecraft 1 by
itself. Without one, only the orbits bring the ports together.

| Value | Unit | Meaning |
|---|---|---|
| `start_s` | s | When the approach starts, from the start of the run. |
| `standoff_m` | m | The distance in front of the port where spacecraft 2 waits. |
| `transfer_speed_m_s` | m/s | The peak of the speed on the way there. |
| `hold_s` | s | How long it waits. |
| `closing_speed_m_s` | m/s | The speed along the axis of the port. |
| `frequency_hz` | Hz | The natural frequency of the position control. |
| `max_force_n` | N | The limit of the force, the same in every direction. |
| `isp_s` | s | The specific impulse, for the propellant. |

**The path.** The app gives the way of port 2 in the frame of port 1,
which turns with spacecraft 1. It has three parts:

1. A straight way to the standoff point. The place is a polynomial of
   fifth degree in the time, so the speed starts and ends smoothly. The
   way takes longer when it needs more than half of the largest force.
2. The wait.
3. The way along the axis of the port. The speed grows smoothly to the
   closing speed and then stays, until the ports join.

**The force.** Basilisk's `inertialCartFeedback` holds the spacecraft on
the path. The app gives it the place, the speed and the full acceleration
that belong to the path in the turning frame. Its gains are those of a
critically damped spring for `frequency_hz`: `K = m ω²` and `P = 2 m ω`,
with `ω = 2π f` and the dry mass `m`. The app limits the force and applies
it at the center of mass.

**The attitude.** From `start_s` on, the flight software mode of
spacecraft 2 is replaced by its joined attitude (Basilisk's
`attTrackingError`). When the ports join, the force ends and the attitude
control of spacecraft 2 lets go. After a separation, its own mode comes
back. The approach does not start again.

**The propellant.** The velocity change is the integral of the force over
the mass. The propellant follows from it with the rocket equation. The
mass of the spacecraft does not change in the run.

The product `ω dt` of the control and the step of the flight software can
be 0.3 at most. A longer step is refused, and the finding
`docking.approach_step` names the step that works.

Let spacecraft 1 come to rest in its attitude before `start_s`. While it
turns, its port turns with it, and a path at some distance then moves
fast. The force can become too small for it. The series
`docking.<name>.approach_error` shows if the spacecraft holds the path.

## The stiffness of the port

The joined ports are held by a spring and a damper for the way between
them, and by a spring and a damper for the angle. They act on both
spacecraft with opposite signs. Basilisk integrates both together, so
the momentum of the pair stays the same.

You give the lowest natural frequency `f` of the joined pair
(`frequency_hz`) and the damping ratio `ζ` (`damping_ratio`). The app
computes the springs from them:

1. A force and a torque between the ports accelerate one port relative to
   the other by `W (f, t)`. The matrix `W` comes from the masses, the
   inertias and the places of the ports.
2. The force spring and the torque spring get the ratio that makes both
   motions alike: `3 / trace(W_force)` to `3 / trace(W_torque)`.
3. Both are scaled until the lowest frequency of the pair is `f`.
4. The damper is `2 ζ / (2π f)` times the spring.

Use the frequency of the real latch from its analysis or test. A higher
one holds the ports closer together and needs a shorter step.

The app uses the dry masses and the inertias at the start of the run. When
propellant burns off, the frequency rises a little.

## The separation

At `release_at_s`, counted from the start of the run, the springs of the
port switch off. With a `separation_speed_m_s` above 0, a push acts
between the ports along the axis of port 1. It acts for one dynamics step
with the force

    F = m_1 m_2 / (m_1 + m_2) · v / dt

`m_1` and `m_2` are the masses at that time, `v` is the speed and `dt` the
step. The centers of mass then move apart at `v`. The push acts on both
spacecraft with opposite signs. When a port is not in line with the
center of mass, the push also turns the spacecraft, as a real spring does.

## The step of the run

The joined pair moves faster than `f` in some directions. When its fastest
motion is above `5 / dt`, the run is refused. The finding
`docking.step_too_large` names the longest step that works. This is the
rule of [Arms and booms](arms-and-booms.md) (decision MB-5).

A capture or a separation happens at a dynamics step, so its time is right
to one step. The step also limits two things:

- Between two steps the ports can pass each other. The way that they move
  in one step must be shorter than the capture distance.
- For a port that is not in line with the center of mass, the push turns
  the spacecraft while it acts. With a step of 1 s in the test case, that
  gave an error of the angular momentum of 1.7 % of the turn. The error
  gets smaller with the step.

The scenario needs the mode `full_attitude` and the integrator `rkf45` or
`rkf78`. It cannot have a mission sequence, because a burn there changes
the speed of one spacecraft at once.

## Results

| Series | Unit | Meaning |
|---|---|---|
| `docking.<name>.joined` | - | 1 while the ports are joined. |
| `docking.<name>.gap` | m | The distance between the ports. |
| `docking.<name>.misalignment` | deg | The angle between the attitude of spacecraft 2 and its joined attitude. |
| `docking.<name>.force` | N | The force that the joined port carries. |
| `docking.<name>.torque` | N·m | The torque that the joined port carries. |
| `docking.<name>.approach_error` | m | How far spacecraft 2 is from its path, 0 from the capture on. |
| `docking.<name>.approach_force` | N | The force of the approach. |
| `docking.<name>.approach_delta_v` | m/s | The velocity change so far. |
| `docking.<name>.approach_propellant` | kg | The propellant so far. |

The findings `docking.late_release`, `docking.two_controls` and
`docking.dispersion_unused` name a separation after the end of the run,
two attitude controls on one joined pair, and a Monte Carlo dispersion
that has no effect. `docking.soft_arm` names an arm that is weak for the
spacecraft on it. `docking.approach_step` and `docking.late_approach` name an approach that the run refuses, and one that starts after its end.

## How it was checked

`tests/test_docking.py` has these checks:

- The springs and dampers of two bodies with their ports at the centers of
  mass are those of the hand calculation.
- A pair with ports to the side starts on its ports, whatever the orbit of
  spacecraft 2 says. It turns as one body and keeps its momentum.
- Two spacecraft that meet join at the first step in reach. They then
  swing with the frequency that is set.
- Two spacecraft that pass outside the capture distance do not join.
- After the push, the centers of mass move apart at the set speed, and the
  momentum of the pair is the same as before.
- A stack of three stays joined at both of its ports.

`tests/test_approach.py` has these checks for the guided approach:

- The path has the place and the speed of its start. Its speed never
  jumps, and it ends at the port with the closing speed.
- A point that rests in the frame of a turning port moves on a circle.
- A spacecraft of 300 kg flies 15 m to a wait point 4 m above the port,
  and closes in at 0.05 m/s. It joins with an angle below 0.1 deg.
- The force that holds it at the wait point is that of Clohessy and
  Wiltshire, `3 m n² x` for the distance `x` above the other spacecraft.
- The propellant is that of the rocket equation.

`tests/test_arm_docking.py` has these checks for a port on an arm:

- A port on two turned joints is at the place of the hand calculation.
- A load on the end of an arm makes its frequency smaller by the root of
  the ratio of the inertias.
- An arm turns a spacecraft of 150 kg by 40 deg. The joint gets to its
  target, and the momentum of the pair stays the same.
- With stiff joints, the pair moves as with the same port on the body.
- A boom that slides out catches a spacecraft and lets it go. After that
  no force acts.
- A guided approach comes in at a port that an arm has turned.

## Assumptions and limits

- Both spacecraft are rigid at the port, and the joined port is a spring,
  not a rigid part. The gap is not zero under load. A pair that turns at
  2 deg/s with a port of 0.1 Hz had a gap of up to 8 mm.
- A capture with a gap or an angle that is left pulls the ports together
  at once. The force of the port then acts a little beside the line
  between the ports, which gives a small error of the angular momentum.
  Keep the capture distance small.
- A run has no contact. Spacecraft that miss the port go through each
  other. A [contact study](contact.md) shows the touch, beside the run.
- An arm has no gripper with fingers. The segment with the port holds
  spacecraft 2 as a docking port does.
- Only spacecraft 1 can have its port on an arm.
- The motors do not learn that they carry a spacecraft. Their gains stay.
- A [contact study](contact.md) of a port on an arm takes the arm stiff, in
  its pose at the start of the run.
- The push is one short kick, one step long. Thus its force, also in
  `joint_force` of the arms that ride on a spacecraft, depends on the step. A real spring pushes over a stroke.
- The flight software does not learn that the two are joined. Its control
  gains are for its own spacecraft. Set one of the two to no attitude
  control.
- The force of the approach is ideal: any size up to its limit, in any
  direction, without a delay. There are no thrusters behind it, and no
  plume. It uses no propellant of a tank.
- The approach knows the state of both spacecraft exactly. There is no
  camera, no range sensor and no navigation error. The attitude comes from
  the navigation of the spacecraft, with its errors.
- The flight software of a spacecraft that flies a guided approach cannot
  be exported, or fly in the loop. The approach gives its attitude guidance.
- The path is a straight line. It does not go around spacecraft 1 or its
  panels. Start in front of the port, and look at the way in the 3D view.
- The path takes the turn of spacecraft 1 as steady. The error is small
  when spacecraft 1 keeps its attitude mode.
- There is no abort. A spacecraft that misses the port stays at it.
- Drag, solar pressure and shadows treat each spacecraft as if it were
  alone. They do not cover each other.
- Propellant does not flow through the port.
- A run is at most 100 days, because the time of a separation counts from
  the start of the run.

## Sources

- The spring and the damper between two spacecraft: J. Vaz Carneiro,
  A. Morell and H. Schaub, "Post-Docking Complex Spacecraft Dynamics Using
  Baumgarte Stabilization"
  ([paper](https://hanspeterschaub.info/Papers/VazCarneiro2023b.pdf)).
- The position control: Basilisk's `inertialCartFeedback`, after chapter 14
  of H. Schaub and J. L. Junkins, *Analytical Mechanics of Space Systems*
  ([book](https://doi.org/10.2514/4.105210)).
- The check of the wait point: W. H. Clohessy and R. S. Wiltshire,
  "Terminal Guidance System for Satellite Rendezvous", Journal of the
  Aerospace Sciences 27(9), 1960.
- The set-up follows Basilisk's example `scenarioConstrainedDynamics.py`,
  and for a port on an arm the guide of `constraintDynamicEffector`.
  Basilisk is by the AVS Lab, University of Colorado Boulder (ISC licence).

The formulas of the stiffness and the push are the usual ones of rigid
bodies, springs and dampers. This page is written in this project's own
words.

## Disclaimer

This model is a design aid. It is not validated against flight data or a
test of real hardware. Check the approach, the contact, the loads of the
port and the separation of a real mission with your own analysis and
tests. The app comes without any warranty, as its licence says.
