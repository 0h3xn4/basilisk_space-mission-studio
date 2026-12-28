## The project's own tests need no program from Microsoft (WIN-10, 2026-12-28)

- **Decision WIN-10: on a Windows CI runner, each pytest process starts
  `tests/crash_debugger.py`, a debugger of about 200 lines of Python. At an
  unhandled exception or a fail-fast it writes the exception and the stack
  of every thread to `<worker>-<pid>.native.log`.** It replaces
  Sysinternals ProcDump, `cdb` and Microsoft's symbol server (decision
  K44-6). The owner wants nothing proprietary from a big company. The
  stacks are walked with `dbghelp.dll`, which is a part of Windows itself.
- **Why not GDB:** it is free software, but it writes no crash dump on
  Windows. It also has no debug information to use here, because the
  libraries of the Windows version are stripped. Its stacks would name the
  same exported functions.
- **What is lost:** the dump file, and the names of functions inside
  Windows' own libraries that are not exported.
- A deliberate fail-fast still checks the evidence before the tests, and
  the job fails when the stack is missing. Two tests now crash a worker on
  Windows and look for its stack in the log.
