### Added

- **Undo and redo in the 3D model editor** (model editor review ME-02).
  Ctrl+Z takes back the last edit in the editor window, Ctrl+Y or
  Ctrl+Shift+Z makes it again, and the parts panel has Undo and Redo
  buttons that name the edit. Typing a value is one step. Delete (the
  key, in the parts list, or the button) removes the part at once and a
  toast says "Deleted bus. Undo: Ctrl+Z.". Ctrl+D duplicates the part
  and Ctrl+N opens the Add menu; the tooltips name the keys.

### Changed

- **The 3D model editor's part form stays readable** (model editor
  review ME-03, ME-04, ME-07, ME-14). With the Equipment tab open, the
  part form's fields no longer move off to the right. Every part's form
  has its units in the fields, not only the first part's. The position
  and rotation boxes are captioned x, y, z and roll, pitch, yaw.
  Duplicate and Delete are off while no part is selected.
