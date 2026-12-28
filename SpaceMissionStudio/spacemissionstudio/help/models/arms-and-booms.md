# Arms and booms

A spacecraft can carry segments that move during the run: a robotic arm
that turns at its joints, or a boom that slides out. Their mass moves
with them, so each move turns and shifts the body. This page tells how
the app simulates that. Code: `engine/arms.py` and `schema/arms.py`.
Decisions: MB-1 to MB-8.

The app does not add equations of its own here. The motion comes from
Basilisk's own multi-body parts, set up as Basilisk's examples set them
up.

| What | Basilisk's module |
|---|---|
| A chain of hinged segments | `spinningBodyNDOFStateEffector` |
| A chain of sliding segments | `linearTranslationNDOFStateEffector` |
| The planned motion of a hinge | `prescribedRotation1DOF` |
| The planned motion of a slider | `prescribedLinearTranslation` |

## One pose describes the segments

You give every position and direction in the body frame, **with every
joint at zero**. Think of one drawing of the arm in one pose. The joints
move it from there.

| Value | Unit | Meaning |
|---|---|---|
| `name` | - | The segment's name. |
| `attached_to` | - | The segment that carries it. Empty: the body. |
| `mass_kg` | kg | Its mass, a part of the dry mass. |
| `joint_position_b_m` | m | A point on the hinge line (hinged segments only). |
| `joint_axis_b` | - | The direction of the hinge line (right-hand turn), or the direction of the slide. |
| `center_of_mass_b_m` | m | The segment's center of mass. |
| `inertia_kg_m2` | kg·m² | Its inertia about its center of mass, along the body axes. |
| `initial_angle_deg`, `initial_extension_m` | deg, m | The joint at the start of the run. |

A segment without mass is only a joint. For example, a shoulder that
turns about two axes is a segment without mass and a segment with mass,
both at the same place.

**Chains.** A segment carries one other segment at most. A chain has
hinged segments only or sliding segments only. A spacecraft can have many
chains, each on its body. These limits come from Basilisk's modules.

## The moves

`moves` is the plan of a joint: a list of start times [s] with the angle
[deg] or the extension [m] to go to.

Each move starts and ends at rest. The joint speeds up at its largest
acceleration `a`. It keeps its largest rate `w`, and slows down at `a`. A
move over the distance `d` takes

    t = d / w + w / a          when d > w² / a
    t = 2 √(d / a)             when it never reaches the rate

The next move must start after that. The scenario check refuses a move
that starts too early, and names the time from which it can start.

## The motor

A joint follows its plan through a spring and a damper, as in Basilisk's
examples. The torque [N·m] or the force [N] of the motor is

    u = k (q_ref - q) + c (q_ref' - q')

You give the frequency `f` and the damping ratio `ζ` of that motion. The
app computes

    k = J (2π f)²        c = 2 ζ J (2π f)

`J` is the inertia, about the hinge line, of all that the joint carries.
For a slider, `J` is the mass that it carries. Every joint is at zero and
the body is held for this. On the free body the motion is a little
faster, because the body gives way.

| Value | Default | Meaning |
|---|---|---|
| `drive_frequency_hz` | 0.1 Hz | How stiffly the motor holds the joint. |
| `drive_damping_ratio` | 1 | 1: no overshoot of its own. |

## The step of the run

The motor gets its command once per dynamics step. Two checks use that
step, `dt`:

- `f dt` above 0.1 gives the finding `arms.coarse_step`. The joint then
  follows its command in jumps, so the rate and the torque swing.
- When the fastest motion of the joints is above `5 / dt`, the run is
  refused (`arms.step_too_large`). The app computes that motion for the
  free body at the start pose. The message names the longest step that
  works. In test runs, `rkf78` was right up to `6 / dt` and stopped from
  `8 / dt` on (decision MB-5).

The scenario needs the integrator `rkf45` or `rkf78`. The finding
`arms.late_move` names a move that ends after the run.

## The body and the flight software

- The body gets the dry mass less the mass of the segments, as for
  flexible solar arrays. `inertia_kg_m2` of the spacecraft is the body's
  own, without the segments.
- The flight software gets one inertia: the body and each segment where it
  is at the start of the run. It does not know that the arm moves. A
  pointing law sees the reaction as a disturbance.
- With a 3D model, **Apply** adds the mass of the segments to the mass of
  the model. Thus do not count a part of the model that draws a segment.

## Results

Each joint has three series.

| Series | Unit | Meaning |
|---|---|---|
| `<name>.hinged.<segment>.angle` | deg | The angle, and its command. |
| `<name>.hinged.<segment>.rate` | deg/s | The rate. |
| `<name>.hinged.<segment>.motor_torque` | N·m | The torque of the motor on the joint. |
| `<name>.sliding.<segment>.extension` | m | The extension, and its command. |
| `<name>.sliding.<segment>.speed` | m/s | The speed. |
| `<name>.sliding.<segment>.motor_force` | N | The force of the motor on the joint. |

## How it was checked

`tests/test_arms.py` has these checks, all in free space:

- A segment turns about the body's center of mass. The body turns the
  other way by `J / (J + I)` of the angle, as the hand calculation gives.
- A mast slides through the center of mass. The body moves back by
  `m / (m + M)` of the extension.
- An arm with three joints and a boom with two move on a turning body.
  The angular momentum is summed part by part from the recorded motion,
  without Basilisk's equations. It stays the same to one part in a
  million. The common center of mass stays within a micrometre.

## Assumptions and limits

- A segment is rigid. A joint has no friction, no play and no end stops.
- Drag, solar pressure and shadows do not see the segments. They use the
  body's areas or facets.
- Gravity gradient torque does not see the segments.
- The segments carry no solar cells and no instruments.
- The 3D views do not move the segments yet.
- A run is at most 100 days, because the times of the moves count from the
  start of the run.
- Segments do not touch each other or the body. Nothing stops an arm that
  is told to move through the body.

## Sources

- The hinged chain: J. Vaz Carneiro, C. Allard and H. Schaub, "Effector
  Dynamics For Sequentially Rotating Rigid Body Spacecraft Components",
  AAS Astrodynamics Specialist Conference, Big Sky, MT, 2023
  ([paper](https://hanspeterschaub.info/Papers/VazCarneiro2023a.pdf)).
- The sliding chain: P. Johnson and J. Vaz Carneiro, "Backsubstitution
  Method For Spacecraft With Generally Translating Appendages", AAS
  Astrodynamics Specialist Conference, Broomfield, CO, 2024
  ([paper](https://hanspeterschaub.info/Papers/VazCarneiro2024b.pdf)).
- The set-up follows Basilisk's examples `scenarioRoboticArm.py` and
  `scenarioExtendingBoom.py`. Basilisk is by the AVS Lab, University of
  Colorado Boulder (ISC licence).

The formulas of the motor are the usual ones of a spring, a mass and a
damper. This page is written in this project's own words.

## Disclaimer

This model is a design aid. It is not validated against flight data or a
test of real hardware. Check the reaction on the body, the loads of the
joints and the clearances of a real mission with your own analysis and
tests. The app comes without any warranty, as its licence says.
