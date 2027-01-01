## The workarounds that Basilisk 2.13.0 no longer needs are gone (2027-01-01)

Burki asked for it on 2026-12-31. It is step 4 of SMP 8.1, which decision
B213-6 left for a change of its own. Source of the three corrections:
Basilisk 2.13.0 (AVS Laboratory, University of Colorado Boulder, and the
Basilisk contributors; ISC licence).

- **B213-12. Basilisk turns the planet inside a step (F-01).** Basilisk
  2.12 moved the orientation of the planet in a straight line over a step,
  which stretches it. So the app gave the gravity model a copy of the
  orientation for the middle of the step. Basilisk 2.13.0 turns the
  orientation by the planet's rate, at each stage of the integrator. The
  gravity model now reads SPICE's own message. The app keeps one small
  module for the gravity fields of the Moon and Mercury. It turns the
  orientation and its rate into the axes that those fields are made for.
- **B213-13. The atmosphere models get the two radii of WGS-84 (F-07).**
  Basilisk's atmosphere models can now calculate the geodetic altitude and
  latitude. `geodesy.use_wgs84` sets the equatorial and the polar radius on
  each of them, in runs and in the lifetime estimate. The stand-in position
  that the app calculated before is gone. The app's own Jacchia-Roberts
  model calculates its geodetic altitude itself.
- **B213-14. The guard against Basilisk's request to github.com is gone
  (F-16).** Basilisk 2.13.0 makes no request when it is imported. The
  offline tests stay, and they now also fail on a mere attempt. So a later
  version of Basilisk that asks again is found.
