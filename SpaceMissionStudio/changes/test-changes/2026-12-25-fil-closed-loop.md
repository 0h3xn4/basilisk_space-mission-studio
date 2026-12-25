## Firmware in the loop: the closed loop (FCL-1 to FCL-9, 2026-12-25)

No test checks less than before.

- New: `test_fil_closed_loop.py`, first the parts without a run. The
  run copy and its refusal of a step that does not divide. The angle
  and estimate helpers. Setups that cannot fly.
- `test_fil_closed_loop.py`, the runs. The reference run equals a plain
  run bit for bit. The reference firmware on four wheels passes RW-12,
  with a new command every ten device steps. At a 1 s step its command
  timeout acts. A program built for another wheel ends the case with
  the reason.
- `test_fil_closed_loop.py`: the exported attitude program and the
  firmware on four wheels fly in one SIL run, each at its own period.
- `test_cli_fil.py`: `fil test` builds a second wheel and passes RW-12.
  `sil --wheel-firmware` builds the wheel and flies both.
