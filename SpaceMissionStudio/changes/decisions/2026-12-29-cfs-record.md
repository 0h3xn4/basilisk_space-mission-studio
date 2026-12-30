## 2026-12-29: the record of a run with cFS, and its repeat

Milestone M6 of `docs/cfs/CFS_PLAN.md`, section 11. These choices are new, or
differ from the plan:

- **CFS-64 The repeat reads the messages, not the commands.** The plan had
  the form of the ground link's record. With the octets of each message, the
  same code checks and acts on them. The events and the clock of cFS are
  there again too. `cfs_commands.txt` stays, for a person to read.
- **CFS-65 Each run with cFS writes its record.** A run with commands is not
  repeatable without it, and the user knows this only after the run. The
  window keeps the last 10, as for the traces of SIL.
- **CFS-66 `--repeat-commands` takes both kinds of record.** Its first line
  tells the app which kind a file is. One option repeats any run.
- **CFS-67 A repeat is refused when a number would mean something else.** The
  record has a hash for each list behind the numbers of the commands. Another
  value of the scenario is allowed, with a note in the report.
- **CFS-68 A thread of its own writes the file.** A step puts a line into the
  memory only. The steps are as punctual as without the record.
