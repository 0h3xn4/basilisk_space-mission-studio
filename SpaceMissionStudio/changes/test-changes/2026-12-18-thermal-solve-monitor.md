## Thermal Solve monitor (thermal coherence review S1, 2026-12-18)

No existing test changed. New: `tests/test_thermal_progress.py` (the
engine's events, bit-identical temperatures with a monitor, quiet
heater sizing, Cancel, `on_case` and `on_failure`) and
`tests/gui/test_thermal_solve_monitor.py` (the monitor's table, chart,
estimate and log; the page shows the monitor during a solve, Cancel,
picking cases, and a real solve case by case).
