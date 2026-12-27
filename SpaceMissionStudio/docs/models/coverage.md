# Coverage and revisit

This page tells how the app finds how often the spacecraft of a run see
each place on the Earth, and how long the place waits in between. The
page **Orbit › Coverage** shows it, and `spacemissionstudio coverage`
does the same.
Code: `analyses/coverage.py`. Decisions: CV-1 to CV-7.

## What sees a place

A place is seen while all these conditions hold:

| Condition | On the page |
|---|---|
| The spacecraft is high enough above the horizon of the place | **Elevation at least**, 10 deg unless you change it |
| The place is in the field of view | **Field of view**: everything above the elevation, a cone straight down with its full angle, or a camera or antenna of the 3D model |
| Enough spacecraft see it at the same time | **Spacecraft at once**. One is usual. Navigation needs four |
| The Sun is high enough at the place | **Sun at least**, when you tick it, for a camera that needs daylight |

A camera or an antenna looks where the attitude of the run points it.
Its field of view and its boresight are those of the 3D model. The cone
straight down looks at the centre of the Earth.

## The places

The region is cut into cells of about equal area, and the app looks at the
middle of each cell on the WGS-84 ellipsoid. Shares and averages are of
the area. For a swath that is narrower than a cell, choose smaller cells
and a smaller region. One place in a cell then still gives the right share
over many cells, but a single cell tells little.

## The numbers

- **Accesses:** how many times in a day the place comes into view.
- **Time in view:** how many minutes in a day it stays in view.
- **Mean gap:** the mean time from the end of an access to the start of the
  next. This is the revisit time. A place needs two accesses for it.
- **Longest gap:** the longest time out of view. The time before the first
  access and the time after the last one count here too, because the gap
  is at least that long.
- **First seen after:** the time from the start of the run. The summary
  tells when 50, 90 and 99 percent of the region was seen once.

All numbers are of the run. Run at least some days, or a whole cycle of a
repeating orbit. The page tells you when most places are seen once or
twice only.

## The method

- The position of a spacecraft between two samples of the run comes from
  the position and the velocity of the four nearest samples.
- The orientation of the Earth is the one that the run used.
- The app moves each spacecraft in steps of about 4 deg over the ground,
  and picks the places that its footprint can reach. For these places it
  looks at samples at most a quarter of the radius of the footprint apart.
- It then finds the moments of rise and set between two samples.

A place that only touches the edge of a footprint can be missed. This is
at most the outermost 0.8 percent of a swath.

## Checked against

- **A search each second** over a day with three spacecraft: the same
  accesses for each place, apart from one of 7 s that grazed the edge. The
  times agree within the second of the search.
- **The area seen.** Averaged over the Earth, a place is in view for the
  share that the footprint is of the globe. The app gives this within 2
  percent.
- **Iridium** (66 satellites at 780 km): no gap on the Earth above 8 deg.
  With one of the six planes removed, there are gaps of an hour.
- **Globalstar** (48 satellites at 1414 km): no gap up to 68 deg of
  latitude above 10 deg.
- **Galileo** (24 satellites at 29600 km): six or more in view at once,
  everywhere above 5 deg.
- **Sentinel-2** (143 revolutions in 10 days, a swath of 290 km): the
  equator is seen by day after 10 days with one satellite, and after 5
  days with two.

These checks are in `tests/test_coverage.py`.

## What it leaves out

- **Clouds and terrain.**
- **The refraction** of the air. It lifts a spacecraft at the horizon by
  about half a degree.
- **What a camera can do in a day.** Each place in view counts. The
  operations plan has the data, the power and the turns of the spacecraft.
- **Other bodies than the Earth.**

## Sources

- J. R. Wertz, *Mission Geometry; Orbit and Constellation Design and
  Management*, 2001: the definitions of the gaps and of the response.
- Copernicus SentiWiki, *S2 Mission*: 143 orbits in 10 days, a swath of
  290 km, 10 days with one satellite and 5 days with two.
- J. Januszewski, *Annual of Navigation* 23, 2016: the Galileo
  constellation and its satellites in view above 5 deg.
- The idea is from the coverage library TAT-C beside NASA's GMAT. The code
  is not its.
