# Wheel imbalance jitter

A reaction wheel is never perfectly balanced. As it turns, it shakes the
spacecraft at its own speed. This page tells how the app turns that
imbalance into pointing jitter, and how it puts the jitter into the
pointing error budget. Code: `engine/wheel_jitter.py` and
`engine/wheel_jitter_run.py`. Decisions: WJ-1 to WJ-14.

## The imbalance of a wheel

| Value | Unit | Where it comes from |
|---|---|---|
| Static imbalance `U_s` | kg·m | The wheel's **Static imbalance** (params `U_s`). If it is not set, the value of the Basilisk wheel model (`rw_type`). A `custom` wheel has none. |
| Dynamic imbalance `U_d` | kg·m² | The wheel's **Dynamic imbalance** (params `U_d`), with the same fallback. |
| Speed | rpm | The bias speed of the magnetic momentum management, if it is set and not zero. If not, the start speed of the wheel (`Omega`). If not, the speed is TBD. |
| Location `rWB_B` | m | The wheel's **Location** in the body frame. If it is not set, the wheel is at the body origin. |
| Harmonics | ratio, kg·m, kg·m² | Optional, params `U_harmonics`, set on the JSON page of the scenario: a list of `[h, U_s, U_d]`, a torque of the same form at `h` times the speed. `h` is more than 0 and not 1. |
| Rotor modes | Hz, - | Optional, see [Rotor modes](#rotor-modes): params `radial_mode_hz` with `radial_damping`, and `rocking_mode_hz` with `rocking_damping` and `rotor_inertia_ratio`. |

The Basilisk wheel models give these values:

| Wheel model | Momentum [N·m·s] | `U_s` [kg·m] | `U_d` [kg·m²] |
|---|---|---|---|
| Honeywell_HR16 | 100, 75, 50 | 4.8e-6, 3.8e-6, 2.8e-6 | 1.54e-6, 1.15e-6, 7.7e-7 |
| Honeywell_HR14 | 75, 50, 25 | 4.8e-6, 3.5e-6, 2.2e-6 | 1.37e-6, 9.1e-7, 4.6e-7 |
| Honeywell_HR12 | 50, 25, 12 | 4.4e-6, 2.4e-6, 1.5e-6 | 9.1e-7, 4.6e-7, 2.2e-7 |
| BCT_RWP015, NanoAvionics_RW0 | fixed | 1e-7 (Basilisk's estimate) | 1e-8 (Basilisk's estimate) |

## The model

The model is the one of Basilisk's `JitterSimple` wheel. A wheel that
turns at `Omega` [rad/s] pushes the hub with a force `U_s Omega^2`. It
also turns the hub with a torque `U_d Omega^2`. Both turn with the rotor,
across the spin axis `g`. About the centre of mass `c`, the torque is:

    T(t) = Omega^2 (U_s (r - c) x w2(t) + U_d w2(t))
    w2(t) = w2_0 cos(Omega t) + w3_0 sin(Omega t)

`r` is the position of the wheel (`rWB_B`). `w2_0` and `w3_0` are two
unit vectors across the spin axis.

## The swing of the hub

The app takes the hub as a rigid body, above the bandwidth of the
attitude loop: `I theta'' = T`. For a torque at the wheel's frequency,
the attitude swings by `theta(t) = -I^-1 T(t) / Omega^2`. The `Omega^2`
cancels. So the amplitude about body axis `k` does not depend on the
speed:

    a_k = sqrt((I^-1 u)_k^2 + (I^-1 v)_k^2)
    u = U_s (r - c) x w2_0 + U_d w2_0
    v = U_s (r - c) x w3_0 + U_d w3_0

`I` is the hub inertia (`inertia_kg_m2`). The speed gives only the
period, `60 / rpm` [s].

## With flexible solar arrays

When the spacecraft has flexible solar arrays and the wheel's speed is
known, the hub swings with the arrays' first modes (decision WJ-9). Each
array is its hinged panel, with its inertia `J_q` about the hinge line
`h`. The spring `k` and damper `c` give its first mode with the hub held.
The panels are undeflected, at their initial drive angle. At the
torque's frequency `w`, about body point B:

    [-w^2 J      -w^2 D               ] [phi]   [T]
    [-w^2 D^T     K - w^2 J_q + i w C ] [q  ] = [0]
    T = u - i v
    D_i = I_c h + m r_c x (h x s)

`J` is the inertia of the hub with the undeflected arrays, the one the
flight software uses. `D_i` couples array `i` to the hub: `I_c` is the
panel's inertia about its centre `r_c`, and `s` runs from the hinge to
the centre. The amplitude about axis `k` is `|phi_k|`.

- Far below the arrays' modes, the hub swings as the rigid spacecraft
  with its arrays.
- Near a mode of the spacecraft with its arrays, it swings more, as much
  as the damping allows. In template 27, rw-1 at 0.246 Hz (14.8 rpm)
  with a dynamic imbalance swings the hub 27 times as much as the rigid
  hub alone. A note gives the ratio.
- At the arrays' first mode with the hub held (0.2 Hz in template 27),
  the arrays hold the hub nearly still. This holds about the axis they
  bend about.
- Far above the modes, the hub swings as with each panel free on its
  hinge.

Without a speed, the frequency is not known: the swing is the rigid
hub's, and a note says so. The hub's translation is left out.

## Harmonics

A wheel's params can list harmonics as `U_harmonics` (decision WJ-10).
This is the harmonic model of wheel disturbances that test stands
measure. Each harmonic is a coefficient times the speed squared, at a
fixed ratio `h` to the speed. Its torque has the form above, with its own
`U_s` and `U_d`, at `h` times the speed.

The rigid hub swings by `|I^-1 (u_h - i v_h)| / h^2`, again whatever the
speed. With flexible
arrays, the frequency `h` times the speed sets the swing. Basilisk's
`JitterSimple` has only the fundamental, so the check run measures only
that.

## Rotor modes

A wheel's rotor sits on its bearings like a mass on a spring. It has a
radial mode, in which it moves sideways, and a rocking mode, in which it
tilts. Near one of them, a wheel frequency puts a larger force and
torque on the spacecraft than the imbalance alone (decisions WJ-11 to
WJ-14). The model follows the published rotor model of R. A. Masterson
and D. W. Miller (see [Sources](#sources)). The rotor sits on a spring and
a damper, and its mount is held fixed.

At the frequency `w` of the torque, the part of the static imbalance is
multiplied by

    G_r = (1 + 2 i z r) / (1 - r^2 + 2 i z r),   r = w / w_r

`w_r` is the radial mode (`radial_mode_hz`) and `z` its damping ratio
(`radial_damping`). The part of the dynamic imbalance is multiplied by

    G_t = (1 + 2 i z r) / (1 - r^2 + s p (Omega / w_t) r + 2 i z r),   r = w / w_t

`w_t` is the rocking mode with the wheel at rest (`rocking_mode_hz`)
and `z` its damping ratio (`rocking_damping`). `p` is the rotor's inertia
about its spin axis over its inertia across it (`rotor_inertia_ratio`,
at most 2). The term with `p` is the gyroscopic stiffening of the
spinning rotor. `s` is +1 for a forward whirl and -1 for a backward one.

- The imbalance is a forward whirl. For a flat rotor (`p` 1 or more) the
  fundamental never meets the rocking mode. For a long rotor it meets it
  at `Omega = w_t / sqrt(1 - p)`.
- The direction of a harmonic's whirl is not known. The app takes the
  larger swing of the two, which is on the safe side.
- Without a speed, the frequency is not known: the modes are left out,
  and a note says so.
- With a speed, a note gives how much the modes change the torque at the
  wheel's speed. The contributor's source names the modes.
- The mount is taken as stiff. Isolators and the wheel bracket's own
  modes are not in the model.

Assumptions:

- The attitude loop does not act at the wheel's frequency. If the wheel
  turns at less than 10 times the natural frequency of the loop,
  `sqrt(K / (4 I)) / 2 pi`, a note says so. The loop then makes the
  jitter smaller, so the value is on the safe side.
- Of the flexible parts, only the solar arrays' first modes are in the
  model. Other appendages and higher modes are not.
- Bearings, motor ripple and other sources are in the model only as
  harmonics that you give.
- The gyroscopic coupling of the wheel momentum is left out. It is small
  at the wheel's frequency.

## In the pointing budget

**Attitude › Pointing budget › Add Wheel Jitter** adds one contributor for each
wheel that has an imbalance:

| Field | Value |
|---|---|
| Name | "rw-1 imbalance jitter", and "rw-1 imbalance jitter at 2x speed" for a harmonic at 2 times the speed |
| Kind, behaviour, distribution | Performance, periodic, sinusoidal |
| Spread | `a_k` about each axis, in arcsec. A sinusoidal spread is an amplitude: its standard deviation is `a_k / sqrt(2)` |
| Period | `60 / rpm` [s], divided by `h` for a harmonic, or TBD without a speed |
| Source | The rule and the source of each input |

The budget's own rules then give each window its share of the jitter.
Wheels at the same speed are independent contributors: their phases are
not known, so they add root-sum-square.

## The check run

`spacemissionstudio wheel-jitter SCENARIO --run` measures the same
jitter in a short Basilisk run:

- The run holds the hub (mass, inertia, centre of mass) and the wheels
  as `JitterSimple`. Each wheel turns at its speed, or at the speed of
  `--speed WHEEL=RPM`. There is no gravity and no flight software.
- The step gives the fastest wheel 64 steps per period. The run lasts
  60 periods of the slowest wheel, and at least 1 s.
- The attitude is a rotation vector from the start. A least-squares fit
  of a quadratic, and a sine and a cosine at each wheel frequency, gives
  the amplitude for each frequency and axis. The quadratic takes out the
  slow drift of the body.
- `--spectrum FILE.csv` writes the amplitude spectrum of the attitude
  (Hann window), in arcsec.

For the wheels of template 12, the measured amplitudes agree with the
estimate to 1.3 % or better (`tests/test_wheel_jitter.py`).

`JitterSimple` has no rotor modes. For a wheel with rotor modes, the run
and the estimate printed beside it both leave them out, and the report
names the wheel.

## Not covered

- The jitter in a mission run. A run's step is far too long for a wheel
  at 50 Hz. Set `RWModel` to 1 (`JitterSimple`) only with a short step. It
  has no field: set it on the JSON page, in the `params` of the wheel.
- Wheel speeds that change during the mission. Give the speed for the
  case of interest with `--speed`, or edit the period in the budget.
- Microvibration isolators, and structural modes other than the solar
  arrays' first modes and the wheels' rotor modes.

## Sources

- The ideas I42-06 (imbalance jitter) and I42-38 (rotor modes) come
  from NASA's 42 spacecraft simulator. 42 is by NASA Goddard Space Flight
  Center, under the NASA Open Source Agreement 1.3. The app uses no code
  or data of 42.
- The imbalance model and the wheel values are Basilisk's `JitterSimple`
  wheel and its wheel models (AVS Lab, University of Colorado Boulder,
  ISC licence).
- The rotor modes: R. A. Masterson, "Development and validation of
  empirical and analytical reaction wheel disturbance models", S.M.
  thesis, Massachusetts Institute of Technology, 1999, hdl:1721.1/80018.
- The measured effect: R. A. Masterson, D. W. Miller and R. L. Grogan,
  "Development and validation of reaction wheel
  disturbance models: empirical model". Journal of Sound and Vibration
  249(3), 2002, pp. 575-598, doi:10.1006/jsvi.2001.3868.

The formulas on this page are written in this project's own words from
these publications.

## Disclaimer

This model is a design aid. It is not validated against a test of a real
wheel. Measured wheel data and a test of the spacecraft are the reference
for a real mission. The app comes without any warranty, as its licence
says.
