### Changed

- **The window shows Home in about 1 s instead of 2.6 s** (start-up review 2026-12). This meets the home screen review's target of under 1.5 s. The app first builds and shows Home, the navigation rail, the top bar, the menus and the status bar. It builds the other areas right after Home is painted.
- **Everything works as before while the other areas are built.** A command or a shortcut used in that moment waits for the area it needs. The whole window is ready after about 2.6 s, as before. When the app opens a scenario file given to it (`spacemissionstudio gui my.json`, **Open with**), it builds the whole window at once, as before. Measured offscreen on a 4-CPU Linux machine with `scripts/measure_start_up.py` (new).

### Fixed

- **Earlier sessions' runs are no longer listed twice** when a run is kept as the app finishes reading them at start. Qt still delivered the reader's result after the app had read it itself.
