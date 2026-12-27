# B-dot detumble

A spacecraft that leaves the launcher often tumbles. Its torque rods can
take out that rate before the reaction wheels take over. This page tells
how the app does that with the B-dot law. Code: `engine/detumble.py`.
Decisions: BD-1 to BD-8.

## The settings

The spacecraft's **Detumble** section (scenario field `detumble`) holds
three values.

| Value | Unit | Meaning |
|---|---|---|
| `until_rate_deg_s` | deg/s | The body rate below which the detumble ends. |
| `hold_s` | s | How long the rate must stay below that limit. Default 60 s. |
| `gain_n_m_s` | N·m·s | The gain `k` of the law. Empty: the published gain below. |

The scenario check asks for these parts:

- at least one `magnetic_torque_rod` actuator;
- reaction wheels and a pointing `fsw_mode` to hand over to;
- no control moment gyros, and thrusters only next to wheels;
- not `spinStabilised` or `momentumBias`, which drive their own actuators
  from the start;
- Earth, Mercury or Jupiter as the central body, which have a magnetic
  field model.

## The law

The rods get the dipole

    m = -(k / |B|²) dB/dt

`B` [T] is the field in the body frame. `dB/dt` is its change since the
last flight software step, divided by the step. A body that turns sees
the field turn, and the torque `m × B` takes out the rate across the
field (Stickler and Alfriend, 1976, see [Sources](#sources)).

- The field comes from a magnetometer of its own, without noise or bias
  (decision BD-4). A sensor of the scenario with noise would make the
  difference noisy.
- Each step the body dipole is split over the rods by least squares.
- When one rod would pass its largest dipole, all rods are scaled down
  together. The direction of the dipole stays.

## The gain

Without `gain_n_m_s`, the gain is

    k = 2 n (1 + sin ξ) J_min

This is the gain of Avanzini and Giulietti, "Magnetic detumbling of a
rigid spacecraft", J. Guid. Control Dyn. 35(4), 2012.

- `n` is the mean motion of the orbit at the start.
- `ξ` is the inclination to the magnetic equator. The app takes the
  orbit's inclination to the body's equator: the tilt of the dipole is
  left out.
- `J_min` is the smallest principal moment of inertia.

## The discrete step

The law is applied once per flight software step `dt`. It turns unstable
in two cases (Yadav and Goyal, 2020):

- when `k dt / J_min` reaches 2;
- when the body turns half a turn or more in one step, so `dt` is at
  least `π / |ω|`.

Before the run, the app checks both against the start rate. Either one
gives the finding `detumble.unstable_step`.

## The hand-over

- While the detumble is active, the wheels get no motor torque. The
  flight software still runs, but its wheel command is not passed on.
- The detumble ends when the body rate stays below `until_rate_deg_s` for
  `hold_s`. It does not start again in the same run.
- After that, the wheels get the flight software's command again.
- The rods then get the dipoles of the magnetic momentum management, if
  the spacecraft has it. Without it, they rest.

A run whose detumble did not end gives the finding `detumble.not_ended`.

## Results

| Series | Unit | Meaning |
|---|---|---|
| `<name>.detumble.active` | - | 1 while the detumble runs, 0 after. |
| `<name>.detumble.body_rate` | deg/s | The body rate the detumble reads. |
| `<name>.detumble.dipole` | A·m² | The size of the body dipole the law asks for. |
| `<name>.mtb.dipole_commanded` | A·m² | Each rod's commanded dipole. |

The run journal records the gain and where it comes from.

## Assumptions and limits

- The field model is the central body's, as for the magnetometer.
- The rods act at once: no coil time constant.
- The gain stays the same for the whole detumble.
- The wheels keep their momentum while they rest: their speed relative to
  the body changes with the body rate.
- The wheels cannot help the detumble, and no thruster detumble is
  modelled.

## Sources

- The idea of a detumble before the pointing mode comes from NASA's 42
  spacecraft simulator. 42 is by NASA Goddard Space Flight Center, under
  the NASA Open Source Agreement 1.3. The app uses no code or data of 42.
- The B-dot law: A. C. Stickler and K. T. Alfriend, "Elementary magnetic
  attitude control system", Journal of Spacecraft and Rockets 13(5),
  1976, pp. 282-287, doi:10.2514/3.57089.
- The gain: G. Avanzini and F. Giulietti, "Magnetic detumbling of a rigid
  spacecraft", Journal of Guidance, Control, and Dynamics 35(4), 2012,
  pp. 1326-1334, doi:10.2514/1.53074.
- The discrete limits: J. Yadav and T. Goyal, "Investigation of
  instabilities in detumbling algorithms", IEEE Aerospace Conference,
  2020, arXiv:2009.14292.
- The magnetometer, `tamComm`, the torque rods and the field models are
  Basilisk's (AVS Lab, University of Colorado Boulder, ISC licence).

The formulas on this page are written in this project's own words from
these publications.

## Disclaimer

This model is a design aid. It is not validated against flight data or a
test of real hardware. Check the detumble time and the hand-over of a
real mission with your own analysis and tests. The app comes without any
warranty, as its licence says.
