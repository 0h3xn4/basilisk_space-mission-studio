# Orbit knowledge

This page tells how the app works out how well an orbit can be known.
The page **Orbit › Orbit knowledge** shows it, and
`spacemissionstudio orbit-knowledge` does the same.
Code: `analyses/orbit_knowledge.py`. Decisions: OK-1 to OK-9.

A run gives the orbit exactly. A real mission knows its orbit from
measurements, and each measurement has noise. The result tells how
exactly, and how fast the knowledge is lost when nobody measures.

> **An estimate, not an orbit determination.** The numbers show what is
> possible with this noise and these passes. A real orbit determination
> is worse. Do not use them for an operational decision, such as a
> collision avoidance maneuver.

## The method

The app makes a linear covariance analysis. It makes up no measurement
and no random number. The error of an orbit determination follows from
the geometry, the noise and the times alone.

- **What is estimated:** the position, the velocity, one factor on the
  drag, and one range bias for each ground station.
- **Between two times:** the covariance `P` goes to `F P Fᵀ + Q`. The
  matrix `F` tells how a small change of the orbit grows. The app gets it
  from the variational equations along the run.
- **The gravity in `F`** is the central term and J2 of the Earth, about
  its true pole. The run itself keeps its full force model.
- **At a measurement:** the covariance becomes smaller, by the update of
  a Kalman filter. The estimate at a time uses the measurements up to
  that time, as in operations.
- **After the last measurement** the covariance only grows. This is the
  prediction.

The noise `Q` is what the orbit model on the ground does not know:

| Part | How it enters |
|---|---|
| Error of the drag | One factor on the drag that changes in about a day (a Gauss-Markov process). The density is that of the atmosphere model of the scenario |
| Unmodelled acceleration | A small acceleration on each axis that changes in about 10 minutes. The app takes it as white noise |

## The measurements

| Measurement | What it gives |
|---|---|
| Range | The distance from the station, with noise and a constant bias that is estimated too |
| Range rate | The speed along the line of sight, from the Doppler shift |
| Angles | The two directions of the antenna of the station |
| GNSS position | The position on each axis, from a receiver on the spacecraft |

A station measures while the spacecraft is above the lowest elevation of
the station, which is in the scenario. Terrain, the radio link and the
plan of the station do not count.

## The numbers

The page and the command show three standard deviations (3 sigma). The
CSV file has one standard deviation. The axes are radial (up), along-track
and cross-track. **Position** is the root of the sum of their squares.

The numbers of the fields at the start are examples of a small satellite
mission with one S-band station. They are not those of a real station.
Give the values of your own station and receiver. The 15 % for the drag
is the usual error of the density models (Marcos, see the sources).

## Checked against

The checks are in `tests/test_orbit_knowledge.py`.

- **The closed solution** of Clohessy and Wiltshire for a circular orbit:
  within 0.02 % over four revolutions without a measurement.
- **A least-squares solution** of the same measurements. Its derivatives
  come from orbits flown with a changed start. The two agree within 0.2 %.
- **Two flown runs** in the full gravity field of the app. One starts
  10 m higher than the other. After two days they are 5,655 m apart, and
  the matrix gives 5,604 m. The test flies half a day.
- **Two flown runs with different drag:** the move along the track agrees
  within 10 % over half a day.

There is no check against the orbit determination of a real mission.

## What it leaves out

- **Errors of the station positions, the clocks and the Earth
  orientation.**
- **The delay of the air and the ionosphere.** A constant part of it is
  like the range bias.
- **Wrong measurements** and passes that are lost.
- **Errors of the gravity field.** Give them as an unmodelled acceleration.
- **The error of a burn.** The page says so when the spacecraft burns in
  the run.
- **The density at another height.** The factor on the drag does not know
  that the air is thicker when the orbit is a little lower.
- **Large errors.** The method is linear. Errors of many kilometres are an
  indication only.
- **Orbits around other bodies than the Earth.**

## Sources

- B. D. Tapley, B. E. Schutz, G. H. Born, *Statistical Orbit
  Determination*, Elsevier Academic Press, 2004, chapter 4: the
  covariance, the update and the process noise.
- O. Montenbruck, E. Gill, *Satellite Orbits*, Springer, 2000, chapters 7
  and 8: the variational equations and the partial derivatives.
- F. A. Marcos, *New Satellite Drag Modeling Capabilities*, AIAA 2006-470:
  density models with an error of about 15 % (1 sigma).
- W. H. Clohessy, R. S. Wiltshire, *Terminal Guidance System for Satellite
  Rendezvous*, Journal of the Aerospace Sciences 27, 1960: the closed
  solution of the check.
- The idea is from the orbit determination and the covariance propagation
  of NASA's GMAT (Apache-2.0). The code is not GMAT's.
