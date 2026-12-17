## Live SIL panel and "Stop above" (FSW review SW-15, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| SW15-1 | The live state (`sil.runner.LiveState`) is built in the progress callback that `run_live` already calls, and sent to the GUI by the run worker's new `sil_live` signal | No new thread or timer; the run's own progress chunks set the update rate, as for the other live plots |
| SW15-2 | The live plots use the comparator's samples (the same times as the report's residuals), with the program's commands sampled at those times; the commands are not added to the report | No format change; at most `MAX_SAMPLES` points per signal however long the run is |
| SW15-3 | "Stop above" compares each step's largest residual, in each signal's own unit, with one value; a step over it ends the run through the failure path (`SilRunError`, phase "step", with that step's inputs) | The same report, Last inputs tab and saved files as any failed run; a limit per signal can come later if users ask |
| SW15-4 | "Stop above" has no CLI flag; the CLI keeps `--max-error`, which checks the whole run at the end | A CI check wants every residual over the limit, not the first; the CLI's options and exit statuses stay as they are |
| SW15-5 | "Stop above" is off by default and is remembered per scenario and spacecraft with the other choices (SW09-1) | An unchanged default keeps every existing run as it was |
