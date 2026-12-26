# Solve for burns and other values (targeting)

Find the values that put a spacecraft where you want it. For example,
the two burns of a transfer. The first puts the apogee at a given
radius, the second makes the orbit there circular. The solver flies
the scenario again and again and changes the values until every goal is
met.

A goal is judged right after a labelled Mission Sequence command, so
give the commands labels first.

## In the app

1. Open **Scenario › Solve** and tick **Solve for values**.
2. Under **Variables**, press **Add** and pick the **Value** and what it
   belongs to. Tick **Largest step** or a limit to set one.
3. Under **Goals**, press **Add**. Pick the command, the spacecraft and
   the quantity, and give the target and tolerance.
4. Pick **Solve** in the run mode beside **Run**, then press **Run**.
5. Read **Results › Solve**: the values found, the goals, and every run.

**Apply solved values** writes the values into the scenario as one
edit; **Undo** takes it back. It is offered only when every goal is met.

## Write the solve section

This is GMAT's Hohmann transfer sample, `Ex_HohmannTransfer.script`,
written for this app. The Mission Sequence has four labelled commands:
propagate to perigee, burn **Apply TOI**, propagate to apogee and burn
**Apply GOI**. Both burns are along the velocity (frame `vnb`).

```json
"solve": {
  "variables": [
    {"value": "maneuver.delta_v_x_m_s", "target": "Apply TOI",
     "perturbation": 0.1, "minimum": 0, "maximum": 3141.59, "max_step": 200},
    {"value": "maneuver.delta_v_x_m_s", "target": "Apply GOI",
     "perturbation": 0.1, "minimum": 0, "maximum": 3141.59, "max_step": 200}
  ],
  "goals": [
    {"command": "Prop to Apogee", "spacecraft": "DefaultSC",
     "quantity": "radius_km", "target": 42165, "tolerance": 0.1},
    {"command": "Apply GOI", "spacecraft": "DefaultSC",
     "quantity": "eccentricity", "target": 0, "tolerance": 0.001}
  ],
  "thread_count": 2
}
```

- **value** and **target**: what the solver may change, and the command
  or spacecraft it belongs to. The list is in the
  [User Manual](../../USER_MANUAL.md#solving-for-values-targeting).
  The burns start from the values in the Mission Sequence.
- **perturbation**: the change that measures how the goals move. Leave
  it out to use one part in 100,000 of the value.
- **minimum**, **maximum**, **max_step**: how far the value may go, and
  the most it moves in one step.
- **command**, **spacecraft**, **quantity**: whose state, after which
  command, and what of it. **target** and **tolerance** are in the
  quantity's unit.

## Run it

```console
$ spacemissionstudio solve hohmann.json --apply hohmann_solved.json --json solve.json
```

The command prints each run as it ends, then the values it found and the
goals it reached:

```text
  Variable                          Start       Solved  Unit
  maneuver.delta_v_x_m_s@Apply TOI    500  2240.741724  m/s
  maneuver.delta_v_x_m_s@Apply GOI    500    1432.3882  m/s
Met: every goal is met after 15 step(s) (25 run(s), 34 s)
```

The two-body Hohmann burns from that perigee are 2240.742 m/s and
1432.387 m/s. The solve finds them within 0.002 m/s.

- `--apply FILE` writes the scenario with the solved values to FILE,
  only when every goal is met. The scenario you gave stays as it is.
- `--json FILE` keeps every run and the result.
- Exit status 5: the solve stopped without meeting every goal. The last
  line says why: a value at its limit, no step that helps, or too many
  steps.

## Tips

- Give a value a **max_step** when the first guess is far off. The
  sample's 200 m/s keeps each step small enough that the transfer stays
  an ellipse.
- A propagate that stops on an event stops on the step after it. A goal
  at that command then sees the state up to one dynamics step late. Use
  a smaller step when the tolerance is tight.
- One goal per variable is the usual case. With more goals than values,
  the solver takes the step that misses least overall.
