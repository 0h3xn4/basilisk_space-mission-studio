# Wheel imbalance jitter

A reaction wheel is never perfectly balanced. As it turns, it shakes the
spacecraft at its own speed. This page tells how the app turns that
imbalance into pointing jitter, and how it puts the jitter into the
pointing error budget. Code: `engine/wheel_jitter.py` and
`engine/wheel_jitter_run.py`. Decisions: WJ-1 to WJ-8.

## The imbalance of a wheel

| Value | Unit | Where it comes from |
|---|---|---|
| Static imbalance `U_s` | kg·m | The wheel's **Static imbalance** (params `U_s`). If it is not set, the value of the Basilisk wheel model (`rw_type`). A `custom` wheel has none. |
| Dynamic imbalance `U_d` | kg·m² | The wheel's **Dynamic imbalance** (params `U_d`), with the same fallback. |
| Speed | rpm | The bias speed of the magnetic momentum management, if it is set and not zero. If not, the start speed of the wheel (`Omega`). If not, the speed is TBD. |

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

Assumptions:

- The attitude loop does not act at the wheel's frequency. If the wheel
  turns at less than 10 times the natural frequency of the loop,
  `sqrt(K / (4 I)) / 2 pi`, a note says so. The loop then makes the
  jitter smaller, so the value is on the safe side.
- The hub is rigid. Solar arrays and other flexible parts are left out.
  Above the first mode of a part, the hub alone swings more. Near that
  mode, the real jitter can be larger.
- Only the first harmonic (once per turn) is in the model, as in
  `JitterSimple`. Bearings, motor ripple and other sources are not.
- The gyroscopic coupling of the wheel momentum is left out. It is small
  at the wheel's frequency.

## In the pointing budget

**Attitude › Pointing budget › Add Wheel Jitter** adds one contributor for each
wheel that has an imbalance:

| Field | Value |
|---|---|
| Name | "rw-1 imbalance jitter" |
| Kind, behaviour, distribution | Performance, periodic, sinusoidal |
| Spread | `a_k` about each axis, in arcsec. A sinusoidal spread is an amplitude: its standard deviation is `a_k / sqrt(2)` |
| Period | `60 / rpm` [s], or TBD without a speed |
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

## Not covered

- The jitter in a mission run. A run's step is far too long for a wheel
  at 50 Hz. Set `RWModel` to 1 (`JitterSimple`) only with a short step.
- Wheel speeds that change during the mission. Give the speed for the
  case of interest with `--speed`, or edit the period in the budget.
- Microvibration isolators and structural modes.
