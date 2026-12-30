### Changed

- **No more JSON boxes in the forms.** The box "Advanced: other parameters
  (JSON)" is gone from the pointing parameters, the control gains, and each
  sensor and actuator. A scenario that sets a parameter without a field
  keeps it. The page names it, and you can change it with **JSON** at the
  top of the Scenario page. The files and the results do not change.
- **A pointing mode without parameters only says so.** The note about
  unticked parameters and **Reset to template** do not show there.

### Added

- **Fields for two parameters that only the JSON box could set.** A
  reaction wheel has a **Location**, which its jitter uses. A thruster has
  **Apply the minimum on-time**. Without it, a run does not use the
  **Minimum on-time**, as before.
