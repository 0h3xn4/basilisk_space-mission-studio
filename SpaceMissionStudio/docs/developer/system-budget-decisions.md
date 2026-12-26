# System Budget Studio merge: decision log

This log holds every non-trivial choice made while System Budget Studio
(SBS) features moved into SpaceMissionStudio (SMS). Each choice has its
alternatives and the reason, in place of a question to the owner. Plan:
[system-budget-merge-design.md](system-budget-merge-design.md); phase 1:
[system-budget-phase1-design.md](system-budget-phase1-design.md). The
owner's answers Q1 to Q7 are in the plan, section 7.

## B-01 Scenario schema version 5 (2026-11-17)

**Chosen:** `CURRENT_SCHEMA_VERSION` becomes 5. The migration from 4 to 5
only sets the version. The 36 templates are saved at version 5, and
`tests/data/scenario_hashes.json` is regenerated (`docs/changes.md`).
**Alternatives:** no step, only the section's own `version`, as thermal
(T-02) and operations (O-06) did.

**Why:** the owner accepted the plan
with "schema version 5 with a migration from 4". The hard rule of
2026-11-17 asks for a version step when a file format changes. The cost
is known: a file saved by 2.11.0 does not open in 2.10.0. The release
notes say so.

## B-02 The section is per spacecraft (2026-11-17)

**Chosen:** `SpacecraftConfig.budgets`, as `SpacecraftConfig.thermal`.
**Alternatives:** a scenario-level section with a spacecraft key per
entry (the operations pattern).

**Why:** power, the 3D model, the mass
budget and thermal are per spacecraft; a per-spacecraft section needs no
rename handling and goes with the spacecraft when it is copied.

## B-03 The equipment list is its own list, not the 3D model's equipment (2026-11-17)

**Chosen:** `budgets.equipment` items. Each has a name, a functional
subsystem, an S-120 mass column, a bus, a maturity, a sourced mass, the
flag `mass_in_model` and sourced power modes.

**Alternatives:** extend
`MountedEquipmentConfig` with power fields; refer to it by name.
**Why:** a mounted item needs a 3D model, a mount position and a
boresight, and its mass changes the run's mass properties. Many budget
items (harness, a PCDU inside the bus) have no place in the model. The
flag `mass_in_model` keeps one mass from being counted twice when the
model already holds it. A link by name to model parts can come later
without a format change.

## B-04 The sourced value and the placeholder (2026-11-17)

**Chosen:** a budget number is `{"value": number or null, "source":
text}`. It is a placeholder when the value is null or the source is
"TBD", as in SBS. A placeholder gives "unknown" to every result that
uses it. A number with an empty source is refused.

**Alternatives:**
`ValueMark` (it needs a finite number); a plain number (no source).
**Why:** Q5 puts the placeholder in the `budgets` section only. The
`ValueMark` and the parameter registry stay as they are.

## B-05 Maturity codes are the mass policy's (2026-11-17)

**Chosen:** an item's `maturity` is "" or a category of the spacecraft's
mass policy (`estimated`, `layout`, `pre_release`, `released`,
`existing`, `measured` for AIAA S-120). The power margin table is keyed
by the same codes.

**Alternatives:** SBS's free class names.

**Why:** SMS
wins; one maturity drives both the mass growth and the power margin. The
SBS reference cases use two classes; they map to `estimated` and
`layout` with the same numbers.

## B-06 Two subsystem fields (2026-11-17)

**Chosen:** `subsystem` is the functional subsystem (AOCS, DHS, as in
IDM-CIC and SBS) and groups the power budget. `mass_column` is "" or an
S-120 column and picks the growth allowance.

**Alternatives:** one field
used for both.

**Why:** the two meanings differ; with one field, an
"AOCS" item would always get the largest allowance of its row.

## B-07 Percent for margins, ratios for efficiencies (2026-11-17)

**Chosen:** `power_margins[].percent` and `system_power_margin_percent`
in percent; `converter_efficiency`, `distribution_loss` and `duty_cycle`
as ratios from 0 to 1.

**Alternatives:** SBS's ratios everywhere.
**Why:** the SMS mass budget uses percent for margins and
`panel_efficiency` is a ratio. The arithmetic is the same: the reference
tests keep their numbers within 1e-12.

## B-08 The IDM-CIC import can fill the section (2026-11-17)

**Chosen:** a new `PowerChoice.budgets` flag and `idm-import --budgets`.
The import writes one item for each unit with a power mode, and the
system modes with their duty cycles. It also writes one bus "main" and
placeholders for what the file does not give (efficiency, distribution
loss, margins).

