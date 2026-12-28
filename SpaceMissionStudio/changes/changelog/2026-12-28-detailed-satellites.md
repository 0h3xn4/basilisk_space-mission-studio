### Added

- **Sources of the satellites' units** (decision SM-1). The page of
  sources has a table of the published sizes and masses that the
  satellites of the templates follow, with a link for each.

- **Solar array drives that you can see** (decision SM-11). The satellite
  of template 51 now has its drive mechanisms in the 3D model. One wing
  turns on a drive with a slip ring and a yoke. The other one has two
  small drives, one for each axis. Results › 3D View turns the shaft, the
  yoke and the boom with the wing, in the results and in a live run. The
  wings sit 0.45 m further out for this, so the results of template 51
  change a little.

### Changed

- **Detailed satellites in every template** (decisions SM-1 to SM-4).
  Each satellite now has its own shape and payload. It has solar wings
  with hinges, blankets, radiators, antennas, wheels, tanks and
  electronics, each with its size, place and mass. A new spacecraft and the spacecraft
  presets have one too.

  The mass properties and the surfaces of the
  templates come from these models, so **the results of the templates with
  an attitude change**. `docs/changes.md` has the numbers. Your own
  scenarios do not change.
- **Drawn covers do not shade any more** (decision SM-5). A blanket
  or the cells of a panel lie within 25 mm over a face of the surface
  model. They no longer count as a shadow on that face, or as an obstacle
  in front of a sensor on it.
- **The temperature map shows the faces under blankets and solar cells**
  (decision SM-9). It leaves out the parts that only cover an outer face.
- **Generate a thermal model from a detailed 3D model** (decision SM-6).
  The model has more than 40 parts: the dialog then proposes a node for
  each part of the surface model. The other parts get one node per group.

- **Customize leaves the parts of a detailed satellite to the 3D model
  editor** (decision SM-8). The page of the spacecraft says so. All other
  settings are in the dialog as before.

### Fixed

- **The stowed checks use the angles of the joints.** The field of view
  and the launcher envelope were checked with the deployed shape when a
  model folds with joints and has no stowed poses. Now the angle for
  launch of each joint counts.
- **The checks stay quick with detailed 3D models** (decisions SM-7 and
  SM-10). The app keeps the mass properties of each shape instead of
  working them out after every edit. One round of checks builds each model
  once. It takes at most 0.05 s, with the same findings.
- **The re-entry estimate of a detailed satellite takes seconds.** Like
  parts now fall once, and each fall is computed three times faster. The
  numbers are the same.
- **The 3D model editor answers quickly with many parts.** Without the C++
  view, the app now writes the picture without a step that took most of the
  time. The checks of a model with more than 40 parts run in the background.
- **The temperature map of a large mesh appears faster.** The app sends
  the outlines of the elements to the 3D view as arrays now.
- **A clearer message when a meshed thermal case has no solution.** It
  now also names the usual reason: a meshed node whose parts do not
  touch.
