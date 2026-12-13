# The scenario file's limits

A scenario file must stay inside the limits below. A file past one limit
is invalid: the app refuses it and the run does not start. It is not a
warning. The error names its rule (`engine/findings.py`), and the rule
gives:

- what the limit is;
- the value found;
- why the limit is there;
- how to correct the file.

**Code:** `spacemissionstudio/schema/scenario.py` (`SimSettings`,
`Scenario.validate`, `name_error`, `load_scenario`) and
`engine/constellation.py`.

**Where the rule shows:**

- **The Problems panel:** put the pointer on the error.
- **`spacemissionstudio validate --explain`:** the rule comes after the
  `INVALID` line. The exit status is 1, as without `--explain`.

## The limits and their rules

| Limit | Value | Rule | Why |
|---|---|---|---|
| A run's length | 3660 days (about 10 years) | `schema.duration_max` | Runs past 100 days are chains of shorter simulations (`engine/long_run.py`); no derivation recorded for the 10 years |
| A run that cannot be split | 100 days | `schema.single_run` | One Basilisk run keeps time in nanoseconds in a double, exact to about 104 days. A run around a small body, or with a mission sequence, phasing keeping, an ROE formation or optical navigation, is one simulation |
| The dynamics step | at least 0.001 s | `schema.step_min` | The least step that the **Scenario** area accepts; a smaller step was accepted and asked for 86 400 billion steps a day (audit R9) |
| The epoch and duration, with third bodies | from 1550-01-01 to 2650-01-24 (UTC) | `schema.ephemeris_span` | The planetary ephemeris DE430 covers 1549-12-31 to 2650-01-25 (TDB); outside it SPICE stops the whole process, the window with it (audit SIM-02). A run with the central body alone asks SPICE for no state and is not limited |
| Spacecraft in a scenario, or a generated constellation | at most 1000 | `schema.spacecraft_max` | Far above any real scenario (the templates have at most 6): it stops a mistyped or damaged input (audit R9) |
| The description | at most 100 000 characters | `schema.description_max` | It stops a damaged input (audit R9) |
| The scenario file | at most 20 MB | `schema.file_size_max` | The templates are at most 30 KB; a larger file is refused after reading one byte past the limit, never whole (audit R9) |
| A name (spacecraft, part, sensor, actuator, ground station) | at most 64 characters | `schema.name_length` | Names become file names and the first part of series names (audit R8) |
| A data-handling instrument's name | at most 127 characters | `schema.data_name_length` | Basilisk's `DataNodeUsageMsgPayload.dataName` is `char[128]` |
| Monte Carlo runs | at most 100 000 | `schema.monte_carlo_runs` | The range of the **Scenario** area: it stops a mistyped count (audit R4) |
| Monte Carlo processes | at most 256 | `schema.monte_carlo_threads` | As for the runs; the batch uses at most one process per CPU in any case |
| An ROE formation's chief eccentricity | at most 0.01 | `schema.roe_chief_eccentricity` | The ROE guidance (`engine/roe.py`) is the near-circular one |

No limit is a parameter. Each limit is a constant of the code, and the
error says so. A project configuration file cannot change them.

## Checks without a limit

Other checks of a scenario file find values that have no meaning.
Examples: a mass that is not positive, an eccentricity of 1 or more, an
elevation outside -90 to 90 deg, a name with a `/`. The app refuses them
with their message, which states the rule. They name no rule id.

## Checked against

- `tests/test_schema_findings.py`:
  - a scenario past each limit is refused, with the message, the rule,
    the value found and the limit;
  - a check without a limit names no rule;
  - `validate --explain`.
- `tests/gui/test_findings_views.py`: the tooltip of the Problems panel
  for an error past a limit.
