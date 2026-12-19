## The thermal 3D viewer with readouts (thermal coherence review S4, TV-01..08, 2026-12-18)

- **TV-01. One scale, the case's whole range, shared by both views.**
  Auto range spans the coldest to the hottest drawn element of the case
  over every time (`thermal_map.CaseField.low_c`/`high_c`), in every
  colour mode, and Results › 3D View takes the viewer's bands, palette
  and fixed range through one application object
  (`thermal_readouts.scale_settings`), not through the main window.
  Rationale: review TC-06 (the same bus in two colours); a colour must
  mean one temperature while the view plays. Before, auto range spanned
  the values shown (the hottest map's own range); a fixed range still
  gives that view.
- **TV-02. Results › 3D View draws a meshed case's thermal elements
  instead of the model while it shows temperatures.** The elements'
  triangles go to the page once, in the body frame; per frame the page
  takes the nearest of at most 400 case samples and paints each element
  in its band (`mission_view_widget.element_field`, bands as bytes:
  about 1.6 MB for 4000 elements). No interpolation between samples: a
  thermal sample is 10 to 60 s apart, finer than a band. Rationale: per
  element on the same scale as the viewer, at a size the page loads in
  a second. A lumped case keeps colouring the model's parts.
- **TV-03. `temperature_frames` without a choice keeps its T-42
  gradient.** The GUI always passes the viewer's choice; the function's
  old table stays for its callers and tests. Rationale: no public
  behaviour of the function changes.
- **TV-04. The readouts always read the time bar; moving it or Play
  switches Colour by to At a time.** Rationale: a time chosen means its
  temperatures; the colours over the run stay one click away. A pinned
  label gives the temperature at the time bar in every mode.
- **TV-05. Labels are Plotly scene annotations.** The hottest and
  coldest marks and the pinned labels do not add traces, so the figure's
  traces stay the mesh, the edges and the legend. In a mode over the run
  the marks name what they mark ("Highest maximum", "Lowest mean").
  Rationale: the existing figure contract; annotations follow the
  camera in Plotly.
- **TV-06. A node's status is a word with a Lucide icon; its margin is
  to the nearer operating limit now** (survival without operating
  limits; negative outside), as `thermal.results.limit_status` words a
  range. Rationale: CLAUDE.md design rule 1 (colour never alone).
- **TV-07. Pinning is on Run › Thermal › 3D model only.** Results › 3D
  View has the readouts without the Label column. Rationale: the 3D
  View draws in three.js with its own labels; one place to pin keeps
  the views simple.
- **TV-08. Choosing temperatures on the 3D View from Whole orbit
  switches to Follow that spacecraft.** Rationale: review TC-05 (the
  spacecraft was a dot); any other view the user chose is kept.
