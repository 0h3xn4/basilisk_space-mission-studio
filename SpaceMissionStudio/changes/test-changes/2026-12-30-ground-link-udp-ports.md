## The ground link tests take ports that UDP may use too (2026-12-30)

- `free_port` in `cpp/tests/ground_link_runs.py` checked its ports for TCP
  only. Two UDP tests then failed to open their port on Windows with
  WinError 10013 (develop's C++ run on c1cc77b97). Windows keeps ranges of
  ports apart for each protocol, so a port that TCP may use
  can be one that UDP may not.
- `free_port` now opens each port for TCP and for UDP, and takes another
  one when either is refused. A new test refuses UDP its first port and
  failed before the change.
