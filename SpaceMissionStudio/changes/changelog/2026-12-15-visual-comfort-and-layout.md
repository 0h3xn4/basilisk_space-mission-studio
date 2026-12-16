### Added

- **A Dim theme** (VC-07). View › Theme › Dim and Settings › Appearance
  offer a calm low-light theme beside Light and Dark: grey surfaces
  (#212429) and body text at about 11:1 instead of 16:1, with its own
  plot colours. Light and Dark keep their look; System still picks light
  or dark.
- **Settings › Appearance names the largest UI scale at which the
  window fits this screen** (VC-01): 150 % on 1280 x 720, 200 % on
  1920 x 1080.

### Changed

- **An error you are still typing shows at the field only** (VC-06,
  rule G8). The banner and the problem counts follow when you leave the
  field, pause for a second or save. The Problems panel no longer opens
  by itself; the status bar's count shows the problem. In the spacecraft,
  ground station and propagation forms the banner sits below the form,
  so the field you type in does not move.
- **Every plot colour of the dark theme is 4.5:1 on the plot background**
  (VC-09; slot 1, which draws every single-series plot, was 3.2:1). The
  order and hue families stay, and the colour-vision checks still pass.
  The 3D View and the live map take the new colours too.
- **Status colours of the light theme are a little darker**, so they
  pass on a hovered or selected row too (VC-10; a warning icon on a
  hovered row was 2.86:1). Links on a selected row and disabled text
  (now 3:1) are checked as well.
- **Error and warning notifications stay at least 10 s, wait while the
  mouse is over them, and are logged and shown in the status bar**
  (VC-05).
- **Budgets › Equipment shows the power modes, system modes and power
  settings as tabs** below the equipment list (VC-13). A mass source that
  every item shares is shown once above the list; **Edit Sources** shows
  the column.
- **Reduce motion follows the system's animation setting** until you set
  it, and with it on the busy bars stand still (VC-14).
- Unticked attitude gains show four significant figures, as the legend
  beside them does (VC-11).

### Fixed

- **The main window no longer grows past the screen** at UI scale 150 %
  or 200 % (VC-01): a page that needs more room scrolls inside the
  window, and so does the navigation rail.
- **The Inspector leaves the page its room in a window narrower than
  1455 px**: it opens at 22 % of the window (282 px at 1280 px) and keeps
  a width you drag it to. Normalize goes under a vector's boxes, and the
  template wizard's hints under their fields, when the line has no room.
- **Dialogs fit the screen at every UI scale and cut off no text**
  (VC-02 to VC-04): the Walker constellation, ROE formation, IDM import,
  project import report, phasing, propagation setup, startup fetch and
  other dialogs scroll their body instead. The 3D model editor's view
  bar wraps onto a second line in a narrow view.
- Compact empty states (the Trace and Inspector panels) show all their
  lines in a narrow panel (VC-08).
- The top bar leaves out the source, then the save state, before it cuts
  the run state; the run phase in the status bar has room for a mission
  sequence step; Home's template filters go under the title in a narrow
  column (VC-12).
- An edit still waiting in a spacecraft's or ground station's form when
  the list changed elsewhere (a rename, Add, Undo) no longer raises an
  error.
