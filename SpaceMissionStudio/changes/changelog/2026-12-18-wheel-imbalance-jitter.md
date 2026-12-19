### Added

- **Wheel imbalance jitter in the pointing budget.** **Budgets ›
  Pointing › Add Wheel Jitter** adds the jitter of each reaction wheel
  with an imbalance as a periodic, sinusoidal performance contributor.
  Its spread about each body axis is the swing that the imbalance gives
  the hub, above the attitude loop. Its period comes from the wheel
  speed (the bias speed, or else the start speed). Each value has its
  source. Also in **Tools › Pointing Budget** and the command palette.
- **Static and dynamic imbalance of a reaction wheel.** The actuator
  form has **Static imbalance** [kg·m] and **Dynamic imbalance** [kg·m²]
  (params `U_s` and `U_d`). Without them, a named Basilisk wheel model
  gives its own values. The run uses them only with `RWModel`
  `JitterSimple`; before, they were ignored.
- **`spacemissionstudio wheel-jitter`.** It prints the jitter of each
  wheel. With `--run`, it also measures the jitter in a short Basilisk
  run of the hub and its `JitterSimple` wheels, beside the estimate
  (`--speed WHEEL=RPM`, `--spectrum FILE.csv`). The method is in
  `docs/models/wheel-jitter.md`.
