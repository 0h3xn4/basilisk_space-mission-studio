## Reading the thermal plots (TPR-1 to TPR-6, 2026-12-20)

Thermal review TH-10 (Low): the thermal plots were static pictures. Two
array nodes had the same curve, there was no read-out, zoom, series
toggle or eclipse shading. Package P8 of the backlog inventory.

- **TPR-1 The view reads a frame; the plots stay SVG.** The plots stay
  the SVG pictures of T-31/T-40 (no plotting library, no web view).
  `thermal.plots.temperature_figure` and `heat_flow_figure` return the
  screen copy with a `Frame`: the plot area, the axis ranges, the legend
  entries and each line at full resolution. `SvgPlotView.set_frame`
  paints the cursor, the dots and the read-out over the picture. It asks
  the owner for a new picture to zoom or hide.
- **TPR-2 The exported files do not change.** `temperature_svg` and
  `heat_flow_svg` call the figure functions with their old defaults, so
  the 2.11.0 hashes of `test_thermal_plot_style.py` hold. Eclipse bands,
  zoom and hidden lines are screen options only.
- **TPR-3 Eclipse is the run's eclipse factor below 0.5.** Each
  `CaseResult` now keeps the pass's eclipse factor and orbit period
  (`sunlight`, `period_s`; not compared, not in any record). A case
  flown on its own pass (R6) keeps that pass's. Penumbra counts as
  eclipse past its midpoint. The band is the theme's secondary text
  colour, see-through, named "Eclipse" in the legend (never colour
  alone).
- **TPR-4 "Orbit phase" is an orbit count.** The review proposed orbit
  phase as an x axis option. **Time axis › Orbits** shows time over the
  orbit period (0 to N orbits). A peak's place in its orbit is the
  fraction, and the orbits stay apart. A phase folded to
  0..1 would draw the orbits on top of each other. It is off, with the
  reason, when the case does not know its period.
- **TPR-5 One zoom for both plots, reset per case.** A drag zooms the
  time span of the temperature and the heat-flow plots together. Another
  case clears the zoom, as a case flown on its own pass has its own
  times. Hidden lines are kept by name over cases.
- **TPR-6 Click to pick, not to cursor.** A click near a line (8 px) on
  the all-nodes temperature plot picks that node in the **Node** list:
  its ranges and heat flows show. The read-out has at most 12 rows (the
  highest values) and then "N more", so a 39-node model stays readable;
  `Ctrl+C` copies every row.
