### Added

- **A process guard for user programs** (firmware in the loop, slice
  FIL-07). `spacemissionstudio.fil.guard` starts a user program under
  limits: memory (1 GiB by default), processor time, 64 open files, no
  core file, 16 MiB of output. The environment is cleaned,
  and the run folder is the temporary folder. On Linux the program also
  gets its own network namespace where the system allows one. On
  Windows it runs in a Job Object that ends it with the app.
- **Each guarded failure has its reason.** A crash, a hang, endless
  allocation and a flood of output each end as an error with the
  reason. The guard lists the measures that were in force. Exports
  from this version on carry `generated/fsw_guard.h`: `fsw_host sil`
  sets the limits named in `SMS_FIL_LIMITS` before any flight-software
  code runs. Without that variable nothing changes.
