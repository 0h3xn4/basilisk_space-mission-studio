## FE-1 to FE-6: forms for the firmware section (2026-12-26)

**Context.** The owner's rule of 2026-11-29 is that every feature works
from the app. Some values could only be edited in the scenario file
(`docs/reference/feature-access.md` called it Backlog). They were a
project's plant values, own cases, bus and some build flags. The SIL
criteria and faults were the others. The interface
is rebuilt in C++ after 2.33.0, so the forms are plain.

**Decisions.**

- FE-1: Software › Firmware gets a Setup tab, a page and not a dialog
  (a wizard is the one place for a modal dialog). An edit stays in the
  form until Apply. Apply checks the whole section as Validate does and
  gives it to the **Scenario** area, one Undo step. A refused value is
  named with its place, and nothing changes.
- FE-2: the forms write only the fields the file already has. Neither
  the file format nor a result changes. An Apply with no change gives
  no new section, so no Undo step and no file change.
- FE-3: the cases are one table; the selected case's criteria, faults,
  profile and dispersions are tables below it. Each case keeps its own
  rows while another case is shown. The page refreshes after every edit
  elsewhere: the same project again keeps the edits not applied.
- FE-4: Copy the standard cases makes the cases that run now the
  project's own. They are the same cases until a value changes.
- FE-5: the SIL criteria are a page of the Software area, one
  spacecraft at a time. Its criteria and its faults are separate
  tables, so a later list (the SIL commands) can go below them. An
  entry with no criterion and no fault is left out, as it does nothing.
- FE-6: a plant value left blank is the default and is not written. A
  value is a whole number where the default is one.

**Consequence.** The firmware row of the feature-access page is OK, and
the strict editability test names the tests of these forms.
