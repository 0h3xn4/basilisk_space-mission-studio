## A closed window does not wait for its worker's job (SRelD K-44, K44-15, 2026-12-18)

- **K44-15. The jobs of every `model_worker.SerialWorker` run in one pool
  of the module, which no window owns.** Before, each worker had its own
  `QThreadPool`, a Qt child of the worker and so of its window. Qt's
  deletion of a pool waits for its running job, on the GUI thread: the
  3D model editor closed during a long file read (a STEP export, review
  ME-10) froze the whole window until the read ended (follow-up of
  K44-14, PR #499). Now the window is deleted at once, the job ends
  later, and its result goes nowhere: the module calls the worker only
  while its Qt object lives. A worker still runs one job at a time, as
  before. Rationale: design rule 6 (never freeze); no result, file
  format or simulation changes.
- **The module keeps each job, what it refers to and its result (or its
  exception) until the GUI thread has seen the job end.** The worker
  thread lets go of its own references before it reports the end, so
  the last reference always goes on the GUI thread. Before, the pool let
  the job go in its thread: a widget that only a job still held would
  have been freed there, the crash class of K-44. Rationale: K-44's rule
  (Qt objects are freed on the GUI thread) also holds for a job whose
  window went.
- **The application waits for the jobs still running when it quits**
  (`aboutToQuit` -> `model_worker.wait_for_all`), so no worker thread
  runs Python while the interpreter shuts down. A quit during a long
  read waits for it, as the closed editor did before. The pool runs at
  most `MAX_THREADS` (64) jobs at once, more than the open windows'
  workers need; it makes a thread only when a job needs one. Rationale:
  the simplest safe end; a cancellable read is a larger change.
