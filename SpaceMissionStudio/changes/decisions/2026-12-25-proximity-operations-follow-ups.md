## Proximity operations follow-ups (2026-12-25)

Follow-up FU-PX of the 42 review idea I42-13. The work ran under the
owner's standing permission (2026-12-13). No schema step: nothing is
added to a scenario or to a run's results, and the golden files are
byte-identical.

- **Decision PX-9: the approach ellipsoid and corridor are view
  settings, like the keep-out sphere (PX-3).** The ellipsoid has a
  semi-axis on each Hill axis and starts at the space station's 1 km
  radial, 2 km along-track and 1 km cross-track (NASA SSP 50808). The
  corridor is a cone about -V-bar, +V-bar, -R-bar or +R-bar with a
  half-angle (10 deg to start); a sample inside the keep-out sphere but
  outside the cone is a violation, the rule of a docking approach.
  **Why:** they say how a reader looks at a run, not what the run is, so
  a scenario file and its results stay as they are. Both start off, so
  the page reads as before until they are switched on.
- **Decision PX-10: the rendezvous planner is the two-impulse
  Clohessy-Wiltshire transfer, planned on the page only.** From the
  deputy's state at the time cursor (the run's start without one) to a
  target point in the chief's frame, stopping there; the mean motion is
  the chief's frame rate at the start. It refuses a whole number of
  orbits (in-plane matrix singular) and a whole number of half orbits
  that would have to move the cross-track position. **Why:** the
  textbook method (Curtis section 7.5, Vallado section 6.8), exact for a
  circular chief, and checked in the tests against two independently
  integrated two-body orbits: a 2 km to 200 m transfer over 40 minutes
  arrives within 1 % of its length. Flying the burns would need a
  scenario setting and a schema step; it is left for when it is asked.
- **Decision PX-11: close approaches on the Timeline from
  `results.proximity_event_range_m` (1 km), once per pair.** The range
  is the distance of the inertial positions, the Hill frame's range, so
  no frame is needed; a spacecraft recorded at other times is
  interpolated onto the first one's samples. The first spacecraft of the
  pair in the run's order is the event's spacecraft, the other its
  `other`, so the row reads "wing - lead" like a pass. **Why:** a
  run-level parameter keeps event extraction free of view settings, so
  the CLI, the reports and the Timeline list the same events; 1 km is
  the short axis of the space station's approach ellipsoid, where
  proximity operations begin. The closest range is kept to the
  millimetre: two spacecraft at one point otherwise differ by 1e-9 m of
  rounding from one computer to the next. Four baselines gain one event
  (docs/changes.md): template 04 shows that leo-01-01 and leo-02-02
  start at the same point, and 21, 40 and 47 compare two copies of one
  spacecraft that start together. Pairs that start together were left
  in: the event is what the run shows, and a rule to hide them would
  also hide template 04's.
- **Decision PX-12: a new event kind, `close approach`, in the main
  kinds.** It gets a slot of its own (colour, Timeline check box, a
  button on the plots), a quantity `closest_range` [m] (CSV column
  `closest_range_m`) and the equation `events.closest_range`. **Why:**
  it is a run event like a pass, not a model analysis; `missing_kinds`
  says "fewer than two spacecraft" where it can't appear.
