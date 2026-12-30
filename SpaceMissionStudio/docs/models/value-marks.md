# Computed and overridden values

This page tells how a scenario records two kinds of value (the
transparency plan, Phase 5b):

- a value that SpaceMissionStudio computed or suggested;
- a value that replaces such a value on purpose.

**Code:** `spacemissionstudio/schema/scenario.py` (`ValueMark`,
`resolve_value_path`, `value_mark_status`) and
`spacemissionstudio/engine/value_consequences.py` (`value_mark_records`).

## A value mark

The `value_marks` of a scenario lists the marks, one per value:

| Field | Meaning |
|---|---|
| `path` | The value, by field names: `sim_settings.duration_days`, `spacecraft[sat-1].orbit.inclination_deg`, `ground_stations[berlin-gs].min_elevation_deg`. A list item is named in brackets, by its `name`, or by its index in a list of unnamed records |
| `state` | `computed`: the field was filled with `value`; `overridden`: the scenario's value replaces `value` on purpose |
| `value` | The value computed or suggested, in the field's own unit |
| `source` | What computed or suggested it, for example "Sun-synchronous inclination at the orbit's a and e" |
| `reason` | Why the scenario's value replaces it; required for `overridden` |
| `author`, `time_utc` | Who marked it and when (ISO 8601), if known |

```json
"value_marks": [
  {"path": "spacecraft[sat-1].orbit.inclination_deg", "state": "overridden",
   "value": 97.59, "source": "Sun-synchronous inclination at the orbit's a and e",
   "reason": "the launcher's injection inclination", "author": "A. Engineer",
   "time_utc": "2026-11-01T09:00:00+00:00"}
]
```

## Its status

- **computed:** the value of the scenario is the computed value. The
  comparison is exact: the field holds the number that was written.
- **edited:** a computed value whose field now holds a different number.
  The mark then only records what was computed. It is not an error.
- **overridden:** the value replaces the computed one, for the reason
  given.

## What a changed value changes

When the field does not hold the computed value (edited or overridden),
a note says what that changes, on a line below it. The provenance records
the same sentences (`consequences`).

**Code:** `spacemissionstudio/engine/value_consequences.py`.

For Earth orbits given as classical elements:

- **Inclination:** the J2 secular drift of the node at the value used and
  at the computed value, `-1.5 n J2 (Req/p)^2 cos i`. The Sun-synchronous
  inclination is solved from this formula.
  - When the computed value was Sun-synchronous, the note gives how fast
    the node now moves against the mean Sun (360 deg per tropical year).
  - It also gives how far its local time moves (1 deg is 4 min).
  - "Not Sun-synchronous" follows the rule of Explain: more than
    `explain.sso_tolerance_deg` (0.1 deg) from the Sun-synchronous
    inclination. Within it, the note says "Still Sun-synchronous", with
    the drift.
- **RAAN computed for an LTAN:** how far the local time of the node moves
  (15 deg of RAAN per hour), the shorter way round.
- **Semi-major axis:** the change of the two-body period.

For any other value, or the orbit of another body, the note gives the
difference from the computed value. The unit is the unit that the field
name gives.

These are first-order, analytic statements. No simulation runs for them.

**Checked against:** `tests/test_value_consequences.py`. It also checks
that the drift at the Sun-synchronous inclination is the Sun's drift. The
limit is the 0.01 deg that the inclination is rounded to (within
1e-3 deg/day).

## Rules

- A mark names a field that exists and holds a number. A value has one
  mark at most.
- An override needs a reason. The computed value must be a finite number,
  and the source must say what computed it.
- A field that no longer holds a number (an orbit changed to a Cartesian
  state) makes the mark invalid. Set the value, or remove the mark.
- A scenario without marks writes no `value_marks`. Thus it saves, and
  hashes, as if marks did not exist, and an older version of
  SpaceMissionStudio reads it.
