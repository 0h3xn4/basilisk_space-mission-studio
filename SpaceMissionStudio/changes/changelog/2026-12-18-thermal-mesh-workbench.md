### Added

- **A Mesh tab in the thermal model editor.** It shows the mesh that the
  solver uses in 3D, each node in its own colour. Click a node's elements
  to select it. Its table gives each node's element type, element size,
  shell thickness and conductivity (the same cells as the Nodes tab) and
  what the cut gives: the element count, the smallest and largest element
  and the worst aspect ratio. Each edit cuts the model again after a
  moment (thermal coherence review TC-03).
- **Triangle elements.** A meshed node can use triangles instead of
  quadrilaterals. Triangles also cut a sphere and an imported mesh to the
  element size, so an imported part gets a temperature gradient
  (TC-04). Quadrilaterals stay the default, and their results do not
  change.
- **Element sizes per face.** On the Mesh tab, **Add face size** gives a
  face of the selected node its own element size, for example a finer
  mesh on a radiator or a mounting face.
- **The Generate dialog keeps its choices.** With **Keep these choices
  for the next Generate** (on by default), the choices are saved with the
  thermal model and the dialog opens with them again. The dialog also
  has an element type for the model and for each part. Generate again
  keeps the face sizes of a node that keeps its name.

### Changed

- **Thermal section version 6.** The element type, the face sizes and the
  kept Generate choices make a file use thermal section version 6, which
  SpaceMissionStudio 2.29 and earlier cannot open. A model that uses none
  of them saves as before. The templates do not change.
