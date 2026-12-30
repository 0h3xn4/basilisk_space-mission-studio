## The satellite gallery

The user asked why not all satellites are available for a new spacecraft
(2026-12-30): only the default one and four presets were, and the others
existed only inside the mission files.

- **GAL-1. One copy of each satellite.** The gallery reads a satellite from
  its mission's file when it is chosen (10 to 50 ms), so it cannot drift
  from the missions. `engine/satellite_gallery.py` lists what each is. Two
  that differ in little are one satellite with versions. A test fails when a
  mission has a satellite that the gallery does not.
- **GAL-2. Stored pictures and facts.** Masses, sizes and pictures are in
  `scenarios/satellites/` (1.4 MB), so the dialog opens without reading a
  mission. `scripts/build_satellite_gallery.py` draws them with the app's own
  3D view on a transparent background, one picture for both themes. The file
  keeps the SHA-256 of each 3D model, and a test fails when a model changed.
- **GAL-3. What belongs to the satellite.** All that is on board comes with
  it. The orbit, the maneuvers, station keeping, formations, the target it
  points at and the ground link's packets are its mission's and stay out.
- **GAL-4. A swap is of the body, or of everything on board.** The body is
  the 3D model and what follows from it, moving arrays and arm joints
  included. The user's own devices stay, unless they ask for the new
  satellite's: then each group (wheels with their gains, sensors with their
  errors, power, radio, data, budgets) comes whole, and a group that the new
  satellite does not have stays.
- **GAL-5. Areas of a satellite that flew without drag and sunlight** are the
  mean of the areas of its six sides, since its mission gives none.
- **GAL-6. In Orbit only** moving arrays and arms become fixed parts, so the
  mass stays what it is with the attitude.
- **GAL-7. The scenario gets what the satellite needs,** when ticked: the
  attitude, the Sun, and the dynamics step of its mission. At the default
  step of 10 s the flexible wings and the arm fail. The recording interval
  stays, so the results do not grow. The attitude is ticked at first only in
  a scenario without spacecraft, since it changes the others' runs.
- **GAL-8. The app's own mesh files are copied at a save.** A new spacecraft
  names them by their place in the app, which can move or change.

No format step and no changed results: a spacecraft from the gallery uses
the fields that every spacecraft has. Template 22's description names the new
button, so the hash of its file changed, and nothing else in it.
