## Documentation screenshots for 2.29.0 (2026-12-18)

- **DS-1. The capture script gives Qt an offscreen screen of at least
  1920 x 1080 px.** The offscreen platform's own screen is 800 x 800 px,
  and Qt cuts a wider dialog to it. So the pictures showed the 3D model
  editor, the IDM-CIC import and the Customize dialog cramped. The
  script writes a screen configuration to a temporary folder and points
  `QT_QPA_PLATFORM` at it, only on the plain `offscreen` platform.
  Rationale: the dialogs open at the sizes users see; no app code
  changes.
- **DS-2. The thermal map shows template 33 as it opens: the hottest
  temperatures over the run, 12 bands, Plasma, auto range.** Template 48
  takes about 10 minutes to solve offscreen against 4 for template 33,
  and its picture is not clearer. Rationale: the default view is the
  one a user sees first.
- **DS-3. The Help menu is drawn on the main window's picture.** The
  menu is a window of its own, so `window.grab()` leaves it out; the
  script paints `menu.grab()` where the menu opened. Rationale: one
  picture shows where **Template files** is.
- **DS-4. The new pictures go in the how-to pages, and only the Help
  menu goes in the user manual.** The manual's images are copied into
  the package (`scripts/sync_help.py`). Rationale: the installers stay
  small.
