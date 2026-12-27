# Orbit design

This page tells how the app finds an orbit by what the orbit has to do.
The page **Orbit › Orbit design** shows the orbits that fit, and gives
one to a spacecraft. `spacemissionstudio orbit-design` does the same.
Code: `engine/orbit_finder.py`. Decisions: OD-1 to OD-8.

The orbits are around the Earth only. A search needs no run and no
Basilisk.

## The orbits

| Orbit | What it does | What sets it |
|---|---|---|
| Repeating ground track | The ground track closes after `R` revolutions in `D` days | The altitude |
| Sun-synchronous | The orbit plane turns with the mean Sun, 360 deg in 365.2422 days | The inclination |
| Frozen | The perigee stays over one latitude | The eccentricity, with the perigee at 90 or 270 deg |
| Molniya | Two revolutions in a day, with the apogee high over one hemisphere | The period, the critical inclination of 63.43 deg and the altitude of the perigee |
| Tundra | The same with one revolution in a day | The same |
| Geostationary | The spacecraft stays over one longitude | The radius |

A repeating orbit can also be Sun-synchronous, frozen, or both. Most
Earth observation missions use all three.

## The mean orbit

The Earth is not a sphere. Its zonal terms turn the orbit plane, turn the
perigee and change the period. The app calculates the three mean rates,
of the mean anomaly `M`, of the perigee `ω` and of the node `Ω`:

- **First order:** J2 to J20 of the gravity field GGM03S, which a run
  around the Earth also uses. The app averages the disturbing function
  over one revolution with a sum over the true anomaly, and puts its
  derivatives in the planetary equations of Lagrange.
- **Second order:** the terms in J2 squared of Brouwer (1959), in the
  form of Hoots and Roehrich, *Spacetrack Report No. 3* (1980).

The conditions are:

- **The ground track closes:** (dM/dt + dω/dt) / (ω_E - dΩ/dt) = R / D,
  where ω_E is the rotation rate of the Earth. A cycle that divides, such
  as 30 revolutions in 2 days, is not in the list: it closes sooner.
- **The orbit is Sun-synchronous:** dΩ/dt is 360 deg in 365.2422 days.
- **The orbit is frozen:** dω/dt = 0. The even zonal terms give a rate,
  and the odd ones give a rate divided by the eccentricity. They cancel
  at one small eccentricity. Close to the critical inclination there is
  no such eccentricity, and the app says so.

The **mean altitude** is the mean semi-major axis less the equatorial
radius, 6378.1366 km. The **track spacing** is the distance on the equator
between two neighbouring tracks after a full cycle.

## The start of a run

A run needs the osculating orbit at one time, in J2000. The app makes it
in three steps:

1. It adds the short-period terms of J2 to the mean orbit, at the
   ascending node.
2. It flies the state for about one day in the zonal field, and changes
   the speed until the nodes have the period of the design. Without this
   step the semi-major axis has an error of about 50 m, and the ground
   track moves about 4 km in ten days.
3. It turns the state from the equator of the date to J2000 (IAU 2006
   precession, without nutation).

You choose where the orbit starts: the local mean solar time of the
ascending node for a Sun-synchronous orbit, else an east longitude. It is
the longitude of the node, of the first apogee (Molniya and Tundra) or
of the spacecraft (geostationary).

## The accuracy

**Against known missions** (`tests/test_orbit_finder.py`):

| Mission | Cycle | Semi-major axis, app / published [km] | Inclination, app / published [deg] | Eccentricity, app / published |
|---|---|---|---|---|
| TOPEX/Poseidon | 127 in 10 days | 7714.429 / 7714.43 | 66.04 (given) | 0.000094 / 0.000095 |
| SPOT | 369 in 26 days | 7200.54 / 7200.5 | 98.72 / 98.72 | 0.00114 / 0.00114 |
| Sentinel-2 | 143 in 10 days | 7164.27 (786 km) / 786 km | 98.57 / 98.57 | 0.00115 / not published |

**Against runs in Basilisk** (degree 20 field, the Sun and the Moon, no
drag, from 2030-01-01). The offset is how far the nodes are from those of
the cycle before:

| Orbit | Offset after one cycle |
|---|---|
| 46 revolutions in 3 days, 51.6 deg, frozen | below 0.1 km |
| Sentinel-2's, 143 in 10 days | 1.5 km |
| Molniya, 2 in 1 day | below 1 km |
| Tundra, 1 in 1 day | 2 to 4 km |

**A frozen orbit at 786 km** held its height over 40 deg north within
0.15 km for 30 days. A circular start at the same altitude moved by 11 km.

## What it leaves out

- **The Sun, the Moon and drag.** They move a real orbit away from its
  design in days or weeks. Orbit control holds it.
- **The tesseral terms.** They matter most for an orbit with 1 or 2
  revolutions in a day. A geostationary orbit drifts to one of the two
  stable longitudes.
- **The gravity degree of your run.** A run with a low
  **Degree** does not have the odd terms J3 to J19 that hold a frozen
  orbit. Set the degree to 20 or more.
- **Other central bodies.**

## Sources

- D. Brouwer, "Solution of the Problem of Artificial Satellite Theory
  Without Drag", *The Astronomical Journal* 64, 1959.
- F. R. Hoots and R. L. Roehrich, *Spacetrack Report No. 3*, 1980.
- M. Capderou, *Handbook of Satellite Orbits*, Springer, 2014.
- The idea is from the Repeat Ground Track and Frozen Orbit tools of
  NASA's GMAT. The code is not GMAT's.
