## Freed objects that share an id (2026-12-25)

- New `tests/test_pipeline.py::test_the_snapshot_keeps_every_connection_when_freed_objects_share_an_id`
  gives every object the same id in Basilisk's message walk. Template 01
  must still have both connections and only the epoch input unresolved
  (decision PG-1). It failed before the fix with no connection at all.
  `tests/test_cli.py::test_pipeline_prints_the_modules_in_execution_order_as_text`
  failed this way in CI twice in one shard of PR #549.
