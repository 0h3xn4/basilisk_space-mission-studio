# SpaceMissionStudio documentation

All SpaceMissionStudio documents, in groups. If you are new, read
[Start here](start-here.md). You can skip the last two groups: they are
for people who change the app or examine its records.

| Group | For |
|---|---|
| [1. Start here](#1-start-here) | Your first hour |
| [2. Do a task](#2-do-a-task) | Daily use of the app |
| [3. Find a detail](#3-find-a-detail) | How it calculates, what it can do, formats, commands |
| [4. Change the app](#4-change-the-app) | Developers |
| [5. Project records](#5-project-records) | Reviewers: decisions, audits, compliance |

## 1. Start here

| Page | Use it to |
|---|---|
| [Start here](start-here.md) | Pick your path, and plan your first hour |
| [Space basics](space-basics.md) | Learn the ideas: orbit, pass, eclipse, delta-V, attitude, budgets |
| [Getting started](getting-started.md) | Install on Linux or Windows, check the installation, do a first run |
| [FAQ](faq.md) | Get short answers: systems, internet, accuracy, data exchange, licence |
| [Troubleshooting](troubleshooting.md) | Find what to do for each error message |
| [Glossary](glossary.md) | Find the meaning of a term or an abbreviation |

## 2. Do a task

| Page | Use it to |
|---|---|
| [How-to guides](user-manual/README.md) | Do one task: one short page for each task and each feature |
| [User Manual](../USER_MANUAL.md) | Learn the full app. It is also in the app (**Help**, `F1`). |
| [Template catalog](../spacemissionstudio/scenarios/templates/README.md) | Select a template: 58 missions in ten categories, from simple to advanced |
| [Tips](tips.md) | Learn the shortcuts and good habits; see each file that the app reads and writes |
| [Python examples](../examples/README.md) | Use the engine from Python: five scripts |
| [PDF editions](pdf/README.md) | Read or print the documents as 22 PDF files. They match the last release. |

## 3. Find a detail

| Page | Use it to |
|---|---|
| [Models, rules and assumptions](models/README.md) | See how each model calculates, each rule with its value, unit and source, and its assumptions |
| [Use the command line](user-manual/command-line.md) | See each `spacemissionstudio` command |
| [The Python API](api.md) | Use `spacemissionstudio.api` from a script: load, check, run, lifetime, budgets, Monte Carlo and more |
| [Capabilities and verification](reference/capabilities.md) | See what the app can do, which Basilisk module does it, and what is verified |
| [Validation against other programs](validation.md) | See how the app compares with GMAT, Orekit, Tudat and other programs, feature by feature, and what has no outside comparison |
| [Known limitations](reference/limitations.md) | See what the app does not do, and why |
| [Feature access](reference/feature-access.md) | See where each feature is in the app (menu, palette, keys), its manual section, its test, and what is still hidden |
| [Template coverage](reference/template-coverage.md) | See which templates show each feature |
| [Input and output formats](reference/io-formats.md) | See each file the app reads and writes, its format and standard, and the formats to use with other tools |
| [Data, standards and the offline policy](reference/data-and-standards.md) | See the qualified Basilisk version, CCSDS, Earth orientation and space weather |
| [Network use, offline mode and telemetry](reference/network.md) | See what can use the network, offline mode, and how the app enforces and logs it |
| [Sources and credits](sources.md) | See where the engine, the data, the methods, the books and the libraries come from |
| [Disclaimer](disclaimer.md) | See what the app is not for, and what the project does not claim |
| [Changelog](../CHANGELOG.md) | See what changed in each release |
| [Changes to results](changes.md) | See each fix that changed a calculated value, with the values before and after |

## 4. Change the app

| Page | Use it to |
|---|---|
| [Contributing](../CONTRIBUTING.md) | Propose a change |
| [Developer guide](developer/README.md) | Prepare a development environment, run the tests and the linter, make the generated files |
| [Code map](../spacemissionstudio/README.md) | Find the folder that holds a feature |
| [Architecture](developer/architecture.md) | See the layers, the flow of a run, and where things are |
| [Tests](../tests/README.md) and [scripts](../scripts/README.md) | See what is in these folders |
| [Writing style](developer/writing-style.md) | Write documentation: the rules (ASD-STE100 principles), the term list, the check |
| [Design system](DESIGN.md) and [UX/UI standard](ux-standard.md) | See the rules for the interface: colours, type, layout, components, goals |
| [Packaging](../packaging/README.md) | See how the installers are built and checked |
| [Releasing](developer/releasing.md) | Make a release: version numbers, checks, packages |
| [Keeping up with upstream Basilisk](developer/upstream-sync.md) | Merge upstream Basilisk; update the upstream part of the root README |
| [Third-party assets](THIRD_PARTY_ASSETS.md) | See the fonts, icons and libraries of the GUI, with their licences |

The design of each large feature:

| Feature | Documents |
|---|---|
| Analyses on the 3D model | [Design](developer/model-analyses-design.md), [decisions](developer/model-analyses-decisions.md), [progress](developer/model-analyses-progress.md), [sources](developer/model-analyses-sources.md) |
| cFS interface | [How-to](user-manual/cfs.md), [the messages and commands](models/cfs.md), [brief](cfs/CFS_BRIEF.md), [plan](cfs/CFS_PLAN.md), [trial with NASA cFS](developer/cfs-trial/README.md) |
| Firmware in the loop | [Design](developer/firmware-in-the-loop-design.md), [trial in Renode](developer/renode-trial/README.md) |
| Ground link | [How-to](user-manual/ground-link.md), [the packets](models/ground-link.md), [brief](ground-link/GROUND_LINK_BRIEF.md), [plan](ground-link/GROUND_LINK_PLAN.md), [trial with Yamcs and AIT](developer/ground-link-trial/README.md) |
| IDM-CIC import | [Design](developer/idm-cic-integration.md) |
| JSON page | [Design](developer/json-editor.md) |
| Monte Carlo | [Plan](developer/monte-carlo-plan.md) |
| Operations planning | [Design](developer/operations-planning-design.md), [decisions](developer/operations-planning-decisions.md), [progress](developer/operations-planning-progress.md) |
| Pointing error budget | [Design](developer/pointing-error-budget-design.md) |
| System budgets | [Merge plan](developer/system-budget-merge-design.md), [phase 1 design](developer/system-budget-phase1-design.md), [decisions](developer/system-budget-decisions.md) |
| Thermal analysis | [Design](developer/thermal-design.md), [decisions](developer/thermal-decisions.md), [progress](developer/thermal-progress.md) |
| Transparency (**Show calculation**, parameters, history) | [Design](developer/transparency-design.md), [definition of done](definition-of-done.md) |
| Views in their own windows | [Design](developer/windows-views-design.md) |

## 5. Project records

These pages tell how the app came to be. They are not guides, and they
are not always current.

| Page | What it records |
|---|---|
| [Decisions](DECISIONS.md) | The choices made where a brief or a plan said nothing, each with its reason |
| [Development log](../HISTORY.md) | Why each change was made |
| [Compliance records](../compliance/README.md) | The ECSS and CCSDS requirements, design, verification and compliance matrix |
| [Audits](audit/README.md) | The December 2026 audit and the superseded October 2026 pre-release audit |
| [Transparency audit](transparency_audit.md) | Each hard-coded value and hidden assumption, with file and line ([all numeric literals](transparency_audit_constants.csv)) |
| [Documentation audit](DOCS_AUDIT.md) | The audit of this documentation set, and what changed |
| [Interface work](ui/README.md) | The briefs, plans, audits and pictures of the interface |
| [Legal notes](legal/OBLIGATIONS.md) | The licence duties, with the [data terms](legal/DATA_TERMS.md), the [risks](legal/RISK_REGISTER.md), the [origin of the files](legal/PROVENANCE.md) and the [plan](LEGAL_AND_WEBSITE.md) |
| [NEPTUNE plan](neptune/NEPTUNE_PLAN.md) | A plan to add a second propagator. It is parked: nothing of it is in the app ([brief](neptune/NEPTUNE_BRIEF.md)). |

## Upstream Basilisk documentation

SpaceMissionStudio is in a fork of
[Basilisk](https://github.com/AVSLab/basilisk). The Basilisk
documentation is not changed:

| Page | Use it to |
|---|---|
| [Basilisk documentation online](https://avslab.github.io/basilisk/) | Install Basilisk, and read about its modules and examples |
| [Original Basilisk README](../../README.md#original-basilisk-readme) | Read the upstream README, in the root README |
| [`docs/source/`](../../docs/source/) | Read the Sphinx sources of the Basilisk documentation |
| [Basilisk's contributing guide](../../CONTRIBUTING.md) | Contribute to Basilisk itself |

---

**Next:** [Start here](start-here.md) ·
[How-to guides](user-manual/README.md)
