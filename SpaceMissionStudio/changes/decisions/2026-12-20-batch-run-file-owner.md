## Monte Carlo run files: owner check instead of a keyed hash (AR-7, 2026-12-20)

Audit BLD-01 asked for a second layer after #431: a keyed hash (HMAC)
on each pickle the tool writes, with a key per account. Burki decided
"HMAC later" on 2026-12-12. Since #431 the tool reads only the
`run<N>.data` pickles that the same call had Basilisk's Controller
write (`collect_batch`). The summaries it shows are pickle-free.

- **AR-7 Before unpickling a run file, `collect_batch` checks who could
  have written it.** `monte_carlo.unpickle_allowed` wants a regular
  file, not a link. On POSIX the running account must own it, and not
  every account may write it. A refused file is logged, and its case
  counts as not finished.

  **Why:** one way in is left. In a shared batch folder, another
  account could swap a file in after the Controller wrote it. That file
  is owned by the other account. A keyed hash cannot close this gap.
  Basilisk's data writer writes the files in its own processes, so the
  tool could sign them only after the swap. Signing at write time would
  mean changing Basilisk, which this project does not do.
- **The keyed hash is not built.** **Why:** it would only show that a
  batch was made by the same account. A colleague's batch carries the
  colleague's key, so a received summary could not be checked with it.
  It would only stop `--add-cases` on another account's batch, which
  the manual recommends. Checking a received summary needs signed
  batches with exchanged keys; `docs/reference/limitations.md` says so.
- Windows has no POSIX owner, so there only the link check applies
  (security analysis S-04 residual). A group-writable file passes,
  because Ubuntu's default umask (002) makes every file group-writable.
