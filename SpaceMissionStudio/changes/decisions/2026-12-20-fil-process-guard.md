## The FIL process guard (FG-1 to FG-6, slice FIL-07, 2026-12-20)

Slice FIL-07 of the firmware-in-the-loop plan builds the isolation of
decision FIL-12 (design section 12.2) in `fil/guard.py` and the harness
header `fsw_guard.h`.

- **FG-1 The harness sets its own limits from one variable.** The guard
  names the limits in `SMS_FIL_LIMITS` (`as`, `cpu`, `nofile`), and
  `fsw_guard_apply` sets them with `setrlimit` before any user code
  runs. A core file is always off. Without the variable nothing changes.
  **Why:** the harness is generated, so the limits are in force before
  user code; Python's `preexec_fn` is not safe in a program with
  threads, such as the GUI.
- **FG-2 The hard processor time limit is one second over the soft
  limit.** **Why:** with equal limits Linux sends `SIGKILL` at once, and
  the reason then names no cause. One second later, `SIGXCPU` arrives
  first and the report says "processor time limit exceeded".
- **FG-3 Windows: start suspended, then the Job Object, then resume.**
  The job has a memory limit, a processor time limit, "kill on job
  close" and "die on unhandled exception". The program resumes through
  `NtResumeProcess`. **Why:** `subprocess.Popen` gives no thread handle;
  a process put in the job after it starts would run some code with no
  limit; "die on unhandled exception" stops the Windows error dialog
  from holding a crashed program.
- **FG-4 The network namespace comes from `unshare --user --net`,
  probed once.** **Why:** the kernel decides whether an unprivileged
  user may create the namespace (Ubuntu 24.04 restricts it). Where the
  probe fails, the measures say "Network: not blocked" and give the
  reason. Windows has no per-process block without administrator rights,
  and the measures say so.
- **FG-5 Output goes through a pipe and a thread, with a cap.** The log
  in the run folder holds at most 16 MiB by default. Past it, the guard
  stops the program and says why. A report keeps the last 4000
  characters, as the SIL runner does. **Why:** design section 12.4
  ("output flooding"); one path on every platform.
- **FG-6 A crash that a failed allocation can cause names the memory
  limit.** A segmentation fault, a bus error, an abort, a kill and their
  Windows codes are such crashes. After one, the reason adds "the memory limit was 1 GiB, and
  an allocation over it fails". **Why:** an allocation at the limit
  returns no memory, and most programs then crash. The guard cannot
  know the cause for certain, so it gives the fact, not a verdict. Two
  exit statuses get words: `SIGXCPU` and the Job Object's
  `ERROR_NOT_ENOUGH_QUOTA` (0x718), both "processor time limit
  exceeded".

  Windows can also end such a program with `STATUS_QUOTA_EXCEEDED`
  (0xC0000044), so that status gets the same words (seen on CI).
