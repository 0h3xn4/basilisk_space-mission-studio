## No widget is deleted while Qt restyles the application (SRelD K-44, 2026-12-16)

The CI watch found a crashed Windows test worker on PR #474 (job
153691360173): an access violation in `apply_theme`, at the new sheet of
`set_app_style_sheet`. The dump's native stack is `QPalette::operator=`
on a null palette under `QStyleSheetStyle::polish` (by its place among
the unexported frames) under `QApplication::setStyle`. `setStyle`
restyles from a copy of the list of all widgets made before it starts;
a widget deleted during the walk stays in the copy and is read later.
A Linux script that deletes a widget at that point crashes the same way
(`QWidget::style()`, SIGSEGV). Python code runs during the walk (the
app's style polishes each widget; event filters see style and palette
changes), and Python can delete a widget there. A probe on the whole
Linux GUI suite saw no widget destroyed during a restyle, so what
deleted the widget on Windows is not known.

- **K44-13. `theme.widgets_kept_alive(app)` wraps every app-wide
  change of a theme switch** (`setStyle`, `setFont`, `setPalette` and
  both `setStyleSheet` calls of `set_app_style_sheet`). It deletes the
  widgets waiting in `deleteLater` first, but only when no event loop
  runs on the thread (start-up, scripts, tests; Qt WebEngine does the
  same for its own widgets); it holds the automatic garbage collection
  until the end and gives it back as it was; and each change holds a
  Python reference to every widget there is when it starts, so a
  widget that Python owns and drops meanwhile is deleted after that
  change. **Why:** these are the ways Python can delete a widget while
  Qt walks its copy; a running event loop is left alone, because a
  delete there could reach an object whose code is still on the stack.
  It costs nothing measurable (a switch of the main window, about 4200
  widgets: 530 to 800 ms before and after, offscreen, Linux). The
  application already collects garbage on its GUI thread only
  (`background_threads`), so the collector path was open mainly for
  scripts and tests; the dropped-window path was open everywhere.
- **The stress test runs in a child process** with the main window and
  the automatic collection on (`tests/gui/test_theme_switch_stress.py`):
  on each style change a widget's content is replaced and the old
  content dropped (a reference cycle and a window whose last reference
  goes), for 12 switches. Before K44-13 the child crashed (SIGSEGV,
  every run, Linux); with it no widget is destroyed during Qt's
  restyle.
