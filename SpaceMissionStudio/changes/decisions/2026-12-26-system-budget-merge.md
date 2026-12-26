## System Budget Studio merge, phases 2 to 7 (B-27 to B-40, 2026-12-26)

Burki asked for the rest of the accepted merge plan on 2026-12-26. The
decisions are in `docs/developer/system-budget-decisions.md`, B-27 to
B-40. The plan is `docs/developer/system-budget-merge-design.md`. The main
ones:

- **The run's use of the budgets is a choice (B-27, B-36).** The system
  modes as the bus load, and the Eb/N0 and attenuation tables, are off
  until the scenario sets them. No existing scenario changes a result.
  The `budgets` section goes to version 4; the scenario schema does not
  step.
- **An unknown load stops the run (B-29).** It is never counted as zero.
- **The published Eb/N0 values are checked by calculations in the tests
  (B-34).** The reference cases of the old tool are lost.
- **The report is in CSV, Markdown and PDF (B-39).** The project's
  coordinator (an assistant) chose the formats, not Burki. Qt writes the
  PDF, so there is no new dependency. Other formats can come later.
- **The import of System Budget Studio projects is dropped (B-40).** Burki
  deleted the old repository and said that nothing is left of it. There is
  no project to test an import with, and its file format is not
  documented here.
