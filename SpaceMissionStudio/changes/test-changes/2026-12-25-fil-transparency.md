## Firmware in the loop: the transparency hooks (FT23-1 to FT23-5, 2026-12-25)

No test checks less than before.

- `test_fil_closed_loop.py`: the closed-loop run's record has the
  firmware block, and the firmware's series name the program by its
  SHA-256.
- `test_fil_monte_carlo.py`: a run record without firmware has no
  firmware block.
- `test_fil_closed_loop.py`: the closed-loop run's journal names the
  encoder's counts as the plant field and a drive default as the
  default. Its pipeline record marks the firmware as an external
  program, in JSON, text and DOT.
