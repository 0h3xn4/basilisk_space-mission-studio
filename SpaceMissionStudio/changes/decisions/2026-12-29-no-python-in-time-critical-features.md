## No Python in time-critical features (NP-1 and NP-2, 2026-12-29)

- **NP-1 The rule: SMS must not use Python for any time-critical feature.**
  The owner's instruction of 2026-12-27. It is a hard rule of `CLAUDE.md`,
  with the definition in `docs/developer/architecture.md` ("Design rules").
  - **What is time-critical.** A feature is time-critical when its result
    or its correct function depends on the time at which code runs.
    Examples: real-time pacing, an exchange with an external program in
    each step, a step deadline, a time stamp that goes into a timing result
    (round trip, jitter, late steps), a heartbeat, and a link to a program
    that runs on its own clock.
  - **What is not.** Setup before a run, file generation, analysis after a
    run, reports and the GUI. The GUI has its own rule ("Never freeze").
  - **What to use.** C++ or C: a Basilisk module, a Basilisk extension, a
    library with a C interface, or generated C. Python can start, configure
    and read such a part. Python must not be in its timed path.
  - **New code.** From now on, no change may add Python to a time-critical
    path. This applies to all work, also to work that is in progress now.
  - **Existing code.** It stays as it is until the owner approves its
    migration. The rule gives no order to migrate.
  - **Results stay the same.** A later move from Python to C++ or C must
    not change a computed result.
- **NP-2 The time-critical paths that are Python today.** Found by reading
  the code of `develop` at `363684ac`. Nothing was measured, changed or
  moved. A later task makes the measured audit and the migration proposal.
  Paths are in `spacemissionstudio/`.

  | Path | What makes it time-critical |
  |---|---|
  | `sil/bridge.py` (`Bridge.UpdateState`, `_exchange`) | A Python module in the Basilisk task. In each step it exchanges the inputs and the outputs with the program, and keeps the times for the timing result |
  | `sil/session.py` (`SimulationSide.step`, `command`, `_await_reply`, `_receive`) | The step deadline, the step time limit, the round trip and the count of late answers |
  | `sil/contract.py` (`encode_frame`, `encode_payloads`, `decode_header`, `check_crc`) | It codes the frames of each step, most of it inside the measured round trip |
  | `sil/transport.py` (`SocketTransport`, `PipeTransport` with its two threads) | It sends and waits for the bytes of each step, with time limits |
  | `sil/commands.py` (`CommandPlan.send`) | It sends each due command before its step and waits for the answer of the program |
  | `sil/pacing.py` (`Pacer.wait`) | Real-time pacing with `time.sleep`, and the count of late steps and the largest lag |
  | `sil/telemetry_link.py` (`PacketTap.step`) and `fsw_export/packets.py` (`Packet.encode`) | A live link to ground software that runs on its own clock. It codes and sends the packets in the step |
  | `fil/device_bridge.py` (`DeviceLink.step`) | The exchange with a firmware program in each device step, over `sil/session.py` |
  | `fil/closed_loop.py` (`WheelFirmware.UpdateState`, `_Run.step`) | A Python module in the Basilisk task. It makes one exchange for each firmware wheel in each step, with a step time limit |
  | `fil/bench.py`, `fil/mtb_bench.py`, `fil/sensor_bench.py`, `fil/thr_bench.py` (their step loops) | An exchange in each device step, the step deadline (dropped steps) and the round trip in the results |
  | `engine/live_view.py` (`LiveFeed.pace`, from `LiveProbe.UpdateState`) | It holds a run to real time, or to a factor of it, for the 3D View, with `time.sleep` |
  | In doubt: `sil/trace.py`, `sil/guidance.py`, `sil/faults.py` and `sil/report.py` (`Comparator.add`) | They work in the step, outside the measured round trip. No result of theirs depends on the clock, but they can make the next step late in a paced run |
  | In doubt: `fil/plants/` (the motor drive, the coils, the valves) | The same: models in simulated time, inside the step loops of `fil/` |
  | In doubt: `fil/guard.py` and `sil/process.py` | Threads and time limits that stop a program that hangs or writes too much. They do not take part in a step |
  | In doubt: `fsw_export/templates/sms_sil.py` | The export's starter for flight software that the user writes in Python. It answers each step and measures its own step time. It runs in the user's program, and Python is the purpose of it |
  | In doubt: `engine/watch_probe.py` (`DebugProbe.UpdateState`) | It measures its own cost in each step of a debug run, for the information of the user |

  The owner's candidates were the first five files of `sil/` without
  `contract.py` and `commands.py`, `sil/telemetry_link.py`,
  `fil/closed_loop.py`, `fil/bench.py` and `fil/device_bridge.py`. The code
  confirms each one. The other rows are additions.
- **Looked at, and not time-critical:** the Python modules in the Basilisk
  task that work in simulated time only (for example
  `engine/mode_manager.py`), `engine_host.py` (it passes on progress and
  results between parts of a run), the handshake with a program before a
  run, the time limits of the compiler search in `fil/compilers.py`, and
  the durations that a report or the log shows.