**Alternatives:**
keep the modes in memory only (today).

**Why:** Q7: one equipment list
and one power-mode model, filled by the IDM-CIC import. The import never
guesses a number.

## B-09 An item a mode does not list is unknown, not an error (2026-11-17)

**Chosen:** the power of an item that a system mode does not list is
unknown in that mode, with the finding `budget.unit_not_in_mode`.
**Alternatives:** refuse the file (SBS `UNIT_NOT_MAPPED`); count 0 W
(the IDM-CIC bus load today).

**Why:** the IDM-CIC files have unstated
units. Zero would hide them; a refusal would stop the import.

## B-10 File order, not alphabetical order (2026-11-17)

**Chosen:** modes, rows, buses and subsystems follow the order in the
file (subsystems and buses: first use).

**Alternatives:** SBS sorts by
id.

**Why:** SMS keeps the user's order in every list. SBS reference case
15 tests the SBS order; the port tests the file order instead and says
so in the test.

## B-11 The Budgets area takes Ctrl+5 (2026-11-17)

**Chosen:** Budgets after Results in the rail, `Ctrl+5`; Timeline and
Reports move to `Ctrl+6` and `Ctrl+7`.

**Alternatives:** put Budgets
last (`Ctrl+7`).

**Why:** Q3 places the area beside the results; the
shortcuts follow the rail order, as the existing tests require.

## B-12 An editable table model for the Equipment grid (2026-11-17)

**Chosen:** a new `QAbstractTableModel` with `ItemIsEditable` and a
`QTableView` from the components.

**Alternatives:** `QTableWidget` (the
UI rules forbid it for lists that can be large); a form per item.
**Why:** an equipment list has tens to hundreds of rows and is edited
like a spreadsheet.

## B-13 Budget findings are SMS findings (2026-11-17)

**Chosen:** `budget.*` rules in `engine/findings.RULES`, emitted from
`plausibility_warnings` only when a spacecraft has a `budgets` section.
They may show values (Q6).

**Alternatives:** the SBS problem catalogue.
**Why:** SMS wins; one Problems panel.

## B-14 The run does not use the budget yet (2026-11-17)

**Chosen:** phase 1 changes no run. `bus_idle_power_w` and `dry_mass_kg`
stay the run's inputs. The Mass page notes the difference between the
budget's dry mass and `dry_mass_kg`.

**Alternatives:** feed the budget
into the run now.

**Why:** phase 2 makes the power modes a Basilisk sink;
the golden files must not change in phase 1.

## B-15 A read-only place for the section in the spacecraft editor (2026-11-17)

**Chosen:** the spacecraft editor keeps the `budgets` section unchanged
through an edit. Its Power tab shows a read-only group, "Equipment list
and power modes", with the number of items, system modes and buses. The
group is visible only when the spacecraft has a section. A problem in the
section opens this group.

**Alternatives:** no place until PR B; leave
the section out of the two GUI tests that need a place for every
spacecraft field.

**Why:** without the copy, an edit of the spacecraft
in the window deleted the section. The tests
`test_every_spacecraft_field_has_a_place` and
`test_every_numeric_spacecraft_field_has_a_title` require a place for
each field, and the hard rule does not let PR A change what they check.
PR B can move the place to the Budgets area.

## B-16 An item without power modes is in the mass budget only (2026-11-17)

**Chosen:** an equipment item with no power mode (a structure, a
harness) is not in the power budget. A system mode that does not list it
gives no finding, and it needs no bus. An item with power modes must
name a bus.

**Alternatives:** an unknown power in every mode, as B-09
gives an item a mode does not list.

**Why:** in SBS each unit has at
least one power mode, and a unit that draws nothing has a 0 W mode. Here
the equipment list also holds mass-only items. To call their power
"unknown" would mark every budget with such an item incomplete without a
reason.

## B-17 A placeholder may have an empty source (2026-11-17)

**Chosen:** a sourced value with a null `value` may have an empty
`source`. A number with an empty source is refused, as the design note
says.

**Alternatives:** SBS refuses an empty source on every sourced
value.

**Why:** the design note refuses only a number without a source.
Thus an empty cell of the Equipment grid (PR B) is a valid placeholder. The design note's example has `"mass_column": "avionics"`,
which is not an S-120 column; the rule of section 3 applies, so the
example is not a valid file in that one field.

## B-18 The Equipment grid holds the item fields; the power modes have their own table (2026-11-17)

