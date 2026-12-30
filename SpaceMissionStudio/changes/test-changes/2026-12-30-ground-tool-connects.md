## Ground tools of the ground link tests (2026-12-30)

- `cpp/tests/test_ground_link_run.py::test_the_link_changes_no_result_and_loses_no_packet[49]`
  failed once in the Windows C++ job. The run's third port got no ground
  tool in 60 s. The re-run passed, and the cause is not proven.
- A run opens all its ports about 0.4 s after the tools start, here on
  Linux. So the tools' 30 s limit was not the cause.
- `free_port(count)` now checks as many ports as asked. The test asks for
  one per spacecraft, so three for template 49. Before, it checked two.
- One attempt to connect takes at most 5 s, so a hanging one cannot use
  up the tool's whole 30 s.
- A connection that comes back to itself is closed and tried again. That
  happens when the system gives an attempt the port it tries to reach.
- When no tool connects, the test now says what each tool did: its
  tries, the ports of its connection and its error.
- New tests: `free_port` finds three ports in a row, and a tool tries
  again after a connection to itself. Both failed before the change.
