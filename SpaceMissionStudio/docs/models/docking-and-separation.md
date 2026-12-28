# Docking and separation

Two spacecraft can be joined at their ports for a part of the run. They
then move as one body. A payload can start on its carrier and separate
with a push. Two satellites can also meet and join during the run. This
page tells how the app simulates that. Code: `engine/docking.py` and
`schema/docking.py`. Decisions: MB-13 to MB-18.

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

The findings `docking.late_release`, `docking.two_controls` and
`docking.dispersion_unused` name a separation after the end of the run,
two attitude controls on one joined pair, and a Monte Carlo dispersion
that has no effect.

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
- The push is one short kick. A real spring pushes over a stroke.
- The flight software does not learn that the two are joined. Its control
  gains are for its own spacecraft. Set one of the two to no attitude
  control.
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
- The set-up follows Basilisk's example `scenarioConstrainedDynamics.py`.
  Basilisk is by the AVS Lab, University of Colorado Boulder (ISC licence).

The formulas of the stiffness and the push are the usual ones of rigid
bodies, springs and dampers. This page is written in this project's own
words.

## Disclaimer

This model is a design aid. It is not validated against flight data or a
test of real hardware. Check the approach, the contact, the loads of the
port and the separation of a real mission with your own analysis and
tests. The app comes without any warranty, as its licence says.
