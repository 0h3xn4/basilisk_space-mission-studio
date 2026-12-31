## NAV-7: tests find the stale text in the documents (2026-12-31)

- **The menus of the app and the User Manual agree.** A test opens the window
  and looks for each menu item in the section "Menus". It found items
  that the manual did not have, and one with an old name.
- **The page of the command line has each command.** The test takes the
  commands from the program itself. The page of the capabilities counts them.
- **An example of `validate` shows the scenario version of the app.** One
  guide showed version 38, and the app was at 49.
- **Not tested:** the text of buttons inside a page. A check by hand compared
  them with the running app.

## PIC-4: pictures taken again after 2.38.0 (2026-12-31)

- All 37 pictures were taken again from the app with its C++ parts. Only
  `mission_view.png` shows something else: the new card of values. The others
  differ in a time, a number of a run or a checksum, so they stay.
- `scripts/capture_screenshots.py` lets Qt delete the widgets that the app
  has dropped. Before, a picture could show an old text under the new one.
- New pictures: `trace_panel.png`, `pipeline.png`, `ground_link.png` and
  `payloads.png`.
