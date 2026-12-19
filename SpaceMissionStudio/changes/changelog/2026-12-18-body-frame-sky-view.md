### Added

- **Results › Sky View: the Sun, the Earth and the Moon in the body
  frame** (idea I42-18, review of NASA's 42). After a run with attitude
  whose spacecraft has a sensor, camera or antenna, a new tab after the
  3D View shows an equal-area map of the sky around the spacecraft, seen
  from inside in its body frame: the paths of the Sun, the central body
  and the Moon over the run, each item's boresight, field of view and
  exclusion cones (Sun, Earth, Moon), the bodies and the Earth's disc at
  the time cursor, and a table with the share of the run that each body
  blinds each item (the sensor blinding analysis's rule), the share with
  the lit Sun in each field of view, and whether each item is blinded at
  the time shown. A click on a path moves the time cursor. When the run
  did not record the Sun or the Moon, the view computes them (ERFA). No
  file format or simulation changes.

### Changed

- **Template 32 checks its star tracker for blinding** (decision
  SKY-8). The star tracker has exclusion angles (Sun 30°, Earth limb 20°
  with 100 km of atmosphere, Moon 10°) and the template runs the sensor
  blinding analysis: the tracker is blinded by the Earth for 48.3 % of
  the orbit. Only new outputs; `docs/changes.md` has the entry.
- **Blinding series have plot titles and a lineage.** Results › Plots
  lists `<spacecraft>.blinding.<item>` and
  `<spacecraft>.blinding.all_star_trackers` under Sensors › Blinding,
  with each body's column named, and Results › Lineage says which
  analysis computes them.
