## 2026-12-29: stored commands and limits in cFS

Milestone M5 of `docs/cfs/CFS_PLAN.md`, section 8. These choices are new, or
differ from the plan:

- **CFS-55 The scenario says who decides the mode changes.** `cfs.limits.decided_by`
  is `app` or `cfs`. With `cfs` the run needs a cFS and does not start without
  one. In silence, a run without mode changes would look like a correct one.
  This is the one setting of the block `cfs` that can change a result.
- **CFS-56 The app still computes when it would have made each change.** The
  report puts it beside the event of LC and the command. So a cFS with the
  tables of an older scenario is found, and named.
- **CFS-57 A change from any mode is one limit for each mode.** LC then counts
  anew after another change, as the app does, and `SET_MODE` can carry the
  mode that it starts from. It needs more relative sequences. A user whose cFS
  has more than 4 says so in `cfs.limits.sequences`.
- **CFS-58 The run starts 0.05 s before the wake-up of SC.** The app sees this
  wake-up on the bus and chooses the start of the run. A stored command came
  1 s after its time before, and comes 0.1 s after it now. This is done only
  in a run that starts a plan or lets cFS decide.
- **CFS-59 A sequence has 800 commands.** The plan said 1000. The buffer of
  SC has 16000 octets, and one command takes 20.
- **CFS-60 Loads and maneuvers are left out, with the reason.** The plan had
  the loads as `SET_DEVICE_POWER`. But a load belongs to an activity, and the
  flight software has no device for it.
- **CFS-61 The run loads the tables and waits for the words of cFS.** It does
  not start when cFS TBL or SC refuses a table. At its end it stops the
  sequence, so that the next run gets no command of this plan.
- **CFS-62 HK and DS get entries, not tables.** Their tables in a cFS have the
  entries of all its apps. A table of the app would remove those.
- **CFS-63 Files that a scenario does not need any more go away.** The build
  of cFS would take an old table from the folder. The app removes only a file
  that it wrote and that nobody changed.
