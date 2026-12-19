## Wheel imbalance jitter in the pointing budget (2026-12-18)

Review idea I42-06 (`reviews/42-inspiration-2026-12.md`). The idea only:
no code or data of NASA's 42. The model is Basilisk's `JitterSimple`.

- **WJ-1. The imbalance is the wheel's params `U_s` [kg·m] and `U_d`
  [kg·m²], with Basilisk's names; no schema step.** `engine.fsw` sets
  them on the wheel that `rwFactory.create()` returns, because
  `create()` takes no argument for them. A params key was accepted
  before and ignored, so every file opens and runs as before. Without
  them, a named wheel model keeps its factory values; a `custom` wheel
  has none. Rationale: the params map is open, and no template sets
  either key (a test checks it).
- **WJ-2. The estimate is the rigid-hub swing `a_k = |I^-1 (u, v)|_k`,
  which does not depend on the speed.** The torque grows with
  `Omega^2` and the hub's response falls with `Omega^2`. The speed gives
  only the period. Rationale: closed form, no run, no Basilisk in the
  GUI.
- **WJ-3. The attitude loop is left out of the estimate; a wheel below
  10 times the loop's natural frequency gets a note.** The loop runs at
  the flight software rate and has a bandwidth far below a wheel's
  frequency. Below it, the loop makes the jitter smaller. Rationale: the
  value stays on the safe side, and the note tells when it is coarse.
- **WJ-4. The speed is the magnetic momentum management's bias speed
  when it is set and not zero, else the start speed `Omega`, else TBD.**
  Rationale: the bias speed is where the wheel stays in operation; a TBD
  period follows the budget's rule (PE-8).
- **WJ-5. One periodic, sinusoidal performance contributor per wheel,
  named "WHEEL imbalance jitter", with no mean.** The spread per axis is
  `a_k` [arcsec] with its source; the period is `60 / rpm` with its
  source. Add Wheel Jitter adds a wheel once, by name. Wheels at one
  speed stay independent (root-sum-square), because their phases are
  not known. Rationale: the budget's own window rules (PE-7) then apply,
  with no new field in the format.
- **WJ-6. The check run (`wheel-jitter --run`) is for the command line
  only.** It runs the hub and its `JitterSimple` wheels with no gravity
  and no flight software. It takes 64 steps per period of the fastest
  wheel and lasts 60 periods of the slowest, at least 1 s. A least-squares fit of a
  quadratic plus each wheel tone gives the measured amplitude.
  Rationale: it checks the estimate on the real dynamics; on template
  12 the two agree to 1.3 % or better.
- **WJ-7. Mission runs and the templates do not change.** A run's step
  is too long for a wheel tone, so nothing turns `JitterSimple` on. The
  golden files stay byte-identical. Rationale: results change only when
  a user asks for it.
- **WJ-8. No catalog imbalance values.** The catalog's wheel data sheets
  give no imbalance. Rationale: the app guesses no number; the factory
  values of the Honeywell models have their source, and Basilisk marks
  its BCT and NanoAvionics values as estimates, which the source text
  says.
