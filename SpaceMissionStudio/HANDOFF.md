# Handoff: SpaceMissionStudio work session, 2026-12-01 to 2026-12-08

State at 2026-12-08 15:25 UTC. Repository `0h3xn4/basilisk_space-mission-studio`,
default branch `develop` (head `810ff0b` at the time of writing).

## Goal

Keep SpaceMissionStudio moving fast for the owner: work the backlog
(`SpaceMissionStudio/BACKLOG.md`), merge green pull requests, and publish
releases often. The big theme since 2026-12-07 is the engineers' feedback
that the tool feels like a black box: the transparency plan R1 to R6
(`docs/developer/transparency-design.md`, decisions TR-1 to TR-8). The
owner asked for speed ("I need the tool quick") and lets the session work
on its own recommendations, merge its own PRs and publish releases.

## Rules the owner set (keep them)

- Change nothing outside `SpaceMissionStudio/`, except the SpaceMissionStudio
  part of the root `README.md` (badge and Version line) and
  `.github/workflows/spacemissionstudio*.yml`. The Basilisk framework is
  off limits.
- IDM-CIC: synthetic fixtures only. No telemetry. Never name the 3D-viewer
  vendor in SpaceMissionStudio text. Thermal code is clean-room.
- Writing about 80 % ASD-STE100; CHANGELOG and release notes in a natural
  voice. Released CHANGELOG sections never change (body sha256, first 12
  hex: 2.22.0 `c0b6641e139d`, 2.21.0 `665927db2875`, 2.20.0
  `b66e15d0c755`, 2.19.0 `32010a17012f`; the body is the text between
  `## X` and the next version heading).
- Merge only when every check on the PR head is green, except
  "Windows (MAX Python)" failing only
  `LambertInputValidation.RejectsCollinearityBeforeLambdaAndTimeScaling`
  (known issue K-45, in the Basilisk framework). Post one short
  standing-down comment per PR for it.
- CI re-runs: one per job, only for infrastructure failures before tests
  run. New on 2026-12-08: a job whose ONLY failure is a crashed
  pytest-xdist worker ("worker 'gwN' crashed") gets one re-run, said once
  on the PR; a second crash counts as real. Never an empty commit; never
  skip, quarantine or weaken a test.
- The owner allowed cancelling CI runs on commits that are no longer the
  head of any open PR.
- GitHub: only `gh api` REST works (no `gh pr`, no GraphQL).
- Do not work around a permission denial; tell the owner.
- About 3 parallel work streams: that is what CI can test in time. More
  streams only lengthen the CI queue and cost usage.

## Done in this session

Releases (all published, checksums and PDF editions verified, records PRs merged):

| Version | Highlights |
|---|---|
| 2.19.0 | ECSS PDF editions of all 22 documents, transparency R1 core |
| 2.20.0 | four small fixes, thermal new row, filelock pin (pip-audit) |
| 2.21.0 | project file (`.smsproj`, PROJ-01 to -04), pointing budget scope C (PEB-C1 to C3), Trace panel and "How was this computed?" everywhere (TR-R1a-11 to -17), NASA MSFC December 2026 prediction (SW-01, K-55), PDF editions attached to each release (REL-PDF-01/02), weekly-run release rule fixed (decision REL-1) |

Merged to develop after 2.21.0 and tagged as 2.22.0 (not yet published, see below):
Monte Carlo phase C (MC-C1a to MC-C5b), all of Transparency R1a
(TR-R1a-18 to -28, -19b), R1b-01 to -03 and -11 to -17 (budget traces,
Monte Carlo statistic traces, Explain tiles, the deep trace), two Windows
thermal-layout fixes (`widgets.least_size_changed`, plot render height,
three-line sweep headings).

## Open right now

1. **Release 2.22.0 is tagged but not published.** Tag
   `spacemissionstudio-v2.22.0` (object `c9e4c53`) on commit `c7b5111`
   (merge of #386, CHANGELOG `## 2.22.0 (2026-12-08)`). The release run
   48037477048 was cancelled when the Windows test job hit its 90-minute
   limit (no test had failed).
   - **#390** (`ci/windows-suite-timeout`) raises that limit to 150
     minutes. At 15:22 UTC its checks were green except the K-45 job
     (its crashed Windows job passed on the one allowed re-run). **Next:
     merge #390** (merge commit, `-f sha=<head>`).
   - Then run the release again for the existing tag, from develop:
     `gh api -X POST repos/0h3xn4/basilisk_space-mission-studio/actions/workflows/spacemissionstudio-release.yml/dispatches -f ref=develop -f 'inputs[tag]=spacemissionstudio-v2.22.0' -F 'inputs[publish]=true'`
     It builds and tests the tag's own commit with develop's workflow files.
   - Then verify: download all files into an empty folder, compare sizes
     and SHA-256 with GitHub's, `sha256sum -c` each SHA256SUMS file, check
     the 22 PDF editions equal `docs/pdf/` at the tag with 2.22.0 covers.
   - Then the records PR, shaped like #385 (SRelD, SDP, H05,
     `docs/developer/releasing.md` section 6, HISTORY, root README badge
     and Version line). Record the cancelled first run and the re-run.
