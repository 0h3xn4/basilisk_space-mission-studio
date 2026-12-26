## Place a widget before it is shown (2026-12-26)

- **STRAY-1:** a widget gets its parent (through its layout) before
  `setVisible(True)` or `setHidden(False)`. Shown with no parent, a
  widget is a top-level window for a moment. That window takes the
  activation and the focus of the field the user types in. The offscreen
  platform showed this as a flaky `tests/gui/test_typing_errors.py`;
  Windows also activates a new top-level window. Rationale: the smallest
  change that removes the cause.
- Fixed in `EmptyState`, `DataTable`, `ParamForm`, `NumberListEditor`,
  the Timeline's kind boxes, the workspace intro, Home's Learn, the
  spacecraft form's notes and the results card.
  `EmptyStack.hide_while_empty` keeps a widget with no parent hidden, and
  shows it when a layout takes it.
- `tests/gui/test_no_stray_windows.py` builds the whole window: start-up,
  a template, every area and every section of the spacecraft form. It
  fails on each widget the app shows with no parent, so new call sites
  are caught too.
