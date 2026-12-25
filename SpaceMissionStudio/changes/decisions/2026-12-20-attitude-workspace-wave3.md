## Attitude workspace, wave 3 (AW-7 to AW-10, 2026-12-20)

Slices A-2, A-3 and A-4 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.1 and §7),
approved by the owner on 2026-12-19. They use the kit parts of the
Orbit slices (ORB-7 to ORB-9).

- **AW-7: Attitude, Sensors and actuators and Navigation are borrowed
  through the area's `SectionBorrower`.** In orbit-only mode the form
  hides Attitude and Sensors and actuators, so their pages
  (`AttitudeSectionPage`) show "Needs Full attitude" with **Switch to
  Full attitude**, the Thermal model section's own switch (Undo brings
  Orbit only back). Navigation stays, as in the form. **Why:** a hidden
  tab moved into a page would edit values the run does not use.
- **AW-8: the model analyses are split by subject: each workspace shows
  its tables in a `ModelAnalysesWidget(tables=..., sizing=..., lazy=True)`
  of its own, fed the run by `MainWindow._set_model_analyses_tab` through
  `MainWindow.model_analyses_views`.** Attitude takes the disturbance
  torques with the momentum and the sizing (Actuator sizing) and the
  sensor blinding (Results). A lazy view computes its report only when it
  shows. Results › Model Analyses stays until X-1. **Why:** the review
  (WK-09, §5) gives each table to its subject; one widget with a filter
  keeps the traces, the Save... and the margin as they are.
- **AW-9: the wheel jitter estimate stays on the Pointing budget page.**
  **Why:** it is a pointing budget contributor (WJ-1); the review's
  "wheel jitter per wheel" is already there, one page above.
- **AW-10: Edit attitude control opens Attitude › Attitude**, as ORB-10.
