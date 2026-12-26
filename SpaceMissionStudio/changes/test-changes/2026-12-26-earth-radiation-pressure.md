## Earth albedo and infrared pressure (ERP-1 to ERP-9, 2026-12-26)

- New `tests/test_earth_radiation_pressure.py` (19 tests). A patch sum
  of the Knocke model checks the net flux factor at four altitudes for
  the infrared. It checks it at three Sun angles for the albedo. The infrared is
  also checked against the analytic `F (R / r)^2`.
- With Basilisk: the module's fluxes are the plain patch sums and point
  away from the Earth. Template 22: the push is 28 % to 48 % of the mean
  solar pressure (published: 38 %), points away from the Earth, and
  moves the orbit; with it off nothing of it is built.
- The force laws of the area and of a plate, and the area and
  coefficient read at Reset. The schema's refusals, round trip and step
  to 34, the lineage and the plot titles.
- New `tests/gui/test_earth_radiation_editor.py`: the editor's switch
  shows and gives back the value.
- `tests/gui/test_field_editability.py`: the field is claimed on template
  26's spacecraft page.
- `tests/test_scenario_explainer.py` (decision ERP-9): a new test checks
  that the force is **Off** and under **Not modelled** until it is on. It
  failed before the fix. The list of what no run models no longer has to
  name the albedo pressure, as a spacecraft can now turn it on.
