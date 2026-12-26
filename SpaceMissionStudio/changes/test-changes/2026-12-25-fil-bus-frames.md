## Firmware in the loop: inputs as bus frames (slice FIL-43)

- New `test_fil_frames.py`: each bus's frames round trip and match the
  byte layouts of their standards. Broken frames are refused, one test
  per rule. The generated C decoder agrees with the Python one.
- With a compiler, the power reference firmware passes PWR-04 over each
  bus and with its own parser. A parser that refuses every frame makes
  it fail. `fil test` runs a project with a space packet bus.
- New in it: a project's bus is checked and saved without its defaults.
- `test_sil_contract.py`: version 2 round trips, a version 2 session,
  and a version 1 program refused where a variable port is needed. The
  refusal of an unknown version now uses version 3.
- `test_sil_transport.py`: a C program with variable ports speaks
  version 2 and moves their lengths. A simulation that expects fixed
  ports refuses it.
