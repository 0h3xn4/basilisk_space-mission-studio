## The 3D model editor as workspace pages (MWS-1 to MWS-7, 2026-12-19)

Slice M-2 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.5 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. No file format,
no simulation result and no existing workflow changes.

- **MWS-1: the pages embed the window's editor, not a copy of its
  parts.** `ModelEditorDialog.embed` takes away the window frame;
  `model_editor_dialog.shown_in(host)` sends an editor that shows into the
  host page. The spacecraft list still opens, applies, renames and closes
  every editor (`open_model_editor`). **Why:** one editor per spacecraft
  wherever it shows, and the file of the spacecraft list (owned by
  another slice) stays as it is.
- **MWS-2: the pages keep the editor's copy and its explicit apply.**
  OK is **Apply to** *spacecraft* and Cancel is **Discard changes**; both
  emit `accepted` and `finished` as before, so the owner applies the
  model as it did. After either, the page opens a fresh editor of the
  scenario's model. **Why:** live edits into the scenario would change
  what OK means in the window, and need changes in the spacecraft list.
- **MWS-3: an editor open in a window is not moved by itself.** The page
  says so and offers **Move it here**; **Open in own window** goes the
  other way. **Why:** the user opened the window; the app does not take
  it away without a click.
- **MWS-4: Parts is a page; each bottom tab is a page of its own, named
  as the tab** (`TAB_TITLES`). On Parts the tabs give their height to the
  parts, the form and the view; on a tab's page the tab shows under the
  view, without its tab bar. **Why:** the review lists them as pages;
  the view stays in sight while a pose, a mount or a measurement changes.
- **MWS-5: embedded, the editor's own shortcuts are off, and it takes the
  same keys only while the focus is in it** (a `ShortcutOverride` on the
  editor). **Why:** Ctrl+Z, Ctrl+Y and Ctrl+N are the main window's too,
  and a key bound twice fires neither. Esc and Enter do not discard or
  apply on a page.
- **MWS-6: Apply is not in the accent, and the page has no default
  button.** **Why:** the top bar's Run is the one accent of a view (UI
  audit UI-03), and Enter in a field must not apply the model.
- **MWS-7: the area is registered after Software with id `model`, label
  "Model", no Ctrl key and no Go command, by
  `MainWindow._register_model_area`, until the workspace kit (slice W0-2)
  places it and gives it its Go command, shortcut and menu place.** An editor on the pages whose
  spacecraft is removed is discarded: its model has nowhere to go.
  **Why:** W0-2 owns the rail order and the shortcuts; this keeps the two
  slices apart.
