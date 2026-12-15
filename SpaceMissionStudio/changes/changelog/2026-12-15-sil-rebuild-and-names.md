### Fixed

- **A rebuilt flight-software program no longer blocks every SIL run**
  (review FSW-UX-01, -03, -04, -09). Before, after a rebuild, **Run**
  said "start the run again" each time, and the only way out was to
  pick the file again. Now **Run** reads the program again: a rebuild
  shows "Rebuilt" with the new file's time and SHA-256 in the form and
  clears the trust tick; tick it and run. **Run › Run** finds a build
  made while the app is open (when the `build` folder changes, and when
  the page is shown). Each refusal says its own cause (not built yet,
  not a program, not ticked) and shows on the **Flight Software** page
  as "SIL run not started" with the full reason.
- **The export card keeps saying "Not saved" until you save** (review
  FSW-UX-05). The hint "save the scenario to keep the record" went away
  after a third of a second. The SIL panel now also says whether its
  program was built from the export, with the export's time and state
  (FSW-UX-17).

### Changed

- **SIL signals have names in words** (review FSW-UX-11, -12):
  "Commanded torque, body x" instead of
  `mrpFeedback_cmdTorqueOutMsg.torqueRequestBody[0]`, which stays in the
  tooltip and in **Ctrl+C**. The residual plots are in a new plot group,
  **Flight software**, with titled axes and named lines. The largest
  residual's tile shows the value and unit, and the signal on its own
  line. The report, its JSON and its CSV keep the message names.
