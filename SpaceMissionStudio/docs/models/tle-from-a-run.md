# A TLE from a run

This page tells how the app makes a two-line element set (TLE) from a
run. The page **Orbit › TLE from a run** shows it, and
`spacemissionstudio make-tle` does the same.
Code: `engine/tle_fit.py`. Decisions: TF-1 to TF-7.

Ground station software, tracking antennas and pass predictors read a
TLE. Before a launch, no tracking service publishes one for your
satellite. A TLE from your run lets you test these tools with your own
orbit.

## Why a fit

A TLE holds the mean elements of the SGP4 theory. One position and
velocity does not give them: the theory leaves out part of the short
movements of the orbit. So the app looks for the elements whose SGP4
orbit stays closest to the run over a part of it.

- **What is fitted:** the mean motion, the shape and direction of the
  orbit, the place on the orbit, and the drag term `B*`. The app uses
  equinoctial elements, which also work for a circular orbit and for one
  over the equator.
- **How:** least squares on the distances between the two orbits, at up
  to 400 times in the part.
- **From a short part to the whole part:** the fit starts with one
  revolution and makes the part four times longer each time. A long part
  thus does not end one revolution away.
- **`B*`:** SGP4 has only this term for the drag. It also takes up other
  slow changes of the period, so it is not the drag coefficient of your
  spacecraft. When the part does not show drag, the app leaves it at
  zero. It does the same for a part shorter than 1.25 days. The gravity
  field of the Earth has effects that repeat each day, and SGP4 leaves
  them out for a low orbit. A short part would put them in `B*`.
- **The frame and the constants:** SGP4 with the constants of WGS-72, as
  the published TLEs. The app turns its frame (TEME) to EME2000 as it does
  for a TLE that a scenario starts from.

## How good it is

The app reads the two lines back as written, with their rounded digits.
It flies them with SGP4 over the whole run and compares. The table gives
the distance for each stretch, in the part fitted and after it. Its
along-track column gives the largest difference along the orbit.

SGP4 is a simple theory. Its orbit moves away from the run by some
kilometres in some days. The drag of your run changes from day to day
with the Sun, and a TLE has one `B*`.

## The choices

| Choice | What it does |
|---|---|
| Fit from, to | The part of the run to fit. The app starts with the first three days, or with the whole run when it is shorter |
| Epoch at the start | The TLE starts with the part. Use it to follow the part itself |
| Epoch at the end | The TLE starts where the part ends. Use it to look ahead, as the tracking services do |
| Catalogue number | 99999 marks an object that has no number yet |
| Designator | The year, the number and the piece of the launch. It can stay empty |

A TLE cannot follow a burn. When the spacecraft burns in the part, the
page says so. Fit a part between two burns.

## Checked against

- **Orbits flown with SGP4.** The app fits a TLE to the orbit of another
  TLE. The two stay together within 2 m for the International Space
  Station over two days, within 17 m for a geostationary satellite and
  within 28 m for a Molniya orbit over three days. These are the digits
  that a TLE holds (`tests/test_tle_fit.py`).
- **A run at 500 km** with the gravity field of the app, the Sun, the Moon
  and drag: 0.67 km RMS over the three days fitted. A TLE from the first
  day alone was 5.4 km away (RMS) at the end of the third day.

## What it leaves out

- **Orbits around other bodies than the Earth.**
- **The alphanumeric catalogue numbers** (Alpha-5) above 99999.
- **The rate of the mean motion** in the first line is zero. SGP4 does not
  read it.
- **The revolution number** at the epoch is zero.

## Sources

- D. A. Vallado, P. Crawford, R. Hujsak, T. S. Kelso, *Revisiting
  Spacetrack Report #3*, AIAA 2006-6753.
- The idea is from the TLE output of NASA's GMAT. The code is not GMAT's.
