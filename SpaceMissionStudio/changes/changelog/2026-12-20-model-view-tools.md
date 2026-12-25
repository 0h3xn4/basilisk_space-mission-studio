### Added

- **Section, labels, grid and handles in the 3D model view** (model editor
  review 2026-12, the rest of slice S4). The view's new **Tools** menu
  shows each part's name (key L), a grid in the body x-y plane through B
  with its spacing (G), and a section across x, y or z that cuts every
  part at a plane you move under the buttons, with the cut outlined. In
  the model editor it also puts move arrows and turn rings on the
  selected part (H): a click moves it one **Move step** along a body
  axis or turns it one **Turn step** about it, as one undo step.
  **Larger view** (M) gives the view the full window. The section
  changes only the view, never the facets, the mass or the results.

### Changed

- **A new part starts at 0 kg** (review ME-14). A box, prism, cylinder,
  cone, sphere or panel added in the model editor used to bring a default
  mass with it (an 80 kg prism), which changed the total at once. It now
  adds no mass, and its row in the parts list says "needs a mass" until
  it has one or stops counting toward the mass.
- **The 3D view has more of the model editor's width by default**
  (S4): 610 of 1,280 px instead of 570.
