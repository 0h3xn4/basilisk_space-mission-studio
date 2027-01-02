# CLAUDE.md: rules for work on SpaceMissionStudio

Read `CONTRIBUTING.md` and `docs/developer/README.md` first. The GUI was
overhauled milestone by milestone for 1.3.0 (`docs/ui/UI_OVERHAUL.md`, the
brief; `docs/ui/UI_OVERHAUL_PLAN.md`, the plan). Every session that
touches the GUI follows the design rules below; where they and older
documents disagree, these win.

## Hard rules

- **Engine and format changes come with their records** (replaces the
  1.3.0 overhaul's "UI only" rule, owner 2026-11-17): a change to
  computation, the engine, the scenario or project file formats, CLI
  commands and flags, or a generated output file is allowed only with
  - a schema version step and a migration when a file format changes, so
    every older file still opens;
  - the golden files of the existing templates byte-identical, unless the
    owner decides otherwise and `docs/changes.md` explains each change;
  - a decisions entry (a new file in `changes/decisions/`, which the
    release appends to `docs/DECISIONS.md`, or the feature's decisions
    file).

  Every existing test passes and none is weakened. A GUI test may change
  only how it reaches a widget, each change logged in
  `docs/ui/TEST_CHANGES.md` (as a new file in `changes/test-changes/`).
- **Do not modify the Basilisk framework** (anything outside
  `SpaceMissionStudio/`): no edits, patches or monkey-patching.
- **Qt only:** PySide6, and the C++ part in `cpp/` that replaces it step by
  step (the owner, 2026-12-26; decisions CPP-1 to CPP-8, `cpp/README.md`).
  No web frontend, no Electron/Tauri, no third-party Qt theme package. New
  plots and 3D views use nothing from the web.
- **No Python in time-critical features** (the owner, 2026-12-27): SMS must
  not use Python for any time-critical feature. `docs/developer/architecture.md`
  ("Design rules") says what is time-critical and what to use (decision NP-1).
- **Offline:** every font, icon and script is bundled; nothing is fetched
  at run time, no CDN.
- **Dependencies:** prefer none. Anything new is permissively licensed,
  pinned, in the `gui` extra only, and recorded in `docs/DECISIONS.md` and
  `docs/THIRD_PARTY_ASSETS.md`.
- **Decisions:** where the brief is silent, take the simplest option and
  record it in `docs/DECISIONS.md` (through `changes/decisions/`) with a
  one-line rationale; ask where a
  choice changes a workflow users rely on.
- **Never claim compliance without evidence;** a target that is not met
  is written down with the measured value.

## Design rules

**Character:** calm, dense, precise. Quiet neutral surfaces, crisp type,
very few lines, colour only where it means something.

1. **Colour means something.** The interface is neutral. The accent is
   for the primary action, selection and focus only. Status colours
   (critical, serious, caution, normal, standby, off) are for status
   only, always with an icon or text, never colour alone.
2. **Surfaces, not lines.** Separate areas by background (`bg.canvas`,
   `bg.surface`, `bg.raised`) and spacing. Borders are 1 px and subtle,
   for inputs, table headers, panels and splitters. No boxes in boxes, no
   group-box frames.
3. **Density with order:** a strict 4 px grid (4, 8, 12, 16, 24, 32);
   controls 32 px (28 px compact); table rows 26 px.
4. **Precision:** every number shows its unit (field suffix or column
   header), right-aligned with tabular figures, consistent significant
   figures per quantity; timestamps ISO 8601 UTC with `Z`; values, IDs
   and table selections copyable.
   **Never a sentence of numbers:** several values of one thing are a
   `value_sheet.ValueSheet` (name, value, unit per row) or a
   `ValueTable` (a matrix, a few rows), with a title saying what they
   are; a long or sortable list is a `DataTable`. Raw text dumps
   ("a 6928 km, e 0.0, i 97.59 deg, ...") read as noise (the owner,
   2026-11-12). Notes, warnings and findings are a `NoteList` (one row
   each behind its icon, folded after four), never dash-led lines.
5. **Keyboard first:** Ctrl+K command palette, shortcuts for frequent
   actions shown in tooltips and menus, visible focus everywhere.
6. **Never freeze:** nothing over about 50 ms on the GUI thread;
   simulations, generation, imports, file I/O and checks in workers with
   progress and cancel; heavy tabs and every `QWebEngineView` (installations from
   source only) created lazily; typing-triggered recomputation debounced (about 250 ms).

## How the code applies them

- **One source of truth: `spacemissionstudio/gui/theme/`.** Tokens
  (`tokens.py`), type and spacing (`typography.py`), chart palette
  (`palettes.py`), fonts (`fonts.py`), icons (`icons.py`), the generated
  style sheet (`qss.py`), the Plotly template (`plotly_template.py`; the C++
  plots of the installers take the same tokens),
  `apply_theme` and the `changed` signal (`apply.py`). `docs/DESIGN.md`
  describes it.
- **No colour, font family, CSS size or style sheet in GUI code outside
  `gui/theme/`** (`tests/gui/test_design_rules.py` enforces it). Read
  `theme.TOKENS["text.secondary"]`; give a widget its look with
  `theme.set_role(widget, role=..., tone=..., badge=...)`; use
  `theme.ui_font(size, weight)`, `theme.mono_font()`,
  `theme.numeric_font()`; icons with `theme.icon(name, ink)` (Lucide,
  bundled).
- **Live theme switch:** the whole UI restyles at once. Anything that
  paints a colour itself (plots, diagrams, item colours, rich text)
  redraws on `theme.on_change(...)`; item colours go through
  `theme.items.tint` / `retint`.
- **Contrast:** every text/background pair the GUI draws is in
  `tokens.CONTRAST_PAIRS` and passes WCAG 2.2 AA in the light and dark themes
  (`tests/gui/test_dark_theme.py`). A new pair is added there.
- **Type:** Inter for the UI, JetBrains Mono for numbers in tables, IDs,
  code and logs. Sizes 11 caption, 12 small and table, 13 body, 15
  section title, 18 page title, 22 display. Weights 400, 500, 600 only.
- **Shape:** radius 6 px for controls, 8 px for panels, popovers and
  dialogs; 2 px accent focus ring; shadows only on floating elements.
- **Icons:** Lucide only, 16 px in the UI, 20 px in the navigation rail.
- **Motion:** 120-180 ms ease-out for hover, panel open/close and toasts;
  never animate data values or plots; respect "reduce motion".
- **Plots:** the look from the tokens, in the C++ plots and in the
  Plotly template; axis titles with units;
  the 8-colour categorical palette in fixed order, never cycled; a legend
  for more than one series.
- **Shell (M2 onward):** left navigation rail, top bar with Ctrl+K,
  central tabs and splitters, right inspector, status bar with jobs,
  collapsible Problems panel. Modal dialogs only for destructive
  confirmations and multi-step wizards; success feedback is a toast;
  every list and table has an empty state with its primary action.
- **Tables:** `QTableView` + `QAbstractTableModel`, sortable and
  filterable, sticky header, numeric columns right-aligned with units in
  the header, copy as TSV, column-visibility menu, row hover, no zebra.

## Checks before a commit

- `python -m ruff check spacemissionstudio tests scripts compliance/tools`
- `QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto -p no:cacheprovider`
- the compliance generators run (`compliance/tools/build_icd_schema.py`,
  `build_sdd_components.py`, `build_test_specs.py`), leave
  `compliance/docs` unchanged except `SUITP_test_cases.md`,
  `SVS_test_cases.md` and `SDD_components.md` (do not commit those three:
  the release refreshes them, decision REC-4), and
  `compliance/tools/check_drds.py` passes;
- `python scripts/sync_help.py` after a change to `USER_MANUAL.md`;
- the screenshot harness (`scripts/capture_ui_screens.py`) at the end of a
  milestone, with the differences noted;
- **Records as new files, never in the shared documents** (decisions
  REC-1 to REC-6, `changes/README.md`): the CHANGELOG entry in
  `changes/changelog/<YYYY-MM-DD>-<topic>.md` (`### Added` /
  `### Changed` / `### Fixed` ... with `- **...**` entries), the
  decisions section in `changes/decisions/<same name>` and a test change
  in `changes/test-changes/<same name>` (each starting with `## `). Do
  not edit `CHANGELOG.md`, `docs/DECISIONS.md` or
  `docs/ui/TEST_CHANGES.md`; `python packaging/records.py check` passes.
  Then two pull requests do not conflict, and a merge into `develop`
  does not make the others merge again.

## Autonomous workflow

Every session follows this section and the two after it, except the
unattended backlog run: that run keeps its own procedure ("Backlog and
release procedure"), which pushes to the default branch and opens no
pull request. The hard rules above still apply.

**The real values.**
- Repository: `0h3xn4/basilisk_space-mission-studio`. Default branch:
  `develop` (check with `git symbolic-ref refs/remotes/origin/HEAD`).
- Install (once per container; skip it when `/opt/sms-venv` exists):
  `uv venv -p 3.14 /opt/sms-venv`, then from `SpaceMissionStudio/`
  `uv pip install -p /opt/sms-venv/bin/python -c packaging/constraints.txt bsk==2.13.0 -e ".[dev,gui]" pre-commit`.
  All tests (not only the GUI ones) need the Qt runtime libraries that
  `.github/workflows/spacemissionstudio.yml` installs with `apt-get`
  (`docs/developer/README.md` lists them). Then fetch the reference data
  as CI does, before the first test run, with
  `/opt/sms-venv/bin/python scripts/retry_download.py -- /opt/sms-venv/bin/spacemissionstudio <command>`
  for each of `kernels-status`, `earth-orientation --fetch`,
  `small-bodies --fetch` and `gaseous-attenuation --fetch`. Without them
  `tests/conftest.py` stops the run with this hint (audit 2026-12 X-04).
- Lint (from `SpaceMissionStudio/`):
  `/opt/sms-venv/bin/python -m ruff check spacemissionstudio tests scripts compliance/tools`
- Test (from `SpaceMissionStudio/`):
  `QT_QPA_PLATFORM=offscreen /opt/sms-venv/bin/python -m pytest tests -q -n auto -p no:cacheprovider`
  (more than an hour on 4 CPUs; run the affected test files first, then the suite;
  `--shard K/N` runs one of N parts, as CI does; the parts are shared
  out by `tests/shard_durations.json`, decision CI-5).
- Build (from `SpaceMissionStudio/`): `packaging/build_wheel.sh dist`
  (the wheel and the sdist, with the pinned build tools of
  `packaging/constraints-build-hashes.txt`; it works with the uv
  environment above, which has no pip); the release workflow builds the
  rest. `packaging/build_deb.sh dist` builds the `.deb` (about 10 minutes).
- The checks on a pull request: "SpaceMissionStudio" (`changes`,
  `pre-commit`, `test (1/4)` to `test (4/4)`, `quality`,
  `platforms (windows-latest, 1/5)` to `5/5`, `docs`),
  and "SpaceMissionStudio sign-off". Some others run only when their
  paths change (licences, Windows installer, release). Basilisk's "Pull
  Request" (decision CI-2) and "Canary Build" (decision CI-6) workflows
  are turned off in the repository settings, not in their files;
  "Nightly Wheels" stays on.

**Work until the task is complete.** Do not stop to ask about routine
work: commits, pulls, rebases, pushes, pull requests, CI fixes, merges,
version steps, tags and releases. Choose the most reasonable option,
record it in the pull request description, and continue.

**Git flow.**
1. Branch from an up-to-date `develop`:
   `git fetch origin develop && git switch -c <branch> origin/develop`.
2. Make small commits with conventional messages (`feat: ...`,
   `fix: ...`, `docs: ...`, `chore: ...`), signed off with
   `git commit -s` (the sign-off check needs it). Write the body as the
   hard rules and the backlog procedure say (about 80 % ASD-STE100).
3. Run `git pull --rebase origin develop` and resolve the conflicts
   yourself. Run the lint and the tests and fix the failures. Run
   `/opt/sms-venv/bin/pre-commit run --files <changed files>` from the
   repository root; the "pre-commit" check runs the same hooks.
4. Push with `git push -u origin <branch>`.

**GitHub through REST only.** `gh pr` and `gh issue` do not work here,
because the GitHub proxy blocks GraphQL. Use the built-in GitHub tools
or REST through `gh api`. Write each call with the path first and the
method after it:
- open a pull request:
  `gh api repos/0h3xn4/basilisk_space-mission-studio/pulls -f title=... -f head=<branch> -f base=develop -f body=...`
- the checks of a commit (give the full 40-character hash):
  `gh api repos/0h3xn4/basilisk_space-mission-studio/commits/<sha>/check-runs -X GET -f per_page=100`
- the jobs and logs of a CI run:
  `gh api repos/0h3xn4/basilisk_space-mission-studio/actions/runs/<id>/jobs`,
  then `gh api repos/0h3xn4/basilisk_space-mission-studio/actions/jobs/<job id>/logs`
- merge:
  `gh api repos/0h3xn4/basilisk_space-mission-studio/pulls/<n>/merge -X PUT -f merge_method=squash -f sha=<head sha>`

**Merge.** When all checks pass, merge the pull request yourself with a
squash merge. A release pull request (`chore(release): X.Y.Z`) and a
branch that has merge commits from `develop` take a merge commit
instead (`merge_method=merge`), as #383, #386, #392 and #393 did. Then
check out `develop` and pull. Do not delete branches:
the proxy blocks it, and GitHub deletes a branch after its merge. Two
project exceptions:
- K-45 (only while Basilisk's "Pull Request" is turned on again):
  "Windows (MAX Python)" may be red when its only failure is the
  Basilisk framework test
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`.
  Read the job log to make sure, post one short comment on the pull
  request that says so
  (`gh api repos/0h3xn4/basilisk_space-mission-studio/issues/<n>/comments -f body=...`), and merge.
- An integration pull request, which merges the branches of other open
  pull requests, uses `merge_method=merge`, so that those pull requests
  show as merged.

**CI failures.** If CI fails, read the logs, fix the cause, and push.
Do this up to 3 times, then stop and report. A job whose only failure is
a crashed pytest-xdist worker ("worker 'gwN' crashed") gets one re-run
(`gh api repos/0h3xn4/basilisk_space-mission-studio/actions/jobs/<job id>/rerun -X POST`),
said once on the pull request; a second crash is a real failure (SRelD
K-44). Before the re-run, read the job log's section "crash evidence
(SRelD K-44)" (and, on Windows, "Native stacks from ...") and add one
line to K-44 in `BACKLOG.md`: date, job id, test, exit code and Qt's
fatal message or the top native frames. A re-run without that line hides
the crash rate (audit 2026-12 CQ-01). Never skip, quarantine or weaken a
test.

## Releases

**The release tool.** This repository has its own release tool, the
two workflows `spacemissionstudio-tag-release.yml` (checks the commit,
tags it, starts the release) and `spacemissionstudio-release.yml`
(builds, installs, checks, attaches the 11 files and publishes; the PDF
editions are in the installers, not attached: decision PDF-29). No
release-please, semantic-release, changesets or goreleaser. Follow its
flow, `docs/developer/releasing.md` sections 1 to 6, and do not create
tags by hand.
- Tag format: `spacemissionstudio-vX.Y.Z`, all lower case. The latest
  is in
  `git ls-remote --tags --refs origin 'spacemissionstudio-v*' | sed 's|.*/spacemissionstudio-v||' | sort -V | tail -1`.
- **Never create a `v*` tag or release.** `vX.Y.Z` belongs to Basilisk
  upstream: a `v*` tag starts `publish-container.yml` and
  `publish-wheels.yml`, which publish Basilisk.
- The version is in `pyproject.toml`, `spacemissionstudio/__init__.py`
  and `packaging/windows/spacemissionstudio.iss` (all in
  `SpaceMissionStudio/`).
- `CHANGELOG.md` (in `SpaceMissionStudio/`) has `## Unreleased` on top,
  then `## X.Y.Z (YYYY-MM-DD)` per release, newest first, each with a
  one-paragraph summary first (the release notes use it). A released
  section never changes.

**When to release.** After each merge to `develop`, read the commits
since the latest tag (`git log spacemissionstudio-v<latest>..origin/develop`)
and the CHANGELOG entries waiting in `changes/changelog/`
(`python packaging/records.py preview`). Publish a release if they hold
a `feat`, `fix` or `perf` change or a breaking change, or (for older
commits without a conventional type) a waiting entry that users
notice. Skip the release if they hold only `docs`, `chore`, `test`,
`ci` or `style` changes.
**Until release R2 is complete** (`BACKLOG.md` "Transparency R2: see the
pipeline"; the owner, 2026-12-09, decision CI-4), publish no release:
merge the R2 slices to `develop` and release once, when the last R2
slice is in `## Done`. A fix that users of a published release need
before then goes to the owner first.

**The version.** Semver from the conventional commits: a breaking
change is a major step (a minor step while the version is 0.x), `feat`
a minor step, `fix` or `perf` a patch. A scenario schema step is a
minor step (it adds a feature and a migration). The new version must
not exist as a tag.

**The release pull request.** Name it `chore(release): X.Y.Z`. Make it
by `releasing.md` sections 1 to 4: set the version in the three files,
run `python packaging/records.py release X.Y.Z --summary-file <file>`
(it moves the waiting CHANGELOG entries under `## X.Y.Z (YYYY-MM-DD)`,
today in UTC, as the release check wants the tag's day; appends the
waiting decisions and test changes; regenerates the SUITP, SVS and SDD
listings), update the records
(HISTORY, SRelD and the others section 3 names), rebuild the PDF
editions, and run `python packaging/release_check.py --commit
"$(git rev-parse HEAD)" --tags "$(git ls-remote --tags origin)"`.
Merge it with a merge commit (`merge_method=merge`) when CI passes.
Merge nothing else into `develop` between
that merge and the tag.

**Tag and publish.** The proxy rejects tag pushes: never run `git push`
with a tag. When CI on the merge commit has passed, and that commit
is still the head of `develop`, start the tag workflow:
`gh api repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-tag-release.yml/dispatches -X POST -f ref=develop -f 'inputs[version]=X.Y.Z' -f 'inputs[ref]=develop' -F 'inputs[publish]=true'`.
It checks the commit again (CI passed, pip-audit, the CHANGELOG), tags
it and starts the release workflow. Do not create the release with
`POST repos/0h3xn4/basilisk_space-mission-studio/releases`: the release workflow creates it, attaches the files
and then publishes it, so it is never public without its files.

**Verify.**
- `gh api repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-tag-release.yml/runs -X GET -f per_page=3`
  and `gh api repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-release.yml/runs -X GET -f per_page=3`:
  both runs succeed. If one fails, read its logs and report the cause.
  If the cause is a missing secret, tell the owner: a session cannot
  add secrets. If a job only hit its time limit before any test failed,
  start the release workflow again for the existing tag
  (`gh api repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-release.yml/dispatches -X POST -f ref=develop -f 'inputs[tag]=spacemissionstudio-vX.Y.Z' -F 'inputs[publish]=true'`),
  but only while that release is not yet published.
- `gh api repos/0h3xn4/basilisk_space-mission-studio/releases/tags/spacemissionstudio-vX.Y.Z`: published, not a
  draft, 11 files (no PDF: the installers carry them). Download them
  into an empty folder, compare each size and SHA-256 with GitHub's, and run `sha256sum -c` on each
  `SHA256SUMS-*` file.
- Then open the records pull request of the publication
  (`releasing.md` section 6: SRelD, SDP, H05, HISTORY, the root
  `README.md` badge and Version line).

**Never delete, move or overwrite a published tag or release.** If a
release is wrong, fix the problem and publish a new patch version.

## Rules for autonomous work

- If the permission system blocks an action, do not get around the
  block with another command. Use a different legitimate approach if one
  exists. If none exists, finish the rest of the work and list the
  blocked action in the final report.
- Stop and ask only when the requirements contradict each other, a
  secret is missing, data could be lost, or the only fix is a force push
  or a history rewrite.
- Never force push. Never use `--no-verify`. Never commit secrets.
- **Final report:** what changed, the pull request links, the merge
  commits, the version and the release link, the decisions you made,
  and anything that was blocked.

## Backlog and release procedure

An unattended run (a scheduled task) follows this procedure. Paths are
relative to `SpaceMissionStudio/` unless they start with `.github/`.

- **The backlog** is the items under `## Next release` in `BACKLOG.md`.
- **Items to skip.** Skip these items. Leave them where they are:
  - an item marked **In progress**: another branch works on it;
  - an item whose "After:" names a slice that is not in `## Done`.
- **Order and budget.** Work the other items in their order. When the
  turn budget is near its end, stop. Leave the remaining items where
  they are. They are not failures.
- **Stop at once**, change nothing and report it in one short message,
  in each of these cases. Check them before any other work:
  - `## Next release` has no item to work: each item is skipped (see
    "Items to skip") or there is none. This is a finished run, not a
    failure;
  - GitHub cannot be reached, so the release cannot be published: the
    `gh` command is not found, or
    `gh api repos/0h3xn4/basilisk_space-mission-studio --jq .full_name`
    fails. The built-in GitHub MCP tools are retired; use `gh api` (REST)
    only. `gh` porcelain commands (`gh pr`, `gh release`, ...) and
    GraphQL do not work in the cloud sessions;
  - the tests cannot run in this container: Basilisk is missing and
    `pip install -c packaging/constraints.txt bsk==2.13.0` fails, or the
    Qt libraries for the GUI tests are missing.
- **Python:** the cloud environment's setup script installs Python 3.14,
  Basilisk 2.13.0, the app (`-e ".[dev,gui]"`) and `pre-commit` in
  `/opt/sms-venv`. Use `/opt/sms-venv/bin/python` (and
  `/opt/sms-venv/bin/pre-commit`) for every check when that folder
  exists.
- **Branch.** Find the default branch with
  `git symbolic-ref refs/remotes/origin/HEAD` (today it is `develop`).
  Never assume it is called `main`. Work on that branch and push to it.
  A backlog run does not open pull requests.
- **One item at a time:**
  1. Fix the item.
  2. Add a test that fails without the fix.
  3. Run the checks below.
  4. Commit with `git commit -s`. Write the message in short, plain
     sentences, about 80 % of the way to ASD-STE100 Simplified Technical
     English. Name every choice you made without asking.
  5. Push. First run `git pull --rebase origin <default branch>`: other
     work lands on the same branch. If the rebase conflicts, abort it,
     drop your commit and move the item to `## Needs human`.
  6. Move the item to `## Done` with the short commit hash.
- **The checks** (from `SpaceMissionStudio/`), all must pass before a push:
  - `python -m ruff check spacemissionstudio tests scripts compliance/tools`
  - `QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto`
  - `pre-commit run --files <changed files>` (from the repository root;
    `pip install pre-commit` first, it is not in the `dev` extra)
  - the generators and `check_drds.py` as in "Checks before a commit",
    and `python packaging/records.py check`
  The hard rules above still apply. The golden files stay byte-identical.
- **Unclear or blocked items** move to `## Needs human` with a short
  reason. Examples: the fix breaks a hard rule, changes a golden file,
  or needs a choice that changes a workflow users rely on. Skip the item
  and continue.
- **Never ask questions** during a backlog run. Make reasonable choices
  and note them in the commit message.
- **A denied tool call** is not retried in another form. Report it and
  stop.
- **Waiting for CI** uses a background command or the Monitor tool, never
  a foreground `sleep`. Wait at most two hours; then stop and report.
  CI is red when a check of the "SpaceMissionStudio" workflow failed.
  Read the checks with
  `gh api "repos/0h3xn4/basilisk_space-mission-studio/commits/<full sha>/check-runs?per_page=100"`
  (give the full 40-character commit hash).
  If CI turns red after one of your pushes and the cause is in your
  change, fix it once; otherwise stop, publish nothing and report it.
- **Semver:** a breaking change is a major step, a new feature a minor
  step, anything else a patch.
- **No release without done items.** If every item of this run went to
  `## Needs human`, push the moves, publish nothing and report it.
- **No release of other work.** `changes/changelog/` can hold
  entries of work that a person or another session merged and that is
  not finished. If it holds any entry that did not come from an item of
  this run, do not release: push the item commits, publish nothing and
  report that the release waits for that work. Do the same when CI was
  already red on the default branch before your first push.
- **Release** (not until release R2 is complete, see "When to release";
  only when this run moved at least one item to `## Done`
  and the two rules above allow it). Items that stay in
  `## Next release` do not stop the release; they go into a later one.
  Follow `docs/developer/releasing.md` sections 2 to 4 and 6:
  1. The version: take the newest tag with
     `git ls-remote --tags --refs origin 'spacemissionstudio-v*' | sed 's|.*/spacemissionstudio-v||' | sort -V | tail -1`
     and raise it by the semver rule above. It must be new. Sort by
     version (`sort -V`): a plain sort puts 2.9.0 after 2.11.0. Every
     SpaceMissionStudio tag is `spacemissionstudio-vX.Y.Z`, all lower
     case: the release workflow starts only on that pattern, git tags
     are case sensitive, and `vX.Y.Z` belongs to Basilisk upstream.
  2. Set it in `pyproject.toml`, `spacemissionstudio/__init__.py` and
     `packaging/windows/spacemissionstudio.iss`.
  3. Write a one-paragraph summary (the release notes use it) to a
     file and run
     `python packaging/records.py release X.Y.Z --summary-file <file>`:
     it moves the waiting entries of `changes/changelog/` under
     `## X.Y.Z (YYYY-MM-DD)`, dated today in UTC, appends the waiting
     decisions and test changes, and regenerates the SUITP, SVS and
     SDD listings. Each item of this run has its entry there.
  4. Update the release records: HISTORY, SRelD, and the others
     `releasing.md` sections 3 and 4 name. Commit them (`-s`).
     Then rebuild the PDF editions from that commit and commit them
     (decision PDF-22):
     `python scripts/build_pdf_docs.py --all --out docs/pdf && git add docs/pdf && git commit -s -m "Rebuild the PDF editions for X.Y.Z"`.
     It needs pandoc, Node.js with Playwright, poppler-utils and qpdf
     (`apt-get install qpdf`); if one is missing and cannot be
     installed, stop, publish nothing and report it.
     `tests/test_pdf_docs.py` fails while a cover shows the old version.
  5. Run the checks and
     `python packaging/release_check.py --commit "$(git rev-parse HEAD)" --tags "$(git ls-remote --tags origin)"`.
     It must pass. Commit (`-s`), pull with rebase, push.
  6. Wait until CI is green on that commit (see "Waiting for CI").
  7. **Tag and publish in one step:** start the workflow
     `spacemissionstudio-tag-release.yml` with
     `gh api -X POST repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-tag-release.yml/dispatches -f ref=<default branch> -f 'inputs[version]=X.Y.Z' -f 'inputs[ref]=<default branch>' -F 'inputs[publish]=true'`.
     It checks the head commit again (CI passed,
     pip-audit with today's advisories, the CHANGELOG), tags exactly that
     commit `spacemissionstudio-vX.Y.Z` and starts the release workflow,
     which builds, installs, checks, attaches the 11 files (packages,
     checksums and sources; no PDF, decision PDF-29: the installers
     carry the 22 PDF editions, and the workflow checks each installer
     holds all of them) and publishes. Do not tag by hand. Use `gh api`
     only for GitHub. If another commit landed on the branch after yours, the check runs on
     that head; wait for its CI first.
  8. Wait for both workflows (at most two hours). If one fails, stop and
     report it: a failed check tags nothing, a failed build leaves at
     most a draft.
  9. Check that `git ls-remote --tags origin` shows the tag and that the
     published release has its 11 files. Read the release with
     `gh api repos/0h3xn4/basilisk_space-mission-studio/releases/tags/spacemissionstudio-vX.Y.Z`.
     Download the files and run
     `sha256sum -c SHA256SUMS-linux` and `sha256sum -c SHA256SUMS-windows`.
  10. Record the publication as `releasing.md` section 6 says (SRelD
      status and baseline, `compliance/human_actions.md` H05, then
      `compliance/tools/build_matrix.py`). Commit, pull with rebase, push.
- **Progress** goes to `PROGRESS.md`, next to this file. Git ignores it.
