## Basilisk's message walk keeps what it meets (PG-1, 2026-12-25)

CI lost one connection of template 01 in the pipeline test twice in one
shard (PR #549). Basilisk's `GetMessageConnectionGraph` walks each
module's attributes and marks the objects it has seen by `id()`. Each
attribute read gives a new SWIG proxy, and the proxy is freed after its
visit. The next proxy can then get the same address, so the walk takes
it as seen and leaves its messages out.

- **PG-1 The snapshot keeps every walked object alive until the graph is
  made.** `engine.pipeline.snapshot` puts its own `id` in the namespace
  of Basilisk's `SimulationBaseClass` for the call: it keeps the object
  and returns its real id. A lock keeps two snapshots from overlapping,
  and the module's own `id` is back afterwards. **Why:** the framework
  is not changed (project rule), and the graph is otherwise right.
  Without a `_walkMessageLeaves` in Basilisk, nothing is put there.
