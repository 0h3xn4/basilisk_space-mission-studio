### Added

- **What the attitude gains give.** The **Attitude control** page of a
  spacecraft shows, under **Control gains**, the natural frequency, the
  damping ratio, the settling time and the overshoot that K and P give
  about each body axis. A warning shows when the loop is too fast for the
  integration time step, or barely damped (42 review I42-02).
- **Control margins.** **Software › Control margins** and the new command
  `control-margins` find the gain margin and the delay margin of a
  spacecraft's attitude loop. The test runs the scenario again with a
  gain and a delay between the controller and the actuators, and shows
  each run and the predicted delay margin of the small-angle loop.
  `--gains-only` gives the read-out without a run (42 review I42-03).
- **Actuator sizing from the disturbance momentum.** **Results › Model
  Analyses** shows the secular torque, the cyclic momentum, the wheel
  momentum needed with a margin that you set, the time between dumps and
  the torque-rod dipole that cancels the secular torque. The record
  `model_analyses.json` gives them under `disturbances.sizing`, and
  `model-analyses --wheel-margin` sets the margin (42 review I42-04).
