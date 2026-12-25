## Monte Carlo "Later" items MC-L1 to MC-L3 (2026-12-20)

The three Monte Carlo items of `BACKLOG.md` "Later". The work ran under
the owner's standing permission (2026-12-13). The scenario file and the
batch summary do not change. The golden files are byte-identical.

- **Decision MC-54: an orbit batch has envelopes of its altitude and
  offsets.**
  - `to_result_set` adds `<sc>.monte_carlo.altitude_envelope` and
    `<sc>.monte_carlo.<radial|along_track|cross_track>_offset_envelope`:
    `percentile_envelope` over every run, by the batch's percentiles and
    method. **Why:** the same function and model as the thermal and
    operations envelopes (MC-50), so a P95 means the same on every page.
  - Every run, not only the first `MAX_PLOTTED_RUNS`. **Why:** the
    plotted runs are a display limit; a percentile of a part of the runs
    would be another number.
  - The Plots tab features the along-track and altitude envelopes. The
    spread (1-sigma) stays the first plot. **Why:** a user who reads the
    spread keeps it; the envelope adds what it cannot say.
- **Decision MC-55: Add cases... in the window runs `add_cases` in a
  child process.**
  - Results › Monte Carlo has **Add cases...**. It asks for the number
    of cases (a number dialog; the default is the most that a
    requirement with an allowed probability still needs,
    `runs_to_show` minus the runs evaluated, else as many cases as the
    batch has). The main window runs `engine.monte_carlo.add_cases` in
    a spawned child (`gui.monte_carlo_process.run_addition`), as a batch
    runs. **Why:** Basilisk's Controller needs a main thread (as for a
    batch); the dialog is one number, and the default is the number a
    user needs to choose.
  - `monte_carlo_case.add_cases_refusal` checks first, on the GUI
    thread, without Basilisk: the batch's scenario hash, random
    sampling, an orbit batch with its summary, and the case limit. The
    refusal is a row of the Problems panel, as a refused case's.
    `add_cases` checks again. **Why:** a refusal before anything runs
    leaves the views as they are; the engine stays the backstop.
  - The progress counts the files in `.adding-cases`. Cancel ends the
    child and its processes and deletes `.adding-cases`; the batch stays
    as it was. **Why:** `add_cases` changes the batch only after every
    added case ran and was read (MC-53), so there is nothing to keep.
  - Run this case takes the batch's number of cases from its
    provenance (`monte_carlo_settings.num_runs`), not from the scenario.
    **Why:** an added case is a case of the batch, and adding cases does
    not change the scenario (its hash must stay the batch's).
  - Only an orbit batch of random draws. **Why:** `add_cases` refuses
    the others (MC-51, MC-53).
- **Decision MC-56: the Requirements tab plots a requirement's
  convergence.**
  - Picking a requirement plots `requirement_convergence`: the
    estimate k/N and the upper bound after each case, in case order,
    as step lines, and the allowed probability as a dashed line. The
    subtitle gives `runs_to_show` and the runs evaluated now. **Why:**
    the command line's convergence table (MC-49) in the window; the last
    point is the table's row.
  - The first requirement is picked only when the tab is shown. **Why:**
    a plot's web view costs a Chromium renderer.
- **Decision MC-57: a custom outcome's series is picked from what the
  spacecraft records.**
  - The Series field is an editable list of
    `engine.series_names.expected_series_names` for the spacecraft
    picked, by their names after `"<spacecraft>."`. It follows a change
    of spacecraft. **Why:** the same prediction as the Report step's
    list; a Basilisk test compares it with real runs of every template.
    This replaces the reason of MC-48 for a typed name.
  - A typed name stays allowed; a note under the field says when the
    prediction does not list it. **Why:** the prediction can miss a
    series that a plug-in adds; a run without the series gives no value,
    as before (MC-48).
