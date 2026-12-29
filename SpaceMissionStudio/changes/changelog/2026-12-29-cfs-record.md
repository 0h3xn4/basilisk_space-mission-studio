### Added

- **A run with NASA cFS can be repeated without cFS** (cFS interface,
  milestone 6). Each run writes its messages to `cfs_messages.txt`. **Repeat
  without cFS** on **Results › cFS**, or `run --repeat-commands
  cfs_messages.txt`, runs again with them. The results are the same, bit for
  bit, and the run does not wait for real time.