- An older version refuses a scenario with marks, and names the field
  that it does not know.

## Where they are recorded

Every provenance record lists the marks (`value_marks`). Each mark has its
status, the value used and the computed value. These records hold them:

- the `provenance.json` of a run (for a long run, from the scenario as
  given, not from the copy of a segment);
- the records of a lifetime, a budget, a Monte Carlo archive and a SIL
  report.

The app writes them only when there are marks. Thus the record of a
scenario without marks has no `value_marks`.

- The provenance view shows the marks under **Scenario**.
- The own record of a Monte Carlo run shows a dispersed value as edited,
  which is correct.

## In Explain and the results

- **Scenario › Overview (Explain):** a section "Computed and overridden
  values".
  - It counts the marks by status ("12 computed", "1 overridden").
  - It gives a note for each value used in place of the computed one. The
    note has the path, the value used and the computed value, the reason,
    and what it changes.
  - A value that is still as computed gets no note. A scenario without
    marks gets no section.
- **The Results area:** when the run used an overridden or edited value,
  the provenance line below the buttons ends "· 1 value overridden" (or
  edited).
  - Its tooltip lists them as Explain does.
  - A run that used none shows the line without this end.

## In the Scenario area

- **What marks itself:** the orbit of a spacecraft, on its **Orbit**
  page.
  - **Compute Sun-sync inclination for this altitude** marks the
    inclination as computed.
  - **Compute RAAN for LTAN...** marks the RAAN as computed.
  - The value is the value that the field holds, rounded to its 4
    decimals. The source says what it is computed from.
- **The note below the field:** "Computed: <source>"; "Edited (computed
  <value>)" with **Give a reason...**; or "Overridden (computed <value>):
  <reason>". Its tooltip has the whole record. A field without a mark
  shows no note.
- **Give a reason...** asks why the value used replaces the computed one.
  The answer marks it overridden. **Cancel** or an empty answer changes
  nothing.
- **A compute button, clicked again,** marks the new value as computed, in
  place of the old mark.
- **A renamed spacecraft or station keeps its marks.** A removed one, or
  an orbit given another way (Cartesian, TLE), takes them with it.
- **Undo, the JSON page and saving** carry the marks with the rest of the
  scenario.

## What else marks itself

