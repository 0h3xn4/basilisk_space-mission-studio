### Fixed

- **Run › Thermal solves the thermal model you edited** (thermal review
  TH-01, High). Solve used the thermal model of the last run, so after an
  edit it showed the old temperatures: in template 33 a battery that
  reaches 31 °C with a degraded radiator showed 22 °C, within limits.
  Now Solve solves the editor's thermal model on the last run when only
  thermal models changed after it, and the status line says "with the
  thermal model as edited after the run". After any other change (orbit,
  attitude, 3D model, other settings), Solve is off and says to re-run
  first. A solve on screen says when the editor's model changed after
  it. The empty Thermal page now has **Open the thermal model** and
  **Run** buttons (TH-08). A model that you do not edit gives the same
  temperatures as before; no file format changes.
