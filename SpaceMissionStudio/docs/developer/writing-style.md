# Writing style

How to write SpaceMissionStudio documentation. The rules follow the
public principles of ASD-STE100 Simplified Technical English (STE). This
page is a short summary in our own words, not the specification. The
check `scripts/check_writing.py` tests the rules that a script can test.

## Which documents follow it

| Follow this page | Keep their own form |
|---|---|
| The READMEs (the root README's SpaceMissionStudio part, `SpaceMissionStudio/README.md`, the folder READMEs) | Append-only records: `CHANGELOG.md`, `HISTORY.md`, `docs/DECISIONS.md`, `BACKLOG.md`, `docs/ui/TEST_CHANGES.md` |
| Getting started, the FAQ, the tips, troubleshooting, the glossary, the documentation index | The CHANGELOG and the release notes keep a natural voice (the owner's decision) |
| The how-to guides (`docs/user-manual/`) and the User Manual | Generated documents (`compliance/docs/` tables, `spacemissionstudio/help/`, `field_help.json`) |
| The model and reference pages (`docs/models/`, `docs/reference/`) | Basilisk's own documents (everything outside `SpaceMissionStudio/`, and the root README from "Original Basilisk README" down) |
| The developer guides (`docs/developer/`) | Quoted text: messages, licences, standards |

The documents that pass the check are listed in
`tests/test_writing_style.py`. Add a document to that list when you
rewrite it.

## The rules

<!-- check-writing: off -->

| Rule | Write | Do not write |
|---|---|---|
| A procedure sentence has 20 words or fewer | Click **Run**. | When you are ready to start the simulation, you can now click the Run button in the top bar. |
| A description sentence has 25 words or fewer | The run uses NASA MSFC's prediction after the end of the observed record. | (one long sentence with three clauses and two lists) |
| One instruction in each sentence | Open the template. Click **Run**. | Open the template and then click Run. |
| Use the imperative for steps | Save the scenario. | You should save the scenario. |
| Use the active voice | The app writes the log file. | The log file is written by the app. |
| Use the present tense | The run stops. | The run will stop. |
| One word for one meaning, one meaning for one word | Use the names in the [term list](#term-list) only. | the sidebar, the nav bar, the rail (for one thing) |
| Use a simple verb, not a phrasal verb | Do the check. Find the cause. | Carry out the check. Find out the cause. |
| Keep the articles | Click the **Run** button. | Click Run button. |
| Keep paragraphs short: 6 sentences or fewer | Split a long paragraph, or make a list. | |
| Put lists and tables before prose | A table of the install paths. | A paragraph that compares three install paths. |
| Use the app's names exactly | **Settings › About** | the About page in the preferences |

<!-- check-writing: on -->

More rules:

- **Steps** are a numbered list, one action in each step. Put the result
  of a step after the step, in a new sentence: "The Results area opens."
- **Warnings and cautions** come before the step that they apply to.
- **Numbers** have their unit: `550 km`, `35 min`, `1.7 GB`.
- **Abbreviations:** write the full term the first time on a page, or
  link it to the [glossary](../glossary.md).
- **Links:** use relative links to files in the repository. A link text
  says where the link goes ("Getting started"), not "here".
- **Code, commands, file names and keys** are in `code`: `Ctrl+R`,
  `spacemissionstudio run`, `scenario.json`.
- **Names in the app** (areas, tabs, menus, buttons, fields) are in
  **bold** and are spelled as the app spells them, with its capitals.
  `tests/test_docs_navigation.py` compares the paths of the documents
  with the areas and the menus of the app.
- **A path in the app** uses "›", as the app does:
  **Results › Plots**, **File › Save as...**. Do not use ">".
- **Block quotes** are for quoted text only (a message, a licence
  clause). Do not put your own text in a block quote.
- **Examples of bad text** in a document go between the lines
  `<!-- check-writing: off -->` and `<!-- check-writing: on -->`. The
  check does not read them.
- **History** goes to `CHANGELOG.md` and `HISTORY.md`. A user document
  tells what is true now. It does not tell what changed in which
  release, except where a user must know it (a file that an older version
  cannot open).

## Term list

Use these names, and only these names, for the parts of the app. They
come from the code: the navigation rail (`gui/shell.py`), the menu bar
(`gui/menu_bar.py`), the commands (`gui/actions.py`, the command
palette), and the area pages. When the app changes a name, change it
here and in every document of the list in `tests/test_writing_style.py`.

### The window

| Name | What it is |
|---|---|
| navigation rail | The column of area buttons at the left edge |
| area | One button of the navigation rail and its page: **Home**, **Scenario**, **Run**, **Results**, **Model**, **Orbit**, **Attitude**, **Power**, **Comms**, **Thermal**, **Software**, **Timeline**, **Exports**; at the bottom **Settings** and **Help** |
| top bar | The bar at the top: the scenario name, **Save**, undo and redo, **Run**, the run mode (**Single run**, **Monte Carlo**, **Sweep**, **Solve**, **SIL (flight software in the loop)**, **Debug run (step and inspect)**) and **Search...** |
| command palette | The search box of the top bar (`Ctrl+K`); it finds every command, area, page, setting, template and result series |
| menu bar | **File**, **Edit**, **View**, **Go**, **Run**, **Tools**, **Help** |
| **Inspector** | The panel at the right (`Ctrl+I`) |
| **Trace** panel | The panel that **Show calculation** opens (**View › Trace**) |
| **Problems** panel | The panel at the bottom (`Ctrl+J`) |
| status bar | The bar at the bottom edge |
| own window | A view that you move out of the main window (**View › Own Windows**, `Ctrl+Shift+D`) |

### The areas and their pages

| Area | Pages and main buttons |
|---|---|
| **Home** | The recent scenarios and the template cards in ten categories; in a card's details **Open template** and **Customize and open...**; **New blank scenario**; **Open a scenario file...**; the card **Fetch or update reference data?** with **Fetch now** and **Not now** |
| **Scenario** | **Form** and **JSON** (the JSON page); **3D Model**; **Change History**. The tree: **Overview**, **General**, **Environment**, **Spacecraft** (each spacecraft: **Orbit**, **Orbit control and propulsion**, **Mass and drag**, **Attitude** and **Sensors and actuators** in full attitude, **Navigation**, **Power**, **Communications**, **3D model**, **Thermal model**), **Ground stations**, **Links**, **Docking**, **Contact**, **Payloads**, **Ground link**, **NASA cFS**, **Mission sequence**, **Operations** (while the scenario has an operations section: **Activity types**, **Targets**, **Requests**, **Station planning**, **Spacecraft planning**, **Scheduler**, **What-if events**, **Verification**), **Monte Carlo**, **Sweep**, **Solve**, **Assumptions** |
| **Run** | Tabs **Run**, **Thermal**, **Plan**, **Pipeline**, **History**, **Log**; buttons **Run**, **Cancel run**, **Open Monte Carlo results...**, **Check reference data** |
| **Results** | Tabs **Overview**, **Plots**, **3D View**, **Dashboard**, **Output**, **Compare**, **Thermal**; when the run has them, also **Sky View**, **Relative Motion**, **Libration Orbit**, **Ground Link**, **cFS**, **Sweep**, **Solve** and **Monte Carlo** |
| **Model** (Spacecraft model) | List **Overview**, **Parts**, the other pages of the 3D model editor (**Mass properties**, **Mass report**, **Measure and check**, **Surfaces**, **Equipment**, **Stowed**, **Groups**, **Joints**, **Materials**, **Budget and launcher**, **Use**), **Mass and drag**, **Equipment list**, **Mass budget**, **Design checks**, **Results**; buttons **Open 3D model**, **Apply to** *spacecraft*, **Discard changes** |
| **Orbit** (Orbit and lifetime) | List **Overview**, **Orbit**, **Orbit design**, **Constellations and formations**, **Coverage**, **Orbit control and propulsion**, **Lifetime and disposal**, **Delta-V and propellant**, **TLE from a run**, **Orbit knowledge**, **Radiation belts**, **Results** |
| **Attitude** (Attitude and pointing) | List **Overview**, **Attitude**, **Sensors and actuators**, **Navigation**, **Pointing budget**, **Control margins**, **Controller test**, **Actuator sizing**, **Results** |
| **Power** | List **Overview**, **Power system**, **Power modes**, **Power budget**, **Energy balance**, **Results** |
| **Comms** (Communications) | List **Overview**, **Ground stations**, **Links**, **Spacecraft radio and data**, **Eb/N0 and attenuation**, **Link budget**, **Sun outages**, **Results** |
| **Thermal** | List **Overview**, **Model**, **Cases**, **Solve**, **Results**, **Studies** |
| **Software** | List **Projects**, **Firmware**, **SIL runs**, **SIL criteria**, **Modules and modes** |
| **Timeline** | The events of the run: passes, eclipses, burns, modes; button **Export CSV...** |
| **Exports** | Tab **All exports**; button **Reproduce a bundle...** |
| **Settings** | Sections **Appearance**, **Start and files**, **Runs**, **Plots**, **Layout**, **Keyboard**, **Reference data**, **Network**, **Change history**, **Firmware**, **Back up and reset**, **About** |
| **Help** | Opens the User Manual (`F1`) |

### Windows and dialogs

| Name | How to open it |
|---|---|
| **Reference data** window | **Tools › Reference Data...**, or **Settings › Reference data** |
| 3D model editor | **Tools › 3D Model...**, or **3D Model** in the Scenario area |
| Customize dialog | **Customize and open...** on a template card |
| User Manual | **Help** on the navigation rail, **Help › User Manual**, `F1` |
| **About SpaceMissionStudio** | **Help › About SpaceMissionStudio**, or **Settings › About** |
| **Comms › Link budget** page | **Go › Go to Communications** (`Ctrl+Shift+5`), **Tools › Link budget at a geometry...**, or **What if...** on **Results › Dashboard** |

### Menus and shortcuts

| Menu | Items (shortcut) |
|---|---|
| **File** | **New scenario** (`Ctrl+N`), **Open...** (`Ctrl+O`), **Open Recent**, **Continue last scenario** (`Ctrl+Shift+O`), **Save** (`Ctrl+S`), **Save as...** (`Ctrl+Shift+S`), **Change History...**, **Export script...**, **Import script values...**, **Export orbits as CCSDS...**, **Export ephemeris as CCSDS OEM...**, **Export budget report...**, **Export reproduction bundle...**, **Export run comparison...**, **Export project...**, **Import project...**, **Open ephemeris as run...**, **Reproduce a bundle...**, **Quit** |
| **Edit** | **Undo** (`Ctrl+Z`), **Redo** (`Ctrl+Shift+Z`; `Ctrl+Y` on Windows), **Settings...** (`Ctrl+,`) |
| **View** | **Inspector** (`Ctrl+I`), **Trace**, **How was this computed?** (`Ctrl+Shift+I`), **Problems** (`Ctrl+J`), **Explain**, **Own Windows**, **3D View**, **Menu bar**, **Status bar: all details**, **Navigation: icons only**, **Theme: System**, **Theme: Light**, **Theme: Dark**, **Theme: Dim**, **Reset layout**, **Command palette...** (`Ctrl+K`) |
| **Go** | **Go to Home** to **Go to Software** (`Ctrl+1` to `Ctrl+9`; `Ctrl+Shift+2` to `Ctrl+Shift+5` for **Orbit** to **Comms**), **Time Cursor** |
| **Run** | **Run** (`Ctrl+R`), **Cancel run** (`Esc`), **Run Mode**, **Debug**, **Live plot**, **End of Life**, **Budget**, **Design Checks**, **Thermal**, **Plan**, **Open Monte Carlo results...**, **Run this case** (`Ctrl+Shift+R`) |
| **Tools** | **3D Model...**, **Flight Software**, **Firmware**, **Firmware Tests**, **Scenario** (add a spacecraft or a ground station, the satellite gallery, the generators, add an operations section, an activity type, a target, a request or a what-if event), **Budgets**, **Pointing Budget**, **Link budget at a geometry...**, **Check a CCSDS file...**, **Reference Data...**, **Check reference data**, **Space-weather file of the run** |
| **Help** | **User Manual** (`F1`), **How SpaceMissionStudio Computes**, **PDF documents**, **Template files**, **Keyboard shortcuts** (`Ctrl+/`), **Disclaimer and sources...**, **Third-party licences...**, **About SpaceMissionStudio** |

### Things and files

| Name | What it is |
|---|---|
| scenario | One mission set-up, saved as a JSON file (`.json`) |
| template | A ready-made scenario that comes with the app (58, in ten categories) |
| run | One simulation of a scenario; its results |
| Monte Carlo batch | Many runs of one scenario with drawn inputs |
| reference data | The data files that runs need: SPICE kernels, gravity fields, the magnetic model, Earth orientation, space weather |
| project configuration file | A YAML file that changes the parameters of a project (`config_file`) |
| change history | `mission.history.jsonl` beside the scenario |
| provenance | `provenance.json`, written with each run's results |
| reproduction bundle | A folder that runs a result again (`run --bundle`) |
| installer | The Linux `.deb` package or the Windows setup program |
| setup program | The Windows installer, `spacemissionstudio-<version>-setup.exe` |

## Words not to use

`scripts/check_writing.py` reads this table. Each word or phrase in the
left column is an error in a checked document, outside code. Separate
the variants with commas.

<!-- check-writing: off -->

| Do not use | Use |
|---|---|
| sidebar, side bar, nav rail, navigation bar, nav bar | navigation rail |
| start page, start screen, welcome page, welcome screen | **Home** |
| preferences, options dialog | **Settings** |
| toolbar, tool bar | top bar |
| scenario editor | the **Scenario** area |
| Results tab, Results page, Results view, Results window | the **Results** area |
| problems pane, problems view | the **Problems** panel |
| reference data dialog, Reference Data dialog | the **Reference data** window |
| e.g. | for example |
| i.e. | that is |
| etc. | (list the items) |
| click on | click |
| in order to | to |
| utilize, utilise | use |
| please | (delete it) |
| simply, just | (delete it) |
| carry out | do |
| find out | find |
| look up | find |
| set up | install, prepare, make |
| make sure | check that |
| fill in | write, type |

<!-- check-writing: on -->

---

**Next:** [Developer guide](README.md) ·
[Documentation index](../README.md)
