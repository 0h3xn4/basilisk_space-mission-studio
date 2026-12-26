# Plan a mission in steps (Mission Sequence)

Fly a mission as a list of commands (coast, burn, report, repeat), not
as one run of a fixed length.

## Add commands

1. Click **Mission sequence** in the scenario tree.
2. Click **Add step**.
   The app adds a command after the selected one. Each step reads as a
   sentence, for example "Propagate until sat-1's next pass over
   berlin-gs starts".
3. To add a command in an `if` or a `while`, select it and click
   **Add inside**.
4. Select a step to edit it in the form beside the list.
   The change applies while you type.
5. To move a step, drag it, or click **Move up** (`Alt+Up`) or
   **Move down** (`Alt+Down`).
   You can drag a step into an `if` or a `while`.
6. To copy or delete a step, click **Duplicate** or **Remove**.
7. To leave a step out of the run, clear its tick.
   The file keeps the step (`"enabled": false`) and the app still checks
   it. So when you tick it again, the scenario stays valid.
8. Click **Run** (`Ctrl+R`).
   The status bar shows the step of the run, for example "Step 2 of 5:
   ...". The run follows the commands, not the scenario's duration. With
   all steps cleared, the run lasts the scenario's duration.

A step with a problem shows in red. The form shows the problem above
it, and the **Problems** panel lists it. Double-click the problem to
open the step.

## The duration

**Scenario › Overview** shows how long the sequence runs, marked
"(sequence)", and counts the passes in it. A note under
**Duration [days]** on the **Environment** page tells the same.

The **Duration [days]** must still cover the full sequence. The app
loads the space weather for the duration and 10 days after it. A run with
drag that goes past these data stops, with a message to set a longer
duration.

## The commands

| Command | What it does |
|---|---|
| `propagate` | Coasts until a stop condition: a duration, an epoch or an event |
| `maneuver` | An instant burn: a delta-V in the frame `inertial`, `vnb` (velocity, normal, binormal) or `rtn` (radial, along-track, normal) |
| `lambert_transfer` | Calculates the burn that gets to a target position after a set time, and applies it |
| `assignment` | Sets a value, for example a field of a spacecraft, or the system mode of its power budget ([Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run)) |
| `report` | Records the quantities that you choose at this time. **Results › Output** shows them |
| `if`, `while` | Runs the commands in it when, or while, a condition is true |
| `script_block` | Runs your own Python code (see below) |

A `propagate` can stop at these events: `periapsis`, `apoapsis`, and
`pass_start` or `pass_end` of the next pass over a ground station. A
`pass_start` during a pass waits for the next pass.

## Conditions

`if` and `while` take a short expression, for example:

```text
spacecraft["sat-1"]["altitude_m"] < 500e3
t_s < 86400
```

| Name | What it is |
|---|---|
| `t_s` | The elapsed time [s] |
| `duration_days` | The scenario's duration [day] |
| `spacecraft["name"]` | A spacecraft, with `r_BN_N`, `v_BN_N`, `altitude_m` and `mass_kg` |

A small expression reader checks the conditions, not Python's `eval()`.
So a condition cannot run code. `%` is the remainder of two numbers
(`t_s % 600 < 10`). The reader refuses `%` to format a text. A `while`
stops with an error after 10 000 rounds.

## Script blocks ask first

A `script_block` is Python without limits.

**Caution:** run script blocks only from files that you trust and have
read.

1. Click **Run** for a scenario with script blocks.
   You should see the dialog **Run script blocks?**. The default button
   is **No**.
2. Click **Show Details...**.
   You should see the full code of each block, with its length and its
   SHA-256.
3. Read all of the code.
4. Click **Yes** to run, or **No** to stop.

On the command line, `spacemissionstudio run` refuses a scenario with
script blocks. Add `--allow-scripts` to run it.

## Examples

| Template or example | What it shows |
|---|---|
| Template **08** | Coast, report, a prograde burn, coast, report |
| Template **16** | A Lambert transfer to a target position |
| Template **23** | Propagate to the start of a Berlin pass, report, propagate to its end, report |
| Template **46** | Assignments switch a thruster off and on. A `while` fires 0.05 day at a time until the altitude is 420 km, and an `if` checks it. A script block adds the semi-major axis and the period to **Results › Output**. The run asks before the script block |
| [`examples/hohmann_transfer.py`](../../examples/hohmann_transfer.py) | A two-burn Hohmann transfer in Python. It prints, for example, `Final orbit: altitude 699.69 to 700.31 km (target 700 km)` |

**More detail:** User Manual chapters 12 and 7,
[Mission sequence](../../USER_MANUAL.md#mission-sequence).

---

**Next:** [Orbit keeping and formations](orbit-keeping-and-formations.md) ·
[Read the results](read-the-results.md)
