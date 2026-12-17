### Added

- **Meshed thermal models.** A thermal node can be cut into elements of
  a size you give (Spacecraft › Thermal model › Nodes, **Element [m]**),
  each element with its own temperature; **Shell t** and **Shell k** give
  the wall's conducting thickness and conductivity. Conductors, heat
  pipes, links, heaters and dissipation land on the elements; the results
  still list each node, with its coldest and hottest element. **Save**
  writes each case's elements and their temperatures as CSV. A model with
  a mesh saves as thermal section version 5.
- **Banded temperature map** on Run › Thermal › 3D model: each element in
  the flat colour of its band, a legend in °C, a fixed range with `<` and
  `>` bands, element edges, a caption naming the case and time, Plasma or
  Rainbow, and **Export picture…**.
- **Generate from the 3D model always meshes**, at an element size
  suggested for about 4000 elements (5 cm on a 150 kg microsatellite);
  command line: `thermal --generate` with `--element-size`;
  `api.thermal_model` meshes too. A single node can still be made lumped
  in the editor by clearing its **Element [m]**.

### Changed

- **Templates 33, 34 and 48 are meshed** (their structure, arrays and
  radiators): their thermal results now resolve the temperature over each
  panel and differ from before (docs/changes.md). The other templates'
  results are unchanged.