2. **#389** (`integ/2.23-batch1`, head `bffebcb`): #388 (TR-R1b-07 to -10)
   and #381 (TR-R1b-04 to -06) merged together, plus a crash fix: the
   Exports page's calculation-report QThread was a Qt child of the page,
   so deleting the page while the thread ran aborted the process; it now
   lives in a module-level set until `finished`, and the window waits for
   it on close (new tests reproduce it). At 15:22 its only failure was
   "Windows (MAX Python)" (verify it is K-45 only, then post the comment
   and merge it after #390). With #389, all 17 R1b slices are done.
   #388 and #381 then show as merged.
3. **Windows test-worker crashes, cause unknown** (recorded under SRelD
   K-44): native crashes of an xdist worker in different GUI tests on
   Windows only (`test_workspace`, `test_theme`, `test_wheel_in_dialogs`).
   A root-cause agent started on branch `ci/windows-crash-evidence` (add
   faulthandler files and Windows crash dumps to the Windows CI job, log
   each worker's test order) but stopped on a usage limit before pushing;
   that branch may not exist yet. Start it again if needed.
4. **Status-bar test depends on an earlier test's look**:
   `tests/gui/test_shell_chrome.py::test_a_reported_path_is_not_clipped_in_the_status_bar`
   (the known local-only failure) measures with whatever theme an earlier
   test left; use the `app_look` fixture (`tests/gui/conftest.py`). See
   the DECISIONS section "Run › Thermal on Windows CI".

## What is next on the backlog

After #389, release 2.23.0 (R1b complete). Then Transparency R2 "see the
pipeline" (TR-R2-01 to -22: the Basilisk modules, messages and task rates
per spacecraft, the build journal, a pipeline page with a lane graph,
which fields each module uses), then R3 (exact script export, values back),
R4 (model options in the app), R5 (debug run: pause, step, inspect,
breakpoints), R6 (override anything through plugins). The owner's
questionnaire answers (pending) may reorder R2 to R6.

The weekly scheduled run (Mondays 04:17 Europe/Berlin) works the backlog
on its own and may release (decision REL-1).

## How work was organised (lessons)

- Every PR push starts about four CI workflows of 1 to 1.5 hours. Sessions
  should push only when a PR is ready, in one or two pushes.
- Each merge makes the other open PRs conflict on BACKLOG, CHANGELOG,
  HISTORY and DECISIONS. Merge several green PRs at once through one
  integration branch (as #384 and #389 did), then run CI once.
- Git puts Unreleased CHANGELOG entries into the newest released section
  when merging. After every merge, compare the released sections with the
  tags; to repair, restore the section to the tag's text and move the
  extra entries under Unreleased.
- Sessions subscribed to their PRs wake up on CI events even when paused;
  give one owner per branch to avoid two sessions pushing the same fix.
- Hold merges into develop between a release PR's merge and its tag.

## Files that matter most

- `SpaceMissionStudio/CLAUDE.md`: the project's rules, checks and the
  weekly backlog-and-release procedure.
- `SpaceMissionStudio/BACKLOG.md`: Next release, Later, Done, Needs human.
- `SpaceMissionStudio/docs/developer/releasing.md`: the release steps.
- `SpaceMissionStudio/docs/developer/transparency-design.md`: R1 to R6.
- `SpaceMissionStudio/CHANGELOG.md`, `HISTORY.md`, `docs/DECISIONS.md`,
  `docs/ui/TEST_CHANGES.md`: the records every change updates.
- `SpaceMissionStudio/compliance/docs/SRelD.md`: release records and
  known problems (K-44 crashes, K-45 Lambert test).
- `.github/workflows/spacemissionstudio.yml` (the test workflow, the
  Windows `platforms` job), `spacemissionstudio-release.yml`,
  `spacemissionstudio-tag-release.yml`.
- `SpaceMissionStudio/scripts/build_pdf_docs.py` and `docs/pdf/`: the 22
  PDF editions (rebuilt in each release PR).

## Branches pushed by this session that are not merged

- `ci/windows-suite-timeout` (#390), `integ/2.23-batch1` (#389).
- `claude/wip-release-pdf-editions-2026-12-02`: an early, superseded
  attempt at REL-PDF-01/02, kept only so no work is lost; the shipped
  version is on develop.
- `claude/handoff-2026-12-08`: this file.