**Chosen:** the grid of Budgets › Equipment has one column per item
field: name, subsystem, mass column, bus, maturity, mass, mass source and
"mass in model". The power modes of the item picked are a second table
(name, average and peak with their sources, duty cycle). The system
modes are a third table (name, duty cycle, the power mode of each item).
The section's numbers (distribution loss, system margin, efficiency per
bus, margin per maturity) are a fourth, "Power settings".

**Alternatives:**
the design note's section 8: the power of each mode as more columns of
the grid.

**Why:** an item has any number of power modes, each with two
sourced values and a duty cycle. As columns they make a grid with a
varying shape that does not fit 1280 px. The owner's task for PR B asked
for the item fields in the grid and the power modes in a details table.
The editable grids keep the file's order (B-10), so they do not sort;
`Ctrl+C` copies their rows as TSV, as `DataTable` does.

## B-19 The rail shows icons only when it is too short for the names (2026-11-17)

**Chosen:** the navigation rail shows icons only while its height is
less than it needs with the names. The names come back when there is
room. It is not the user's "icons only" choice: that stays as it was.
Each button keeps its tooltip ("Budgets (Ctrl+5)") and its accessible
name.

**Alternatives:** smaller rail buttons for everyone; a scrolling
rail.

**Why:** with Budgets, the rail has eight areas. At 1280 x 720
with the Problems panel open, the rail is 510 px high. With the names it
needs 578 px, so Settings and Help lost their labels (measured). Before
Budgets it needed 519 px.

## B-20 The Budgets area's icon is Lucide's "calculator" (2026-11-17)

**Chosen:** `calculator.svg` from the same `lucide-static` 1.52.0
archive (SHA-256 checked against `docs/THIRD_PARTY_ASSETS.md`), copied
unchanged.

**Alternatives:** the design note's "budget" (Lucide has no
icon of that name); an icon already bundled.

**Why:** a budget sums
numbers; no bundled icon says that, and the rail's icons are all
different.

## B-21 The Budgets commands are window commands (2026-11-17)

**Chosen:** three commands of the registry: Budgets › Add Equipment
Item (`Ctrl+Shift+N`), Remove Equipment Item (`Ctrl+Del`) and Copy as
CSV (`Ctrl+Shift+C`). They are in **Tools › Budgets** and the palette. Their
shortcuts are the window's. Remove and Copy act only on the Budgets page
shown; from another area they show the area and change nothing.
**Alternatives:** shortcuts that work only inside the area, as the time
cursor's do in Results.

**Why:** `test_shell_reachability.py` requires
every command except the time cursor's to be on the window, and a GUI
test may not change what it checks. Acting only on the page shown keeps
`Ctrl+Del` from removing an item the user does not see.

## B-22 Add makes placeholders, never a number (2026-11-17)

**Chosen:** a new item has the mass `{"value": null, "source": "TBD"}`;
a new power mode the average `{"value": null, "source": "TBD"}`; a new
bus a placeholder efficiency. **Add Budgets Section** makes one bus,
"main". It also makes placeholders for its efficiency, the distribution
loss and the system margin, as the IDM-CIC import does (B-08). An item
with power modes must name a bus. Thus an item that gets its first power
mode takes the bus when the section has only one.

**Alternatives:** zeros; an
empty section.

**Why:** never guess a number; a placeholder is visible
("TBD" and a finding) and does not stop a run, where an empty source
would.

## B-23 The budgets are computed on the GUI thread, for the page shown (2026-11-17)

**Chosen:** the Budgets pages compute on the GUI thread, only the page
shown, only while the area is shown, and only when the spacecraft
changed.

**Alternatives:** a worker thread, as Design Checks.

**Why:**
the calculation is small. Measured offscreen, without painting: with
the 18 items of the SBS `microsat_250kg_clean` example, at most 20 ms;
with 180 items, at most 31 ms for a page and 0.5 ms when nothing
changed. A worker would add a waiting state to a page that is ready at
once.

## B-24 A problem in the section opens Budgets › Equipment (2026-11-17)

**Chosen:** a problem or finding whose field is in the `budgets`
section opens Budgets › Equipment of its spacecraft. The spacecraft
editor's read-only group (B-15) stays, so the two GUI tests that need a
place for every spacecraft field are unchanged; its text now points to
the Budgets area.

**Alternatives:** the group in the spacecraft editor,
as in PR A.

**Why:** the section is edited in the Budgets area.

## B-25 Power and Mass CSV are not rows of Reports › Exports (2026-11-17)

