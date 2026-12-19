## Results › Sky View, the body-frame sky (idea I42-18, 2026-12-18)

- **SKY-1. The view computes its directions when it is shown and keeps
  nothing.** `analyses/sky_view.py` builds the sky from the run's
  geometry (`run_geometry`) and the blinding rule of
  `analyses/blinding.py`; it adds no series to a run and writes no file.
  Rationale: the 42 review said "no format or results change"; the
  series it needs (position, attitude) are in every run with attitude.
- **SKY-2. A Sun or Moon the run did not record is computed with ERFA**
  (already a dependency): `epv00` for the Sun from the Earth, `plan94`
  from Mercury, Venus, Mars and Jupiter, `moon98` for the Moon about the
  Earth. Against the SPICE states of template 32 the computed Sun is
  0.000001° and the Moon 0.0003° off. A note says which bodies were
  computed. Rationale: a run records the Sun and the Moon only for a
  model or thermal analysis; without them the view would be empty for
  most runs.
- **SKY-3. Hammer's equal-area projection of the body sphere, seen from
  inside (a sky chart), with a chosen body axis in the middle.** At
  first the axis nearest the first item with exclusion angles, so the
  map's back edge does not cut it. Rationale: equal area keeps the share
  of the sky a cone covers honest; a sky chart is how a sensor's view
  is read; a line across the back edge is cut there.
- **SKY-4. Drawn with QPainter, not Plotly.** The map is a widget of its
  own (`gui/sky_view_widget.py`), with no web view. The fields of view
  and the Earth's disc are rasters of the map's directions; the lines,
  the paths and the labels are painted. A full redraw takes about 40 ms
  and a time cursor move about 8 ms (1280 x 900, template 32). Rationale:
  no `QWebEngineView` to create lazily, and the 3D View's files
  (`model_view_widget.py`, `mission_view_widget.py`) stay untouched.
- **SKY-5. The sky is drawn as the 3D View draws space: black in every
  theme**, with the depicted colours of the Sun, the atmosphere and a
  plain body (the Moon), and the items in the categorical palette's dark
  steps (`theme/sky_view_style.py`). Paths are faint at the start of the
  run and full at its end instead of a colour scale, so each body keeps
  its own colour; the Sun's path is dotted in umbra. Exclusion cones are
  dashed (Sun), dotted (central body) or dash-dot (Moon). With more than
  two fields of view each fill is fainter, so the sky under eight
  overlapping sun-sensor cones still shows.
- **SKY-6. The tab is there only for a run with a sky to show**: a
  spacecraft with a recorded attitude and an item that looks at the sky
  (a star tracker, sun sensor, camera or antenna, or any item with
  exclusion angles). It sits after the 3D View and comes and goes as
  Model Analyses does. Rationale: the Results tabs already fill a
  typical window; a run without such an item has nothing to compare the
  paths against.
- **SKY-7. The shares are of the samples, as Results › Model Analyses
  gives them**, and for an item without exclusion angles but with a
  field of view, the share with the lit Sun inside it (coarse sun
  sensors). Rationale: the two views give the same numbers for the
  same run.
- **SKY-8. Template 32's star tracker has exclusion angles, and the
  template runs the sensor blinding analysis** (Burki, 2026-12-19: "Add
  them to 32"): Sun 30°, the Earth's limb 20° with 100 km of atmosphere,
  the Moon 10°, common values for a small-satellite star tracker. Only
  new outputs: the blinding series and events (`docs/changes.md`).
  Rationale: the Sky View and the blinding analysis need an example
  with exclusion cones; no template had one.
