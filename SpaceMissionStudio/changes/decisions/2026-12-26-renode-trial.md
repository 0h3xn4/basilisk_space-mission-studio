## Firmware on an emulated processor: the trial (SW-23, 2026-12-26)

- **RNT-1 The app stays without a target emulator.** The wheel reference
  firmware ran in Renode on a Cortex-M4, at about 2 ms per step. It gave
  the values of the build for the computer, bit for bit. The trial needed
  no change to the app. Its files and findings are in
  `docs/developer/renode-trial/`.
- **RNT-2 No setting for the network of a firmware program yet.** The
  process guard blocks it, and Renode needs a local socket. A setting
  would weaken the guard, so it waits for a project that needs it.
