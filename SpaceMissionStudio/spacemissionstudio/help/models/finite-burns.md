# Finite burns and stop events

This page tells how the [Mission Sequence](../user-manual/mission-sequence.md)
flies a burn with thrust over time, and how it finds the event at which a
`propagate` step stops.
Code: `engine/finite_burn.py`, `engine/finite_burn_controller.py`,
`engine/stop_events.py`. Decisions: FB-1 to FB-8, SE-1 to SE-6.

## The burn

An impulsive burn changes the velocity at once. A finite burn pushes with
a constant thrust `F` at a constant specific impulse `Isp`, and the orbit
goes on meanwhile. With the mass `m0` at the start, standard gravity `g0`
and the delta-V `ΔV`:

- the propellant is `m0 (1 - exp(-ΔV / (g0 Isp)))`;
- the flow is `F / (g0 Isp)`, so the burn lasts the propellant over the
  flow.

With a **Burn time**, the app takes the delta-V that this time gives, and
the three components give only the direction. The delta-V is the one that
the engine gives. The change of the speed is different, because the
gravity works at the same time.

The mass is that of the whole spacecraft at the start of the burn. The
propellant leaves it at each step. A burn may use at most 95 percent of
the mass.

## The direction

- **The planned point** is where the step before the burn ends, or the
  middle of a centered burn.
- **Inertial steering** keeps the direction that the frame has at the
  planned point.
- **Frame steering** turns the thrust with the frame (VNB or RTN) during
  the burn, so that a burn along the velocity stays along it.

A **centered** burn starts half its burn time early. The `propagate` before
it stops at that earlier time. For an event, the app looks half the burn
time ahead on the two-body orbit at each step. The time of a pass or an
eclipse is known only when it comes, so a centered burn cannot follow
these.

## The gravity loss

A finite burn gives less energy than an instant burn of the same delta-V.
A part of it works at a lower speed, or at an angle to the velocity. The
gravity loss is the delta-V of the burn less that of the instant burn at
the planned point that gives the orbit the same energy. The app flies both
in two-body gravity, so the number has no perturbations in it.

For a thrust with a fixed direction on a circular orbit, centered, the loss
is about `(ω T)² / 24` of the delta-V. Here `ω` is the angular rate of the
orbit and `T` the burn time. A burn across the velocity hardly changes the
energy, so it has no such number.

## In the simulation

The app sets a force on Basilisk's `extForceTorque` at each dynamics step.
Basilisk integrates it with the gravity and all other forces.

- **The force of a step** is the one that gives exactly the delta-V of the
  rocket equation in that step. Basilisk holds the mass during a step, so
  the force has the factor of the mean mass.
- **The last step** has only what is left of the burn. The delta-V and the
  propellant thus do not depend on the step.
- **The direction** is that at the middle of the step.
- **Errors of a Monte Carlo batch** (`burn_magnitude_error`,
  `burn_direction_error`) change the delta-V. The thrust stays, so the
  burn time changes.

The run records `finite_burn.burn_on`, `thrust`, `delta_v`,
`propellant_used` and `gravity_loss` of each spacecraft with a finite burn.
**Results › Events** lists each burn.

## The events

The app looks at the state of the spacecraft at each dynamics step. The run
stops at the first step after the event.

| Event | When |
|---|---|
| `periapsis`, `apoapsis` | The radial velocity changes its sign |
| `ascending_node`, `descending_node` | The spacecraft crosses the equator of the inertial frame, northbound or southbound |
| `true_anomaly` | The osculating true anomaly passes the value |
| `altitude_rising`, `altitude_falling` | The height above the equatorial radius of the central body passes the value |
| `distance_rising`, `distance_falling` | The distance from the centre of the body passes the value |
| `latitude_northbound`, `latitude_southbound` | The latitude below the spacecraft passes the value (geodetic on the Earth, WGS-84) |
| `pass_start`, `pass_end` | A ground station starts or stops to see the spacecraft |
| `eclipse_start`, `eclipse_end` | The first shade on the spacecraft, and the first full sunlight after it. The run needs `sun` in the third-body perturbers |

A step that starts at its event goes to the next one. A pass or an eclipse
that is there at the start is not its own start. An event that does not
come stops the run with a message.

## Checked against

- **An independent integration** (Runge-Kutta, with the exact mass at each
  stage): a burn of 492 s on a circular orbit at 622 km ends within 3 m at
  a step of 10 s, and within 0.12 m at 2 s.
- **The published loss:** the loss of a centered burn with fixed direction
  is within 6 percent of `(ω T)² / 24`. With four times the thrust it is 16
  times less.
- **The energy of the orbit flown:** it gives the same loss as the report,
  within 0.002 m/s.

| 100 m/s with 100 N and 300 s from 500 kg, on the same orbit | Gravity loss |
|---|---|
| From the point, inertial | 4.6 m/s |
| From the point, frame | 0.03 m/s |
| Centered, inertial | 1.2 m/s |
| Centered, frame | 0.03 m/s |

These checks are in `tests/test_finite_burn.py` and
`tests/test_stop_events.py`.

## What it leaves out

- **The engine's own behaviour.** The thrust and the specific impulse are
  constant: no start, no tail-off, no fall of the tank pressure.
- **The tank.** The propellant leaves the mass of the spacecraft's body. It
  does not empty the tank of station keeping or a **Fuel tank**, and the
  inertia and the centre of mass stay.
- **The attitude.** The burn does not wait for the spacecraft to turn, and
  the thrust does not follow the attitude. The force acts at the body's
  origin. In a full-attitude run with the centre of mass elsewhere, it also
  turns the spacecraft.
- **Burns shorter than a step.** Such a burn is spread over one step. The
  position is then wrong by about half a step times the delta-V. Make the
  step smaller.
- **The true anomaly of a circular orbit.** It has no periapsis. Use a node
  or a latitude there.

## Sources

- G. P. Sutton and O. Biblarz, *Rocket Propulsion Elements*, 9th edition,
  2017, chapter 4: the rocket equation.
- H. M. Robbins, "An Analytical Study of the Impulsive Approximation",
  *AIAA Journal* 4(8), 1966: the loss of a finite burn.
- The ideas are from the finite burns and the stopping conditions of
  NASA's GMAT. The code is not GMAT's.
