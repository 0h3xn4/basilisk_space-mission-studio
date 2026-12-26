## STORE-1: a stored thermal solve is read again while another process holds it (2026-12-26)

**Context.** On a Windows CI runner, a test read a stored thermal solve
right after the store renamed it into place. Opening the JSON file
failed with a permission error, though the solve was written only once.
Another process, most likely the virus scanner, held the new file for a
moment. A user's machine can do the same.

**Decision.** `run_store.load_thermal` reads its two files through
`_read_shared`. On Windows a permission error is tried again, up to 10
times, 0.1 s apart. On other systems, and once the tries are used up,
the error is raised as before.

**Consequence.** A file held for a moment reads after a short wait. A
file that stays refused still gives "does not read" after about a
second.
