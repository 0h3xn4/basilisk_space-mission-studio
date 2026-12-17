### Added

- **Follow a SIL run live, and stop it early** (FSW review SW-15,
  FSW-UX-15). While a SIL run goes, **Software › SIL runs** shows the
  step, the simulated time and the largest residual so far with its
  signal, and plots the residuals and the program's commands so far.
  A new **Stop above** option on the SIL form ends the run at the first
  residual larger than a value, as a failed run that names the signal,
  the step and its inputs. The comparison keeps the steps run before
  the stop. It is off by default, and it is remembered with the other
  SIL choices.
