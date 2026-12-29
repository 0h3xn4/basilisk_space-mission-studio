## Targets on the map (2026-12-29)

- **FOV-6: a view of a target is worked out from the attitude flown.**
  `analyses.target_views` goes along the way of each camera in steps of an
  eighth of its half width on the ground (0.1° at most) and tests the
  points of each target with `footprint.sees`. A view starts and ends half
  way between two steps. This is not the opportunity of the planner, and
  the manual says so. It runs in a worker (`gui.target_watch`). For a live
  run it takes each new piece of the scene once. It decides nothing in the
  run, so it is not time-critical (NP-1).
- **FOV-7: three states, by shape and by colour.** Not seen: an empty ring.
  In view: a larger green ring with a cross and the name. Seen: a dot in
  the ring. A view that is shorter than a frame shows at the next frame.
  The names of the others stay hidden, because twenty names on a small map
  hide the map; a tooltip gives them. The targets are those of the scenario
  as edited now, so a new target needs no new run. The views are events of
  a new kind on the Timeline ("target in view") with one box. The web page
  that replaces the C++ view has no targets.
- **FOV-8: a click on the map proposes a target, a button adds it.** The
  panel is no dialog. Its times are the windows of
  `operations.opportunities` over the whole run. The limits start as those
  of the last target, else at 30° off nadir and 15° of Sun elevation, as in
  templates 35 and 36. They are shown and can be changed. O-07 (no invented
  mission value) holds for the form of the section; here a time needs a
  limit. A scenario without an operations section gets one, with an
  acquisition of 20 s that points the camera of all planned spacecraft, or
  straight down without one. The message says what was added. The map's
  latitude is geocentric and a target's is geodetic: the click converts it.
- **FOV-9: templates 35 and 36 get a camera of 15°.** No field of view was
  configured there. The value follows from the swath (185 km) and the
  altitude (705 km) of Landsat 8, both published by NASA and USGS. The
  equipment has no mass, because the telescope parts have it, and it sits
  just before the telescope, where no part blocks it. The golden files do
  not change.

The file format and the results do not change. The library `sms_view3d` has
version 4 of its interface (`setTargets`).
