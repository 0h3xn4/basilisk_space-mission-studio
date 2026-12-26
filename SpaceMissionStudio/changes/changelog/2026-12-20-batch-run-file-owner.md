### Security

- **A Monte Carlo batch reads back only run files your account wrote**
  (decision AR-7, audit BLD-01). On Linux and macOS a run file is
  skipped when another account owns it, every account may change it, or
  it is a link. Its case counts as not finished, and the log
  says why. Before, the batch read every run file in its folder.
