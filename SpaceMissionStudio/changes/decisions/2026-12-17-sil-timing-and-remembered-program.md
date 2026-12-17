## SIL timing and remembered SIL choices (FSW review SW-04, SW-09, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| SW04-1 | The GUI shows jitter as p99 - p50; the report's JSON keeps `jitter_s` as the standard deviation, and the CLI summary is unchanged | A report and CLI output change is an output change; the page is where the misleading number was read (FSW-UX-10) |
| SW04-2 | The histogram is kept in the in-memory report only (`SilReport.histograms`, removed by `to_json`), with 40 bins spaced evenly in log(time) | No format change; host stalls lie decades above the median, so linear bins would put every step in one bar |
| SW04-3 | The Timing tab uses the Monte Carlo view's `InsightPlot`, made the first time the tab is shown | One Plotly page component; a web view costs a Chromium renderer (design rule 6) |
| SW04-4 | Times in the Timing table are all in microseconds, three significant figures, never in exponent form | One unit per column header (design rule 4); round trips and step times differ by decades |
| SW09-1 | The program, link, deadline, timeout and wrapper are kept per scenario identity (`scenario_id`, else the file path) and spacecraft, in `settings.ini` under a hashed group `sil_run/<hash>` | Settings only, never the scenario file (review: no format change); the hash keeps paths and names out of the key syntax |
| SW09-2 | They are saved when Run accepts the form, not on each edit | "The last run's choices" is what the review asks for; a half-typed path is never remembered |
| SW09-3 | The trust tick and debug mode are never remembered | Security analysis S-15: each program is trusted in each form; debug mode makes the timing non-representative and must be a deliberate choice |
| SW09-4 | A remembered program that is no longer a file falls back to the export's build | The form always offers a runnable default |
