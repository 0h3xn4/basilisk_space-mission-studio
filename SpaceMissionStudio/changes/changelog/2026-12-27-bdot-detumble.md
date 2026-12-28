### Added

- **B-dot detumble after separation** (second-pass 42 review, I42-32 and
  I42-28). A spacecraft has a new **Detumble** group
  (scenario field `detumble`, schema 37). With it, the torque rods take out
  the body rate with the B-dot law from the start of the run. The reaction wheels rest until the
  rate stays below a limit for a hold time; then they and the pointing
  mode take over. The gain is typed, or the published one of Avanzini and
  Giulietti (2012).
- **Detumble warnings and results.** The run warns when the flight
  software step makes the law unstable, and when the detumble does not
  end. Results show `<name>.detumble.active`, the body rate and the
  dipole. New template 52 is a 150 kg microsatellite tumbling at 5.4
  deg/s after separation. A scenario without a detumble runs as before.
