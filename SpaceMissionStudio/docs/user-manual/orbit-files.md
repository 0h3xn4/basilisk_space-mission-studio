# Exchange orbits with other tools (CCSDS and TLE)

Bring a real orbit in (a TLE or a CCSDS message). Give your orbits to
other tools as standard CCSDS files or as a TLE.

## Start from a TLE

1. Open the spacecraft's **Orbit** page.
2. Choose the orbit type **TLE** (Two-Line Element).
3. Paste the two lines into **TLE line 1** and **TLE line 2**, for
   example from [CelesTrak](https://celestrak.org).
   You should see the **TLE epoch** under the lines.

The app propagates the TLE with SGP4 to the epoch of the scenario, and
converts it to the frame of the simulation. **Scenario › Overview**
warns when the TLE epoch is more than 3 days from the scenario epoch:
SGP4 becomes less accurate the further it propagates.

Template **39** has one spacecraft for each orbit input: a TLE (a
synthetic one, not a real satellite), a position and velocity, and
classical elements.

## Get a TLE from a run

Ground station software and pass predictors often read a TLE only.

1. Run the scenario.
2. Click **Orbit › TLE from a run**, and choose the **Spacecraft**.
   You should see the two lines, and how far they are from the run.
3. In **Fit from** and **to**, give the part of the run to fit.
4. Click **Copy** or **Save TLE...**.

![Orbit › TLE from a run: the two lines and their distance from the run of template 22](../images/tle_from_run.png)

The command does the same for a saved run, or for a CCSDS OEM file from
another tool:

```
spacemissionstudio make-tle 12 --out sat.tle
spacemissionstudio make-tle other_tool.oem --epoch end
```

The method and its accuracy are in
[A TLE from a run](../models/tle-from-a-run.md).

## CCSDS orbit messages

CCSDS 502.0-B-3 defines three text (KVN) messages. Flight-dynamics
tools read and write them, GMAT for example:

| Message | Holds | The app can |
|---|---|---|
| OPM (Orbit Parameter Message) | One state: position and velocity at an epoch | Write, read, check |
| OMM (Orbit Mean-elements Message) | Mean elements, for example a TLE | Read, check |
| OEM (Orbit Ephemeris Message) | A trajectory: many states over time | Write, check |

The app and the command line write and read the same files.

### In the app

| To | Do this |
|---|---|
| Set the orbit of a spacecraft from an OPM or OMM | On its **Orbit** page, click **Import CCSDS OPM/OMM...** |
| Write the start orbit of each spacecraft | Click **File › Export orbits as CCSDS...**: one OPM for each spacecraft, an OMM for a TLE spacecraft |
| Write the trajectory of a run | Click **File › Export ephemeris as CCSDS OEM...**, or **Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...** |
| Check an OPM, OMM or OEM | Click **Tools › Check a CCSDS file...** |

**Import.** An OPM becomes a Cartesian state. An OMM with TLE mean
elements becomes a TLE orbit.

- The state of an OPM is at its own epoch. When that epoch is not the
  scenario epoch, the app asks to move the scenario epoch to it. Then
  each spacecraft starts at that time. You can also choose to change
  nothing.
- The app refuses a message for another central body, or one that does
  not conform, and gives the reason.
- The scenario records the file
  ([Where the orbit came from](#where-the-orbit-came-from)).

**Ephemeris.** Choose which recorded states to keep: every Nth, and
always the last. Keep at least the 8 that the degree-7 interpolation
needs. Choose the interpolation that the file suggests: Lagrange for
GMAT.

Each impulsive burn of a Mission Sequence (`maneuver`,
`lambert_transfer`) starts a new segment of the OEM. The segment before
the burn ends with the state before it. The next one starts with the
state after it, at the same epoch. So a tool that reads
the file never interpolates across a burn, as CCSDS 502.0-B-3 asks. Every
Nth state counts within each segment, and each segment keeps its first
and last state. The run records each burn as the series
`<spacecraft>.impulsive_burn.position_at_burn_N`,
`velocity_before_burn_N` and `delta_v_N`.

**Check.** A window of its own tells whether the file conforms. Then it
lists each issue with its line and the clause of the standard.

**Exports › All exports** lists the orbit and ephemeris exports, with the
last time that the app wrote each.

### On the command line: write

```console
$ spacemissionstudio ccsds-export spacemissionstudio/scenarios/templates/22_starter_first_leo_satellite.json --out opm
wrote opm/my-sat.opm
```

The command writes one OPM for each spacecraft. The OPM holds the start
state in EME2000 and UTC, and the osculating Keplerian elements. To write
the full trajectory, add `--oem` to a run:

```bash
spacemissionstudio run scenario.json --out-dir out --oem
```

`--oem-stride N` keeps every Nth state. The OEM starts a new segment at
each impulsive burn of a Mission Sequence, so no interpolation runs
across the jump of the velocity.

### For GMAT

The release GMAT R2026a reads only OEM version 1.0 with Lagrange
interpolation. The app writes version 3.0, the current standard. GMAT's
source code since August 2026 also takes version 2.0. We read that in the
code and did not test it. Version 1.0 is right for both.

1. Write the OEM with Lagrange interpolation: `--oem-interpolation
   lagrange`, or Lagrange in the app.
2. Make a copy of the file for GMAT.
3. In the copy, change the first line to `CCSDS_OEM_VERS = 1.0`.

That is how the OEMs of the app were checked against GMAT.

### On the command line: read

```console
$ spacemissionstudio ccsds-import opm/my-sat.opm scenario.json --spacecraft my-sat --out scenario2.json
my-sat: orbit set from opm/my-sat.opm -> scenario2.json
```

An OPM sets the start orbit of the spacecraft. An OMM with TLE mean
elements sets a TLE orbit. If the epoch of the message is not the
scenario epoch, the command stops and tells you. `--set-epoch` moves the
scenario to the epoch of the message. Without `--out`, the command
writes over the scenario file.

### Where the orbit came from

The scenario records the source of the orbit (`imports`), from the app
or from the command line. It holds the path of the file, its SHA-256 and
the values read. If the file changes, or is not there any more, the pre-run
checks tell you (`import.source_changed`, `import.source_missing`). Each
run records it in its provenance. Import the file again to take the new
orbit.

### On the command line: check

```console
$ spacemissionstudio ccsds-validate opm/my-sat.opm
opm/my-sat.opm: conforms
```

For a file that does not conform, the command lists the errors. You
cannot import an OEM: it is a trajectory, not a start state. The
[implementation conformance statement](../../compliance/ics_ccsds_502.csv)
tells which parts of the standard the app covers.

## Show an ephemeris as a run

Look at an orbit from another tool or from real data in the views of the
app, without simulating it. The file is a CCSDS OEM, with an optional
AEM for the attitude.

1. Click **File › Open ephemeris as run...**.
2. Choose the OEM.
3. Choose its AEM, or click **Cancel** for none.
   You should see the run in **Results**, the **3D View**, the map and
   the **Timeline**. Its scenario opens without a file.

The run holds what the files hold: the positions, velocities and
attitudes. An orbit around the Earth also gets its eclipses from the
cylindrical shadow of the Earth. The app reads the frames EME2000, ICRF
and GCRF, and the time systems UTC, TAI, TT and TDB. Each object of the
OEM is one spacecraft.

To compare an ephemeris with a run, use **Add ephemeris...** in
**Results › Compare** ([Compare two runs](read-the-results.md#compare-two-runs)).

## Results as CSV

Each run also writes plain CSV files in SI units
([Read the results](read-the-results.md)). Any spreadsheet or analysis
tool reads them.

---

**Next:** [Reference data](reference-data.md) ·
[Use the command line](command-line.md)
