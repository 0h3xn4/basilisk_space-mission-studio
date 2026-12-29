## 2026-12-29: ground link, live telemetry (GL-30 to GL-37)

Milestone 2 of `docs/ground-link/GROUND_LINK_PLAN.md`.

- **GL-30. The packets go out in a task of its own, last in each step.** It
  has the priority -1000, so it runs after every module that writes a value.
  Its modules get no random seed and write no message. The results are the
  same bits as without the link.
- **GL-31. A run without its ground tool stops before the first step.** The
  plan asks for a message after 60 s. To go on would give a run to its end
  that nobody sees. `--ground-link-wait 0` starts at once.
- **GL-32. A step waits for a slow ground tool, for 5 s at most.** Then the
  connection counts as broken and the run goes on. The limit is the
  parameter `ground_link.send_limit_s`. The other way is a buffer that
  grows without a limit, or packets left out without a word.
- **GL-33. Bytes that are no packet end the connection.** After them nobody
  knows where the next packet starts. The next ground tool can connect.
- **GL-34. Each spacecraft has its own port**, one after the other in the
  order of the scenario. The packets of two spacecraft have the same
  numbers, so they cannot share a connection.
- **GL-35. A live event has the time of its step.** The list of events of
  the results finds the time between two steps, and needs the step after the
  event for this. A live event cannot wait for that step. The two times
  differ by one step at most.
- **GL-36. The link counts what it does not send.** The packet
  `LINK_STATUS`, the report at the end of the run and `result.ground_link`
  have the count.
- **GL-37. `sil --telemetry-port` sends from C++, with the bytes of
  version 1.** A test compares them with those of the sender in Python. That
  sender stays for an installation from source without the part in C++: the
  option worked there before, and a user keeps it.