**Chosen:** Copy as CSV on Equipment, Power and Mass copies to the
clipboard with the scenario's provenance, as the propellant budget does.
They are not new rows of Reports › Exports; the Budget row's "Made in"
now says Budgets › Propellant › Copy as CSV.

**Alternatives:** three new
rows.

**Why:** `test_reports_and_settings.py` pins the list of exports,
and Q3 moved a tab; it did not add exports. A later version can add the
rows with their test.

## B-26 A Budgets area in its own window is shown (2026-11-17)

**Chosen:** the area can be in a window of its own (2.12.0, decision
"Breakout windows" in `docs/DECISIONS.md`). Then the area and the page
selected there count as shown for B-21 and B-23. They are computed after
an edit, and Remove Equipment Item and Copy as CSV act on them from
either window. A command from the main window brings the area's window
to the front, not the Budgets area.

**Alternatives:** count only the
area in the main window.

**Why:** the owner's answer to Q2 of
`windows-views-design.md`; the page in its own window is the one the
user sees.

## B-27 The run can draw the system modes, and by default it does not (2026-12-26)

**Chosen:** `budgets.run` is a new optional part of the section. When it
is set, the bus load of the run comes from the static power budget. It is
the average source power of the system mode that the spacecraft is in,
with or without the margins. It replaces `power.bus_idle_power_w` as the
draw of the same Basilisk power sink.

Without `budgets.run` the run is as before, so B-14 stays true for it. The
section's own version goes from 3 to 4. The scenario's version does not
change.

**Alternatives:** draw the modes in every run that has them; one power
sink for each item.

**Why:** a run must not change its result because a scenario has a budget
section. The items of one mode are on one battery, so one sink with their
sum gives the same result. The budget already computes that sum. An
older app refuses a version 4 section and does not fly it with the wrong
load.

## B-28 The Mission Sequence switches the mode (2026-12-26)

**Chosen:** an `assignment` command with the controller `power` and the
parameter `mode` puts a spacecraft in a system mode from that time on. The
steps follow a renamed mode. A step that names an unknown mode is an error
in Problems.

**Alternatives:** a new command kind; the scenario rules of System Budget
Studio (eclipse, pass, site).

**Why:** the plan says that the power modes follow the Mission Sequence.
The assignment already sets values of a spacecraft at a time, with its
targets and its conditions.

## B-29 An unknown load stops the run (2026-12-26)

**Chosen:** a run that can use a mode with an unknown load does not start,
and `budget.run_unknown_load` says so before. Only the modes that the run
uses count: the first one and those of the Mission Sequence.

**Why:** Q5 of the plan says that a run never starts with a placeholder in
an input it uses. A mode that no step uses is no input.

## B-30 A load drawn twice is a finding (2026-12-26)

**Chosen:** the run still draws the instruments, the transmitter, comms
pointing, the array drives and the planned activities. When one of them
has a power and the run follows the budget, `budget.run_counted_twice`
names it. The run starts.

**Alternatives:** leave those loads out of the run by itself.

**Why:** nothing ties an item of the list to an instrument, so the app
cannot know if both are the same unit.

## B-31 The hold power per attitude mode (2026-12-26)

**Chosen:** `budgets.run.pointing_loads` gives an attitude mode a power on
a bus. It adds to the system mode while the spacecraft holds that attitude
mode. It goes through the converter and the distribution loss, and with
`margins` it has the system margin. It has no unit margin. An attitude
mode without an entry adds nothing; if another mode has one,
`budget.run_no_hold_power` says so.

**Alternatives:** a system mode for each pair of system mode and attitude
mode.

**Why:** the hold power depends on the attitude mode only, so one number
for each is enough. It is not an item of the list and has no maturity, so
no unit margin applies.

## B-32 Every tool takes the same load (2026-12-26)

**Chosen:** the operations planner, the thermal model, the firmware bench
and Energy balance read the load from `engine/power_modes.py`. The planner
adds the change of the hold power for each activity that it places. The
thermal model and the bench take one number for the run: the load at its
start.

**Why:** a plan that the run does not repeat is wrong. The thermal model's
bus heat is one number for a case, and the start is the only mode that
every run has.

## B-33 The choice is on Power › Power modes (2026-12-26)

**Chosen:** a panel at the top of Power › Power modes holds the choice, the
margins and the hold powers. The panel edits a copy of the section, as the
other budget pages do.

**Alternatives:** fields in the spacecraft's Power section.

**Why:** the page shows the modes that you choose from.

