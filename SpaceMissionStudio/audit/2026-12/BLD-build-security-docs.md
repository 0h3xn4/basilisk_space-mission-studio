# Audit, Phase 1, area 4: build, installers, dependencies, security, performance, documentation

Thread: "Audit build, security and docs". Read only: no code was changed.

| | |
|---|---|
| Baseline | `develop` at `c48228f48` (2026-12-11), SpaceMissionStudio 2.24.0 |
| Environment | Linux x86_64 cloud container, 4 CPUs, 15 GiB; Python 3.14.8 (uv), Basilisk 2.12.0, PySide6 6.11.2, installed with `packaging/constraints.txt` as CLAUDE.md says |
| Out of scope | NEPTUNE (parked, PR #417) and firmware-in-the-loop (PR #424): future work. Basilisk itself. |
| Not reachable | A Windows computer: the setup program and `install.ps1` were reviewed by reading and from the CI log of the v2.24.0 release, not built or run here. |

How each finding was confirmed: **reproduced** (run here, steps given),
**failing test**, or **code reading only**.

## Summary

| ID | Severity | Title | Confirmed |
|---|---|---|---|
| BLD-01 | High | `monte-carlo --add-cases` unpickles files from the batch folder: a shared batch runs code | reproduced |
| BLD-02 | Low | The documented from-source install is unpinned; today it gets PySide6 6.12.1 and other versions that CI does not test (the suite passes with them today) | reproduced |
| BLD-03 | Medium | In-app Help: 80 links lead to "read it in the SpaceMissionStudio folder", which installer users do not have | reproduced (link check) + code reading |
| BLD-04 | Low | `install.sh` / `install.ps1` do not check the Python version; with any Python but 3.14 they fail late and leave a partial install | reproduced (Linux) |
| BLD-05 | Low | Neither install script runs in CI; `install.ps1` has never run | code reading |
| BLD-06 | Low | The build tools of the release wheel are not pinned (`build`, `setuptools`) | reproduced |
| BLD-07 | Low | The build command in CLAUDE.md fails in the environment CLAUDE.md sets up (no pip in a uv venv) | reproduced |
| BLD-08 | Low | `bundle_python.py` hides why a step failed and does not retry downloads | reproduced |
| BLD-09 | Low | GitHub Actions pinned by tag, not by commit; no Dependabot for Actions | code reading |
| BLD-10 | Low | The performance record (`compliance/performance.md`) is two months old, measured on Python 3.11 | code reading + measurement |
| BLD-11 | Low | Windows "Apps & features" links the app's support URL to upstream Basilisk | code reading |
| BLD-12 | Low | Installer size: about 470 MB `.deb`, 1.66 GB installed; duplicate and unused files | reproduced |
| BLD-13 | Low | `network.log` grows without bound | code reading |
| BLD-14 | Low | `SpaceMissionStudio/AUDIT.md` is stale (release check of a "3.0.0" that never shipped) | code reading |

No critical finding. One high (BLD-01), one medium (BLD-03), twelve low. Sections "Checked and found sound" and "Outside
this area" follow the findings.

## Findings

### BLD-01 (High): `monte-carlo --add-cases` unpickles files from the batch folder, so a shared batch can run code

- **Where:** `spacemissionstudio/engine/monte_carlo.py:1335` (`add_cases`),
  `:1315` (`_merge_message_file`: `pd.read_pickle(old)` on the batch's
  own message files) and `:1629` (`collect_batch`: `pickle.load` of every
  `run<N>.data`, the batch's old runs included, which `add_cases` calls at
  `:1392`). The security record `compliance/docs/security_analysis.md:75`
  (S-04) still says the tool "reads pickles in one place only ... on the
  run files that same call has just had the Controller write" and that
  there is "no load path for a pickle from a chosen folder". `--add-cases`
  (decision MC-49) added such a path.
- **What happens:** `add_cases` accepts any folder whose
  `archive.provenance.json` holds the scenario's SHA-256. Whoever hands
  over the batch also hands over the scenario, so that check passes. The
  pickles in the folder are then loaded, and a pickle can run any code.
- **Confirmed: reproduced.**
  1. `spacemissionstudio monte-carlo 09_monte_carlo_dispersion_analysis.json --archive-dir batch --runs 2 --processes 1`
  2. Replace `batch/run0.data` with a gzipped pickle whose `__reduce__`
     calls `os.system("touch PWNED_run0.data")`.
  3. `spacemissionstudio monte-carlo scen.json --archive-dir batch --add-cases 1 --processes 1`
     prints "All 3 run(s) succeeded." and `PWNED_run0.data` exists. The
     same with a poisoned `sat-1.scState.r_BN_N.data` ran the payload
     through `_merge_message_file` (the command then ended with an
     internal error, after the code had run).
  4. `--case 0` and `--summarize` on the same poisoned folder ran nothing:
     they read only the pickle-free summary and `run<N>.json`.
- **Why it matters:** the tool treats other people's files as untrusted
  (script blocks need consent, project imports are checked entry by
  entry). Handing over a Monte Carlo batch to a colleague is a normal
  task, and the manual recommends `--add-cases` when a batch has too few
  runs (`docs/user-manual/monte-carlo.md:278-290`, `USER_MANUAL.md:3049`).
  The command gives no warning. Today only the CLI has this path; the GUI
  has no "add cases" action.
- **Proposed fix:** never unpickle a file that this call did not write.
  1. Take the old runs from the pickle-free summary
     (`batch_results.npz` with `allow_pickle=False`, `batch_results.json`)
     and unpickle only the new runs in `.adding-cases/`.
  2. Do not join the old and new message files by unpickling the old one.
     Keep the added cases' message files beside the batch's (for example
     `<name>.added-<first>.data`), or rebuild the joined file only from
     files this call wrote.
  3. As a second layer, record a keyed hash (HMAC with a per-user key in
     `~/.spacemissionstudio/`) of each pickle the tool writes, and refuse
     to load a pickle whose hash does not verify. A batch from another
     account then cannot be extended, which is a change of public
     behaviour (owner's decision).
  4. Test: a poisoned `run0.data` and message file in a batch folder must
     not run code under `--add-cases` (fails today).
  5. Correct S-04 in `security_analysis.md`, and say in the manual which
     files of a batch are safe to receive.

### BLD-02 (Low): the documented from-source install is unpinned and gets versions CI does not test

- **Where:** `README.md:29` (repository root) and `SpaceMissionStudio/README.md:32-36`,
  `docs/getting-started.md:118-128`, `docs/developer/README.md:24-27`.
  They run `pip install "bsk[all]==2.12.0"` and `pip install -e ".[gui]"`
  (or `".[dev,gui]"`) without `-c packaging/constraints.txt`. `pyproject.toml`
  has lower bounds only (`PySide6>=6.6`, `plotly>=5.0`).
- **Confirmed: reproduced.** `uv pip compile` of those two lines for
  Python 3.14 today gives, against the pins CI and the installers use:
  PySide6, PySide6_Addons, PySide6_Essentials and shiboken6 6.12.1
  (pinned 6.11.2), plus two packages that 6.11 did not have
  (`pyside6-webengine`, `pyside6-pdf`); plotly 7.2.0 (7.1.0);
  python-dateutil 4.0.0 (2.9.0.post0); contourpy 1.4.0; 17 more minor
  steps. The "Canary Build" workflow (`.github/workflows/canary.yml`)
  builds Basilisk with the newest packages; it does not run the
  SpaceMissionStudio tests, so no CI job runs the app with the versions
  that this documented install gives. I installed exactly that set in a
  fresh Python 3.14 venv and ran the full suite: 7420 passed, 32
  skipped, 0 failed (44 min 57 s). So nothing breaks today; the risk is
  the next release of PySide6 or plotly, which nothing would catch before
  a user does. Rated low for that reason.
- **Why it matters:** a colleague who installs from source as the README
  says runs a GUI stack that no test has run, without a warning. A
  problem there looks like a bug in the app, and a result could differ
  from a colleague's who used the installer, with nothing in the
  provenance to explain why beyond the version list.
- **Proposed fix:** add `-c packaging/constraints.txt` to every
  documented install command (it is what CI and CLAUDE.md use), and add
  a weekly SpaceMissionStudio job that installs without constraints and
  runs the suite, so a new PySide6 or plotly is seen before users meet it.

### BLD-03 (Medium): in-app Help sends installer users to a folder they do not have

- **Where:** `spacemissionstudio/gui/help_dialog.py:847-856`; the bundled
  copies `spacemissionstudio/help/USER_MANUAL.md` (54 links) and
  `spacemissionstudio/help/models/*.md` (26 links).
- **What happens:** a link in Help to a document that is not bundled
  (every how-to guide, the template catalogue, `docs/api.md`, the
  troubleshooting page, `docs/getting-started.md`, ...) shows "This
  document is not part of the help in the app; read it in the
  SpaceMissionStudio folder: docs/user-manual/...". The `.deb` and the
  Windows setup program install no `SpaceMissionStudio` folder; the same
  texts are in the PDF editions they do install
  (`/usr/share/doc/spacemissionstudio/pdf/SMS-HOWTO.pdf`,
  `{app}\docs\SMS-HOWTO.pdf`), but the note does not name them.
- **Confirmed:** reproduced with a link check of the package's Help
  files (80 targets missing in the installed package; all links in the
  repository's own documents resolve), and code reading of
  `_on_link`. Not clicked in a running GUI.
- **Why it matters:** the users are new to the tool, and these links are
  how the manual sends them to the step-by-step guides and to
  troubleshooting. Each one ends at a dead end.
- **Proposed fix:** map each not-bundled path to its PDF edition and
  section (the mapping is in `scripts/build_pdf_docs.py --list`) and open
  the PDF from the installation's PDF folder, or bundle the how-to pages
  with the help. At the least, name the PDF in the note. Add a test that
  every link in `spacemissionstudio/help/` resolves to a bundled page or a
  known PDF.

### BLD-04 (Low): the install scripts do not check the Python version and fail late

- **Where:** `packaging/install.sh:70-97`, `packaging/install.ps1`
  (`python -m venv` with whatever `python` is on PATH).
- **Confirmed: reproduced** with Python 3.13 as `python3`: the script
  built the wheel, created the venv, upgraded pip, then stopped with pip's
  "Package 'spacemissionstudio' requires a different Python: 3.13.18 not
  in '>=3.14'" and left `<prefix>/venv` and `<prefix>/dist` behind.
  Ubuntu 24.04 ships Python 3.12 and Debian 12 Python 3.11 as `python3`.
  `install.sh` is the documented way for Linux on ARM, which has no
  installer.
- **Proposed fix:** check the version first and say what to do (for
  example `python3.14` or `--python <path>`); take the interpreter as an
  option; remove the partial venv on failure.

### BLD-05 (Low): neither install script runs in CI; `install.ps1` has never run

- **Where:** `.github/workflows/` has no job that runs `install.sh` or
  `install.ps1`; `docs/getting-started.md:96-97` and the header of
  `install.ps1` say the Windows script was not run on a real Windows
  computer. The last full run of `install.sh` recorded is the 3.0.0
  release check (`AUDIT.md` section 6, Python 3.11), before the move to
  Python 3.14 and hash-checked installs.
- **Confirmed:** code reading (workflow search).
- **Proposed fix:** a job on `ubuntu-24.04` and one on `windows-latest`
  that run the script into a temporary prefix (with
  `--basilisk-wheel "bsk[all]==2.12.0"`), then `--version`,
  `kernels-status` and one template run, on changes under `packaging/`.

### BLD-06 (Low): the build tools of the release wheel are not pinned

- **Where:** `packaging/build_wheel.sh:62-64` (`python3 -m pip install build`),
  `.github/workflows/spacemissionstudio-release.yml:104`
  (`python -m pip install --quiet build`), `pyproject.toml`
  `[build-system] requires = ["setuptools>=77.0.3"]`; `build` and
  `setuptools` are not in `constraints-dev.txt`.
- **Confirmed: reproduced:** the local `.deb` build log shows the isolated
  build environment installing `setuptools==84.2.1`, the newest that day.
- **Why it matters:** every runtime package of the installers is
  hash-checked (S-08), but the wheel those installers carry is built by
  tools taken unpinned from PyPI at release time. A broken or compromised
  setuptools release would go into the release; the build cannot be
  repeated with the same tools.
- **Proposed fix:** pin `build` and `setuptools` (with hashes) in
  `constraints-dev.txt`, and build with `PIP_CONSTRAINT` set to it (it
  applies inside the isolated build environment) or with
  `--no-isolation` after installing the pinned setuptools.

### BLD-07 (Low): CLAUDE.md's build command fails in the environment CLAUDE.md sets up

- **Where:** `SpaceMissionStudio/CLAUDE.md:139-148`; `packaging/build_wheel.sh:62`.
- **Confirmed: reproduced:** `/opt/sms-venv` made with `uv venv` has no
  pip. With it first on PATH, `packaging/build_wheel.sh dist` prints
  "No module named pip" and stops. It works with a system Python that
  has pip.
- **Proposed fix:** in `build_wheel.sh`, test for the `build` module with
  `python3 -c "import build"` and install it with `uv pip` when pip is
  missing; or add `build` to the install line in CLAUDE.md.

### BLD-08 (Low): `bundle_python.py` hides why a step failed and does not retry downloads

- **Where:** `packaging/bundle_python.py:271-274` (`run_python` captures
  stderr and raises `CalledProcessError` without it), `:284-299`
  (support data and Earth orientation downloads, no retry).
- **Confirmed: reproduced:** two of three local `.deb` builds stopped at
  the Earth orientation download with only a Python traceback of
  `subprocess.run` and no reason; the proxy log showed a dropped
  connection to `naif.jpl.nasa.gov`. The third build passed. CI's test
  jobs already wrap these downloads in `scripts/retry_download.py`; the
  installer build does not. The v2.8.0 to v2.24.0 release runs all
  passed, so this has not stopped a release yet.
- **Proposed fix:** print the child's stderr in the error; retry the two
  downloads as `retry_download.py` does.

### BLD-09 (Low): GitHub Actions pinned by tag, not by commit

- **Where:** every SpaceMissionStudio workflow (`actions/checkout@v5`,
  `setup-python@v6`, `upload-artifact@v6`, `download-artifact@v6`,
  `attest@v4`), including the release workflow, whose jobs hold
  `contents: write`, `id-token: write` and `attestations: write`. The
  repository has no `.github/dependabot.yml`, and Dependabot security
  updates are off.
- **Confirmed:** code reading; repository settings through the API.
- **Why it is low:** all of them are GitHub's own actions. A moved tag
  would still change what the release workflow runs, with write access
  and the signing identity.
- **Proposed fix:** pin each action to a full commit SHA with the tag in
  a comment, and add a Dependabot configuration for the
  `github-actions` ecosystem to keep the pins current.

### BLD-10 (Low): the performance record is two months old

- **Where:** `compliance/performance.md` (measured 2026-10-08, Python
  3.11, for SRS-P-09 and SRS-R-02).
- **Confirmed:** code reading, plus the measurements below on today's
  `develop`. The app moved to Python 3.14 and grew from 1.0.0 to 2.24.0
  since; the one-year case (SRS-R-02) then took 2914 s.
- **Measured here** (installed `.deb`, offline, a normal user, 4 CPUs,
  while the test suite ran on the same machine, so upper bounds):

  | What | Value |
  |---|---|
  | `spacemissionstudio --version` | 0.24 s |
  | `kernels-status` | 1.06 s |
  | `validate` template 22 | 0.43 s |
  | `run` template 01 | 2.0 s |
  | `run` template 22 | 3.6 s |
  | Main window shown (offscreen) | 3.3 s, 376 MB peak |
  | `import spacemissionstudio.gui.main_window` | 0.5 to 1.0 s |
  | SRS-P-09 reference case (1 day, every step recorded), `measure_performance.py --case day`, venv, machine idle | 6.0 s, 275.5 MiB peak (October record: 12.1 s, 255.6 MiB; limit 300 s) |
  | SRS-R-02 one-year case | not run here (about 50 minutes in October) |
  | Full test suite, `-n 4` | 50 min 28 s, while the `.deb` builds ran on the same machine |

- **Proposed fix:** re-measure with `compliance/tools/measure_performance.py --write`
  in each release (or each minor release), and record the Python and app
  version in the table.

### BLD-11 (Low): Windows shows upstream Basilisk as the app's support link

- **Where:** `packaging/windows/spacemissionstudio.iss:37`
  (`MyAppURL "https://github.com/AVSLab/basilisk"`), used for
  `AppPublisherURL` and `AppSupportURL`.
- **Confirmed:** code reading.
- **Why it matters:** "Apps & features" sends a user who looks for help
  to the Basilisk project, which does not support this app.
- **Proposed fix:** point both at this repository (or the internal
  support channel).

### BLD-12 (Low): installer size

- **Confirmed: reproduced:** the `.deb` built here is 469 MB and 1.66 GB
  installed (the README says about 1.7 GB). Of that: PySide6 607 MB (Qt
  WebEngine 195 MB, translations 59 MB, FFmpeg's `libavcodec` three
  times, 15 MB each, because wheels store copies instead of links),
  Basilisk 308 MB (the bundle holds 48 MB of static `.a` libraries that only a C++
  build needs), and packages that the app does not import: bokeh (32 MB)
  and tornado (6 MB, a web server), which come with `bsk[all]`, and pip
  (14 MB).
- **Proposed fix:** in `bundle_python.prune_unused`, drop the Qt
  translations the app does not use, Basilisk's `.a` files, and bokeh and
  tornado after a check that no code path the app uses imports them;
  replace the duplicate `.so` copies with links on Linux. Measure the
  start-up and run times again afterwards.

### BLD-13 (Low): `network.log` grows without bound

- **Where:** `spacemissionstudio/network.py:174-183`: every permitted and
  refused network use is appended to `~/.spacemissionstudio/logs/network.log`.
  The per-launch logs are pruned (`logging_setup._prune_old_logs`); this
  file is not.
- **Confirmed:** code reading. Small in practice (2.4 kB after this
  audit's downloads), unless something keeps triggering refusals (for
  example a web view request the interceptor blocks on every redraw).
- **Proposed fix:** rotate it at a fixed size (`RotatingFileHandler` or
  the same pruning as the per-launch logs).

### BLD-14 (Low): `SpaceMissionStudio/AUDIT.md` is stale

- **Where:** `SpaceMissionStudio/AUDIT.md` (baseline `f2f0ce140`,
  2026-10-12). Section 6 is a "Release check (3.0.0)"; no 3.0.0 was
  released (the CHANGELOG goes 1.0.0 ... 2.24.0). Its "What remains
  uncertain" still lists the Windows installer as never run, which the
  release workflow now does on every release.
- **Confirmed:** code reading.
- **Proposed fix:** mark it as the October audit, superseded. **Note for
  the combined Phase 1 report:** a new `AUDIT.md` must not overwrite this
  file without the owner's decision; put the new one at another path or
  move this one to `docs/` first.

## Checked and found sound

- **Packages:** `pip-audit` over `constraints.txt` and
  `constraints-dev.txt` today finds 67 advisories, all in pillow 12.2.0
  and all listed in `packaging/audit-exceptions.txt`. The reason given
  there holds: no code in SpaceMissionStudio or in the installed Basilisk
  calls `PIL`, `Image.open`, `imread`, `imsave` or `savefig` (searched).
- **The wheel** holds every file of `spacemissionstudio/` that git
  tracks (compared file by file).
- **The `.deb`** builds; installs with `apt`; every file is root-owned,
  none is group- or world-writable. As a normal user with the network cut
  (`unshare --net`) and an empty support-data cache: `--version`,
  `kernels-status` (all OK from the package), all 47 templates found,
  template 22 validates, templates 01 and 22 run, the main window opens.
- **The Windows setup program** builds, installs silently and starts the
  GUI on `windows-latest` in the release workflow (v2.24.0 run
  48263954058, job "windows", "GUI started ... font Inter"). It installs
  per user without administrator rights. It is not code-signed; that is
  a recorded decision (deviation D-13, `docs/getting-started.md:74`).
- **Supply chain of the installers:** the CPython archive is checked
  against a recorded SHA-256; every package is installed with
  `--require-hashes --only-binary=:all:`; the build fails on a package
  that is not pinned; each installer carries a CycloneDX bill of
  materials; each release file gets a Sigstore build provenance.
- **Network:** one module (`network.py`) with an allow-list per purpose,
  an audit hook over all Python sockets, an offline policy an
  administrator can force, and a request interceptor that keeps every web
  view on local schemes.
- **Web views:** plot data is embedded as plotly JSON, which escapes `<`,
  `>` and `/` (a trace named `</script><b>` was checked); no QWebChannel.
- **Project import** (`project_file.py`): entries checked for absolute
  paths, `..`, links, case clashes, size, total size and compression
  ratio before anything is written; staged in a temporary folder.
- **SIL:** the Unix socket is in a 0700 folder, and the program must
  return a 128-bit session token (`hmac.compare_digest`) before it is
  trusted.
- **Plugins** load only from installed distributions' entry points; the
  installers start Python with `-I`.
- **Secrets:** no keys, tokens or private keys in the tracked files of
  `SpaceMissionStudio/`. GitHub secret scanning and push protection are
  on; private vulnerability reporting is on, as `SECURITY.md` says.
- **Documentation links:** every relative link and anchor in the
  repository's Markdown under `SpaceMissionStudio/` resolves (the only
  broken ones are the bundled Help copies, BLD-03).
- **Lint:** `ruff check spacemissionstudio tests scripts compliance/tools` passes.
- **Full test suite:** 7420 passed, 32 skipped, 0 failed in 50 min 28 s (`pytest tests -q -n 4`, Python 3.14.8, the pinned packages, offscreen Qt, the support data, Earth orientation, Eros and ITU files fetched as CI does).

## Outside this area (for the other threads and the owner)

- **Repository visibility and distribution (owner).** The repository is
  public, with 35 public releases, and its README calls the app "an
  independent personal project". The brief describes an internal tool
  about to be released to colleagues. If the app, its scenarios or its
  device catalogue are to carry company data, decide this before the
  first internal release.
- **Data redistribution rights (owner, legal).** The installer build
  prints "redistribution right still open" for the CelesTrak and NASA
  MSFC space-weather files and the Basilisk gravity, albedo and
  atmosphere tables it bundles (`docs/legal/DATA_TERMS.md`); the licence
  gate warns and goes on.
- **Earth orientation data in the installers ages.** The bundled NAIF
  files built today are "high accuracy until 2027-02-18"; after that each
  run warns and uses predicted values until the user fetches new data
  (handled with a warning; for the human factors thread: users may not
  read it).
- **Template 01** runs with "Earth orientation: predicted (low accuracy)
  for the whole run", because its epoch is in the future (for the
  simulation correctness thread, if a template should show a warning).
