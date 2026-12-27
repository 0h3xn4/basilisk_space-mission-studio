# Verification and validation: equipment list and static power budget

This is the record of how the `budgets` section and the static power
budget (requirement SRS-F-31) were checked. Each case is a test that runs
in the suite. The reference is a hand calculation, System Budget Studio
(SBS) 2.15.1's own reference cases and results, or the code before the
change. It is never the code under test. Measured 2026-11-17 on Python
3.14, x86-64. The design is in
`docs/developer/system-budget-phase1-design.md`. The decisions (B-nn) are
in `docs/developer/system-budget-decisions.md`.

System Budget Studio's repository was deleted in December 2026 (B-40).
Its reference cases that are named below are in this suite. No others are
left.

By default, the budget is a design check and no run uses it (B-14). The
parts that a run can use (`budgets.run`, `budgets.link_tables`) and the
report have the last three sections.

## The power budget (`tests/test_power_budget_reference.py`)

| Case | Reference | Tolerance | Result |
|---|---|---|---|
| SBS cases 01 to 17: the scalar steps, the full chain on three units and two buses, a zero duty cycle, placeholder and missing margins, a TBD source, missing settings, a unit off, the order, the findings, determinism | SBS `tests/regression/test_static_power.py`, the same inputs and expected numbers (classes m1 and m2 as `estimated` and `layout`, B-05; ratios as percent, B-07) | relative 1e-12 | Equal |
| Case 15, the order | SMS keeps the file's order (B-10); SBS sorts by id | exact | The file's order |
| SBS example `microsat_250kg_clean`: the five modes' load, system-margined load and source power with margins; the peaks; the imaging mode's buses and subsystems | SBS 2.15.1 run on the example (the study's section 2.6; its compare golden file) | relative 1e-12, or 5e-7 W for a value given to 6 decimals | Equal |
| The same example, source power | The system-margined load / (0.9 × 0.97): both buses at 0.9, loss 0.03 | relative 1e-12 | Equal |
| The example as a fixture | Each unit, mode, margin, efficiency and loss compared with the SBS YAML files by a script, once | exact | Equal |
| An item a mode does not list, a placeholder power, the duty-cycle average | Hand calculation | relative 1e-12 | Unknown where it must be, never 0; the average equals the weighted sum |

## The section and the mass budget

| Case | Reference | Result |
|---|---|---|
| Round trip, absence, placeholders, every refusal (`tests/test_budgets_schema.py`) | The design note's rules (section 3) | As specified; a scenario without the section saves as before |
| The mass budget of the 47 spacecraft of the 36 templates | The module before the change, loaded from git, once | Identical lines, notes and totals |
| The equipment list's mass lines (`tests/test_budgets_mass_and_findings.py`) | Hand calculation with AIAA S-120's allowances | Equal |
| No template gives a `budget.*` finding; the golden output files | `tests/test_golden_outputs.py` | Unchanged |

## The schema step

The 36 templates at version 5, with the version set back to 4, give the
recorded version 4 hashes of their saved text and their scenario (checked
once, `docs/changes.md`). A version 4 file opens with no recorded change
(`tests/test_migrations.py`).

## The IDM-CIC import (`tests/test_budgets_import_and_cli.py`)

| Case | Reference | Result |
|---|---|---|
| Cruise's load from the imported section | The IDM-CIC total of `idm.power.mode_powers`, 10.5 W | Equal |
| An item's mass without the model merge | The masses the model import gives the unit's parts | Equal |
| The bus load with and without the section | The power budget and its record without the flag | Identical |

The model is synthetic (`tests/data/idm/powersat`). No real IDM-CIC file
is used.

## The bus load in the run (`tests/test_power_modes.py`, 2026-12-26)

| Case | Reference | Result |
|---|---|---|
| A scenario without `budgets.run` | The run before the change: the golden output files, `tests/data/scenario_hashes.json` | Unchanged; templates 03, 23, 26 and 38 save section version 4 |
| The load of each mode, with and without margins, and the hold power | The static power budget; hand calculation of the converter, the loss and the margin | Equal |
| The battery of a run that changes its mode | The energy balance, integrated from the recorded load | Equal within the step |
| An unknown load | Q5 of the plan | The run does not start; the check before it says why |
| The planner's load of a plan with hold powers (`tests/test_operations_flight.py`) | The resource model's own load of the finished plan | Equal |

## The link tables (`tests/test_link_tables.py`, 2026-12-26)

| Case | Reference | Tolerance | Result |
|---|---|---|---|
| Uncoded BPSK at 1e-5 and 1e-6 | 9.59 and 10.53 dB, the textbook values | 0.005 dB | Equal |
| ECSS-E-ST-50-01C's 11.9 dB for uncoded frames of 8920 bits | The closed form of the bit error rate | 0.05 dB | Equal |
| Convolutional (7, 1/2) | The union bound with the first four terms of the weight spectrum | 0.3 dB | Agrees |
| Reed-Solomon (255,223) | The count of symbol errors, five codewords in a frame | 0.1 dB | Agrees |
| Concatenated, turbo and LDPC codes | The capacity of the binary-input channel at their rate, integrated in the test | above it, by less than 3 dB | As expected |
| The margin of a run with both tables | The margin without them, less the change of the required Eb/N0 and the table's loss at the recorded elevation | 1e-9 dB | Equal |
| The gate of the data downlink | A table with 200 dB of loss sends nothing | exact | 0 bit |

## The budget report (`tests/test_budget_report.py`, 2026-12-26)

| Case | Reference | Result |
|---|---|---|
| The summary's figures | The mass, power, pointing and link modules | Identical |
| A placeholder | Q5 of the plan | "unknown"; an empty cell in the CSV |
| Each table in the Markdown and the CSV | The report's own tables | Present, with the numbers as computed in the CSV |
| The PDF | Read back by Qt | Every page has its number; the last one has the provenance |
