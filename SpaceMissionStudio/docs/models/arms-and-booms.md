# Arms and booms

A spacecraft can carry segments that move during the run: a robotic arm
that turns at its joints, a boom that slides out, or a folded solar array
that opens. Their mass moves with them, so each move turns and shifts the body. This page tells how
the app simulates that. Code: `engine/arms.py` and `schema/arms.py`,
and `engine/joint_loads.py` for the loads in the joints.
Decisions: MB-1 to MB-12. Two templates show it: 53 has a robotic arm and
a telescopic boom, and 54 a folded solar array.

The app does not add equations of its own here. The motion comes from
Basilisk's own multi-body parts, set up as Basilisk's examples set them
up.

| What | Basilisk's module |
|---|---|
| A chain of hinged segments | `spinningBodyNDOFStateEffector` |
| A chain of sliding segments | `linearTranslationNDOFStateEffector` |
| The planned motion of a hinge | `prescribedRotation1DOF` |
| The planned motion of a slider | `prescribedLinearTranslation` |
| A joint held for its release | the `motorLockInMsg` of the two chains |
| Solar cells on a segment | `simpleSolarPanel` |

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

## Deployment: springs, latches and solar cells

A folded solar array is a chain of hinged segments. Three groups of
values make it open as real ones do.

**What moves the joint (`drive`).** A `motor` follows the plan, as above.
A `spring` is a spring hinge. The joint is locked until its move starts.
Then the spring and the damper, with `drive_frequency_hz` and
`drive_damping_ratio`, pull it to the angle of the move. The largest rate
and acceleration do not count.

**The latch (`latch_frequency_hz`).** Above 0, the joint latches when it
first comes within 0.05 deg or 0.5 mm of its target, or goes past it.
From then on it has the spring and the damper of the latch:

    k = J (2π f_latch)²        c = 2 ζ_latch J (2π f_latch)

The latch holds the joint at the angle that it has at that time. Thus the
latch adds no energy, and the joint is at most one step's motion from its
target. The latch pushes on both sides of the joint, so the angular
momentum does not change. The body feels the shock, and the open array
then swings. Use the frequency of the open structure from its analysis or
test. A chain of more than one joint swings more slowly than that,
because each joint gives way.

A joint that latches, or that a spring opens, moves once. It is locked
until its move.

**Solar cells (`cell_area_m2`).** With a power system, a segment with
cells is a solar panel. It faces `cell_normal_b`, given with every joint
at zero, and turns with the segment. Its power is

    P = S A η cos θ

`S` is the sunlight at that place, with the eclipse, `A` the area, `η` the
`panel_efficiency` of the power system and `θ` the angle to the Sun. It is
0 when the Sun is behind the cells. With `cells_covered_until_move` the
cells make no power before the segment's first move, as for a panel that
is folded against another one.

| Value | Default | Meaning |
|---|---|---|
| `drive` | `motor` | `motor` or `spring`. |
| `latch_frequency_hz` | 0 Hz | How stiff the latched joint is. 0: it does not latch. |
| `latch_damping_ratio` | 0.02 | The damping of the latched joint. |
| `cell_area_m2` | 0 m² | The area of the solar cells. |
| `cell_normal_b` | +z | The direction that the cells face. |
| `cells_covered_until_move` | no | The cells are dark before the first move. |

## The step of the run

The motor gets its command once per dynamics step. Two checks use that
step, `dt`:

- `f dt` above 0.1 gives the finding `arms.coarse_step`. The joint then
  follows its command in jumps, so the rate and the torque swing.
- When the fastest motion of the joints is above `5 / dt`, the run is
  refused (`arms.step_too_large`). The app computes that motion for the
  free body at the start pose. The message names the longest step that
  works. In test runs, `rkf78` was right up to `6 / dt` and stopped from
  `8 / dt` on (decision MB-5). Latched joints count at the end of their
  moves.

The scenario needs the integrator `rkf45` or `rkf78`. A release or a
latch happens at a dynamics step, so its time is right to one step. The
finding `arms.late_move` names a move that ends after the run.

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

Each joint has five series, and up to two more.

| Series | Unit | Meaning |
|---|---|---|
| `<name>.hinged.<segment>.angle` | deg | The angle, and its command. |
| `<name>.hinged.<segment>.rate` | deg/s | The rate. |
| `<name>.hinged.<segment>.motor_torque` | N·m | The torque of the motor on the joint. |
| `<name>.hinged.<segment>.hold` | - | 1 while the joint is held for its move, and 1 when it has latched. Only for a joint that latches or that a spring opens. |
| `<name>.hinged.<segment>.power` | W | The power of the segment's solar cells. Only with cells and a power system. |
| `<name>.sliding.<segment>.extension` | m | The extension, and its command. |
| `<name>.sliding.<segment>.speed` | m/s | The speed. |
| `<name>.sliding.<segment>.motor_force` | N | The force of the motor on the joint. |

