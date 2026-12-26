### Added
- **Commands to your flight software, and events back.** A scenario's
  `firmware.sil` entry can hold timed `commands`. A program in the loop
  declares the commands it takes, and takes or refuses each at its step. It
  can also report events. The comparison lists both in the tab **Commands
  and events**, and so do the report, the `sil` summary and the replay.
  Python checks get `await_event` and `assert_no_event`;
  programs without commands run as before (SW-19).
