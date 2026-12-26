# Sweep a value over a range (parameter sweep)

Fly a scenario once for each value of one or more inputs, and see each
outcome against those values. For example, the lowest altitude for
altitudes from 300 km to 900 km, or the delta-V for three launch dates.

A sweep differs from Monte Carlo: you pick the values, they are not
drawn. So each point answers "what if this value were X".

## In the app

1. Open **Scenario › Sweep** and tick **Sweep this scenario**.
2. Press **Add**. Pick the **Value** and what it belongs to.
3. Give the values: a list, or evenly spaced values from a start to a
   stop.
4. Pick **Sweep** in the run mode beside **Run**, then press **Run**.
5. Read the points in **Results › Sweep**: the table, and the chart of
   an outcome against a variable.

**Fly this point** flies the point picked as an ordinary run, with its
plots. **Export CSV...** writes the table.

## Write the sweep section

```json
"sweep": {
  "variables": [
    {"value": "orbit.altitude_km", "target": "sat-1", "start": 300, "stop": 900, "count": 7},
    {"value": "spacecraft.drag_coeff", "target": "sat-1", "values": [2.0, 2.2, 2.4]}
  ],
  "design": "grid",
  "thread_count": 4
}
```

- **value**: what changes. The list is in the
  [User Manual](../../USER_MANUAL.md#parameter-sweeps).
- **target**: the spacecraft, ground station or labelled Mission
  Sequence command that the value belongs to. Leave it out for a value
  of the run, such as `run.duration_days`.
- **values**, or **start**, **stop** and **count**: the values it takes,
  in the unit of the value.
- **design**: `grid` flies every combination (here 7 × 3 = 21 points).
  `paired` takes the first value of each variable together, then the
  second, and so on.
- **thread_count**: the points that fly at the same time.
- **point_limit** (400): a sweep with more points is refused, as every
  point is a whole run.

The outcomes and the requirements are those of the **Monte Carlo**
section: the overview figures, the custom outcomes and the requirements.
Each point meets a requirement, or not.

## Run it

```console
$ spacemissionstudio sweep scenario.json --out sweep1 --csv sweep1.csv
```

The command prints each point as it ends, then the table of points.
It keeps the sweep in `sweep1/sweep.json` and writes the table to
`sweep1.csv`.

- Exit status 3: a point is invalid or failed. An invalid point is one
  the scenario cannot take, or one whose orbit starts below the surface.
- Exit status 5: a point does not meet a requirement.

## Look at one point again

```console
$ spacemissionstudio sweep --summarize sweep1
$ spacemissionstudio sweep --summarize sweep1 --point 4 --out-dir point4
```

The first command prints the kept sweep again. The second flies point 4
again as a normal run, and writes what `run --out-dir` writes. Its
outcomes agree with the kept ones to about one part in a billion.