| `<name>.<kind>.<segment>.joint_force` | N | The force in the joint, on the outer part. `<kind>` is `hinged` or `sliding`. |
| `<name>.<kind>.<segment>.joint_torque` | N·m | The torque in the joint, on the outer part. |

A sliding segment has `hold` and `power` too. The torque or the force is
that of the motor or the spring, and that of the latch once the joint has
latched. While the joint is held, the lock carries the load, which only
the loads in the joint show.

## The loads in a joint

The motor holds one axis. The bearing and the structure of the joint carry
the rest. `joint_force` and `joint_torque` give all of it, as three
components in the axes of the segment. Those axes are the body axes, turned
with the joints.

The app computes the loads from the motion. Over one dynamics step `dt`,
a segment of the mass `m` and the inertia `I` got

    F = m (Δv - g dt) / dt    and    T = Δ(I ω) / dt

`Δv` is the change of its speed, `g` the gravity and `ω` its turn rate.
The load of a joint is the sum over all segments outward of it, with the
lever arms at the middle of the step. A spacecraft that the arm holds adds
the load of its port ([Docking and separation](docking-and-separation.md)).

- The torque is about the joint of a hinged segment. A sliding segment
  gives no point for its joint, so its torque is about its center of mass.
- Each value is the mean over the last dynamics step before its time. The
  first value is that of the first step.
- The values are at the record interval. A short peak between two records
  is not in them. Set a shorter interval to see a latch or a capture.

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
- A folded array of three panels opens on spring hinges and latches, next
  to a boom that latches. The same sum stays the same to one part in a
  million through the releases and the latches.
- A segment latches in motion. It then swings with the period and the
  size that the hand calculation gives, to one percent.
- The cells of a folded array make no power before the move. Open and
  flat, the three panels make the same power, to 5 percent.

`tests/test_joint_loads.py` has these checks of the loads:

- Two segments and a port agree with the hand calculation.
- A body that turns pulls its segment with the force `m ω² r`.
- About its axis, a joint carries what its motor gives, within 2 %. The
  difference gets four times smaller with half the step.
- The force in an arm that moves a spacecraft is the change of the momentum
  of all that is outward of the joint.

## In the 3D View

**Results › 3D View** and a live run draw each segment where its joints
put it. The angles and extensions are those of the run.

- **With the parts of the 3D model:** give the model a joint with the
  name of the segment, and let it carry the parts of the segment. Place
  the parts as they are with every joint at zero, and keep the joint of
  the model at 0°. A part that the joints of several segments carry goes
  with the outermost one.
- **Without them:** the view draws the segment as a grey box. It is the
  box of even density that has the mass and the inertia of the segment.
  A segment without mass has no box.

For a boom, use such a joint too. The view takes only the name and the
parts from it, and the direction from the segment.

This is a drawing and changes no result. The view keeps up to 1,500
frames of a run, so a fast move in a long run shows in steps.

## Assumptions and limits

- A segment is rigid, so the loads have no bending of it and no local
  stress. A joint has no friction, no play and no end stops.
- Drag, solar pressure and shadows do not see the segments. They use the
  body's areas or facets.
- Gravity gradient torque does not see the segments. The loads of the
  joints have no drag, no solar pressure and no gravity gradient.
- Segments do not shade each other's cells or the body's. The segments
  carry no instruments.
- A spring hinge has a torque that goes to zero at the target, and a
  viscous damper. Real hinges can have a torque that stays, friction and
  cables that push back.
- The flight software does not learn that the array has opened.
- **Results › 3D View** moves the segments ([In the 3D View](#in-the-3d-view)).
  The thermal view and the model editor show the body as it is built.
- A run is at most 100 days, because the times of the moves count from the
  start of the run.
- An arm can catch and carry another spacecraft. Set its port on a segment:
  see [Docking and separation](docking-and-separation.md).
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
- The set-up follows Basilisk's examples `scenarioRoboticArm.py`,
  `scenarioExtendingBoom.py` and, for the solar cells on a panel that
  opens, `scenarioDeployingPanel.py`. Basilisk is by the AVS Lab, University of
  Colorado Boulder (ISC licence).

- The loads from the motion, summed from the outside inward: J. Y. S. Luh,
  M. W. Walker and R. P. C. Paul, "On-Line Computational Scheme for
  Mechanical Manipulators", Journal of Dynamic Systems, Measurement, and
  Control 102(2), 1980.

The formulas of the motor are the usual ones of a spring, a mass and a
damper. This page is written in this project's own words.

## Disclaimer

This model is a design aid. It is not validated against flight data or a
test of real hardware. Check the reaction on the body, the loads of the
joints, the latch-up shock and the clearances of a real mission with your
own analysis and tests. The app comes without any warranty, as its licence says.
