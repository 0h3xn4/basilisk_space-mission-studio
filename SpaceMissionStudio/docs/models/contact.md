# Contact studies

A contact study shows how two spacecraft touch at their ports, or how one
spacecraft touches flat ground. It gives the force, the rebound, and
whether the ports join. This page tells what a study simulates and what it
leaves out. Code: `engine/contact.py`, `analyses/contact_study.py` and
`schema/contact.py`. Decisions: MB-19 to MB-24. Template 54 has a
study.

The motion and the contact come from Basilisk's `MJScene`, which uses the
MuJoCo library. The set-up follows two examples of Basilisk's developers:
`scenarioSimpleDocking.py` and `scenarioAsteroidLanding.py`.

## What a study leaves out

A study is not a full run. It is a short simulation beside the run, with
its own start, and it changes nothing in the run. These things are not in
it:

- **Devices:** reaction wheels, control moment gyros, thrusters and
  magnetic rods. Nothing controls the attitude.
- **Moving parts:** arms, booms, drives and panels that bend. Each
  spacecraft is one rigid body.
- **Propellant:** the mass is the dry mass, and nothing sloshes.
- **Flight software and sensors.**
- **The orbit:** there is no drag, no solar pressure and no gravity of a
  planet along the orbit. Two spacecraft move freely about their common
  center of mass. That is a good picture for some minutes, not for an
  orbit.
- **Hollow shapes:** each part of the 3D model is its convex hull. A ring
  or a cone that is open is filled. A probe cannot go into a hole.

For the motion before and after the touch with all devices, use a run
with a docking ([Docking and separation](docking-and-separation.md)).

## The start of a study

**At the ports of a docking.** The study takes the two spacecraft and
their ports from the docking. You give the state of port 2 as seen from
port 1:

| Value | Unit | Meaning |
|---|---|---|
| `distance_m` | m | The distance along the axis of port 1. |
| `offset_m` | m | The offset along the up direction of port 1, and along the axis crossed with it. |
| `closing_speed_m_s` | m/s | The speed against the axis of port 1. |
| `lateral_speed_m_s` | m/s | The speed in the two directions of the offset. |
| `tilt_deg` | deg | The turn from the joined attitude, about the axis, the up direction and the third one. |
| `rate_deg_s` | deg/s | The rate of spacecraft 2 about the same three. |

**Over flat ground.** One spacecraft comes down with the side `down_b` to
the ground. `distance_m` is then the clearance of its lowest point. The
ground has a slope, and the gravity is constant.

`parts_1` and `parts_2` name the parts of the 3D models that can touch.
With an empty list, all parts can. Name the port and the parts near it
when only they matter. The study is then also faster.

## The contact

Two shapes that overlap push each other apart with a spring and a damper.
You give the stiffness `K` of the two bodies against each other and the
restitution `e`. The restitution is the part of the closing speed that a
central touch gives back. With the mass `m`, the app computes:

    ω = √(K / m)
    k = ω²
    b = 2 ζ ω

`m` is the reduced mass `m_1 m_2 / (m_1 + m_2)`, or the mass of the
spacecraft over ground. MuJoCo then holds the overlap `r` with the
acceleration `-(k r + b r')`. The damping ratio `ζ` is the one that gives
`e` back. The spring and the damper push but never pull, so the touch ends
when the force is zero. The formula for `e` of such a contact is from
Schwager and Pöschel:

    e = exp(-ζ / s · (π - atan2(2 ζ s, 1 - 2 ζ²))),  s = √(1 - ζ²)

A touch off the center of mass has a smaller effective mass. MuJoCo scales
the force with it, so the frequency `ω` stays the same.

The friction is Coulomb's, with one coefficient.

## The latch

With `latch` on, the ports join at the first step within the capture
distance and the capture angle of the docking. From then on a second scene
runs. It starts from the last state, holds the two ports together with the
frequency and the damping of the docking, and has no contact. Basilisk's
example does the same.

The contact must be off then. In a trial with both, the two constraints
worked against each other, and a tilted box went from 0.14 J to 3.4 J.

A real port has a stop. The latch of a study has none, so a soft one lets
the ports swing through each other. The study then gives a note.

## The step

Basilisk's fixed-step integrator RK4 runs with `0.04 / ω`, and at most
2 ms. An integrator that chooses its own step can step over a short touch
and add energy. A study has at most 2 million steps. One of 30 s between
two detailed satellites takes some seconds.

## Results

| Value | Unit | Meaning |
|---|---|---|
| First touch | s | When the first force between the shapes acts. |
| Touches | - | How many times the shapes met. |
| Largest contact force | N | The largest force between the shapes. |
| Contact impulse | N·s | The size of that force, summed over the time. |
| Ports joined | s | When the latch caught. |
| Largest force of the latch | N | The largest force that holds the ports after that. |

The page also draws the force, the distance, the speed, the misalignment
and the rate over the time. **Save CSV...** writes every step.

The force is the mass times the change of the speed in a step, without the
weight. It is thus the mean over the step.

## How it was checked

`tests/test_contact.py` has these checks:

- Two boxes that meet face to face touch at the time of the hand
  calculation. The speed that they have after it is the one of `e` within
  0.5 %, and the largest force is the one of the spring and the damper
  within 3 %.
- A touch to the side with friction keeps the momentum and the angular
  momentum of the pair.
- The ports join within the capture distance, and the pair then moves as
  one body.
- A box falls half a metre in the time that the hand calculation gives,
  and then carries its weight.
- On a slope of 20° a box slides as far as the hand calculation says. With
  more friction than the slope, it stays.
- Two detailed satellites with more than 100 parts each run through.

## Assumptions and limits

- The stiffness and the restitution are the ones that you type. The app
  does not compute them from a material or a shape. Take them from a test
  or an analysis of the port.
- The largest force goes with the root of the stiffness. A guess of the
  stiffness gives only a guess of the force.
- Four corners that touch together push together. The number of points does
  not change the force, but a point beside the center of mass turns the
  body.
- The latch pulls at both ports. When they are beside each other at the
  capture, that changes the angular momentum of the pair by the force
  times the gap. Keep the capture distance small.
- The ground is flat, hard and does not give way like sand.
- A structure does not bend or break.

## Sources

- The contact, the friction and the solver: the MuJoCo library, by Google
  DeepMind and its contributors, Apache-2.0
  ([source](https://github.com/google-deepmind/mujoco)); E. Todorov,
  T. Erez and Y. Tassa, "MuJoCo: A physics engine for model-based
  control", IROS 2012
  ([paper](https://ieeexplore.ieee.org/document/6386109)).
- `MJScene` and the two examples: Basilisk, by the AVS Lab, University of
  Colorado Boulder (ISC licence).
- The restitution of a spring and a damper that only push: T. Schwager and
  T. Pöschel, "Coefficient of restitution and linear-dashpot model
  revisited", Granular Matter 9, 2007
  ([paper](https://arxiv.org/abs/cond-mat/0701278)).

This page is written in this project's own words.

## Disclaimer

A contact study is a design aid. It is not validated against flight data
or a test of real hardware. Do not use it alone to decide on a docking, a
capture or a landing. Check the loads, the capture and the rebound of a
real mission with your own analysis and tests. The app comes without any
warranty, as its licence says.
