## More stop events of a propagate step (SE-1 to SE-6, GMAT review GM-03, 2026-12-27)

Asked by Burki on 2026-12-27 ("yes to the GMAT ideas, as per your suggested
order"). The idea is from the stopping conditions of NASA's GMAT
(Apache-2.0). The code is not GMAT's.

- **SE-1 (one watch for all state events):** `engine/stop_events.py` gives
  each event as a margin that goes from negative to positive at the event.
  Basilisk's own event handler asks it at each dynamics step, as it did for
  the apsides. The apsides and the passes stop at the same step as before.
- **SE-2 (a direction in the name of the event):** an altitude, a distance
  and a latitude are passed twice a revolution. `altitude_rising` and
  `altitude_falling` say which one, without a second field.
- **SE-3 (nodes on the inertial equator):** that is where the RAAN of the
  scenario counts. The latitude is the one under the spacecraft, from the
  body's own orientation, so latitude 0 differs a little from the node.
- **SE-4 (altitude over the equatorial radius):** as everywhere in the app.
  The latitude is geodetic, as a map shows it.
- **SE-5 (an eclipse is any shade):** the start is the first sample below
  full sunlight, as in the Events tab. It needs the Sun in the run, and the
  validation says so.
- **SE-6 (the first step after the event, no search between steps):** the
  run stays on its grid of steps, so all recorded series keep their times.
  The distance to the event is at most one step. GMAT goes back to the exact
  time; that needs a step of another size in the middle of a run.