## B-34 An Eb/N0 row holds one value with its source (2026-12-26)

**Chosen:** a row of `budgets.link_tables.ebn0` has a name, the modulation
and coding as text, and an error rate of bits or frames. Its Eb/N0 is a
sourced value. Eb is the energy per information bit.

The button for the published values gives 18 rows:

- uncoded BPSK, from its closed form;
- seven codes from ECSS-E-ST-50-01C (2008), Table D-2;
- nine LDPC codes from JPL's IPN Progress Report 42-184 (2011), Table 2.

**Alternatives:** a curve for each code, with the error rate as an input;
rows for DVB-S2.

**Why:** the link needs one number, and the published tables give one per
error rate. The column of ECSS for a frame error rate of 1e-6 is left out.
It gives a lower Eb/N0 for the concatenated code than at 1e-4, so its
reading is in doubt. The plan sets DVB-S2 aside until there is a sourced
copy of ETSI EN 302 307-1.

The two documents were read through a web reader. Thus the tests check the
values with calculations of their own. These are the closed form, a union
bound, a count of symbol errors and the capacity of the channel.

## B-35 An attenuation table is a loss over elevation (2026-12-26)

**Chosen:** a table has a name, a source, an optional frequency, whether it
includes the gases, and rows of elevation and loss. Between the rows the
loss is linear. Above the last row it is the last row's. Below the first
row it grows as 1 / sin(elevation), down to 1 degree. Its loss adds to the
one of `link.atmospheric_loss`. Three findings say when the frequency
differs by more than 10 %, when the gases count twice, and when a station
works below the first row.

**Alternatives:** the first row's loss below it; an error below it; a model
of rain (ITU-R P.618).

**Why:** both rules give at least the loss of a real path, so the margin is
never too good. The first row's loss held constant would be too low. The
owner discarded the rain model (section 8 of the plan).

## B-36 The downlink names the entry that it uses (2026-12-26)

**Chosen:** `use_ebn0` and `use_attenuation` name one entry each. Empty is
the link as before. The choice holds for every budget of the spacecraft's
`rf_link`. A name that is not in the table, an entry that is a placeholder,
or a spacecraft without a downlink is an error. The scenario's `links` keep
their own `required_ebno_db`.

**Alternatives:** use a table as soon as it has a row; a choice for each
ground station.

**Why:** a table can hold values for a comparison, and a run must not
change because one was typed. `rf_link` has one required Eb/N0 for all
stations, so the row has the same reach.

## B-37 A page of its own under Comms (2026-12-26)

**Chosen:** Comms › Eb/N0 and attenuation holds the two choices and the
tables. The choices offer only the entries that can be used.

**Alternatives:** more fields in the spacecraft's Communications section.

**Why:** the section is one long form, and three tables do not fit in it.

## B-38 One report for all budgets (2026-12-26)

**Chosen:** `analyses/budget_report.py` collects the mass, power, pointing
and link budgets of each spacecraft from the modules that the app shows,
and computes nothing itself. The summary is first, and the findings and the
provenance are last. File › Export budget report..., `budgets --report` and
`api.budget_report` write it. The link budget is at each station's minimum
elevation. The delta-V and propellant budget has its own exports and is not
in the report, because most of its figures need a run.

**Alternatives:** one file for each budget.

**Why:** the plan asks for one report. Copy as CSV already gives each
budget alone (B-25).

## B-39 CSV, Markdown and PDF (2026-12-26)

**Chosen:** the ending of the file gives the format. Qt makes the PDF
(`gui/report_pdf.py`), so there is no new dependency. The project's
coordinator (an assistant) chose these three formats, not the owner. The
owner can ask for XLSX or DOCX later.

**Alternatives:** CSV and Markdown only; XLSX with openpyxl and DOCX with
python-docx.

**Why:** a review needs a file that prints the same everywhere, and Qt is
in the app already. The CSV opens in every spreadsheet.

## B-40 The old tool is gone, and the project import is dropped (2026-12-26)

**Chosen:** the owner deleted the repository of System Budget Studio and
said that nothing is left of it. So:

- phase 6, the import of its projects, is dropped;
- the reference cases that were not ported yet are lost. The 17 cases of
  the static power budget and the 250 kg example stay in the tests
  (`tests/test_power_budget_reference.py`, `tests/data/budgets/`);
- the tests check the parts that have no old reference case against
  published standards and hand calculations;
- the documents name the tool in the past tense, without a link.

**Why:** no document here describes its project files, and there is no
project left to test an import with. An import built from memory would be a
guess.
