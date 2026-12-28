# Plan a mission in steps (Mission Sequence)

Fly a mission as a list of commands (coast, burn, report, repeat), not
as one run of a fixed length.

![The mission sequence of template 08: its five steps, and the form of the selected burn at the right](../images/mission_sequence.png)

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
| `maneuver` | A burn: a delta-V in the frame `inertial`, `vnb` (velocity, normal, binormal) or `rtn` (radial, along-track, normal). It is instant, or a finite burn with thrust over time (see below) |
| `lambert_transfer` | Calculates the burn that gets to a target position after a set time, and applies it |
| `assignment` | Sets a value, for example a field of a spacecraft, or the system mode of its power budget ([Use the system modes in a run](budgets.md#use-the-system-modes-in-a-run)) |
| `report` | Records the quantities that you choose at this time. **Results › Output** shows them |
| `if`, `while` | Runs the commands in it when, or while, a condition is true |
| `script_block` | Runs your own Python code (see below) |

A `propagate` can stop at these events:

| Event | When |
|---|---|
| `periapsis`, `apoapsis` | The lowest or the highest point of the orbit |
| `ascending_node`, `descending_node` | The spacecraft crosses the equator, northbound or southbound |
| `true_anomaly` | The true anomaly that you give |
| `altitude_rising`, `altitude_falling` | The altitude that you give, on the way up or down |
| `distance_rising`, `distance_falling` | The distance from the centre of the body that you give, on the way out or in |
| `latitude_northbound`, `latitude_southbound` | The latitude that you give, northbound or southbound |
| `pass_start`, `pass_end` | The start or the end of a pass over a ground station |
| `eclipse_start`, `eclipse_end` | The start or the end of an eclipse. `sun` must be in the third-body perturbers |

A step that starts at its event goes to the next one. The run stops at the
first dynamics step after the event, so a smaller step is closer to it.

## Fly a burn with thrust

An instant burn changes the velocity at once and uses no propellant. A
finite burn takes time and mass. Use it when the burn lasts more than some
minutes, or when you need the propellant.

1. Select the `maneuver` step.
2. Set **Burn** to **finite**.
3. Type the **Thrust [N]** and the **Specific impulse [s]** of the engine.
4. Leave **Burn time [s]** at "as the delta-V takes".
   Or type a time. The delta-V then gives only the direction.
5. Set **Timing** to **centered** to have the middle of the burn at the
   point where the step before it ends.
   This step must be a `propagate`. It then stops half the burn time early.
6. Set **Steering** to **frame** to turn the thrust with the frame during
   the burn.
7. Click **Run** (`Ctrl+R`).

**Results › Events** shows each burn with its duration, delta-V, propellant
and gravity loss. The command `run` prints the same line:

```text
sat-1: finite burn (raise): 100.000 m/s in 491.6 s, 16.71 kg of propellant, gravity loss 1.201 m/s
```

The thrust is constant, and the attitude and the tanks have no part in the
burn. [Finite burns and stop events](../models/finite-burns.md) tells how
the app calculates it, and what it leaves out.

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
