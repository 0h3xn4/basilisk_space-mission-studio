## Copy as script on Compare and Monte Carlo (TR-135, 2026-12-26)

Release R3, the backlog item "Compare and Monte Carlo: Copy as script"
that decision TR-133 left.

- **Decision TR-135: Compare and Monte Carlo copy scripts that run again.**
  On Compare, the script holds each ticked run's scenario as it ran. It
  also holds the project parameters from the run's provenance. It runs
  each scenario with `api.run`. Then it calls `api.compare` of the
  oldest ticked run (the base) with each other run, as the page does.
- The Compare script prints each summary figure of the base and of the run, and their
  difference. It also prints the count and total minutes of each event.
  The button is off until two readable runs are ticked.
- On Monte Carlo, the batch folder records only the SHA-256 of its
  scenario. So the script takes the scenario open when its hash is the
  batch's, the check of Run this case. For another scenario the button
  is off.
- The Monte Carlo script runs `api.monte_carlo` into a new temporary
  folder. The work sits under `if __name__ == "__main__":`, because the worker
  processes of the batch import the file again. The script prints the
  runs and the failed runs. It prints the spreads and altitudes at the
  end for each spacecraft, and the requirements met when the batch
  judges any.
- A thermal or operations batch has no script: their own pages run
  them. Both buttons sit at the end of a row with `copy_as_script.row`
  (TR-134), so neither page gets wider.
