### Changed

- **Home gets you back into your work at once** (home screen review 2026-12, Burki approved 2026-12-16). The Start column now leads with **Continue**: the scenario you opened or saved last, its folder, its last save and what it is, with the one accent button (`Enter` on Home, `Ctrl+Shift+O` anywhere, **File › Continue Last Scenario**). On the first start, **Start here** takes its place: the starter template 22 and one instruction ("Open it, then press Run"). **New blank scenario** and **Open a scenario file...** follow as secondary buttons; **Open template** is secondary too. The Start column is wider (360 px), so names are no longer cut.
- **Recent scenarios open with one click** and show three lines: the name, the folder and last save, and what the scenario is (read one file at a time, so Home never waits). `Alt+1` to `Alt+9` open the entries shown.
- **After a crash, the recovered work is a card on Home** (**Restore**, **Discard**), not a box that must be answered before the window can be used.
- **The window opens faster**: 2.5 s instead of 3.0 s to Home on a 4-CPU Linux machine. Each area's content is now put into its page once, not moved four times while the window is built.
- **The reference-data question shows only when a file needs attention** (missing or out of date). When every file is in order, Home starts without the card.

### Added

- **Pin a recent scenario** (the pin at the right of an entry, or the right-click menu): pinned entries stay at the top and never drop off the list; **Clear** keeps them.
- **A filter for the recent scenarios** once more than three are listed (`Ctrl+F` on Home).
- **Learn on Home**: a folded section with the user manual, how the app computes, the keyboard shortcuts and the command palette, with **Hide**. **Settings › Layout › Home** shows it again.
- **Settings › Layout › At start**: **Show Home** (the default) or **Open the last scenario again**, to skip Home.
- Four Lucide icons from the bundled `lucide-static` 1.52.0 archive: pin, pin-off, history and book-open.
