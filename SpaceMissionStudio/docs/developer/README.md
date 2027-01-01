# Developer guide

This guide tells how to prepare SpaceMissionStudio for development, run
its tests and checks, and keep its generated files current.

**Contents**

1. [Prepare the environment](#1-prepare-the-environment)
2. [Run the tests](#2-run-the-tests)
3. [Lint](#3-lint)
4. [Generated files: regenerate, never edit](#4-generated-files-regenerate-never-edit)
5. [Conventions](#5-conventions)
6. [What CI runs](#6-what-ci-runs)
7. [More developer pages](#7-more-developer-pages)

## 1. Prepare the environment

You need Python 3.14 (CI uses 3.14), git, and on Linux glibc 2.34
or newer. From a terminal:

```bash
git clone https://github.com/0h3xn4/basilisk_space-mission-studio.git
cd basilisk_space-mission-studio/SpaceMissionStudio
python3 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -c packaging/constraints.txt -c packaging/constraints-dev.txt "bsk[all]==2.13.0" -e ".[dev,gui]"
                                       # Basilisk at the verified version; the tool, its GUI and the test tools,
                                       # at the versions CI tests (packaging/constraints*.txt)
spacemissionstudio kernels-status      # downloads the reference data once (about 116 MB)
spacemissionstudio earth-orientation --fetch
spacemissionstudio small-bodies --fetch          # the Eros files, for the small-body tests
spacemissionstudio gaseous-attenuation --fetch   # the ITU-R P.676-13 file, for the gaseous-attenuation tests
```

On Linux, Qt needs system libraries, also for the tests that open no
window (without `libEGL.so.1` pytest stops with an INTERNALERROR). The
list that CI installs:

```bash
sudo apt-get install libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libdbus-1-3 libfontconfig1 libnss3 \
    libxcomposite1 libxdamage1 libxrandr2 libxtst6 libasound2t64
```

CI installs them with `scripts/install_qt_runtime.sh`. Each `apt-get`
command there has a time limit of 120 s, and a failed attempt starts
again, three attempts in all. One apt-get hang held a test shard for an
hour (decision CI-8). The script holds the package list; change it
there.

Without the support data (`kernels-status`) about 300 tests fail with
"support-data file ... is not installed", which looks like a bug. So
`tests/conftest.py` checks both at the start and stops once with the
commands above (audit 2026-12 X-04). Set
`SMS_TESTS_WITHOUT_SUPPORT_DATA=1` to run the tests anyway, for example
one file that needs no data.

**Basilisk comes from PyPI, not from this repository.** The tool imports
the `bsk` wheel installed above. The Basilisk sources in `../src` (the
upstream fork, currently `2.14.0b0`) are not built or used by the tool.
The verified version is set in
`spacemissionstudio/dependencies.py` (`QUALIFIED_BASILISK_VERSION`).

**The C++ part is optional here.** The installers hold libraries in C++
for the plots, the 3D views, the look, the forms and the steps of a run.
Without them, the app uses its Python and web versions, with the same
results. The ground link, cFS and a controller of your own need them.
[`cpp/README.md`](../../cpp/README.md) tells how to build them.

## 2. Run the tests

From the `SpaceMissionStudio` folder, with the environment active:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto
```

- `-n auto` runs on every CPU core (pytest-xdist). The suite needs about
  12 hours of one core, so about 3 hours on 4 cores. Run the files for
  your change, and let CI run all of them (about 70 minutes).
- `QT_QPA_PLATFORM=offscreen` runs the GUI tests without a display. On
  Windows PowerShell: `$env:QT_QPA_PLATFORM = "offscreen"`.
- Markers (`tests/conftest.py`) skip what your machine cannot run:
  - `requires_basilisk`: needs Basilisk;
  - `requires_gui`: needs PySide6 (the `gui` extra);
  - `requires_c_toolchain`: builds the exported C code; needs CMake and a
    C compiler.
- Tests whose data is not installed skip: the Eros files, the IERS Earth
  orientation files, the ITU-R P.676-13 file, the GMAT references, a
  German locale. The tests of
  what happens without Basilisk run with Basilisk hidden (the
  `basilisk_unavailable` fixture in `tests/conftest.py`).
- `slow` marks the tests that take about a minute or more (each a full
  Basilisk run). CI runs them; `-m "not slow"` leaves them out of a quick
  local run.
- One file at a time: `python -m pytest tests/test_cli.py -q`.

**The regression baseline.** `tests/test_golden_outputs.py` checks that
every template still gives the outputs stored in `tests/golden/` (one JSON
fingerprint per template; `tests/golden_capture.py` says what is captured
and how it is compared). When a change of a number is meant, record it in
[`docs/changes.md`](../changes.md) with its before and after values, then
rewrite the baseline:

```bash
python scripts/update_golden_outputs.py           # list the differences, write nothing
python scripts/update_golden_outputs.py --write   # rewrite every fingerprint
python scripts/update_golden_outputs.py 22_ 26_   # only these templates
```

**Offline tests.** `tests/test_offline.py` checks that nothing touches the
network. CI runs it inside a network namespace with no network at all:

```bash
unshare -rn python -m pytest tests/test_offline.py -q -p no:cacheprovider
```

**Coverage**, as CI measures it:

```bash
python -m pytest tests -q -n auto --cov=spacemissionstudio --cov-branch --cov-report=json:coverage.json
python compliance/tools/metrics.py --coverage coverage.json --fail-under 90 --fail-under-branch 80
```

## 3. Lint

```bash
python -m ruff check spacemissionstudio tests scripts compliance/tools
```

The rules are in `pyproject.toml` (`[tool.ruff]`). The repository root's
pre-commit hooks also check trailing whitespace and end-of-file newlines
on every changed file, Markdown included:

```bash
pip install pre-commit
pre-commit run trailing-whitespace --files <files>
pre-commit run end-of-file-fixer --files <files>
```

## 4. Generated files: regenerate, never edit

Several files are written by scripts. Edit the source, then run the
script; CI fails when a generated file is out of date.

| You changed | Run | It rewrites |
|---|---|---|
| `USER_MANUAL.md` or its images in `docs/images/` | `python scripts/sync_help.py` | `spacemissionstudio/help/` (the copy the app shows; `tests/gui/test_help.py` checks it) |
| A template, the schema, or `scripts/_template_descriptions.py` | `python scripts/_generate_templates.py` | `spacemissionstudio/scenarios/templates/*.json` |
| A field's comment in `spacemissionstudio/schema/scenario.py` (or a record's, or `Command`'s docstring) | `python scripts/build_field_help.py` | `spacemissionstudio/schema/field_help.json`, the JSON page's help (`tests/test_schema_fields.py` checks it) |
| A `build_journal.record(...)` call of the build with a `FIELD` source, or a template | `python scripts/build_field_usage.py` (needs Basilisk; it builds each template, template 31 left out) | `spacemissionstudio/schema/field_usage.json`, the module attributes each field sets, for the Inspector (`tests/test_schema_fields.py` checks it) |
| A parameter declared in `spacemissionstudio/config/` | `python scripts/build_config_defaults.py` | `spacemissionstudio/config/defaults.yaml` (`tests/test_config.py` checks it) |
| Code, tests or the schema | the five commands below | `compliance/docs/` (ICD schema, component map, test specifications) and `compliance/traceability_matrix.csv` |
| A compliance assessment | `python compliance/tools/build_matrix.py` | `compliance/compliance_matrix.csv` |
| The app icon (`spacemissionstudio/gui/icons.py`, `APP_ICON` in `gui/theme/palettes.py`) | `QT_QPA_PLATFORM=offscreen python packaging/make_ico.py --from-app packaging/windows/spacemissionstudio.ico` | `packaging/windows/spacemissionstudio.ico`, the Windows setup program's icon (`tests/gui/test_icons.py` checks it). The Linux icons are rendered when the `.deb` is built |
| What a screen looks like | `QT_QPA_PLATFORM=offscreen python scripts/capture_screenshots.py docs/images` (needs Basilisk and the reference data; the thermal solve and the Monte Carlo batch take the longest), then `python scripts/sync_help.py` | The screenshots in `docs/images/`; four of them are also the AppStream screenshots (`packaging/linux/io.github._0h3xn4.SpaceMissionStudio.metainfo.xml.in`; `tests/test_metainfo.py` checks the names and sizes) |

The compliance documents. CI runs the first four commands and fails on a
difference in `compliance/docs`. Three listings are the exception:
`SUITP_test_cases.md`, `SVS_test_cases.md` and `SDD_components.md`
change with nearly every pull request. Pull requests do not commit them;
the release regenerates them (`packaging/records.py release`, decision
REC-4), and the release check runs their `--check`. CI regenerates
`build_traceability.py`'s file in a later step but does not compare it:

```bash
for t in build_icd_schema build_sdd_components build_test_specs check_drds build_traceability; do
  python compliance/tools/$t.py
done
git diff --exit-code -- compliance/docs ':!compliance/docs/SUITP_test_cases.md' \
  ':!compliance/docs/SVS_test_cases.md' ':!compliance/docs/SDD_components.md'
git checkout -- compliance/docs/SUITP_test_cases.md compliance/docs/SVS_test_cases.md compliance/docs/SDD_components.md
```

**The PDF editions.** `scripts/build_pdf_docs.py` prints a document as a
PDF (decisions PDF-1, PDF-8 and PDF-14). It needs pandoc, Node.js with the
`playwright` package and its Chromium, poppler's `pdfinfo` and qpdf
(`apt-get install qpdf`). qpdf compresses each PDF; the build stops when
one is 10 000 KiB or larger (decision PDF-20). Nothing is fetched during
the build. The PDFs go to `build/pdf/`, which git ignores:

```bash
python scripts/build_pdf_docs.py --doc icd            # build/pdf/SMS-ICD.pdf
python scripts/build_pdf_docs.py --doc user-manual    # build/pdf/SMS-UM.pdf
python scripts/build_pdf_docs.py --doc sreld          # build/pdf/SMS-SRelD.pdf
python scripts/build_pdf_docs.py --all                # every registered document
python scripts/build_pdf_docs.py --list               # the registered documents and their sources
```

| Key | PDF | Sources |
|---|---|---|
| `icd` | SMS-ICD, Interface Control Document | `compliance/docs/ICD.md`; annexes RD1 and RD5 |
| `user-manual` | SMS-UM, User Manual | `USER_MANUAL.md`; annexes Getting started, Troubleshooting, FAQ, Tips, Glossary |
| `how-to` | SMS-HOWTO, How-to Guide | `docs/user-manual/`, in the order of its README |
| `models` | SMS-MMR, Models and Methods Reference | `docs/models/` |
| `reference` | SMS-REF, Reference Guide | `docs/api.md` and `docs/reference/` except `io-formats.md` |
| `io-formats` | SMS-IOF, Input and Output Formats | `docs/reference/io-formats.md` |
| `developer` | SMS-DEV, Developer Guide | `docs/developer/` except the decision and progress logs |
| `srs`, `csd`, `sdd`, `sum`, `sdp`, `spap`, `smp`, `sverp`, `svalp`, `suitp`, `svs`, `svr`, `srf`, `spamr`, `sreld` | SMS-SRS to SMS-SRelD, the other ECSS documents | `compliance/docs/<name>.md`; annex RD1 of the SDD, the SUITP and the SVS: `SDD_components.md`, `SUITP_test_cases.md`, `SVS_test_cases.md` |

The PDFs of the last release are in the repository, in
[`docs/pdf/`](../pdf/README.md) (decision PDF-21). The installers carry
them; the release attaches none (decision PDF-29,
`packaging/pdf_editions.py`). Each release rebuilds
them after the version step ([Releasing](releasing.md), section 3):

```bash
python scripts/build_pdf_docs.py --all --out docs/pdf   # also writes the page counts into docs/pdf/README.md
```

`tests/test_pdf_docs.py` checks them (decision PDF-22). It fails when a
PDF of the builder is not in `docs/pdf/` or is 10 000 KiB or larger. It
also fails when a cover shows another version than `pyproject.toml`. Do not rebuild them
between releases. Then they match the release, and the Markdown is the
current text.

Put a new page of these folders or of `compliance/docs` in `DOCUMENTS`,
or in `LEFT_OUT` with the reason. `tests/test_pdf_docs.py` fails until
it is in one of them.

An ECSS document takes its cover from its own `DRD:` and `Document:`
lines. A table row whose first cell is empty continues the row above.
Each Markdown file of a bundle is a chapter. An image alone in its paragraph becomes a numbered figure, with its
alternative text as the caption. `tests/test_pdf_docs.py` builds each
PDF and checks it. It skips the PDF checks when one of the tools is
missing.

**The bundled manual's links.** `spacemissionstudio/help/USER_MANUAL.md`
is a copy that lives inside the package, so its relative links to other
files (`GETTING_STARTED.md` and so on) do not resolve on GitHub. The app
shows such links as "Not found in the manual". Leave the copy out of link
checks; check `USER_MANUAL.md` itself.

## 5. Conventions

- **Code:** follow `compliance/docs/coding_standard.md` and the rules of
  `../AGENTS.md` for the full repository. These include unit comments on
  physical values and a docstring on each test. Each new source file has
  the EUPL-1.2 licence header of `spacemissionstudio/legal.py`
  (`tests/test_legal.py` checks it).
- **Basilisk is not modified.** No edits to `../src`, no patches, no
  monkey-patching of its internals. Where Basilisk falls short, the tool
  works around it in its own code and says so.
- **Reference data is real.** Space weather, Earth orientation and the
  other reference data come from their publishers; nothing is made up.
- **Nothing touches the network without asking.** See the
  [FAQ](../faq.md#does-it-need-the-internet).
- **Commits:** one logical change each. Code commits name the requirement
  they address (for example `SRS-F-19: ...`, from
  `compliance/docs/SRS.md`); documentation commits start with `docs:`.
  Each commit has a `Signed-off-by:` line (`git commit -s`; see
  [Contributing](../../CONTRIBUTING.md#sign-off)).
  The root `.pre-commit-config.yaml` also has Basilisk's `[#1234]`
  commit-message hook; it is upstream's convention and applies only if
  you install the commit-msg hook.
- **Records:** a change worth explaining gets an entry in
  [`HISTORY.md`](../../HISTORY.md) (the development log) and, when it
  changes what users see, in [`CHANGELOG.md`](../../CHANGELOG.md).

## 6. What CI runs

`.github/workflows/spacemissionstudio.yml`, on each pull request and
each push to `develop` that touches `SpaceMissionStudio/`. A push to
another branch starts no run (decision CI-1). The jobs:

| Job | Runs on | What |
|---|---|---|
| `changes` | Ubuntu | Decides which of the next jobs run: `docs` when a push or pull request changes only Markdown files, `test` and `platforms` otherwise |
| `pre-commit` | Ubuntu, each run with a base commit | The hooks of `.pre-commit-config.yaml` on the changed files (decision CI-2) |
| `docs` | Ubuntu, when only Markdown files changed | The compliance-document checks, `tests/gui/test_help.py` |
| `test (1/4)` to `test (4/4)` | Ubuntu, Python 3.14 | Reference data download and a quarter of the suite each, with coverage (`pytest --shard K/4`, decisions CI-3 and CI-5); in shard 1 also the offline tests and the network audit (`scripts/network_audit.py`) |
| `quality` | Ubuntu, after the four `test` shards | Lint; the desktop entry and the AppStream metadata; compliance-document checks; the shards' coverage combined and their reports merged; metrics (statement coverage at least 90 %, branch at least 80 %); `pip-audit` of the pinned packages (`packaging/constraints.txt`, `constraints-dev.txt`); traceability, ICS and compliance matrix |
| `platforms (windows-latest, K/5)` | `windows-latest`, Python 3.14 | Reference data download and a fifth of the suite each (`--shard K/5`); in shard 1 also the 3D View tests and the network audit |

**How the shards are made** (decision CI-5). `--shard K/N` shares the
tests out by their measured time. The times are in
[`tests/shard_durations.json`](../../tests/shard_durations.json), per
platform, for each test of a second or more. Any other test counts as
0.3 s. Longest first, each test goes to the shard with the least time so
far, so the shards end near the same time.

A shard starts its tests of 30 s or more first. With
`pytest-xdist --dist worksteal`, an idle worker takes queued tests from a
busy one. The "Test times" step of each test job prints the slowest
tests. It also prints one `DURATION <seconds> <node ID>` line for each
test of a second or more. It warns about a test of a minute or more that
the file does not know.

To refresh the file, save the logs of the `test` and `platforms` jobs of
a green run. Then run
`python scripts/test_durations.py update --platform linux <Linux logs>`
and the same with `--platform windows <Windows logs>`. A new test that
the file does not know still runs in exactly one shard. It only makes
the shards less even until the next refresh.

**A worker out of memory or hung.** A Linux runner with no memory left
stops answering GitHub, and GitHub then keeps none of the job's log. So
the Linux test step runs
[`scripts/ci_test_watch.py`](../../scripts/ci_test_watch.py) beside
pytest (decision CI-17). Every 5 minutes it prints a `WATCH` line with
the memory left and each worker's memory and test. It stops the worker
that uses the most memory with `SIGABRT` when less than 1 GB is left. It
also stops a worker that has run one test for more than 30 minutes. The crash evidence section of the log
then names that test, and faulthandler writes its Python stack.

**Reference data downloads.** The `test` and `platforms` jobs need
four sets of data. They are the support data (`kernels-status`), the
Earth orientation files, the 433 Eros files and the ITU-R P.676-13 data
file. The first three come through the action
[`.github/actions/sms-reference-data`](../../../.github/actions/sms-reference-data/action.yml)
(decision CI-9). It restores them from this repository's Actions cache
and checks each file against its checksum
([`scripts/ci_reference_data.py`](../../scripts/ci_reference_data.py)).
It deletes a file that differs and downloads only what is missing. The
cache key changes each ISO week, so the Earth orientation files are at
most a week old. The crash loop and the latest-dependencies run use the
same action. Each download uses
[`scripts/retry_download.py`](../../scripts/retry_download.py). A failed
download runs again, four attempts in all, 60 s apart. Thus a source
that is away for a few minutes does not stop CI.

The release and Windows installer builds use the same action (decision
CI-10). They give the restored folders to `packaging/bundle_python.py`
through `SMS_SUPPORT_DATA_SEED` and `SMS_EARTH_ORIENTATION_SEED`. It
checks each file again before it bundles it. It uses the restored Earth
orientation files only when NAIF does not answer.

After the last attempt, the step fails with the command's own exit
status. A download is never skipped. Each failed attempt is a warning in
the step's log. The same wrapper runs the downloads of
`spacemissionstudio-sil-stress.yml`. To run a download the same way on
your computer:
`python scripts/retry_download.py -- spacemissionstudio gaseous-attenuation --fetch`
(`--attempts N`, `--pause S`).

If a process in the `test` job crashes in native code (Qt, numpy,
Basilisk), Python's faulthandler shows only `<no Python frame>` for the
crashed thread. The job therefore keeps core dumps in `/tmp/cores`, and
the step **Native stacks of crashed processes, if any** runs
[`scripts/print_core_backtraces.sh`](../../scripts/print_core_backtraces.sh)
on them: `gdb` prints the crashed thread's C/C++ stack, every thread and
the loaded libraries. The output is in that step's log and in the
`native-stacks` artifact; the step finds nothing on a run without a
crash. Before the tests, the job crashes one Python process on purpose
to check that cores are written and readable, and warns if not.

SpaceMissionStudio has fourteen more workflows of its own:

| Workflow | When | What |
|---|---|---|
| `spacemissionstudio-release.yml` | A tag `spacemissionstudio-v*`, or by hand | Builds the release files of a tag, tests them and attaches them (see [Releasing](releasing.md)) |
| `spacemissionstudio-release-check.yml` | By hand, or called by the tag workflow | Checks that a commit is ready to tag (`packaging/release_check.py`) |
| `spacemissionstudio-tag-release.yml` | By hand | Runs the release check, tags the commit and starts the release workflow ([Releasing](releasing.md), section 6) |
| `spacemissionstudio-release-guard.yml` | Every day, a push to `develop`, a tag, a release | Keeps an issue open for the owner while a prepared release is not tagged or not published (`packaging/release_guard.py`; [Releasing](releasing.md), section 6, "Unfinished releases") |
| `spacemissionstudio-windows-installer.yml` | A change to its files, or by hand | Builds and installs the Windows setup program |
| `spacemissionstudio-licences.yml` | A change to the files that feed the wheel | The licence gate of the wheel ([`packaging/legal/README.md`](../../packaging/legal/README.md)) |
| `spacemissionstudio-signoff.yml` | A pull request from a fork | Checks the `Signed-off-by:` line of each commit (`scripts/check_signoff.py`) |
| `spacemissionstudio-cpp.yml` | A change to `cpp/`, `engine_host.py` or its file | Builds and tests the C++ part with GCC on Linux and Windows ([`cpp/README.md`](../../cpp/README.md)) |
| `spacemissionstudio-cfs.yml` | A change to the link to NASA cFS, or by hand | Builds the real cFS and flies runs on its Software Bus (decision CFS-21) |
| `spacemissionstudio-install-scripts.yml` | A change to `install.sh`, `install.ps1` or what they install | Runs both install scripts from start to end |
| `spacemissionstudio-latest-deps.yml` | Every Monday, or by hand | Runs the suite with the newest release of each package |
| `spacemissionstudio-crash-loop.yml` | Every night, or by hand | Looks for native crashes of the GUI tests on Windows and Linux |
| `spacemissionstudio-windows-stack.yml` | A change to `packaging/windows/gcc/`, or by hand | Builds Python, Qt and Basilisk for Windows with GCC ([the guide](../../packaging/windows/gcc/README.md)) |
| `spacemissionstudio-sil-stress.yml` | By hand, or a change to its file | The SIL link test, many times, and the whole suite several times, each run split over two runners, on Windows |

Basilisk's own workflows (in `.github/workflows/`, from upstream) also
run. They build and test Basilisk itself, on Linux and Windows only.
Their macOS jobs were removed (`docs/DECISIONS.md`, macOS removed).

## 7. More developer pages

| Page | What it tells |
|---|---|
| [Architecture](architecture.md) | How the code is organised |
| [Releasing](releasing.md) | How to make a release |
| [Writing style](writing-style.md) | How to write the documentation (Simplified Technical English), the app's names for its parts, and `scripts/check_writing.py` |
| [IDM-CIC import: design](idm-cic-integration.md) | How the importer reads an IDM-CIC model (© CNES) and maps it into a spacecraft, with its decisions |
| [The JSON page as a code editor](json-editor.md) | Highlighting, problem marks, completion and help from the schema, and refactoring (rename, go to definition, quick fixes, format), with its decisions |
| [Analyses built on the 3D spacecraft model: design](model-analyses-design.md) | The design checks and the model analyses, with the [decision log](model-analyses-decisions.md), the [progress](model-analyses-progress.md) and the [sources](model-analyses-sources.md) |
| [cFS interface: plan](../cfs/CFS_PLAN.md) | The approved design for a run on the Software Bus of NASA cFS, with its [trial](cfs-trial/README.md). It is [in the app](../models/cfs.md) since version 2.38.0 |
| [Ground link: plan](../ground-link/GROUND_LINK_PLAN.md) | The approved design for live packets to a ground tool and commands from it, with its [trial](ground-link-trial/README.md). It is [in the app](../models/ground-link.md) since version 2.37.0 |
| [Monte Carlo: plan](monte-carlo-plan.md) | What a batch does, its gaps with file and line references, and the phases that make it useful |
| [Mission operations planning: design](operations-planning-design.md) | The operations section, the planner and the scheduler, with the [decision log](operations-planning-decisions.md) and the [progress](operations-planning-progress.md) |
| [Spacecraft thermal analysis: design](thermal-design.md) | The thermal model, with the [decision log](thermal-decisions.md) and the [progress](thermal-progress.md) |
| [System Budget Studio merge, phase 1](system-budget-phase1-design.md) | The equipment list and the static budgets, with the [merge plan](system-budget-merge-design.md) and the [decision log](system-budget-decisions.md) |
| [Pointing error budget: design](pointing-error-budget-design.md) | The pointing budget |
| [Windows and views (design)](windows-views-design.md) | Own windows, the ground map and the other views of 2.12.0 |
| [Transparency, part 2: design and phased plan](transparency-design.md) | How each number gets a trace, the series lineage, the Trace panel, and the releases R1a to R6, with the owner's decisions TR-1 to TR-5 |
| [Firmware in the loop: design and slice plan](firmware-in-the-loop-design.md) | The accepted design (2026-12-11): bring your own C code for the attitude flight software and for a reaction wheel's firmware, build it in the app, and test it against a simulated device; the compiler choice and the slices FIL-01 to FIL-43 |
| [Syncing with upstream Basilisk](upstream-sync.md) | How to take a new Basilisk, and refresh the upstream part of the root README |
| [`compliance/`](../../compliance/README.md) | The ECSS and CCSDS compliance work: requirements, design and verification documents |

---

**Next:** [Architecture](architecture.md) ·
[Contributing](../../CONTRIBUTING.md) · [Documentation index](../README.md)
