# Firmware in the loop: the wheel bench and the test metrics

This page tells how the app tests a reaction wheel's own firmware on a
bench. It also tells how each pass or fail figure of a test case is
computed. Code: `fil/bench.py`, `fil/device_bridge.py`, `fil/cases.py`
and `fil/metrics.py`; the steps of a run are in C++ (`cpp/firmware`). Design: `docs/developer/firmware-in-the-loop-design.md`,
sections 8 and 9. Decisions: FB15-1 to FB15-6, FM-1 to FM-8.

## The bench

The bench holds one wheel on a hub that cannot turn. The hub has an
inertia of 1e9 kg·m² and no orbit environment. The wheel is the normal
run's own Basilisk wheel (`reactionWheelStateEffector`), made from the
scenario's actuator. Thus the firmware meets the same wheel limits,
friction and imbalance as in a normal run.

The dynamics step is the device period. In each step, in this order:

1. The wheel reads the motor torque of the last step.
2. The spacecraft integrates to the step's time and writes the wheel
   speed at that time.
3. Basilisk's `encoder` measures the speed. Its resolution is one count
   per step: `2 pi / (counts per revolution * T)`.
4. The app makes the firmware's inputs from the case's profile and the
   sensors and sends one step. Then the motor drive runs over the next
   period with the firmware's outputs and writes the motor torque.

The firmware sees the state at the start of its step. Its outputs act
over the step that follows, as on a real wheel. The angle in counts is
the trapezoidal integral of the wheel speed. The current sensor adds a
Gaussian noise and a step size. Its seed comes from the case's seed and
the device's name, so a case gives the same numbers each time.

A crash, a hang or a wrong answer of the firmware ends the run with an
error that says why. The series stop at the last step. The next run
starts a fresh program.

## How each test metric is computed

Each metric reads one recorded series `y` over the criterion's window,
from `t_0` to `t_1`. The final value `y_f` is the mean over the last
10 % of the window. A crossing time is linear between two samples.

| Metric | Unit | Equation |
|---|---|---|
| `rise_time` | [s] | `t_r = t(y_0 + 0.9 (y_f - y_0)) - t(y_0 + 0.1 (y_f - y_0))`, with `y_0` the value at `t_0` |
| `overshoot` | [%] | `OS = 100 max(0, max(sign(y_f - y_0) (y - y_f))) / abs(y_f - y_0)` |
| `settling_time` | [s] | From `t_0` to the first sample after the last one outside `y_f +- b`. The band `b` is 2 % of the step, or `options.band` times the step, or `options.band_abs` |
| `steady_state_error` | the signal's unit, or [%] | `e_ss = abs(mean(c - y))` over the last 10 % of the window. With `options.percent`, divided by `abs(mean(c))` |
| `rms_error` | the signal's unit | `e_rms = sqrt(mean((c - y)^2))` over the window |
| `max_abs`, `min`, `max`, `mean` | the signal's unit | Over the window |
| `change` | the signal's unit | `dy = y(t_1) - y(t_0)` |
| `flag_latency` | [s] | From the event to the first sample with bit `options.bit` set. The event is `options.event_s`, or the time the wheel speed's magnitude first passes `options.speed_above` |
| `sign_changes_rate` | [1/s] | Sign changes (zeros skipped) over the window's duration |
| `step_time_p99` | [us] | The 99th percentile of the program's own step time, over the answered steps |
| `target_step_time_p99` | [us] | `t_99,target = S * t_99`: the host's step time times the host-to-target scale `S` (`options.scale`, default 1) |
| `budget_overruns` | [-] | The steps with `S * step time > T`. `T` is the device period, or `options.period_us` |
| `dropped_steps`, `unwritten_steps` | [-] | Counts over the window |
| `max_residual` | the signal's unit | `max abs(y - y_ref)`, with the reference run linear between its samples |
| `ratio_to_reference` | [-] | `abs(y(t_1))` over the reference run's, or `max abs(y)` over the reference run's with `options.of_max` |
| `longest_near_zero` | [s] | The longest run of samples with `abs(y) <= b`, last time minus first. The band `b` is `options.band`, default 0.1 |

The command `c` of the error metrics is the command that the signal
follows:

| Signal | Command |
|---|---|
| `motor_torque_Nm` | `cmd_torque_Nm` |
| `wheel_speed_rad_s`, `speed_meas_rad_s` | `cmd_speed_rad_s` |
| `motor_current_A`, `motor_current_mean_A` | `current_cmd_A` |
| `motor_voltage_V` | `voltage_cmd_V` |

A criterion passes when its value meets the comparator and the limit.
The margin is `limit - value` for `<=` and `<`, and `value - limit` for
`>=` and `>`, so a positive margin is good. A metric without a value,
such as a flag that was never set, fails its criterion. A case passes
when each criterion passes. A case that ended with an error has no
verdict.

## What the bench does not cover

- The hub does not turn, so the wheel's reaction on the spacecraft is
  left out. The closed-loop run covers it.
- The motor is one winding with an ideal commutation. Torque ripple,
  cogging and the bridge's switching are left out.
- The temperature is a constant of the case.
