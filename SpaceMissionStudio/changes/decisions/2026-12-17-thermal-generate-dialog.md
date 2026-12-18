## Thermal model generation dialog (TG-01, 2026-12-17)

- **TG-01 Generate opens a dialog with a live mesh preview; nothing is
  saved.** The owner asked for more control while generating (2026-12-17
  12:03Z) and chose "Dialog with preview, nothing saved" on the thread's
  card (12:20Z). Model choices: element size (Auto, about 4000 elements,
  or typed), contact coefficient (bare joint, filled joint or typed),
  contact conductors for touching parts and for enclosed parts. Per part:
  include, node name (parts given one name share a node; contacts inside
  it are dropped, contacts to another node summed), element size,
  shell thickness and conductivity, the node's material and a coating
  for all its faces. A node of several parts takes their smallest
  element size and the first thickness and conductivity given. The
  model and the preview's figure with its JSON (about 50 ms for 2500
  elements) are made in a `SerialWorker`, about 0.3 s after the last
  change; Generate is enabled only for a current
  preview. The choices go into the section's usual records, so the file
  format does not change. Rationale: the owner's choice; a saved recipe
  would change the format and can come later. `thermal --generate`
  keeps only `--element-size`.
