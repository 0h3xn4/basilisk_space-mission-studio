# Flight software and navigation

This page gives the rules inside the run's flight software and
navigation filters that a scenario does not set:

- the reference attitude of the attitude timeline;
- the modules and pointing modes that you add to a spacecraft;
- the Schmitt trigger of the attitude thrusters;
- the filter of optical navigation (Basilisk's `relativeODuKF`);
- the filter of landmark navigation (the tool's own filter);
- the sensor faults that reach the flight software.

The scenario sets these values (`fsw_mode`, `control_params`,
`fsw_params`, `optical_navigation`, `landmark_navigation`):

- the control gains, the modes and the sensors;
- the camera, noise, intervals and initial uncertainty of each navigation
  chain.

The User Manual describes those settings.

**Code:** `spacemissionstudio/engine/fsw.py`,
`engine/attitude_timeline.py`, `engine/optical_navigation.py`, `engine/landmark_navigation.py`,
`engine/landmarks.py`.

## The attitude controller's gains: their units

The gains that `control_params` sets (`K`, `P`, `Ki`, `integral_limit`)
are the gains of Basilisk's `mrpFeedback`. The spacecraft's page in the
**Scenario** area shows each gain with the unit of its control law,
Basilisk's `mrpFeedback.rst`:

L_r = -K sigma - [P] delta_omega - [P][K_I] z, with
z = K integral(sigma) dt + [I_RW](delta_omega - delta_omega_0)

Here sigma (the MRP error) is dimensionless, delta_omega is in rad/s and
L_r is a torque, N·m:

| Gain | Unit shown | From the law | `mrpFeedback.h`'s comment |
|---|---|---|---|
| `K` | N·m | K sigma is a torque | `[rad/sec]` |
| `P` | N·m·s | P delta_omega is a torque | `[N*m*s]` |
| `Ki` | 1/(N·m·s²) | z is in N·m·s, so [P][K_I] z is a torque only if K_I is | `[N*m]` |
| `integral_limit` | s | it bounds each element of the integral of sigma (`mrpFeedback.rst`: "within the desired limit") | `[N*m]` |

The header's comments for `K`, `Ki` and `integralLimit` do not agree with
the law. The app follows the law. This changes no computed value:
Basilisk reads the numbers as they are.

The gain of the magnetic momentum management (`c_gain`, the module's
`cGain`) is in 1/s. The module's torque is -cGain times the momentum error
of the wheels. The app shows it as **Control gain [1/s]**. The next
section gives the module.

## The command of the magnetic torque rods

The torque rods take momentum out of the wheels all the time. Each step,
the module `rodMomentumManagement` reads the magnetic field b and the wheel
speeds Omega, and calculates the dipoles m of the rods:

(G m) x b = -c Gs Js (Omega - Omega_bias)

- G has the axes of the rods, Gs the axes of the wheels, and Js their
  inertias. c is the **Control gain [1/s]**, and Omega_bias are the
  **Wheel speed biases**.
- No rod can make a torque about the direction of the field. So the module
  takes the dipoles whose torque comes nearest to the wanted one, and of
  these the smallest.
- Then it limits each dipole to the **Max dipole** of its rod. The wheels
  compensate the torque of the rods on the body.

**Source.** The law and the names are those of Basilisk's module
`mtbMomentumManagement` (Autonomous Vehicle Systems Lab, University of
Colorado at Boulder, ISC licence). It comes from E. Hogan and H. Schaub,
"Three-Axis Attitude Control Using Redundant Reaction Wheels with
Continuous Momentum Dumping", Journal of Guidance, Control, and Dynamics
38(10), 2015. The module in the app is a changed version. Its source files
say so. Basilisk's authors did not review it.

**The difference to Basilisk's module** is only how the dipoles are
calculated (decision ROD-1). Basilisk uses an iteration (`svdcmp`). About
once in 10,000 to 30,000 steps it does not reach its result in 30 tries,
and the command of that step is wrong by up to all of it. The last bits of
the field decide which step that is, so two computers could give different
commands. The app writes the equations in two directions across the field
and solves them with a fixed number of operations. It gives the same
dipoles as Basilisk's module to 9 digits in all the other steps.

**Limits.** Use the results for design studies. They are no proof that a
real spacecraft works. The magnetic field is that of the model in the
scenario. The rods have no lag, no remanence and no effect on the
magnetometer.

**Code:** `spacemissionstudio/fsw_export/app_modules/rodMomentumManagement.c`
is the module in C. The installed app flies it, and the
[flight software export](../user-manual/flight-software-and-sil.md) writes
it into its projects. An install from source flies the same module in
Python (`engine/rod_momentum.py`). Both give the same bits
(`cpp/tests/test_native_rod_momentum.py`).

## What the gains give: frequency, damping and settling

K and P alone do not say how fast or how damped the loop is. The
spacecraft's page (**Attitude** › Control gains) and **Attitude ›
Control margins** show what they give about each body axis (42 review
I42-02, `engine.control_gains`).

Near zero error the MRP is a quarter of the rotation angle,
sigma = e tan(theta / 4). About one body axis the law above is then
I theta'' = -(K / 4) theta - P theta', a second-order loop:

- natural frequency `w_n = sqrt(K / (4 I))`, shown in Hz;
- damping ratio `zeta = P / sqrt(I K)`;
- settling time: the last time the error of the loop, released from rest,
  is above 2 % of its start;
- overshoot `exp(-pi zeta / sqrt(1 - zeta^2))` for zeta below 1, else 0.

`I` is the diagonal moment of the axis: the form's moments on the page,
and the flight software's inertia (with the arrays) on Control margins.
The products of inertia are left out. The gains are those that the
engine applies: the scenario's, else the scaled reference gains.

The read-out leaves out the actuator limits, the sampling and the
gyroscopic terms. Two warnings say when it cannot be trusted:

- the natural frequency is above a tenth of the flight software rate
  (one over the integration time step);
- the damping ratio is below 0.3.

`tests/test_control_gains_response.py` checks the closed forms and a
simulated step response: the overshoot within half a percentage point,
the settling time within 5 %.

## Gains from a bandwidth and a damping ratio

The spacecraft's page can also work K and P out from the loop that is
wanted (42 review I42-02 step 2, decision GD-1). The same small-angle
loop, solved for the gains, gives

- `K = 4 I w_n^2` [N·m],
- `P = 2 zeta I w_n` [N·m·s],

with `w_n = 2 pi f` and `f` the bandwidth (natural frequency) in Hz. K and
P are scalars, the same about every axis. So the design uses one moment
of inertia `I` of the hub's diagonal: the largest, the mean or the
smallest. The mean (trace / 3) is how the reference gains are scaled. On
the largest, every axis gets at least the bandwidth and damping asked
for, as a smaller moment gives a larger `w_n` and `zeta`. The gains keep
six significant figures.

The design uses the hub's moments, as the page's read-out does. The
flight software's inertia adds the solar arrays, so on **Attitude ›
Control margins** a spacecraft with arrays reads a little slower than the
design; the page says so.

The scenario keeps the design in the spacecraft's `control_design`
(`natural_frequency_hz`, `damping_ratio`, `inertia_axis`; schema 15) and
K and P in `control_params`. The run applies K and P; the design changes
no computed value. K or P can differ from what the design gives for the
inertia by more than 1 part in 10,000. Then the checks while editing warn
(`attitude.design_stale`), and Control margins adds a note.
`tests/test_control_design.py` checks that the gains give the design back
through the read-out.

## Control margins: gain and delay

**Attitude › Control margins** › Run the test finds the gain margin and
the delay margin of a spacecraft's attitude loop. The command
`control-margins` does the same (42 review I42-03,
`analyses.control_margins`). The method is the classic one: make the loop
worse until it goes unstable.

`engine.loop_margin` puts a gain and a delay between the controller and
the modules that read its torque (`rwMotorTorque`, `thrForceMapping` or
`extForceTorque`). The delay is whole flight software steps. With gain 1
and no delay the run is identical to the run without it. The stage is
built only for this test.

Each test run is the scenario again, shortened:

1. A baseline (gain 1, no delay) gives when the attitude error has
   settled, `t_0`, and its final level. The noise floor is three times
   that level plus 1 µrad.
2. Each run lasts `t_0` plus 12 periods of the crossover frequency. The
   spacecraft starts with an extra body rate about each axis: 1 deg
   times `w_n`. So the loop always has an error to remove.
3. The time from `t_0` to the end is cut into four windows. A stable run
   keeps its error finite. Its largest error in the last window is below
   half of the first window's, or below the floor.
4. The gain steps by 3 dB from 1 up to the largest gain (default 10).
   It then steps down to the smallest gain (default 0.25). The search
   halves the step down to 0.5 dB.
5. The delay starts at half the predicted margin and doubles while the
   loop is stable. It then bisects down to one step or 2 % of the delay.

The margins are the largest stable values. The first unstable value is
beside each. The attitude error is the principal angle of `sigma_BR`,
`4 atan |sigma_BR|`.

The prediction beside it is the small-angle continuous loop,
L(s) = (P s + K / 4) / (I s^2):

- crossover `w_c^2 = (a + sqrt(a^2 + 4 b^2)) / 2`, with
  `a = (P / I)^2` and `b = K / (4 I)`;
- phase margin `atan(4 P w_c / K)`;
- delay margin: the phase margin over `w_c`.

A rigid body under this law has no upper gain margin in continuous time.
Only the sampling, the delays and the actuator limits give it one. So
the test often reports "> 20 dB". The measured margins hold for the
whole simulation: large angles, actuator limits, the sampled loop and
the sensor noise.

`tests/test_control_margins.py` runs a fast loop (I 1 kg·m², K 1,
P 0.7, 0.1 s step). The measured delay margin (1.4 s) is within one step
of the predicted 1.47 s, and 1.5 s is unstable. On template 07 (reaction
wheels, 1 s step) the test finds 23 s. The template points its z axis at
the Sun, and the loop controls no angle about that axis. So the
prediction to compare is that of the x and y axes, 24.6 s. The 19.0 s of
the z axis, the smallest of the three, is on the safe side.

## The controller test

**Attitude › Controller test** turns the spacecraft away from its target
and measures how each controller brings it back. The command
`controller-test` does the same (`analyses.controller_test`).

The list of controllers is that of the **Controller** group on the
**Attitude** page (`schema.attitude_controllers`). The choice is kept in
the [modules](#the-modules) of the spacecraft. The standard controller
keeps none, so a scenario that has not chosen one is unchanged.

The test flies the scenario again, shortened, once for each controller:

1. A first run of two steps gives the reference attitude at the start.
2. Each run starts turned from that reference by the angle. The turn is
   about one body axis, or about all three equally. The start rate is the
   reference's own.
3. The runs have the same length. The automatic length is the turn at the
   largest rate, plus 1.5 settling times of the slowest axis.

The mission sequence, further pointing modes and the later entries of an
attitude timeline are left out: they would change the target. Everything
else is as in the scenario.

What the table shows, from the error that the controller reads at each
step (`4 atan |sigma_BR|`, the shorter way round):

- **Settling:** the last time that the error is above the limit. It is
  given only when the error stays below the limit in the last tenth of
  the run.
- **Overshoot:** how far the error passes through zero along its first
  direction, as a part of the first error.
- **Final error:** the largest error in the last tenth of the run. The
  sensors' errors are in it.
- **Peak torque, peak rate, wheel speed:** the largest of the run.
- **Delay margin:** the
  [prediction](#control-margins-gain-and-delay) from the gains alone.

A controller beside your own has its default values. So the comparison
shows how the laws behave, not which one is best. A mode that points one
axis, such as Sun pointing, does not see a turn about that axis.

`tests/test_controller_test.py` compares a fast loop (0.5 rad/s, damping
0.7) with the second-order response. The overshoot agrees within 0.01 of
the turn, and the settling time within 0.3 s. A run with the test's
recorder gives the same results as one without it, bit for bit.

Source of the steering laws: Schaub and Piggott, *Speed-constrained
three-axes attitude control using kinematic steering*, Acta Astronautica
147, 2018, doi:10.1016/j.actaastro.2018.03.022. Source of the feedback
laws: Schaub and Junkins, *Analytical Mechanics of Space Systems*,
doi:10.2514/4.105210. Basilisk's modules implement them. The test is a
simulation: it does not qualify a controller for flight
([disclaimer](../disclaimer.md)).

## A controller of your own

**Your own design** in the **Controller** group is a law whose numbers
you give, without code (decision CTL-7). The table is `design` of the
module `designedController`
(`schema.designed_controller`, `engine.designed_controller`).

The law reads three errors, all in the body frame. They are e, the
rotation vector from the target to the body (rad), w, the rate error
(rad/s), and q, the integral of e (rad·s). The law is

v = -(Kp e + Kd w + Ki q + C x + D [e, w]), and x becomes A x + B [e, w]

- **Gains for each axis** give Kp, Kd and Ki about x, y and z.
- **Gain matrix** gives [Kp, Kd] or [Kp, Kd, Ki] as full matrices.
- **State space** gives A, B, C and D, with x at zero at the start.

Then, in this order:

1. The filters, each about the axes that it names.
2. The feedforward: the gyroscopic torque `omega x (I omega + h_wheels)`
   and the torque of the target's own motion, as `mrpFeedback` has them.
   Each can be switched off. The known outside torque is taken out.
3. The largest torque about each axis.

An axis rests while its angle and its rate are both inside the deadband.
At its largest torque, an axis does not add to its integral, but lets it
go back. `mrpFeedback` uses the MRP of the error, which is the angle / 4
for small turns. So its K / 4 and P are Kp and Kd here. The two laws
differ in large turns.

The law runs once in each flight software step. The app changes filters
and continuous matrices to that step with the bilinear transform. A
filter is exact at its own frequency. A filter at or above half the rate
of the flight software is refused, and so are matrices for another step.

The law is a module in C, in the form of Basilisk's own
(`fsw_export/app_modules/designedController.c`). Basilisk itself is
unchanged. The [flight software export](../user-manual/flight-software-and-sil.md) has
the same file, and its replay gives the outputs of the run bit for bit.
Without the compiled module, a run is refused: there is no slower version
(decision NP-1).

### The calculated loop

The form, **Control margins** and its spread use a linear loop
(decision CTL-8):

- a rigid body with the full inertia matrix, whose torque is held for a
  step;
- the law with its filters, but without the limits, the deadband, the
  sensor errors and the large angles;
- each margin with the loop open about one axis and closed about the
  others.

The poles of the sampled loop decide if it is stable. The margins come
from 200 frequencies up to half the rate of the flight software. The
settling time (2 %) and the overshoot are those of a release at rest. The
spread draws each principal moment of inertia evenly within the
percentage, 100 times, always with the same draws.

For a standard controller the chart shows the loop of its gains near zero
error. An integral term and a filter of the chain are not in it.

Checks:

- With gains for 0.5 rad/s and a damping of 0.7, the crossover, the phase
  margin and the overshoot are those of the second-order loop
  (`tests/test_designed_controller.py`).
- The gain and delay margins are where the poles leave the unit circle.
- The compiled law gives the torque of the same law written out in the
  test, to 9 figures (`cpp/tests/test_native_designed_controller.py`).
- On template 07, a delay 10 % below the calculated margin of the
  smallest axis is stable in the whole simulation. One 10 % above it
  makes the spacecraft tumble.

Sources: Wie, Weiss and Arapostathis, *Quaternion feedback regulator for
spacecraft eigenaxis rotations*, JGCD 12(3), 1989 (feedback with the
gyroscopic torque taken out); Franklin, Powell and Workman, *Digital
Control of Dynamic Systems*, 3rd ed., 1998 (sampled loops, the bilinear
transform); Åström and Murray, *Feedback Systems*, 2nd ed., 2021
(margins, integral windup). A good margin here does not qualify a
controller for flight ([disclaimer](../disclaimer.md)).


## A control law in C

A firmware project with the interface `control_law` is a law that you
write (decision CTL-9). The app makes the flight software of the
spacecraft as its [export](../user-manual/flight-software-and-sil.md)
does. In the place of the controller it puts the module `userController`,
which calls your two functions. The guidance before it, a low-pass filter
after it, and the mapping to the wheels or thrusters do not change.

Your law gets, in the body frame:

| Value | Unit | What it is |
|---|---|---|
| `error_rad` | rad | The rotation vector from the target attitude to the body, the shorter way |
| `rate_error_rad_s` | rad/s | The body's rate minus the target's |
| `body_rate_rad_s`, `target_rate_rad_s` | rad/s | The two rates in the inertial frame |
| `target_acceleration_rad_s2` | rad/s² | The acceleration that keeps the body at a moving target |
| `wheel_speed_rad_s` | rad/s | Each wheel, relative to the body |
| `time_s`, `step_s` | s | The time of the run, and the step |

The inertia, and the axis, the inertia and the largest torque of each
wheel come once, at the start. The wheels are there when the
spacecraft's own flight software reads their speeds. Else `wheel_count`
is 0.

The starter is the standard law on the rotation vector, with the gyroscopic
torque and the torque for a moving target. Its gains are those of the
spacecraft's controller near zero error. So a small turn is the same, and
a large turn differs a little.

The program runs in its own process and exchanges its data with the simulation
in each step. The [SIL contract](../user-manual/flight-software-and-sil.md)
describes the exchange. The controller test builds the program for its own start
attitude and flies it as it flies the other controllers. The largest
torque in its table is that of the wheel commands. For thrusters it is
left out.

Limits:

- The app does not know your law. So it has no calculated margins, and
  **Control margins** still reads the controller of the scenario.
- The modes for spin and for momentum bias have no place for a law. A
  spacecraft with further pointing modes, comms pointing, a detumble or a
  guided approach cannot be exported, and so cannot fly a law either.
- The test is a simulation. It does not qualify a law for flight
  ([disclaimer](../disclaimer.md)).

Check: `tests/test_own_law.py` flies the starter beside the controller
that it took its gains from.

## A complete flight software in C

**Create Starter Files** on **Software › Firmware** can write a whole
attitude flight software in C (decision CFT-2,
[how to use it](../user-manual/flight-software-in-c.md)). It is plain C11
without dynamic memory. It is an example for simulation, not qualified
flight software ([disclaimer](../disclaimer.md)). A quaternion has its
vector first and its scalar last.

| Part | What it computes |
|---|---|
| Attitude filter | A multiplicative extended Kalman filter with six states: the attitude error and the gyro bias. The gyro carries the quaternion over each step with the mean of its two readings. Each star tracker reading corrects it. A reading more than 7 sigma off is refused, and after 5 of them in a row the filter starts again |
| Filter noise | `Q` from the angle random walk of the gyro and a small rate random walk; `R` from the star tracker's noise |
| Sun direction | Least squares over the Sun sensors with a reading above 0.1: (Σ **n** **n**ᵀ) **s** = Σ **n** *y* |
| Detumble | Torque rods only: the torque that is wanted is -*k* **ω**, with *k* = 2 *n* (1 + sin *i*) *J*min. The dipole is **B** × **T** / B² |
| Turn to the target | The wanted rate goes along the shortest turn: the smaller of *ω*c φ / (2 ζ) and the largest slew rate. The torque is **J** (2 ζ *ω*c (**ω**wanted - **ω**)) plus the gyroscopic torque and the torque for a moving target |
| Wheels | The pseudo-inverse of the wheel axes. Over a wheel's limit, all get smaller, so that the direction stays |
| Unloading | The rods take the momentum **h** of the wheels out with -**h** / 1000 s, as far as the field allows. The wheels take up the torque of the rods |

Here *n* is the mean motion, and *i* the inclination of the orbit to the
magnetic equator. *J*min is the smallest inertia. *ω*c is the bandwidth
of 0.05 rad/s, ζ the damping of 0.9, and φ the angle to the target.

**What the program reads.** A program that the app builds gets the
outputs of the spacecraft's sensors (decision CFT-1). They are its star
trackers, IMUs, coarse Sun sensors and magnetometers, and the position of
the navigation. The
app's own modules do not read these sensors. They read the navigation,
with its error.

So a program that estimates its attitude gives other
commands than they do, and its residuals are not errors. An exported
project has no sensors among its inputs, as before.

**In template 58,** the filter finds the gyro bias to 0.1 deg/h. The
true error between -X and the centre of the Earth stays below 0.02 deg.
In the safe mode, the cells point within 6 deg of the Sun: light from the
Earth on the Sun sensors gives this error.

Limits: one star tracker and one IMU are used, with their axes along the
body. There is no model of the Sun's or the Earth's position in the code,
so in eclipse the safe mode only keeps the body still. The rods and the
magnetometer do not disturb each other.

Sources: Markley and Crassidis, 2014 (the filter, the orbital frame, the
wheels and the unloading); Lefferts, Markley and Shuster, 1982;
Farrenkopf, 1978; Shepperd, 1978; Wie, 2008; Avanzini and Giulietti,
2012. The full references are in [Sources](../sources.md).

Check: `tests/test_flight_software_in_c.py` flies template 58 with the
files that the app writes, and compares it with the simulation's truth.

## A spacecraft's own modules and pointing modes

**Software › Modules and modes** sets the optional `flight_software`
section of a spacecraft. It adds modules of Basilisk's flight software to
the attitude chain, and further pointing modes. A spacecraft without the
section flies exactly as before.

**Code:** `spacemissionstudio/schema/flight_software.py`,
`engine/fsw_chain.py`, `engine/mode_manager.py`.

### The modules

Each module is Basilisk's own, unchanged, but for `designedController`,
which is the app's. The app connects the messages
by their type: a module reads the newest message of the type that it
needs, from the modules before it. Thus the order in the list is the
whole wiring.

- The first three modules change the reference attitude, before the app
  takes the pointing error. They need a pointing mode that writes a
  reference: `inertial3D`, `hillPoint`, `velocityPoint` or
  `attitudeTimeline`.
- The others follow the pointing error. A chain with its own controller
  replaces `mrpFeedback`, and the control gains of the spacecraft's form
  are then not used.
- A chain without a controller keeps `mrpFeedback`. A low-pass filter
  then follows it.

| Module | What it does | Values (unit, default) |
|---|---|---|
| `eulerRotation` | Turn the reference by yaw, pitch and roll, at constant angle rates | `angleSet`: yaw, pitch and roll (3-2-1) from the reference (rad, 0 0 0); `angleRates`: their rates (rad/s, 0 0 0) |
| `mrpRotation` | Turn the reference about a fixed axis, at a constant rate | `mrpSet`: start rotation from the reference (MRP) (no unit, 0 0 0); `omega_RR0_R`: rate of the turn, in the turned frame (rad/s, 0 0 0) |
| `attRefCorrection` | Point another body frame at the reference | `sigma_BcB`: that frame from the body frame (MRP) (no unit, 0 0 0) |
| `mrpPD` | Attitude controller without an integral term | `K`: attitude gain (N·m, from the inertia); `P`: rate gain (N·m·s, from the inertia); `knownTorquePntB_B`: known outside torque in the body frame (N·m, 0 0 0) |
| `mrpSteering` | Steering law: a rate command from the attitude error (MRP) | `K1`: gain on the error (rad/s, 0.05); `K3`: gain on the cube of the error (rad/s, 0.75); `omega_max`: largest rate the law asks for about an axis (rad/s, 0.0174533) |
| `prvSteering` | Steering law: a rate command along the shortest turn | `K1`: gain on the angle (1/s, 0.0125); `K3`: gain on the cube of the angle (1/s, 0.0117); `omega_max`: largest rate the law asks for about an axis (rad/s, 0.0174533) |
| `rateServoFullNonlinear` | Rate servo: a torque that follows the rate command | `P`: rate gain (N·m·s, from the inertia); `Ki`: integral gain (0 or less: off) (N·m, -1); `integralLimit`: largest integral of the rate error (rad, 0); `knownTorquePntB_B`: known outside torque in the body frame (N·m, 0 0 0) |
| `designedController` | Your own controller: a table of gains, matrices and filters | Its own form in **Attitude**, not in this list ([A controller of your own](#a-controller-of-your-own)) |
| `lowPassFilterTorqueCommand` | Low-pass filter on the torque command | `wc`: cut-off frequency (rad/s, you give it) |

"From the inertia" is the same scaling as the
[default gains](#the-attitude-controllers-gains-their-units) of
`mrpFeedback`.

The catalogue leaves out `inertial3DSpin`: it integrates its attitude
with first-order steps, and the reference drifts in a long run. It leaves
out the attitude estimators too. They need sensor chains that the app
does not build.

### A steering law and its rate servo

`mrpSteering` and `prvSteering` ask for a rate. `rateServoFullNonlinear`
turns it into a torque. Near zero error the rate is -k theta, where k is
K1 / 4 for `mrpSteering` and K1 for `prvSteering`. The feed-forward of
the law adds I k^2 theta to the torque. The loop is then

I theta'' = -P theta' - (P k - I k^2) theta

This is the loop of [`mrpFeedback`](#what-the-gains-give-frequency-damping-and-settling)
with a gain K of 4 (P k - I k^2). Control margins and the slew planner
use it.

The loop settles only for k below P / I. A faster law gets the warning
`attitude.steering_too_fast` before the run.

The slew planner also keeps to `omega_max`. It leaves out `K3`, so it
gives a longer time than the run for a large slew.

### The pointing modes

The spacecraft's own pointing mode is the mode `nominal`. It is in force
at the start. The guidance of each mode runs all the time, and the mode
manager (`ModeManager`) passes on the one in force. Thus a change of mode
changes the attitude that the controller follows, not the attitude itself.

At each step the manager looks at the changes that start from the mode in
force, or from `any`, in the order of the list. It makes the first one
whose signal has been past its value for the hold time. The signals are:

- the pointing error of the mode in force, and the body's rate;
- the fastest wheel's speed over its largest;
- the battery's charge over its capacity;
- the visible part of the Sun;
- the time in the mode, and the time since the start.

The run records `<sc>.pointing_modes.mode` (0 for `nominal`, then the
place in the list) and `<sc>.pointing_modes.pointing_error_deg`. Each
further mode in force is an event.

The reference modules act on the spacecraft's own mode only. The mode
manager is a Python module of the app. Thus a spacecraft with further
modes has no C export, and does not fly in SIL.

## The pointing error of target pointing

With `fsw_mode` `"locationPointing"`, the run records
`<sc>.target_pointing.pointing_error_deg` (decision VAL-11). It is the angle
between the body axis p (`pHat_B`) and the direction to the target:

`d = [BN] (r_T - r_S)`, `error = atan2(|d × p|, d · p)`

- r_S is the true position of the spacecraft, and [BN] is its true
  attitude. The error thus holds the error of the control and the error of
  the navigation.
- r_T is the centre of the target body, or the ground station. It comes from
  the same Basilisk message that the guidance reads.
- The direction is geometric, without the light time.
- Basilisk's recorders take the samples during the run. The app calculates
  the angle after the run, so no step of the run changes.
- The pointing budget does not measure this series. Its error is the one that
  the flight software sees
  ([Pointing errors measured from a run](reading-results.md#pointing-errors-measured-from-a-run)).

## The attitude timeline's reference

With `fsw_mode` `"attitudeTimeline"`, the tool's own module
(`AttitudeTimelineReference`) writes the reference attitude that
Basilisk's `attTrackingError` and `mrpFeedback` follow (decisions AT-1
to AT-8). Each entry gives a primary body axis p and a secondary body
axis s. Each axis has a target direction in the inertial frame, P and S.

- **The attitude** is the TRIAD solution (Shuster and Oh, 1981). p lies
  on P exactly. s lies in the plane of P and S, on the side of S. The
  formulas are below.

  ```
  t1 = p,  t2 = p x s / |p x s|,  t3 = t1 x t2   (and u1, u2, u3 from P, S)
  [RN] = [t1 t2 t3] [u1 u2 u3]^T
  ```

- **The reference rate** is a central difference of [RN] over 0.5 s on
  each side of the step. The positions move along their velocities over
  that span, and the spacecraft also takes its two-body acceleration.
  The angular acceleration is set to zero. For nadir with the orbit
  normal, the run's attitude is that of `hillPoint` to 2e-7 (MRP).
- **The events** are edges between two steps. The shadow factor goes
  below 1 or back to 1 (the rule of the Events tab). A station's
  geodetic access starts or ends. r . v turns positive (periapsis) or
  negative (apoapsis). The first step has no edge.
- **A pass event can come one step late.** The module runs before the
  access modules in the task. It reads their messages of the step
  before.
- **Parallel targets:** when |P x S| < 1e-6, the module keeps the S of
  the step before and counts the step in
  `<sc>.attitude_timeline.degenerate`.
- The schema refuses two body axes nearer than 1 deg.

## The attitude thrusters' Schmitt trigger

With thrusters for attitude control, the app maps the torque of
`mrpFeedback` to the force of each thruster (`thrForceMapping`, all three
body axes). Then Basilisk's `thrFiringSchmitt` turns each force into an
on-time for the control period:

- **A request of at least `thruster_min_fire_time_s`** (2 ms) fires as
  asked, up to the whole period.
- **A shorter request** fires for the minimum fire time or not at all:
  - **on** when it is at least `thruster_level_on` of the minimum (0.75);
  - **off** when it is at most `thruster_level_off` of the minimum (0.25);
  - **between the two**, the thruster keeps its last state.

The defaults are those of Basilisk's
`examples/scenarioAttitudeFeedback2T_TH.py` for its attitude-control
thrusters. Nobody derived them for this app's thrusters.

## Optical navigation's filter

`relativeODuKF` (Basilisk, unmodified) filters the positions that
`pixelLineConverter` gives, with two-body dynamics about the central
body. The settings of its unscented transform:

- `opnav_ukf_alpha` (0.02), the spread of the sigma points;
- `opnav_ukf_beta` (2), the weight on the prior's distribution;
- `opnav_ukf_kappa` (0), the secondary scaling;
- `opnav_ukf_noise_scale` (1), `noiseSF`, which Basilisk's header calls
  the scale factor for measurement noise.

The defaults are those of Basilisk's own `relativeODuKF` unit test and
`examples/OpNavScenarios`.

## Landmark navigation's filter

The tool's extended Kalman filter (`landmarks.LandmarkFilter`) predicts
to each image with the gravity of the shape and the spin of the body.

1. It integrates the state and its transition matrix with RK4, in steps
   no longer than `landmark_filter_max_step_s` (60 s).
2. Then it updates with the landmarks seen.

## Sensor faults in the flight software

A sun sensor and a magnetometer can have a fault (`fault_mode`). The
fault changes the sensor's reading. It also reaches the flight software
where the flight software reads the sensor (decisions SF-1 to SF-4, the
owner's choice of 2026-11-30):

- **The Sun heading from the sun sensors**
  (`fsw_params.use_css_estimation`). The estimate (`cssWlsEst`) reads
  its own copy of each sun sensor. A copy has the sensor's direction,
  field of view and noise. The copy of a sensor with a fault also has
  the same fault: the fault mode and `fault_noise_std`. It does not have
  the sensor's bias or saturation.
- **The torque rods' momentum management**
  (`magnetic_momentum_management`). It reads its own magnetometer,
  without noise or bias. This magnetometer takes the fault of the
  spacecraft's first magnetometer with a fault. It takes the fault mode,
  the axis, the stuck value and the spikes.

A copy with a fault draws from the sensor's own seed
(`engine.seeds.link_seeds`). Thus it draws the same noise and the same
random fault values as the sensor. The `random` values are the same
sample by sample, `stuck_rand` holds the same value, and the spikes come
at the same steps. The provenance gives the momentum management's
magnetometer (`<spacecraft>_desatTAM`) the sensor's seed.

A sensor without a fault does not change its copy. The other sensors
(star tracker, IMU, thermal sensor, GNSS receiver, fine sun sensor,
accelerometer) do not feed the flight software.

## GNSS receiver, fine sun sensor and accelerometer

Schema 18 adds three sensor kinds (42 review I42-07, decisions SEN-1 to
SEN-4). They are telemetry, as the other sensors are: the flight
software does not read them.

**GNSS receiver** (`gnss_receiver`, `engine.sensor_models`). A fix is
the true position and velocity in the run's inertial frame. That frame
is centred on the Earth. Each axis has a normal error of
`position_noise_m` and `velocity_noise_m_s` (1-sigma). A new fix comes
every `update_interval_s` (1 s by default) and is held in between.

- There is no fix above `max_altitude_km`, when set.
- There is no fix while the antenna (`nHat_B`, when set) points more
  than `max_zenith_angle_deg` (90 deg by default) from the local zenith.
- Without a fix the position and velocity are NaN and `valid` is 0.
- The Earth must be the central body.
- Series: `<sc>.sensor.<name>.position` [m], `.velocity` [m/s] and
  `.valid` [-].

**Fine sun sensor** (`fine_sun_sensor`, `engine.sensor_models`). It
gives two angles of the Sun in the sensor's frame:
`alpha = atan2(s . x, s . n)` and `beta = atan2(s . y, s . n)`.

- The boresight `n` is `nHat_B`. The first axis `x` is `x_axis_B` made
  perpendicular to it (unset: the body axis least along the boresight).
  The second axis `y` is the boresight crossed with the first.
- Each angle has a normal error of `noise_arcsec` and is rounded to
  `lsb_arcsec` when set.
- The reading is valid only while the Sun is inside half of `fov_deg`
  (120 deg by default) and the spacecraft is not in umbra.
- The sensor ignores the light that the planet reflects.
- Series: `<sc>.sensor.<name>` (`alpha`, `beta` [deg]) and `.valid` [-].

**Accelerometer** (`accelerometer`). It is Basilisk's `imuSensor`, of
which only the accelerometer is read. It measures the acceleration that
is not gravity (drag, thrust, solar pressure) at the body point. Its
settings are `noise_m_s2`, `bias_m_s2`, `saturation_m_s2` and
`lsb_m_s2`. Series: `<sc>.sensor.<name>.accel` [m/s^2].

Each model draws its noise from its own seed (`engine.seeds`), so the
same scenario gives the same readings.

## Star tracker blinding in the loop

SMS has no attitude filter, on purpose. Set
`navigation_error.blinded_drift_deg_h` to let blinding reach the loop
(schema 18, 42 review I42-08, decisions SEN-5 to SEN-8). The attitude
that the flight software reads then drifts while **every** star tracker
with exclusion angles is blinded. An attitude kept on gyros alone does
the same.

- `engine.blinded_navigation` sits between `simpleNav` and the flight
  software. It uses the condition of the model analyses' blinding check:
  the same exclusion angles, the bodies' angular radii, and the Sun only
  outside umbra.
- A blinded period starts when the last tracker is blinded. From then
  the attitude turns away from the truth at `blinded_drift_deg_h`. The
  axis is drawn at random (from the module's seed) at the start of the
  period. The Sun heading turns with the attitude. The body rate does
  not change, because the gyros measure it.
- When one tracker sees stars again, the added error is 0 at once
  (reacquisition).

The attitude loop then points the spacecraft by the drifted attitude, so
the true pointing error grows while the trackers are blinded. Series:
`<sc>.navigation_error.all_trackers_blinded` [-] and
`.blinding_drift` [deg]; the navigation error series include the drift.
A drift without a star tracker that can be blinded has no effect, and the
pre-run checks say so (`navigation.blinding_no_tracker`).

## Spin-stabilised and momentum-bias modes

Two `fsw_mode` values have SMS's own controllers instead of
`mrpFeedback` (schema 19, 42 review I42-09, decisions ATM-1 to ATM-4).
Their laws are textbook ones (Wertz, chapters 17 and 19; Sidi,
chapter 7). The control gains do not apply to them.

**`spinStabilised`** (`engine.attitude_modes.SpinController`). The body
spins about `spin_axis_b` at `spin_rate_rpm`. The commanded torque has
three parts:

- the spin rate error times the spin-axis inertia, over
  `spin_rate_time_constant_s`;
- the rate across the spin axis times the mean transverse inertia, over
  `nutation_time_constant_s` (nutation damping);
- the momentum's size over `precession_time_constant_s`, pushing the
  momentum toward the target: `spin_axis_target_n` or, with
  `point_spin_axis_at_sun`, the Sun.

Thrusters give the torque through `thrForceMapping`; without actuators
it is applied ideally. `max_torque_nm` limits its size. Series:
`<sc>.spin.rate` [rpm], `.axis_error` [deg] (spin axis to target) and
`.nutation` [deg] (spin axis to momentum).

**`momentumBias`** (`engine.attitude_modes.MomentumBiasController`).
One reaction wheel holds a bias momentum. Its speed `Omega` [rpm] is the
bias, and its momentum is kept on the negative orbit normal. The body
axis `nadir_axis_b` points at the central body.

- **Pitch** (about the wheel axis) is a PD loop on the wheel's motor
  torque. Its frequency is 1 / `pitch_time_constant_s`, with damping
  ratio 0.707.
- **Roll and yaw** are stiff from the bias momentum alone.
- **With magnetic torque rods,** a wanted torque turns a tilted momentum
  back (over `roll_yaw_time_constant_s`) and damps nutation (over
  `nutation_time_constant_s`). It also brings the wheel back to its bias
  speed (over `wheel_speed_time_constant_s`). The dipole is
  B x torque / |B|^2, spread over the rods by least squares. All dipoles
  are scaled down together so that none passes its largest value.

The field is the field model's at the spacecraft, with no magnetometer
error. Series: `<sc>.momentum_bias.pitch_error` and `.roll_yaw_error`
[deg], the wheel speed and, with rods, their dipoles.

Checked: on template 32 started 10 deg off in roll, the roll and yaw
error falls to 0.03 deg in 3.6 h. Pitch stays within 0.5 deg, and the
wheel returns to its bias speed (`tests/test_attitude_modes.py`).

## Control moment gyros

The actuator kind `control_moment_gyro` builds Basilisk's own chain,
unchanged (schema 19, I42-11, decisions ATM-5 to ATM-8):

1. `mrpFeedback`, as for reaction wheels, gives the wanted torque.
2. `vscmgVelocitySteering` turns it into gimbal rates and wheel
   accelerations (Schaub and Junkins, section 8.8.2). Its weights are
   the module's documented ones (`W0_s` 200, `W_g` 1, `mu` 1e-9).
3. `vscmgGimbalRateServo` (gain 1 /s) turns those into motor torques.
4. `vscmgStateEffector` integrates the balanced wheels in their gimbals.

The gimbals and the body exchange momentum quickly. The coupled mode's
frequency is about h / sqrt(J_g I_min). A run refuses a dynamics step
longer than half a radian of it (ATM-7), and the pre-run checks warn
first (`attitude.cmg_step_too_large`). At two to four radians per step
the run goes unstable, and near one radian the gimbals drift away from
their short-step path.

Series: `<sc>.cmg_gimbal_angles` [deg], `.cmg_gimbal_rates` [deg/s],
`.cmg_wheel_speeds` [rpm] and `.cmg_singularity` [-]. The last is
det(D1 D1^T) / h_bar^6, the measure that the steering law watches: it
is near 0 close to a singular gimbal set.

## Propellant slosh

Liquid that moves in a tank pushes back on the body (schema 20, I42-10,
decisions SL-1 to SL-6). A spacecraft's `slosh` list adds one equivalent
mechanical model per mode, as Basilisk's own state effectors (Abramson,
NASA SP-106; Dodge 2000):

- `spring_mass` builds `linearSpringMassDamper`. A mass moves along
  `axis_b` from its rest point `position_b_m`. Its stiffness and damping
  come from `frequency_hz` and `damping_ratio` (hub held):
  k = m (2 pi f)^2 and c = 2 zeta m (2 pi f).
- `pendulum` builds `sphericalPendulum`. A mass hangs on a rod of
  `length_m` from the tank centre `position_b_m` and rests along
  `axis_b`, the way thrust settles the liquid. Its damping is
  `damping_n_s_m`. Its frequency follows the acceleration,
  sqrt(a / L). Without thrust it has no restoring force, as liquid in
  free fall.

A spring-mass mode holds for one settling acceleration: a real slosh
frequency grows with it. The slosh mass is part of `dry_mass_kg`; the
hub gets the rest, as for flexible arrays. The flight software's inertia
counts each mass at its rest point. Slosh needs full-attitude dynamics
and an `rkf45` or `rkf78` integrator.

Series: `<sc>.slosh.<name>.displacement` [m] (spring-mass) or
`<sc>.slosh.<name>.angles` [deg] (the pendulum's two angles from rest).

## Rules and parameters

Each rule is a named parameter: `flight_software.<name>` or
`navigation.<name>`.

- `spacemissionstudio assumptions --area flight_software` (or `--area
  navigation`) lists the values in effect.
- A project configuration file changes them
  ([Change a parameter](../user-manual/project-configuration.md)).
- The run reads them when it builds each module.

| Parameter | Default | Unit | What it changes | Source |
|---|---|---|---|---|
| `flight_software.thruster_min_fire_time_s` | 0.002 | [s] | The shortest on-time the Schmitt trigger commands | Basilisk's `examples/scenarioAttitudeFeedback2T_TH.py` |
| `flight_software.thruster_level_on` | 0.75 | [-] | The share of the minimum fire time a short request needs to fire | Same example |
| `flight_software.thruster_level_off` | 0.25 | [-] | The share at or below which a short request turns the thruster off | Same example |
| `navigation.opnav_ukf_alpha` | 0.02 | [-] | The spread of `relativeODuKF`'s sigma points | Basilisk's `relativeODuKF` unit test and `examples/OpNavScenarios` |
| `navigation.opnav_ukf_beta` | 2 | [-] | The weight on the prior's distribution | Same |
| `navigation.opnav_ukf_kappa` | 0 | [-] | The secondary scaling | Same |
| `navigation.opnav_ukf_noise_scale` | 1 | [-] | `relativeODuKF`'s `noiseSF` | Basilisk's `relativeODuKF` unit test |
| `navigation.landmark_filter_max_step_s` | 60 | [s] | The longest RK4 step of the landmark filter's prediction | SpaceMissionStudio's own choice (no derivation recorded) |

**Not parameters:**

- **The `angErrThresh` of the momentum-dump mapping (3.15).** Above pi,
  it turns off the output scaling of the mapping, which momentum dumping
  needs (Basilisk's `examples/scenarioMomentumDumping.py`). It is a
  switch, not a tuning value.
- **The control axes of the thruster mapping:** all three body axes. The
  app builds one thruster cluster per spacecraft.
- **The focal length of the landmark camera (25 mm).** The app derives
  the pixel pitch from it and the field of view. Thus the pinhole model's
  ratio f / w, and every pixel, are the same for any focal length.
  Checked: `tests/test_landmarks.py::test_the_focal_length_sets_no_result`.
- **Rounding to whole pixels:** the landmark filter takes its noise as
  1/sqrt(12) px, the standard deviation of rounding. It is exact, not a
  choice.
- **The smallest variance that optical navigation writes** (1e-3 px): a
  numerical floor, because the filter takes a Cholesky factor of it.
- **Task priorities:** the two navigation chains run after the dynamics.

## Assumptions

From the [transparency audit](../transparency_audit.md), Section 2:

- **The attitude loop is closed on `simpleNav`:** truth, or truth plus
  the scenario's navigation error. The star tracker, IMU, magnetometer
  and CSS models (and the GNSS receiver, fine sun sensor and
  accelerometer) are telemetry. A program of your own can read them
  ([above](#a-complete-flight-software-in-c)). Star tracker blinding reaches the loop
  only as the drift of `navigation_error.blinded_drift_deg_h`
  ([above](#star-tracker-blinding-in-the-loop)). The exceptions are the CSS estimate when
  `fsw_params.use_css_estimation` is set, and the momentum management's
  magnetometer. Both read copies of the sensors, which take the
  sensors' faults ([above](#sensor-faults-in-the-flight-software)).
- **The inertia of the flight software is the truth's inertia:** there is
  no model uncertainty.
- **The attitude knowledge of optical navigation is perfect**, and its
  filter uses two-body dynamics.
- **Landmark navigation knows the attitude and the orientation of the
  body exactly**, and its landmark map is the camera's map.

## Checked against

- `tests/test_config.py`:
  - each parameter changes what it controls:
    - the on-times that `thrFiringSchmitt` commands for a set of requests;
    - the filter that the run builds for template 30;
    - the steps of the landmark filter;
  - each parameter at its default leaves that as it was.
- `tests/test_fsw_chain.py`: each controller settles template 07; the
  gains near zero error are those of Basilisk's modules, within 1 part in
  a million; the modes change at their times; an empty section changes no
  value.
- `tests/test_fsw_export.py`: chains with each module export, build and
  give the outputs of the run.
- `tests/test_attitude_timeline.py`: the TRIAD attitude and the rate;
  the events that start the entries; a run with nadir and the orbit
  normal flies as `hillPoint`; over one orbit, the eclipse entries
  switch where the Events tab puts the eclipse, within 2 steps.
- `tests/test_landmarks.py`: the landmark filter finds the orbit from
  landmark pixels; the focal length sets no result.
- `tests/test_optical_navigation_run.py`, `tests/test_landmark_navigation_run.py`:
  the chains in Basilisk runs.
- `tests/test_sensor_faults_in_fsw.py`: a stuck sun sensor moves the
  estimated Sun heading; a stuck magnetometer axis changes the torque
  rods' dipoles; a copy reads the same random fault values as its
  sensor; a sensor without a fault changes nothing.
