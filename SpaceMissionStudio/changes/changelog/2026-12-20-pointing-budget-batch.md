### Added

- **Pointing errors over a Monte Carlo batch** (backlog item PEB-D,
  decisions PE-38 to PE-43). A batch of a scenario with a pointing
  budget keeps each run's attitude error. **Attitude › Pointing budget**
  then shows, under **Measured over the Monte Carlo batch**, the
  absolute, mean and relative errors over the runs of the batch that
  Results › Monte Carlo shows, by each requirement's interpretation:
  the worst run with how many runs miss the limit (temporal), the
  largest over time of the value across the runs (ensemble), or all
  samples together (mixed). A crashed run counts as not meeting the
  requirement. On the command line: `budgets --pointing --batch DIR`.
