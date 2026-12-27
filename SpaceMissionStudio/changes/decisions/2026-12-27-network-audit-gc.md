## The network audit's GUI session collects garbage as the app does (SRelD K-44, K44-16, 2026-12-27)

- **K44-16. `scripts/network_audit.py` installs `gui.background_threads`
  before its window, as `gui.app.main` does.** The session drives the real
  window, but it left Python's automatic garbage collection on. That
  collection runs in any thread. On Linux, a worker thread did 165 of the
  341 collections in the first 25 s of the session, and with the change it
  does none. Such a collection can delete widgets in a worker thread,
  which is the known cause of K-44. On 2026-12-27 the session ended with
  an access violation on Windows, 7 s after its start (job 161109664197).
  The log of that session was not kept, so the cause of that one crash is
  very likely, not proven. The app itself was not affected.
- **A failed session shows its log.** The session writes each thread's
  Python stack when it crashes, and the report ends with the last 60 lines
  of the log. The checks of the audit do not change.