- **The template wizard:** the orbit page of a starter template keeps the
  orbit Sun-synchronous at the size that you choose.
  - It marks the inclination that it computes again as computed ("...,
    set by the template's wizard").
  - It does not write a field that you do not change, so that field gets
    no mark.
- **Generate Walker constellation...** (on the **Spacecraft** page, or
  **Tools › Scenario › Generate Walker constellation...**):
  - It marks these values of each satellite:
    - the semi-major axis (the equatorial radius of the body plus the
      altitude);
    - the RAAN (its plane);
    - the mean anomaly (its slot).
  - The source gives the pattern, the plane and the slot.
  - With J2 in the run, the generator writes osculating elements from the
    mean elements of the pattern. Thus it marks all six, the anomaly as a
    true anomaly.
  - The inclination is the one that you typed. Thus it is marked only with
    J2, or when the **Sun-synchronous** button of the dialog set it.

## Spacecraft made from a preset

**Choose a satellite...** (on the **Spacecraft** page, or **Tools ›
Scenario › New spacecraft from the satellite gallery...**) records the
satellite, here called the preset, one time per spacecraft, in the `presets` of the scenario (`PresetRecord`). The
record holds:

- the spacecraft, the name of the preset, and when;
- every number that the preset gave the spacecraft as added (`values`, by
  field path: `dry_mass_kg`, `inertia_kg_m2[0]`,
  `sensors[st-1].params.noise_arcsec`).

The record leaves out the name and the orbit, because you set the orbit
after. The app keeps the values and does not look them up again. Thus a
later change to a preset never makes an older scenario look edited.

- **Status:** the app compares each kept value with the spacecraft as it
  is now (`preset_status`). A value is as the preset gave it, changed, or
  gone (a device removed).
- **Where it shows:**
  - a line on the page of the spacecraft: "From preset Microsatellite
    (150 kg): 38 of 40 values as it gave them, 2 changed". Its tooltip
    gives the changes;
  - the section "Computed and overridden values" of Explain ("1 from a
    preset", and a note that lists up to five changes);
  - every provenance record (`presets`), written only when there is one.
- **Rules:** the spacecraft must exist, the preset must have a name, and
  the values must be numbers. One record per spacecraft. A renamed
  spacecraft keeps it. A removed one takes it with it.

## Values read from a file

A value read from a file keeps the file that it came from. Thus you can
see a later change of the file, or of the value (the transparency plan,
Phase 8c).

- **An orbit from a CCSDS message** (`spacemissionstudio ccsds-import`,
  or **Import CCSDS OPM/OMM...** on the **Orbit** page of a
  spacecraft). The `imports` of the scenario (`ImportRecord`) keeps:
  - the spacecraft, and what was set (`orbit`);
  - the format (`ccsds_opm` or `ccsds_omm`);
  - the absolute path of the file and its SHA-256;
  - when, and who;
  - every value as it was read (`values`: the numbers and text of the
    orbit, the lines of a TLE included).

  A second import of the same orbit replaces the record.
- **Mass properties from a file** (**Import file...** of the model): the
  mass properties keep the name and the SHA-256 of the file. They also
  keep its absolute path (`source_path`), written only when there is one.
- **Meshes** (`.obj`) keep their SHA-256. A changed mesh gives a warning
  when the app builds the model.
- **A spacecraft from an IDM-CIC model** (`spacemissionstudio idm-import`,
  or **Import IDM-CIC model...** in the 3D model editor
  ([Import a spacecraft from IDM-CIC](../user-manual/idm-cic.md))):
  - one record per target that it set:
    - `model`: the imported parts, point masses and stowed poses of the 3D
      model;
    - `devices`: the sensors and actuators that it added;
    - `power`: the values of the power budget;
  - the format `idm_cic`, with the values set;
  - in `details`, notes, for example the stowed configuration used and
    where the bus load came from.

  A new import replaces the record. These are pre-run warnings:
  - an imported item that the file no longer has
    (`import.source_item_gone`);
  - a device added without its own values (`import.device_defaults`);
  - a power budget made with the values that the **Scenario** area gives
    a new spacecraft (`import.power_defaults`).

**Status:** the app calculates the hash of the file again: unchanged,
changed or missing (`file_state`). It compares the values now with the
values read (`import_status`), and names each changed value.

**Where it shows:**

- A changed file is the pre-run warning `import.source_changed`. A
  missing file is `import.source_missing`.
- These are with the other pre-run warnings: in the **Problems** panel,
  in the count of the **Overview** page ("Overview (1 to check)"), and in
  `validate`.
- The provenance of every run (`imports`, written only when there is one)
  records each import. The record has the state of the file when the run
  started, and the values edited since.
- The run uses the values in the scenario in all cases: a warning does
  not stop it.

**Rules:** the spacecraft must exist, the target and the format must be
known, and the SHA-256 must be 64 hex digits. One record per spacecraft
and target. A renamed spacecraft keeps it. A removed one takes it with
it.

## Checked against

- `tests/test_imports.py`:
  - the record of an import;
  - a changed and a missing file, values edited since, a rename;
  - the file saved only with records;
  - the path of the mass properties file;
  - the provenance of the run.
- `tests/test_idm_import.py`, `tests/test_idm_devices.py`,
  `tests/test_idm_power.py`: the records of the IDM-CIC import, new
  imports and warnings.
- `tests/test_value_marks.py`: a round trip through the file, each
  status, the paths, each rule, the provenance records.
- `tests/test_scenario_hashes.py`: every template saves, and hashes, as
  it does without marks.
