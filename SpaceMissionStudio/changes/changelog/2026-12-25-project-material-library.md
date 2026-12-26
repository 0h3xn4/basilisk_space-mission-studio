### Added

- **A project material library with end-of-life optics** (thermal review
  R10, decisions ML-01 to ML-07). **Thermal model › Material library...**
  edits a file of your own optics and materials, which several scenarios
  can share. Each material can have a conductivity and end-of-life optics
  with the mission age at which they are reached.
  **Use in this spacecraft** copies the file's materials into the 3D
  model. The window then says when the file and the copies differ.

  The new **Mission age** of the thermal environment moves each such
  material from its beginning-of-life optics toward its end-of-life ones.
  A case can set it as an override, for example a hot case at end of
  life. A mission age makes the file use thermal section version 10,
  which 2.30 and earlier cannot open.
