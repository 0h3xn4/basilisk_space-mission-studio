# Releasing

This page is the checklist for a SpaceMissionStudio release. The formal
procedure is in the Software Maintenance Plan,
[`compliance/docs/SMP.md`](../../compliance/docs/SMP.md) section 10.6.

**Contents**

1. [Before you start](#1-before-you-start)
2. [Set the version](#2-set-the-version)
3. [Update the records](#3-update-the-records)
4. [Check](#4-check)
5. [Build](#5-build)
6. [Publish](#6-publish)

## 1. Before you start

- The release branch has green CI on every job (`test` and the
  `platforms` job).
- The bundled space weather is current. Download the latest CelesTrak
  `SW-All.txt` and NASA MSFC tables into
  `spacemissionstudio/data/spaceweather/` (see the `README.md` there).
  Then run the tests. The forecast part ages within months.
- If the release moves to a new Basilisk version, requalify it first
  (SMP section 8, "Requalify a new Basilisk release"). Run the full suite
  and the validation against it. Do this before you change
  `QUALIFIED_BASILISK_VERSION` in `spacemissionstudio/dependencies.py`.

## 2. Set the version

The version (semantic versioning) is in three places. Change all three
to the same value:

| File | Line |
|---|---|
| `pyproject.toml` | `version = "X.Y.Z"` |
| `spacemissionstudio/__init__.py` | `__version__ = "X.Y.Z"` |
| `packaging/windows/spacemissionstudio.iss` | `#define MyAppVersion "X.Y.Z"` |

The `.deb` reads `spacemissionstudio.__version__`, so it needs no change.

## 3. Update the records

- [`CHANGELOG.md`](../../CHANGELOG.md), `docs/DECISIONS.md` and
  `docs/ui/TEST_CHANGES.md`: pull requests leave their records as files
  in [`changes/`](../../changes/README.md) (decision REC-1). Put them in
  with one command:

  ```bash
  python packaging/records.py release X.Y.Z --summary-file summary.md
  ```

  It moves the waiting CHANGELOG entries under a new
  `## X.Y.Z (date)` heading (today, UTC; `--date` for another day),
  after the summary, sorted by heading; appends the waiting decisions
  and test changes to their files; deletes the files it used; and
  regenerates the listings `compliance/docs/SUITP_test_cases.md`,
  `SVS_test_cases.md` and `SDD_components.md`, which pull requests do
  not commit (decision REC-4). `git add -A` takes the deleted files.
  The release notes are built from the CHANGELOG section (section 5).
  Thus write it for a person who decides whether to download:
  - The summary file: one or two paragraphs that say what the release
    is for. They become the summary of the notes. The first paragraph
    is also the text of the release in software centres (the AppStream
    metadata of the `.deb`, `packaging/metainfo.py`). Thus it must
    stand alone.
  - The list of changes, which becomes "What's new", comes from the
    files. Edit the section afterwards where entries overlap.
  - After the list, you can add `### Who should update` and
    `### Known limits`. Each runs to the next `###` heading and gets a
    section of its own. The known limits follow the standing ones (the
    unsigned Windows setup, no installer for ARM Linux).
- [`HISTORY.md`](../../HISTORY.md): a short entry for the release.
- [`README.md`](../../README.md): the version badge and the "Install"
  table. Also the "Version" and "Platforms" lines of its status section
  (they name the release). After the
  publication, the root `README.md` gets the same changes. Its "Install"
  table links straight to the files of the release.
- The Software Release Document,
  [`compliance/docs/SRelD.md`](../../compliance/docs/SRelD.md): the
  release's contents, known problems and dependency versions. Its status
  names the release in one paragraph. Add the release as the first row
  of its change record. Add its record at the top of section 8, as
  `### Release X.Y.Z`, with `#### How X.Y.Z was tagged and published`
  when it is published.
- Regenerate the generated documents (see the
  [developer guide](README.md#4-generated-files-regenerate-never-edit)).
- The PDF editions in [`docs/pdf/`](../pdf/README.md) (decision PDF-22).
  Do this last, in the release pull request, after the version step and
  the other records. Commit the records first: the cover of each PDF
  shows the commit that it was built from. Then rebuild the 22 PDFs and
  commit them:

  ```bash
  python scripts/build_pdf_docs.py --all --out docs/pdf
  git add docs/pdf && git commit -s -m "Rebuild the PDF editions for X.Y.Z"
  ```

  The build needs pandoc, Node.js with Playwright, poppler-utils and
  qpdf (see the developer guide). It also writes the page counts into
  `docs/pdf/README.md`. `tests/test_pdf_docs.py` fails when a cover
  shows another version than `pyproject.toml`.

## 4. Check

```bash
cd SpaceMissionStudio
python -m ruff check spacemissionstudio tests scripts compliance/tools
QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto
for t in build_icd_schema build_sdd_components build_test_specs build_traceability check_drds; do
  python compliance/tools/$t.py
done
git diff --exit-code -- compliance/docs   # at the release, all of it is current
python packaging/records.py check          # and nothing waits in changes/
```

## 5. Build

**The release files are built in CI.** The tag (section 6) starts the
workflow `.github/workflows/spacemissionstudio-release.yml`
("SpaceMissionStudio release"). On GitHub's runners it does these steps:

- It checks that the tag matches the version files, and that the
  CHANGELOG has a section for the version.
- It runs the SpaceMissionStudio workflow on the tagged commit (job
  `tests`). This is lint, the document checks, the whole test suite on
  Linux and Windows, and pip-audit on every pinned package. Nothing is
  attached unless it passes.
- On Linux it builds the wheel, the sdist and the self-contained `.deb`
  (the bundled Python of `packaging/bundle_python.py`).
- It checks what the `.deb` gives the desktop:
  - the desktop entry (`desktop-file-validate`);
  - the icon at every hicolor size;
  - the AppStream metadata (`appstreamcli validate --no-net`, which fails
    on a warning).
- It installs the `.deb` with the network cut off and runs the installed
  tool offline. It checks the version and the support data, and
  validates every template. It runs template 01 from the bundled
  kernels, finds the Earth orientation files and opens the main window
  in Inter.
- On Windows it builds the bundled Python, then the setup program around
  it. It installs the setup program silently and runs it the same way.
  `packaging/gui_smoke.py` opens the main window. When the window
  passes its checks, the script stops that process from outside. The
  exit code of the stopped process is not checked (decision F12-22).
- It takes the software bill of materials of each installer
  (`SPACEMISSIONSTUDIO_SBOM.cdx.json`, written by `bundle_python.py`).
  The bill lists every package with the file installed and its SHA-256.
  It attaches it beside the installer as
  `spacemissionstudio_X.Y.Z_amd64.cdx.json` and
  `spacemissionstudio-X.Y.Z-setup.cdx.json`.
- It downloads the complete source of the Qt and PySide6 libraries that
  the installers carry (`packaging/legal/qt-sources.json`). It checks
  them against the size and SHA-256 that Qt publishes, with
  `SHA256SUMS-sources`. It signs a build provenance of every built file
  (Sigstore; `gh attestation verify <file> --repo 0h3xn4/basilisk_space-mission-studio`).
- It writes `SHA256SUMS-linux` and `SHA256SUMS-windows` (with the bills
  of materials), and checks every file against them. It attaches all of
  them, and the source archives, to the release of the tag. A release
  that does not exist yet is created as a draft. An existing release
  keeps its notes unless they are empty, and its files are replaced.
- It writes the notes with `packaging/release_notes.py`, in a fixed
  layout:
  1. summary;
  2. who should update;
  3. downloads with their sizes;
  4. install or upgrade;
  5. how to check a download (with the SHA-256 of the installers);
  6. what's new;
  7. what the installers contain: the Python, Basilisk and PySide6
     versions and the bundled space weather, read from this checkout;
  8. how the files were checked (with a link to the run);
  9. the known limits.

  The text comes from the CHANGELOG section (section 3). A release
  without one gets no notes, and the job fails. To see the notes before
  you tag, run
  `python3 packaging/release_notes.py --version X.Y.Z --files <folder with the four packages> --run-url <any URL>`.

**A release without the Windows setup program** (decision WIN-1). List
the version in `packaging/releases_without_windows.txt` with the reason,
before you tag. The release workflow then skips the Windows build. It
attaches 8 files: the wheel, the sdist, the `.deb` with its bill of
materials, `SHA256SUMS-linux`, and the Qt sources with their checksums.
The notes give the reason. The tests still run on Windows.

To add the setup program later, use **Actions** › "SpaceMissionStudio
Windows installer" › **Run workflow** on `develop`, with the tag and
**attach** ticked. It bundles the wheel of the release, checked against
`SHA256SUMS-linux`. It attaches the setup program and
`SHA256SUMS-windows`. The version files on `develop` must still name that
release. Then correct the notes of the release by hand.

To run the workflow again for an existing tag, use **Actions** ›
"SpaceMissionStudio release" › **Run workflow**, with the tag. A pull
request that changes the workflow runs the tests, the build and the
install jobs for its own commit. It attaches nothing.

To check a build on your computer before you tag, use these commands
from the `SpaceMissionStudio` folder:

| Artifact | Command | Output |
|---|---|---|
| Wheel (any platform) | `packaging/build_wheel.sh` (Windows: `packaging\build_wheel.ps1`) | `dist/spacemissionstudio-X.Y.Z-py3-none-any.whl` |
| Linux installer | `packaging/build_deb.sh` (about 8 minutes; downloads CPython, the packages and the support data) | `dist/spacemissionstudio_X.Y.Z_amd64.deb` |
| Windows installer | Windows only (`bundle_python.py --platform windows`, then Inno Setup): the release workflow above, or **Actions** › "SpaceMissionStudio Windows installer" › **Run workflow** | `spacemissionstudio-X.Y.Z-setup.exe` |

[`packaging/README.md`](../../packaging/README.md) explains each one and
what has been verified where.

## 6. Publish

- Compare `develop` with the last tested head of the release pull
  request, as soon as that pull request is merged:

  ```bash
  git fetch origin develop
  git diff --stat <last head of the pull request> origin/develop
  ```

  The diff must be empty. If it is not, find the cause before you
  wait for CI on `develop`. For 2.31.0 the merge brought back three
  record files that the release had deleted. The branch of another pull
  request had been merged into the release branch and into `develop`, so
  Git had two merge bases. Thus merge `develop` into the release branch
  after the other pull request is in, not its branch.
- Check the commit first: **Actions** › "SpaceMissionStudio release
  check" › **Run workflow**, on `develop`
  (`.github/workflows/spacemissionstudio-release-check.yml`). It changes
  nothing. It fails unless all of these are true:
  - CI passed on the commit at the head of `develop`;
  - pip-audit finds no vulnerability that
    `packaging/audit-exceptions.txt` does not accept (today's
    advisories);
  - the version files agree;
  - the newest section of the CHANGELOG is that version, dated today;
  - no Unreleased entries are left out and no record file waits in
    `changes/`;
  - the listings the release refreshes (SUITP, SVS test cases, SDD
    components) are current;
  - the tag does not exist yet;
  - the notes render (`packaging/release_check.py`, which also runs on
    your computer).

  Its summary names the commit and gives the two commands below with it
  filled in. Tag that commit, once.
- Tag it, preferably with **Actions** › "SpaceMissionStudio tag
  release" › **Run workflow**, with the version
  (`.github/workflows/spacemissionstudio-tag-release.yml`; the assistant
  can start it when asked to tag). It runs the release check above and
  stops on any failure. Else it tags exactly the commit that the check
  passed. Then it starts the release workflow for the tag (a tag pushed
  with a workflow's token starts no workflow by itself).

  With **publish** ticked, the release workflow publishes the release
  when every file is built, installed, checked against its checksum and
  attached. Any failure leaves it a draft (or creates none). Without
  **publish**, the release stays a draft for a person to check and
  publish. The owner asked for automatic publication from 2.8.0 on
  (2026-11-15). The assistant starts the workflow with **publish** when
  asked to publish.

  If a tag ruleset (**Settings** › **Rules** › **Rulesets**) restricts
  the creation of tags, GitHub Actions must be on its bypass list. Or
  tag by hand:
- Tag the release commit (`develop` after the release pull request is
  merged) and push the tag:

  ```bash
  git tag -a spacemissionstudio-vX.Y.Z <commit> -m "SpaceMissionStudio X.Y.Z"
  git push origin spacemissionstudio-vX.Y.Z
  ```

  The release workflow (section 5) builds, checks and attaches the files
  to a draft release titled "SpaceMissionStudio X.Y.Z". If the tests, the
  Linux job or the Windows job fail, nothing is attached. Fix the cause
  and run the workflow again for the tag.
- Read the draft on
  <https://github.com/0h3xn4/basilisk_space-mission-studio/releases>.
  Check the 11 files:
  - the wheel and the sdist;
  - each installer and its bill of materials;
  - `SHA256SUMS-linux` and `SHA256SUMS-windows`;
  - from 2.7.0, the two Qt source archives and `SHA256SUMS-sources`.

  No PDF file is attached (decision PDF-29, the owner on 2026-12-09).
  The 22 PDF editions of `docs/pdf/` are in the installers. The .deb
  has them in `/usr/share/doc/spacemissionstudio/pdf/`. The Windows
  setup has them in `{app}\docs`, with a Start Menu shortcut. The release
  workflow stops when an installer lacks one or holds one that differs
  from `docs/pdf/` (`packaging/pdf_editions.py check`), and
  `packaging/release_check.py` refuses a commit that lacks one. The
  releases 2.21.0 to 2.24.0 attached the PDFs as well, 33 files in all
  (decision PDF-23); their records stay as they are.

  Check the notes. They say which platform has which file, and name the
  workflow run that installed them. Then publish the draft.
- After the publication, download the assets from the release. Run
  `sha256sum -c SHA256SUMS-linux` and `sha256sum -c SHA256SUMS-windows`.
- Update the records that name the release:
  - the Software Release Document (status, baseline commit);
  - `compliance/human_actions.md` H05;
  - the compliance assessments (then run
    `compliance/tools/build_matrix.py`).

**Unfinished releases** (decision GUARD-1). A release is done when its
tag exists and its GitHub release is published, not when its pull
request merges. 2.25.0 was merged on 2026-12-11 and never tagged, and
nothing said so for four days. The workflow "SpaceMissionStudio release
guard" (`.github/workflows/spacemissionstudio-release-guard.yml`, with
`packaging/release_guard.py`) now checks this. It runs every day and
after each push to `develop`, each tag, each run of the tag and release
workflows, and each published release:

- Each CHANGELOG section `## X.Y.Z (date)` on `develop` is a prepared
  release. It is finished when the tag `spacemissionstudio-vX.Y.Z`
  exists and its release is published (not a draft).
- While one is not finished, the run's summary names it, and the run
  has a warning annotation.
- Where the repository has Issues turned on, an open issue with the
  label `release-unfinished`, assigned to the repository's owner, also
  names it. The issue closes itself when every release is finished or
  withdrawn. If someone closes it by hand, the next run opens a new one.
  Where Issues are off, the summary says that there is no issue. A failure to write the issue never fails the run (decisions
  GUARD-6 and GUARD-7).
- From the day after the heading's date (UTC), the release is overdue.
  Then the run fails with an error annotation that names the release.
  The issue, if there is one, gets one comment a day that mentions the
  owner. The release check wants the tag on the heading's date, so an
  overdue release also needs its heading dated again before the tag.
- A prepared release that will never be tagged (for example, because a
  later release includes it) is withdrawn with a line `X.Y.Z  reason`
  in `packaging/withdrawn_releases.txt`. 2.25.0 is listed there: its
  changes ship in 2.26.0.

The guard only reads the repository and writes the issue (where Issues
are on). It never tags, builds or publishes. It does not stop a tag or a merge.

**Tag name: use `spacemissionstudio-vX.Y.Z`, not `vX.Y.Z`.** This fork
keeps Basilisk's own workflows, and a `v*` tag starts two of them:

- `publish-container.yml` pushes a *Basilisk* image tagged with the
  version and `latest` to the GHCR of this repository;
- `publish-wheels.yml` builds Basilisk wheels and tries to upload them
  to PyPI.

Both ran for a `v3.0.0` tag of the earlier numbering. PyPI refused the
upload (no trusted publisher for the fork). The container run was
cancelled after its arm64 image had been pushed. A
`spacemissionstudio-v*` tag starts neither. The SpaceMissionStudio
workflow does not run on a tag push (decision CI-1): the tag is on the
commit that `develop` already passed.

**Releases.** The record of each release follows, as it was written at
the time. It is a historical record (`packaging/release_check.py` and
the HISTORY cite it), so the writing check does not read it. The record
of a new release goes at its end.

<!-- check-writing: off -->

The tool was renewed on 2026-10-14 and its numbering
restarted at 1.0.0; the releases and tags of the earlier numbering
(1.0.0 to 3.0.0) were removed. 1.0.0 is a Linux release: the wheel,
sdist, `.deb` and `SHA256SUMS-linux`, without the Windows setup program
(SRelD K-14). `pip` and `apt` see 1.0.0 as older than the earlier
3.0.0, so the release notes tell users of that build to remove it first.
It was published on 2026-10-14: tag `spacemissionstudio-v1.0.0` on
`f288e0c73`, and GitHub's SHA-256 digest of each attached file equals
the file built and installed for it (SRelD, status).

1.1.0 was prepared on 2026-10-19 by the same checklist, again for Linux,
and rebuilt on 2026-10-20 with the fix of SRelD K-18:
the version set in the three files, the CHANGELOG section, the SRelD
(issue 6), the build, and the `.deb` installed as an upgrade over 1.0.0
(`packaging/README.md`). On 2026-10-20 the user chose to release from
`develop`, which by then held the first step of the UI overhaul (M1, the
new look), so 1.1.0 includes it: its CHANGELOG section and SRelD issue 8
say so, and the files were built and installed again. A first tag, made
before those records on commit `c931ccd4d`, is replaced by one on the
merge of that pull request. Merging, tagging (`spacemissionstudio-v1.1.0`)
and publishing are the user's. 1.1.0 was published on 2026-10-20: tag
`spacemissionstudio-v1.1.0` on `1f8ad1663`, its six files (the first
with a Windows setup program) built and attached by the release workflow.

1.1.1 was prepared on 2026-10-21 by this checklist: the self-contained
installers of PR #89 and no change to the app. The space weather is the
copy refreshed for 1.1.0 (observations to 2026-10-18), one release
earlier. It was published on 2026-10-21: tag `spacemissionstudio-v1.1.1`
on `57a54ae92`, its six files built, installed and attached by the
release workflow. A first tag and release were deleted and the tag
pushed again; a release created by hand before the workflow has attached
its files is public with none, so push the tag and let the workflow
create the draft.

1.2.0 was prepared on 2026-10-21 by this checklist: starting a mission
from scratch (PR #92) and the end of macOS support (PR #92, #93), with
no change to what the tool computes. The space weather is again the copy
refreshed for 1.1.0 (observations to 2026-10-18, updated 2026-10-19), two
days old. It is the first release whose notes the release workflow writes
with `packaging/release_notes.py`. It was published on 2026-10-21: tag
`spacemissionstudio-v1.2.0` on `c92f90040`, its six files built,
installed and attached by the release workflow, which also wrote the
notes because the release had none. The release had been published by
hand before the workflow ran, so it was public without files for
13 minutes: push the tag first and publish the draft the workflow makes.

1.3.0 was prepared on 2026-10-23 by this checklist: the UI overhaul (PRs
#96 to #107), with no change to what the tool computes (the engine, the
schema, the command line and the exported files are unchanged; the
exports are tested byte for byte). The space weather was refreshed for
it on 2026-10-26 (observations to 2026-10-24, updated 2026-10-25); NASA
MSFC's October 2026 prediction is still the latest issue (checked on
2026-10-26: the shipped copy matches the published file but for
whitespace). Its notes come from `CHANGELOG.md` 1.3.0, which has a
summary, "Who should update" and "Known limits". It was published on
2026-10-26: tag `spacemissionstudio-v1.3.0` on `7bdfa21ac`, its six files
built, installed and attached by the release workflow, which wrote the
notes. As with 1.2.0, the release was published by hand before the
workflow ran, so it was public without files for 12 minutes, and the
CHANGELOG heading was dated after the tag: date the heading, then push
the tag, then publish the draft the workflow makes.

1.3.1 was prepared on 2026-10-26 by this checklist: three changes that
shorten the window's pauses (PRs #116 to #118), with no change to what
the tool computes. The space weather is 1.3.0's (observations to
2026-10-24, updated 2026-10-25). The CHANGELOG heading is dated
2026-10-26, the day it was prepared: if the tag is pushed on another
day, correct the date first. It was published on 2026-10-27: tag
`spacemissionstudio-v1.3.1` on `081f74079`, its six files built,
installed and attached by the release workflow, which wrote the notes.
The tag was pushed the day after the heading's date, so `develop`'s
heading was corrected to 2026-10-27 afterwards (the tagged CHANGELOG
reads 2026-10-26). For the third release running, the release was
published four seconds after the tag was pushed, before the workflow
started, so it was public without files or notes for 12 minutes: push
the tag, wait for the workflow's draft (about 13 minutes), read it, then
publish it.

2.0.0 was prepared on 2026-11-03 by this checklist: the audit of
2026-10-27 and the transparency work (PRs #120 to #205), and Python 3.14
only. Two steps could not be done as written. The space weather was not
refreshed: CelesTrak reset every connection from the environment the
release was prepared in, so it is 1.3.0's (observations to 2026-10-24),
said in the CHANGELOG's known limits and SRelD K-13. And by the user's
instruction of the day, the release pull request was merged without
asking, but the tag could not be pushed from that environment (its git
proxy refused tags), so the user tagged and published. It was published
on 2026-11-03 at 12:30 UTC: tag `spacemissionstudio-v2.0.0` on
`6608682a3`, with the user's own notes, which the workflow kept. Published before the workflow
started, it was public without files for 32 minutes, until the workflow
attached them at 13:02, the fourth release so. Push the tag first,
or save the release as a draft and run the workflow on its tag, and
publish only once the files are there.

2.1.0 was prepared on 2026-11-04 by this checklist: the analyses built
on the 3D model (#209), the 3D model editor's equipment, stowed,
materials, budget and launcher tabs (#210, #211) and the IDM-CIC import
(#212). The space weather again could not be refreshed (CelesTrak reset
the connection), so it is 1.3.0's, said in the known limits and SRelD
K-13. The release pull request (#213) was merged once CI was green, and
the user tagged and published (the environment cannot push tags). It was
published on 2026-11-04 at 14:57 UTC: tag `spacemissionstudio-v2.1.0` on
`4346b4189`, with notes written for it, which the workflow kept.
Published two seconds before the workflow started, it was public without
files for 37 minutes, until the workflow attached them at 15:34, the
fifth release so. Push the tag, wait for the workflow's draft (about 37
minutes now that it runs the whole suite on both platforms), then edit
its notes and publish.

2.1.1 was prepared on 2026-11-04 by this checklist, a patch release with
the fixes reported on 2.1.0 (#215: the 3D model editor as a window of its
own, the IDM-CIC import from a template, Vizard's battery in watt-hours).
No scenario field, template or golden file changed. The space weather is
still 1.3.0's (CelesTrak reset the connection again, K-13). The release
pull request (#216) was merged once CI was green, and the user tagged
`spacemissionstudio-v2.1.1` on `a6413c1cb` and published it on
2026-11-04 at 19:58 UTC, with notes written for it, which the workflow
kept. Published two seconds before the workflow started, it was public
without files for 35 minutes, until the workflow attached them at 20:33,
the sixth release so. To avoid it: push the tag, or save the release as
a draft, wait for the files (about 35 minutes), then publish.

2.2.0 was prepared on 2026-11-05 by this checklist: CCSDS orbit files in
the app (#218) and more windows of their own, a minor release because it
adds features. No scenario
field, template or golden file changed. The space weather is still
1.3.0's (CelesTrak reset the connection again, K-13). The release pull
request (#219) was merged once CI was green, and the user tagged
`spacemissionstudio-v2.2.0` on `fa9d2b6b9` and published it on
2026-11-05 at 08:55 UTC, with notes written for it, which the workflow
kept. Published two seconds before the workflow started, it was public
without files for 38 minutes, until the workflow attached them at 09:34,
the seventh release so. To avoid it: push the tag, or save the release as
a draft, wait for the files (about 40 minutes), then publish.

2.3.0 was prepared on 2026-11-05 by this checklist: a Walker
constellation that holds its spacing (#220) and the satellite's
components from IDM-CIC (#222 devices, #223 power, #224 properties), a
minor release because it adds features. No template or golden file
changed; the scenario format gained the import record targets `devices`
and `power`, which 2.2.0 refuses (K-30). The space weather is still
1.3.0's (CelesTrak reset the connection again, K-13). The release pull
request (#225) was merged once CI was green, and the user tagged
`spacemissionstudio-v2.3.0` on `3f11a0227` and published it on
2026-11-05 at 16:17 UTC, with notes written for it, which the workflow
kept. Published two seconds before the workflow started, it was public
without files for 39 minutes, until the workflow attached them at 16:56,
the eighth release so. To avoid it: push the tag, or save the release as
a draft, wait for the files (about 40 minutes), then publish.

2.4.0 was prepared on 2026-11-05 by this checklist: device axes read
from the IDM-CIC model's shapes (#227) and, added on the release branch
at the user's question, the body frame's origin at the centre of gravity,
a minor release because it adds features. No template, golden file or scenario field changed; 2.3.0
opens the files 2.4.0 saves (checked with 2.3.0's code on a file with
devices imported along the model's axes). The space weather is still
1.3.0's (CelesTrak refused the connection again, K-13). The release pull
request (#228) was merged once CI was green, and the user tagged
`spacemissionstudio-v2.4.0` on `ac4b90065` and published it on
2026-11-05 at 20:58 UTC, with notes written for it, which the workflow
kept. Published two seconds before the workflow started, it was public
without files for 35 minutes, until the workflow attached them at 21:33,
the ninth release so. To avoid it: push the tag, or save the release as
a draft, wait for the files (about 40 minutes), then publish.

2.5.0 was prepared on 2026-11-08 by this checklist: thrusters from the
IDM-CIC model (#230) and the JSON page as a code editor (#231, #232),
with the documentation refresh and the 2.4.0 publication record (#229),
a minor release because it adds features. No template, golden file or
scenario field changed; 2.4.0 opens the files 2.5.0 saves (checked with
2.4.0's code on a file with a thruster imported at the centre of
gravity). The space weather is still 1.3.0's (CelesTrak refused the
connection again, K-13). The release pull request (#233) was merged once
CI was green, and the user tagged `spacemissionstudio-v2.5.0` on
`1951a028c` and published it on 2026-11-08 at 19:29 UTC, with notes
written for it, which the workflow kept. Published one second before the
workflow started, it was public without files for 33 minutes, until the
workflow attached them at 20:01, the tenth release so. To avoid it: push
the tag, or save the release as a draft, wait for the files (about 35
minutes), then publish.

2.6.0 was prepared on 2026-11-09 by this checklist: network use enforced
and offline mode (#235), the network audit (#236), hash-checked
installers with a bill of materials (#237) and the 3D View in place of
the Vizard download (#239), with the documentation refresh and the 2.5.0
publication record (#234), a minor release because it adds features.
The first release whose files include each installer's bill of
materials (`*.cdx.json`), listed in `SHA256SUMS-*`. No template, golden
file or scenario field changed; 2.5.0 opens the files 2.6.0 saves
(checked with 2.5.0's code on the 32 templates as 2.6.0 saves them). The
space weather is still 1.3.0's (CelesTrak reset the connection again,
K-13). The release pull request (#240) was merged once CI was green, and
the user tagged `spacemissionstudio-v2.6.0` on `dcbb95e09`, pushed the
tag and published the release on 2026-11-10 at 06:51 UTC, with notes
written for it, which the workflow kept. The release had been saved as a
draft first, as advised, but was published about two minutes after the
tag, so it was public without files for 38 minutes, until the workflow
attached its eight files at 07:29, the eleventh release so. To avoid
it: keep the draft until the workflow has attached the files (about 40
minutes: the full suite runs on both platforms first), then publish.

2.7.0 was prepared on 2026-11-10 by this checklist: the 3D View as a
renderer (#248) that can show a run live (#249), the start on Home with
no scenario open (#246), the external viewer support removed (#247),
and the legal groundwork (#241 to #243, #245), with the 2.6.0
publication record and the repository's new name (#244), a minor release
because it adds features. The first release under the EUPL-1.2, and the
first whose files include the Qt and PySide6 source archives with
`SHA256SUMS-sources` (eleven files) and a signed build provenance of
each built file. No golden file changed and no scenario field was added
(the templates lost only the external viewer's fields); 2.6.0 opens the
files 2.7.0 saves (checked with 2.6.0's
code on the 32 templates as 2.7.0 saves them). The space weather was
refreshed: CelesTrak answered for the first time since 1.3.0
(observations to 2026-11-09). NASA MSFC's November 2026 prediction was
not adopted, because it changes every template's drag (SRelD K-33).
It was published on 2026-11-11 at 18:25 UTC, after a day of detours
(SRelD issue 34). A first tag on #250's merge was deleted while its run
was starting. The release was then published from the web, which made
the tag on #251's merge, and was public without files; its run passed
every test and built both installers but failed at pip-audit on a pillow
advisory published that day (accepted in #252). The user deleted the
tag (the release became a draft and kept its notes), tagged #252's
merge `ae5525cb8`, the workflow attached the eleven files at 18:00
([run 43067454786](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43067454786)),
and the draft was published after them. It had been public without
files from 09:31 until the tag was deleted. Two lessons: tag only once, the commit
the release pull request's last CI ran on; and since advisories appear
daily, run the pip-audit step locally just before tagging, so a new
advisory is handled before the tag rather than after.

2.8.0 was prepared on 2026-11-15 by this checklist: the menu bar,
readable lists, values as sheets and dialogs that fit (#257), calm by
default and the plot list in levels (#259), notes as lists and the
remaining values as sheets (#261), with the release check and tag
workflows (#255), the ECSS clause references (#254), the 2.7.0
publication record (#253), private vulnerability reporting (#256),
tornado 6.6.1 and two pillow advisories accepted (#260), and the
documentation's screenshots retaken; a minor release because it adds
features. No golden file, template, scenario field, command or exit
status changed; 2.7.0 opens the files 2.8.0 saves (checked with 2.7.0's
code on the 32 templates as 2.8.0 saves them). The space weather was
refreshed (observations to 2026-11-14); CelesTrak reset the first two
connections and answered the third. NASA MSFC's November 2026
prediction is still not adopted (SRelD K-33). The CHANGELOG's heading
carries 2026-11-16, the day of the tag, not the day it was prepared: the
release check wants the tag's day, and the release pull request's CI and
then `develop`'s take about two hours, past midnight UTC.
It was published on 2026-11-16 at 00:35 UTC, the first release tagged and
published from the Actions tab with **publish** on (SRelD issue 36): the
tag workflow ([run 43778375893](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43778375893)) passed the
release check on `db58ba6`, #262's merge, and tagged it at 00:07; the
release workflow ([run 43778461245](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43778461245)) built,
installed and checked every file, attached the eleven and published the
release 29 minutes later. It was never a public release without files.

2.9.0 was prepared on 2026-11-16 by this checklist: the spacecraft
thermal analysis with templates 33 and 34 (#265), NASA MSFC's November
2026 prediction (#264) and the 2.8.0 publication record (#263); a minor
release because it adds a feature and an optional scenario field
(`thermal`, schema version still 4). 2.8.0 opens the files 2.9.0 saves
except those with a thermal model, which it refuses by name (checked
with 2.8.0's code on the 34 templates as 2.9.0 saves them: 32 open with
no message, 33 and 34 refused). The space weather was not refreshed:
CelesTrak reset all three connections, so 2.9.0 carries 2.8.0's file
(observations to 2026-11-14).
It was published on 2026-11-16 at 19:03 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 38): the tag workflow
([run 43930553885](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43930553885)) passed the release
check on `8646823`, #266's merge, and tagged it at 18:37; the release
workflow ([run 43930715195](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/43930715195)) built, installed
and checked every file, attached the eleven and published the release 26
minutes later. It was never a public release without files.

2.10.0 was prepared on 2026-11-17 by this checklist: mission operations
planning with templates 35 and 36 (#268), the upstream Basilisk sync
(#258) and the 2.9.0 publication record (#267); a minor release because
it adds a feature and an optional scenario field (`operations`, schema
version still 4). 2.9.0 opens the files 2.10.0 saves except those with
an `operations` section, which it refuses by name (checked with 2.9.0's
code on the 36 templates as 2.10.0 saves them: 34 open with no message,
35 and 36 refused). The space weather was not refreshed: CelesTrak reset
the connection, so 2.10.0 carries 2.8.0's file (observations to
2026-11-14). The sync changed upstream Basilisk's files in the
repository, not the Basilisk 2.12.0 the installers carry.
It was published on 2026-11-17 at 10:37 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 40): the tag workflow
([run 44060467004](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44060467004)) passed the release
check on `b074260`, #269's merge, and tagged it at 09:59; the release
workflow ([run 44060591211](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44060591211)) built, installed
and checked every file, attached the eleven and published the release 38
minutes later. It was never a public release without files.

2.11.0 was prepared on 2026-11-17 by this checklist: phase 1 of the
System Budget Studio merge, the equipment list and the static power
budget (#273) and the Budgets area in the window (#274), with the merge
plan (#270), phase 0 (#272) and the 2.10.0 publication record (#271); a
minor release because it adds features and a scenario section
(`budgets`). The scenario file moves to schema version 5, so 2.10.0 and
earlier refuse every file 2.11.0 saves, by its version (checked with
2.10.0's code on the 36 templates as 2.11.0 saves them and a file with a
`budgets` section: all refused, "scenario file is schema_version 5, but
this build of SpaceMissionStudio only understands up to version 4");
2.11.0 opens the files 2.10.0 saves (the 36 templates, with no message).
The space weather was not refreshed: CelesTrak reset the connection, so
2.11.0 carries 2.8.0's file (observations to 2026-11-14).
It was published on 2026-11-17 at 17:54 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 42). The first tag
workflow run ([run 44123360812](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44123360812)), started
at 16:13, stopped at the release check because CI on `d387dc5`, #275's
merge, had not finished yet; it tagged nothing. Once CI had passed, the
second ([run 44133160433](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44133160433)) passed the
release check on `d387dc5` and tagged it at 17:06; the release workflow
([run 44133393083](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44133393083)) built, installed and
checked every file, attached the eleven and published the release 48
minutes later. It was never a public release without files.

2.12.0 was prepared on 2026-11-18 by this checklist: the 2.12.0 windows
and views (`windows-views-design.md`): the thermal results (#278), the
breakout windows (#281), the ground tracks, stations and live 2D map
(#282), the desktop integration (#276) and the new app icon (#280),
with UI audit batch B1 (#283) and the 2.11.0 publication record (#279);
a minor release because it adds features. No file format changed: the
scenario schema is still version 5 and `schema/` is unchanged since
2.11.0. Checked with 2.11.0's code (the tag, `d387dc5`): 2.11.0 and
2.12.0 save the 36 templates and a file with a `budgets` section byte
for byte the same, and each version opens and validates all 37 files of
the other with no message. The space weather was not refreshed (not
tried), so 2.12.0 carries 2.8.0's file (observations to 2026-11-14).
It was published on 2026-11-18 at 09:01 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 44). CI on the release
pull request first failed the breakout windows' timing test (a full
garbage collection in one move); the test was fixed in the pull request
(`docs/ui/TEST_CHANGES.md`). After #284's merge, CI passed on `2718e78`
([run 44260636345](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44260636345)); the tag workflow
([run 44265090291](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44265090291)) passed the release check and tagged it
at 08:14; the release workflow ([run 44265254780](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44265254780)) built,
installed and checked every file, attached the eleven and published the
release 47 minutes later. It was never a public release without files.

2.13.0 was prepared on 2026-11-19 by this checklist: the UI audit's
batches B2 to B12 (#285 to #295), with the B11 follow-up (the thermal
page's least width and the toast follower), a minor release because it
adds features to the window (the Settings page's controls, the command
palette's shortcuts and reasons, the About window). No file format changed: `schema/` changed
only in two comments since 2.12.0, and the templates not at all.
Checked with 2.12.0's code (the tag, `2718e78`): 2.12.0 and 2.13.0 save
the 36 templates and a file with a `budgets` section byte for byte the
same, and each version opens and validates all 37 files of the other
with no message. The space weather was refreshed: CelesTrak answered the
first connection (observations to 2026-11-18, updated 2026-11-19), and
NASA MSFC's November 2026 prediction is still the latest issue (the
published file equals the bundled one but for whitespace). The golden
outputs pass unchanged. The documentation's screenshots were retaken
with `scripts/capture_screenshots.py`; the two dialogs at their earlier
sizes on a 2560 x 1440 offscreen screen, because the offscreen platform's
800 x 800 screen cuts them since B1. CI's "Windows (MAX Python)" job, a
Basilisk framework job, fails one framework test on the runner image
20261111 (MSVC 19.52); by the owner's decision of 2026-11-19 the release
pull request is merged with that check red (SRelD K-45).
It was published on 2026-11-20 at 02:02 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 46). After #296's
merge, CI on `develop` failed one Windows test twice: a stale layout item
wrapper was returned for a new window. #297 fixed the cause before any
tag. It was merged after midnight UTC, so #298 dated the CHANGELOG
heading 2026-11-20 for the release check. CI passed on `c3eeb85`
([run 44652910748](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44652910748)); the tag workflow
([run 44653376716](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44653376716)) passed the release check and tagged
it at 01:25; the release workflow ([run 44653476286](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44653476286))
built, installed and checked every file, attached the eleven and
published the release 37 minutes later. It was never a public release
without files.

2.13.1 was prepared on 2026-11-20 by this checklist, a patch release
with three fixes: one cause of the background-thread crashes removed
(#302, SRelD K-44, partly fixed), the small plot items (#301) and small
window fixes (#300, both K-46), with the 2.13.0 publication record
(#299). #302 was still in CI, so the release branch starts from its
head `ed436170f7` and the release pull request carries #302 until #302
merges. No file format changed: `schema/`, the templates, the golden
files and `packaging/` are as at the 2.13.0 tag `c3eeb85`. The space
weather was not refreshed: 2.13.0 refreshed it the day before
(observations to 2026-11-18). By the owner's decision (SRelD K-45), the
release pull request may be merged with CI's "Windows (MAX Python)" job
red, for the Basilisk framework test `LambertInputValidation` only.
It was published on 2026-11-20 at 16:50 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 48). #303 was merged at
14:50 UTC; CI passed on `a9af24e` ([run 44757407951](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44757407951));
the tag workflow ([run 44768019598](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44768019598)) passed the release
check and tagged it at 15:55; the release workflow
([run 44768147987](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/44768147987)) built, installed and checked every
file, attached the eleven and published the release 55 minutes later.
It was never a public release without files.

2.14.0 was prepared on 2026-11-22 by this checklist: Monte Carlo phase A
(`monte-carlo-plan.md`), with outcomes per run, requirements with the
Clopper-Pearson bound and the draws of crashed runs (#306), one case run
again with the batch's data folders and data files (#307), the plan
(#305) and the 2.13.1 publication record (#304); a minor release
because it adds features and the optional scenario field
`monte_carlo.requirements`. The scenario file moves to schema version
6, so 2.13.1 and earlier refuse every file 2.14.0 saves, by its version
(checked with 2.13.1's code, the tag `a9af24e`, on the 36 templates as
2.14.0 saves them and a file with a requirement: all 37 refused,
"scenario file is schema_version 6, but this build of SpaceMissionStudio
only understands up to version 5"); 2.14.0 opens the files 2.13.1 saves
(the 36 templates, with no message). The golden files are
byte-identical. The space weather was not refreshed: CelesTrak reset all
three connections, so 2.14.0 carries 2.13.0's file (observations to
2026-11-18). By the owner's decision (SRelD K-45), the release pull
request may be merged with CI's "Windows (MAX Python)" job red, for the
Basilisk framework test `LambertInputValidation` only.
It was published on 2026-11-22 at 20:07 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 50). #308 was merged at
18:34 UTC. CI on `1b4060c` first failed before any test, because the
ITU server answered HTTP 404 for the ITU-R P.676-13 data file; the one
re-run passed ([run 45055869064](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45055869064)). The tag workflow
([run 45061002580](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45061002580)) passed the release check and tagged
it at 19:30; the release workflow ([run 45061087902](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45061087902))
built, installed and checked every file, attached the eleven and
published the release 37 minutes later. It was never a public release
without files.

2.14.1 was prepared on 2026-11-22 by this checklist, a patch release
with the fixes of #310: pandas imported in the batch's or the case's
worker, not on the GUI thread (SRelD K-48), the cause of "Slot '...::'
not found" fixed with weak-reference connections (K-44), CI downloads
tried again, and the SIL stress workflow given CI's WebGL set-up; with
the 2.14.0 publication record (#309). No file format changed: the
scenario file is still at schema version 6, and `schema/`, the
templates and the golden files are as at the 2.14.0 tag `1b4060c`. The
space weather was not refreshed: CelesTrak reset all three connections,
so 2.14.1 carries 2.13.0's file (observations to 2026-11-18). The
CHANGELOG heading carries 2026-11-23, the UTC day the tag will be made,
because the release check wants the tag's day. By the owner's decision
(SRelD K-45), the release pull request may be merged with CI's "Windows
(MAX Python)" job red, for the Basilisk framework test
`LambertInputValidation` only.
It was published on 2026-11-23 at 02:20 UTC, tagged and published from
the Actions tab with **publish** on (SRelD issue 52). #311 was merged at
00:34 UTC. CI on `caabf11` passed at the first attempt
([run 45089535321](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45089535321)). The tag workflow
([run 45094821804](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45094821804)) passed the release check and tagged
it at 01:29:52. The release workflow ([run 45094885068](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45094885068))
built, installed and checked every file. It attached the eleven and
published the release 51 minutes after the tag. It was never a public
release without files.

2.14.2 was prepared on 2026-11-23 by this checklist, from the backlog
procedure (`CLAUDE.md`, "Backlog and release procedure") of an
unattended run: a patch release with one fix, the Budgets area shown
quickly (SRelD K-40), and the 2.14.1 publication record (#312). It has
no release pull request: the run commits to `develop` and starts the tag
workflow there. No file format changed: the scenario file is still at
schema version 6, and `schema/`, the templates, the golden files and
`packaging/` are as at the 2.14.1 tag `caabf11`. The space weather was
not refreshed: CelesTrak reset all three connections, so 2.14.2 carries
2.13.0's file (observations to 2026-11-18).
It was published on 2026-11-23 at 11:13 UTC (SRelD issue 54). It was
not tagged on the release commit `ce6123e`: CI on it
([run 45114509231](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45114509231)) failed one Linux test, and the
unattended run stopped and tagged nothing. #315 fixed the cause, a
fault older than 2.14.1, and was merged at 09:02 UTC as `452e164`. CI
on `452e164` passed at the first attempt
([run 45143562273](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45143562273)). The tag workflow
([run 45147869658](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45147869658)) passed the release check and tagged
`452e164` at 09:33:01. The first attempt of the release workflow
([run 45148067729](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45148067729)) failed one Windows test: the 3D
View's move took 64.0 ms, then 72.7 ms, against the 50 ms limit (SRelD
K-40). The attach job did not run, so nothing was published. The same
test had passed on the same commit in CI, so the failed jobs were run
again once. The second attempt built, installed and checked every file,
attached the eleven and published the release 100 minutes after the
tag. It was never a public release without files.

2.15.0 was prepared on 2026-11-23 by this checklist: Monte Carlo phase B
(`monte-carlo-plan.md`), with the batch seed, the thermal node limits
and the small fixes (#313), the outcome statistics, the sensitivity and
the trust checks (#314), the batch report, `monte-carlo --summarize`,
`--report`, `--csv`, `--runs` and `--processes`, and template 37 (#316),
and the 2.14.2 publication record (#317); a minor release because it
adds features and a scenario schema step. The release branch starts
from `records/2.14.2-published` at `79e0331` (#317, not merged yet),
which holds `develop` at `0dc0810`, so the release pull request merges
after #317. The scenario file moves to schema version 7, so 2.14.2 and
earlier refuse every file 2.15.0 saves, by its version (checked with
2.14.2's code, the tag `452e164`, on the 37 templates as 2.15.0 saves
them: all refused); 2.15.0 opens the files 2.14.2 saves. `git diff
452e164` shows the step in `schema/`, the scenario hashes recorded
again, template 37 and its golden file new, and the 36 earlier
templates changed only on their version line; the 36 earlier golden
files are byte-identical. The space weather was not refreshed:
CelesTrak reset all three connections, so 2.15.0 carries 2.13.0's file
(observations to 2026-11-18). The CHANGELOG heading carries 2026-11-24,
the UTC day the tag will be made, because the release check wants the
tag's day. By the owner's decision (SRelD K-45), the release pull
request may be merged with CI's "Windows (MAX Python)" job red, for the
Basilisk framework test `LambertInputValidation` only.
It was published on 2026-11-24 at 00:38 UTC (SRelD issue 56). #318 was
merged at 20:40 UTC on 2026-11-23 as `5ebbd3b`, after #317. On its head
only "Windows (MAX Python)" was red, for that framework test (1 of
842). CI on `5ebbd3b` passed at the first attempt
([run 45261875723](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45261875723)). The tag workflow
([run 45294312275](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45294312275)) passed the release check and tagged
`5ebbd3b` at 00:06:56. The release workflow
([run 45294483106](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45294483106)) passed at the first attempt, the
Windows tests too. It built, installed and checked every file, attached
the eleven and published the release 32 minutes after the tag. It was
never a public release without files. #319, merged after the tag as
`bb00914`, is not in 2.15.0; its CHANGELOG entry stays under
"Unreleased".

2.16.0 was prepared on 2026-11-24 by this checklist, on
`release/2.16.0` from `develop` at `4819c82`: the pull requests since
the 2.15.0 tag, #319 to #330 (a cancelled batch leaves no process, the
2.15.0 publication record, the 3D View's drawing priority, the
atmospheric density dispersion, the insight workers' relay, the
pointing error budget, equal dispersion bounds, the owner's answers,
templates 38 to 42 and Home's template categories; no #324 is in the
range); a minor release because it adds features and a scenario schema
step. The scenario file moves to schema version 8, so 2.15.0 and
earlier refuse every file 2.16.0 saves, by its version (checked with
2.15.0's code, the tag on `5ebbd3b`, on the 42 templates as 2.16.0
saves them: all refused); 2.16.0 opens the files 2.15.0 saves. `git
diff spacemissionstudio-v2.15.0` shows the step in `schema/` with the
budgets section's version 2, the scenario hashes recorded again,
templates 38 to 42 and their golden files new, and the 37 earlier
templates changed only on their version line; the 37 earlier golden
files are byte-identical. The space weather was not refreshed:
CelesTrak reset the one connection tried, so 2.16.0 carries 2.13.0's
file (observations to 2026-11-18). The CHANGELOG heading carries
2026-11-24, the UTC day of preparation; if the tag is made on a later
day, the heading moves to that day first, because the release check
wants the tag's day. By the owner's decision (SRelD K-45), the release
pull request may be merged with CI's "Windows (MAX Python)" job red,
for the Basilisk framework test `LambertInputValidation` only.
It was published on 2026-11-25 at 00:15 UTC (SRelD issue 58). #332 was
merged at 22:25 UTC on 2026-11-24 as `67ccf4d`. On its head only
"Windows (MAX Python)" was red, for that framework test (1 of 842). CI
on `67ccf4d` ([run 45500836193](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45500836193)) failed at the
first attempt in the pointing page's 50 ms timing test only (52.5 ms on
the runner, on the tree that passed on the pull request's head); the
failed job, run again once, passed at 23:22. The tag workflow
([run 45509502664](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45509502664)) passed the release check and
tagged `67ccf4d` at 23:23:51 on 2026-11-24, the CHANGELOG's day. The
release workflow ([run 45509626974](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/45509626974)) passed at the
first attempt, the Windows tests too. It built, installed and checked
every file, attached the eleven and published the release 51 minutes
after the tag. It was never a public release without files.

2.17.0 was prepared on 2026-11-30 by this checklist, on
`release/2.17.0` from `develop` at `64c9d8b`: the pull requests since
the 2.16.0 tag, #331 and #334 to #341 (templates 43 to 47, the 2.16.0
publication record, the feature-access audit, the documents in
Simplified Technical English, groups 1, 2 and 4, the project file's
backlog item and the command line's features in the app), with two test
fixes on `develop` (the 3D View's resize test and the pointing page's
timing test); a minor release because it adds features. No scenario
schema step: `schema/` is unchanged since the tag on `67ccf4d`, and
2.16.0's code opens all 47 templates as 2.17.0 saves them. `git diff
spacemissionstudio-v2.16.0` shows templates 43 to 47, their golden files
and their 10 scenario hashes new; the 42 earlier templates, their 84
hashes and their golden files are byte-identical. The space weather
was not refreshed: CelesTrak reset the one connection tried, so 2.17.0
carries 2.13.0's file (observations to 2026-11-18). The CHANGELOG
heading carries 2026-11-30, the UTC day after preparation began (it
began at 23:32 UTC on 2026-11-29), because the release check wants the
tag's day; if the tag is made on a later day, the heading moves to that
day first. By the owner's decision (SRelD K-45), the release pull
request may be merged with CI's "Windows (MAX Python)" job red, for the
Basilisk framework test `LambertInputValidation` only.
It was published on 2026-11-30 at 02:52 UTC (SRelD issue 60). #343 was
merged at 01:13 UTC as `d15f889`. On its head only "Windows (MAX
Python)" was red, for that framework test (1 of 842). CI on `d15f889`
([run 46333544833](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46333544833)) passed at the first attempt, at
01:52. The tag workflow
([run 46337481832](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46337481832)) passed the release check and
tagged `d15f889` at 01:53:58, the CHANGELOG's day. The release workflow
([run 46337580836](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46337580836)) passed at the first attempt, the
Windows tests too. It built, installed and checked every file, attached
the eleven and published the release 58 minutes after the tag. It was
never a public release without files.

2.18.0 was prepared on 2026-11-30 by this checklist, on
`release/2.18.0` from `develop` at `f9ecc44` (the merge of #345): the
work since the 2.17.0 tag, #342 and #344 to #346 (the operations form,
the 2.17.0 publication record, the User Manual's extra facts with the
app texts that named a wrong place, and the dialog guard's test fix),
and the scheduled backlog run's commits on `develop` (the User Manual,
the reference pages and the API page, the developer documents and the
compliance documents' facts in Simplified Technical English, and a
gyroscope's angle error in the pointing budget, PE-21); a minor release
because it adds features. No scenario schema step: `migrations.py` is
unchanged since the tag on `d15f889`, and the file stays at version 8.
The budgets section steps to its own version 3: `git diff
spacemissionstudio-v2.17.0` shows template 38 changed in that one line
and its two scenario hashes recorded again; the 46 other templates,
their 92 hashes and all 47 golden files are byte-identical. 2.17.0's
code opens 46 of the 47 templates as 2.18.0 saves them and refuses
template 38 by its budgets section's version. The space weather was not
refreshed: CelesTrak reset the one connection tried, so 2.18.0 carries
2.13.0's file (observations to 2026-11-18). The CHANGELOG heading
carries 2026-11-30, the UTC day of the preparation (it began at 07:22
UTC), because the release check wants the tag's day; if the tag is made
on a later day, the heading moves to that day first. By the owner's
decision (SRelD K-45), the release pull request may be merged with CI's
"Windows (MAX Python)" job red, for the Basilisk framework test
`LambertInputValidation` only.
It was published on 2026-11-30 at 11:57 UTC (SRelD issue 62). #347 was
opened with `gh api`, because the GitHub MCP tools were retired that
morning: pull requests, merges and workflow starts now use `gh api`.
#347 was merged at 10:15 UTC as `5c0c86e`. On its head only "Windows
(MAX Python)" was red, for that framework test (1 of 842). CI on
`5c0c86e`
([run 46398300160](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46398300160)) passed at the first attempt, at
10:58. The tag workflow
([run 46405023773](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46405023773)) passed the release check and
tagged `5c0c86e` at 11:00:05, the CHANGELOG's day. The release workflow
([run 46405185516](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46405185516)) passed at the first attempt, the
Windows tests too. It built, installed and checked every file, attached
the eleven and published the release 58 minutes after the tag. It was
never a public release without files.

2.19.0 was prepared on 2026-12-01 by this checklist, on
`release/2.19.0` from `develop` at `f5b5718` (the merge of #356): the
pull requests since the 2.18.0 tag, #348 to #356 (the input and output
formats page and its fixes, the 2.18.0 publication record, the ICD
restructured with its PDF build, the backlog run's `gh api` procedure,
Save As that copies a scenario's own files, sensor faults in the flight
software, the strict field test with its fixes, and the PDF editions of
the user, reference and developer documents); a minor release because
it adds features. No scenario schema step: `schema/` is unchanged since
the tag on `5c0c86e`, and the file stays at version 8. `git diff
spacemissionstudio-v2.18.0` shows template 47 changed in its
description and its two scenario hashes recorded again; the 46 other
templates, their 92 hashes and all 47 golden files are byte-identical.
2.18.0's code opens all 47 templates as 2.19.0 saves them. The space
weather was not refreshed: CelesTrak reset the one connection tried, so
2.19.0 carries 2.13.0's file (observations to 2026-11-18). By the
owner's instruction, the release changes no file outside
`SpaceMissionStudio/`, so the front-page `README.md` still names
2.18.0. The CHANGELOG heading carries 2026-12-01, the UTC day of the
preparation (it began at 09:35 UTC), because the release check wants
the tag's day; if the tag is made on a later day, the heading moves to
that day first. By the owner's decision (SRelD K-45), the release pull
request may be merged with CI's "Windows (MAX Python)" job red, for the
Basilisk framework test `LambertInputValidation` only.
It was published on 2026-12-01 at 19:18 UTC (SRelD issue 64). #363 was
merged at 13:47 UTC as `15e3dc7`. On its head only "Windows (MAX
Python)" was red, for that framework test (1 of 842). CI on `15e3dc7`
([run 46660186805](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46660186805)) passed at the first
attempt, at 14:24. The tag workflow
([run 46713548126](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46713548126)) passed the release
check and tagged `15e3dc7` at 18:21:17, the CHANGELOG's day. The release
workflow ([run 46713745854](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/46713745854)) passed at the
first attempt, the Windows tests too. It built, installed and checked
every file, attached the eleven and published the release 57 minutes
after the tag. It was never a public release without files. The record
of the publication sets the front-page `README.md` to 2.19.0.

2.20.0 was prepared on 2026-12-06 by this checklist, on
`release/2.20.0` from `develop` at `d1616d5` (the merge of #367): the
pull requests since the 2.19.0 tag, #357 to #362 and #364 to #367 (the
transparency design, trace record version 2 with the equation
catalogue, the lineage of every series, the trace of a plot point, "How
was this computed?" with the Calculation panel's new parts, the other
ECSS documents as PDFs, the PDF editions in the repository, the 2.19.0
publication record, a new thermal row that validates and four small
fixes); a minor release because it adds features. No scenario schema
step: `spacemissionstudio/schema/` is unchanged since the tag on
`15e3dc7`, and the file stays at version 8. `git diff
spacemissionstudio-v2.19.0` shows template 43 changed in its
description and its two scenario hashes recorded again; the 46 other
templates, their 92 hashes and all 47 golden files are byte-identical.
2.19.0's code opens all 47 templates as 2.20.0 saves them. The space
weather was refreshed: CelesTrak answered the first connection
(observations to 2026-12-05, updated 2026-12-06), and the golden
outputs pass unchanged. NASA MSFC's December 2026 prediction is not
adopted (SRelD K-55). It is the first release that rebuilds the 22 PDF
editions in `docs/pdf/` (decision PDF-22), after its records were
committed. The CHANGELOG heading carries 2026-12-07, the UTC day the tag
will be made: the preparation began at 20:00 UTC on 2026-12-06, and the
CI of the release pull request and then of `develop` runs past midnight
UTC, and the release check wants the tag's day. By the owner's decision
(SRelD K-45), the release pull request may be merged with CI's "Windows
(MAX Python)" job red, for the Basilisk framework test
`LambertInputValidation` only.
It was published on 2026-12-07 at 00:51 UTC (SRelD issue 66). On the
first head of #368, CI's pip-audit found 30 advisories against the
development tool filelock 4.2.4, published that day; the pull request
pinned filelock 4.3.0 in `packaging/constraints-dev.txt` and rebuilt the
PDFs. #368 was merged at 22:17 UTC on 2026-12-06 as `4917acb`. On its
head only "Windows (MAX Python)" was red, for that framework test (1 of
842). CI on `4917acb`
([run 47709207669](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47709207669)) passed at the first
attempt, at 23:24. The tag workflow was started after midnight UTC, at
00:00:27, for the CHANGELOG's day
([run 47719543524](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47719543524)); it passed the release
check and tagged `4917acb` at 00:01:21 on 2026-12-07. The release
workflow ([run 47719650406](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47719650406)) passed at the
first attempt, the Windows tests too. It built, installed and checked
every file, attached the eleven and published the release 50 minutes
after the tag. It was never a public release without files. The record
of the publication sets the front-page `README.md` to 2.20.0.

2.21.0 was prepared on 2026-12-07 by this checklist, on
`release/2.21.0` from `develop` at `5be85e2` (the merge of #375): the
work since the 2.20.0 tag, #369 to #373 and #375, and the backlog run's
commits on `develop` (the 2.20.0 publication record, the PDF editions in
the release workflow and the release check, the project file's engines,
command line and menu items, the Trace panel, "How was this computed?"
on the results pages and the plots, NASA MSFC's December 2026
prediction and the pointing budget's errors measured from a run); a
minor release because it adds features. No scenario schema step:
`spacemissionstudio/schema/` is unchanged since the tag on `4917acb`,
and the file stays at version 8. `git diff spacemissionstudio-v2.20.0`
shows templates 37 and 45 changed in their descriptions, their four
scenario hashes recorded again and 27 golden files written again for
the December 2026 prediction, by the owner's decision
(`docs/changes.md`); the 45 other templates, their 90 hashes and the 20
other golden files are byte-identical. 2.20.0's code opens all 47
templates as 2.21.0 saves them. The space weather was refreshed:
CelesTrak answered the first connection (observations to 2026-12-06,
updated 2026-12-07), and the golden outputs pass unchanged. It is the
first release whose files include the 22 PDF editions (decision
PDF-23), 33 files in all. The backlog run's release rule in `CLAUDE.md`
no longer waits for an empty "Next release" (decision REL-1). The
CHANGELOG heading carries 2026-12-08, the UTC day the tag will be made:
the preparation began at 18:55 UTC on 2026-12-07, CI is slow that day,
and the release check wants the tag's day. By the owner's decision
(SRelD K-45), the release pull request may be merged with CI's "Windows
(MAX Python)" job red, for the Basilisk framework test
`LambertInputValidation` only.
It was published on 2026-12-08 at 01:42 UTC (SRelD issue 68). On the
last head of #383, CI's "SpaceMissionStudio" workflow passed; the
licences and Canary runs ended in a startup failure with no job, and
Basilisk's "Pull Request" run stayed queued with no job, so no
"Windows (MAX Python)" check ran. #383 was merged at 21:47 UTC on
2026-12-07 as `4f8a493`. CI on `4f8a493`
([run 47926820479](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47926820479)) passed at the first
attempt, at 22:35. The tag workflow was started after midnight UTC, at
00:36:03, for the CHANGELOG's day
([run 47955190402](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47955190402)); it passed the release
check and tagged `4f8a493` at 00:37:14 on 2026-12-08. The release
workflow ([run 47955381270](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/47955381270)) passed at the
first attempt, the Windows tests too. It built, installed and checked
every file, attached the 33, the 22 PDF editions among them, and
published the release 65 minutes after the tag. It was never a public
release without files. The record of the publication sets the
front-page `README.md` to 2.21.0.

2.22.0 was prepared on 2026-12-08 by this checklist, on
`release/2.22.0` from `develop` at `9c618af` (the merge of #384): the
work since the 2.21.0 tag, #380 and #382 (the deep trace), #385 (the
2.21.0 publication record) and #384, which merged #374 (Monte Carlo
phase C), #378 (Transparency R1a, with the closed #376 and #377) and
#379 (the budget traces) with the thermal page's fixes for Windows; a
minor release because it adds features and a scenario schema step. The
scenario file moves to schema version 9, so 2.21.0 and earlier refuse
every file 2.22.0 saves, by its version (checked with 2.21.0's code,
the tag on `4f8a493`, on the 47 templates as 2.22.0 saves them: all
refused); 2.22.0 opens the files 2.21.0 saves. `git diff
spacemissionstudio-v2.21.0` shows the step in `schema/`, the 94
scenario hashes recorded again and the 47 templates changed only on
their version line; the 47 golden files are byte-identical. The space
weather was not refreshed: CelesTrak reset all three connections, so
2.22.0 carries 2.21.0's file (observations to 2026-12-06). The
CHANGELOG heading carries 2026-12-08, the UTC day of the preparation
(it began at 06:48 UTC), because the release check wants the tag's
day; if the tag is made on a later day, the heading moves to that day
first. By the owner's decision (SRelD K-45), the release pull request
may be merged with CI's "Windows (MAX Python)" job red, for the
Basilisk framework test `LambertInputValidation` only.

2.22.0 was published on 2026-12-08. Its release pull request #386 was
merged at 08:34:37 UTC as `c7b5111`. CI on `c7b5111`
([run 48020903223](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48020903223)) passed at the first
attempt, at 10:03. The tag workflow
([run 48037309008](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48037309008)) passed the release
check and tagged `c7b5111` at 10:13:29. The first release workflow run
([run 48037477048](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48037477048)) was cancelled when
the Windows tests reached their limit of 90 minutes, with no test
failed; it attached nothing and published nothing. #390 raised the limit
to 150 minutes. The release workflow was then started again for the
existing tag, from `develop`
([run 48096261280](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48096261280)). It built the tag's
commit, passed, attached the 33 files and published the release at
17:15:52, 7 hours after the tag. It was never a public release without
files. The record of the publication sets the front-page `README.md` to
2.22.0; it is in the 2.23.0 release pull request.

2.23.0 was prepared on 2026-12-08 by this checklist, on
`claude/funny-feynman-ar876l` from `develop` after #389: the work since
the 2.22.0 tag, #387 and #389 (the rest of R1b, with #388 and #381, and
the Exports page's crash fix), #390 (the Windows suite's time limit)
and #391 (the rules of autonomous sessions); a minor release because it
adds features. The scenario file stays at schema version 9, and the 47
templates, their hashes and the 47 golden files are unchanged. The space
weather is refreshed (CelesTrak's file of 2026-12-08, observations to
2026-12-07). The release pull request also records the 2.22.0
publication, to save one CI cycle. By the owner's decision (SRelD
K-45), the release pull request may be merged with CI's "Windows (MAX
Python)" job red, for the Basilisk framework test `LambertInputValidation`
only.

2.23.0 was published on 2026-12-08. Its release pull request #393 was
merged at 20:27:48 UTC as `995e703`, without a new run after one
Windows test worker crashed (K-44), so that the tag had the date of the
CHANGELOG heading. CI on `995e703`
([run 48154045682](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48154045682)) passed at the first
attempt, at 21:32. The tag workflow
([run 48166431369](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48166431369)) passed the release
check and tagged `995e703` at 21:33:40. The release workflow
([run 48166589313](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48166589313)) passed at the first
attempt, attached the 33 files and published the release at 23:08:13.
The Windows tests took 92 minutes, under the limit of 150 minutes. The
record of the publication sets the front-page `README.md` to 2.23.0.

2.24.0 was prepared on 2026-12-09 by this checklist, on
`claude/funny-feynman-ar876l` from `develop` after #398: the work since
the 2.23.0 tag, #392 and #395 (the evidence of a crashed Windows test
worker, K-44), #394 (the record of the 2.23.0 publication) and #396 to
#398 (the engine base of R2, "See the pipeline": the pipeline model,
the build journal and the reader); a minor release because it adds
features, for developers. Users see no change. The scenario file stays
at schema version 9, and the 47 templates, their hashes and the 47
golden files are unchanged. The space weather is not refreshed: the
file of 2.23.0 is one day old. By the owner's decision (SRelD K-45), the
release pull request may be merged with CI's "Windows (MAX Python)" job
red, for the Basilisk framework test `LambertInputValidation` only.

2.24.0 was published on 2026-12-09. Its release pull request #399 was
merged at 07:42:12 UTC as `12cc900`. CI on `12cc900`
([run 48254240603](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48254240603)) passed at the first
attempt, at 08:44. The tag workflow
([run 48263804215](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48263804215)) passed the release
check and tagged `12cc900` at 08:45:40. The release workflow
([run 48263954058](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/48263954058)) failed at the first
attempt in one Windows GUI timing test (52.5 ms against 50 ms). The one
re-run of the failed jobs passed, attached the 33 files and published
the release at 11:34:08. The Windows tests took 65 minutes, under the
limit of 150 minutes. The record of the publication sets the front-page
`README.md` to 2.24.0.

2.25.0 was prepared on 2026-12-11 by this checklist, on
`chore/release-2.25.0` from `develop` after #422 and the records of
#426: the work since the 2.24.0 tag, the rest of R2, "See the pipeline"
(#400, #402, #404, #419 and #422), the User Manual's new structure and
its window (#413, #419, #423, #425), the PDF editions in the installers
(#419), CI once per commit in shards (#401), the timing tests (#403)
and the records (#408, #414, #417, #420, #421, #426). It is a minor
release because it adds features. R2 is complete, so this is the one
release of R2 (decision CI-4). The scenario file stays at schema
version 9, and the 47 templates, their hashes and the 47 golden files
are unchanged. The space weather is not refreshed: CelesTrak reset the
connections from this environment, so 2.25.0 carries the file of
2.23.0. Basilisk's "Pull Request" workflow is turned off (decision
CI-2), so the release pull request has no "Windows (MAX Python)" job.
From this release a release has 11 files: the installers carry the PDF
editions (decision PDF-29).

2.25.0 was never tagged. The December 2026 audit started on the day it
was prepared, and the owner wanted its fixes in the next release, so its
work is released in 2.26.0.

2.26.0 was prepared on 2026-12-15 by this checklist, on the release
pull request's branch from `develop` at `1cb3eaa`: everything since the
2.24.0 tag, that is the work of 2.25.0 (#430) and the fixes of the
December 2026 audit (#427 to #429, #431 to #447), the firmware-in-the-loop
compiler setting (#424, not a finished feature), and in the release pull
request the density timestamp of SIM-06 (decision SIM6-1, the owner's
choice). It is a minor release: it adds features, and the scenario file
moves to schema version 10 with a migration. The golden files changed
by the owner's decisions (`docs/changes.md`). The space weather is not
refreshed: since #440 no package carries it. The owner then asked for the release to go ahead without another
question.

2.26.0 was published on 2026-12-15. Its release pull request #448 was
merged at 09:54:30 UTC as `29b6ae2`. CI on `29b6ae2`
([run 49512714095](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49512714095)) passed at the first
attempt, at 10:33. The tag workflow
([run 49520667857](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49520667857)) passed the release
check and tagged `29b6ae2` at 10:39:10. The release workflow
([run 49520817362](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49520817362)) passed at the first
attempt, attached the 11 files and published the release at 11:27:05.
The record of the publication sets the front-page `README.md` to
2.26.0.

2.27.0 was prepared on 2026-12-16 by this checklist, on the release
pull request's branch from `develop` at `f2b5e35`: the work since the
2.26.0 tag, #449 to #465 (the release guard, records as files, the SIL
and thermal fixes with the Thermal and Software areas, the 3D model
editor's undo, typed units and picking, a 3D model for every template
and the visual comfort fixes). It is a minor release because it adds
features. The scenario file stays at schema version 10. The golden files
changed by the owner's decision on the 3D models (`docs/changes.md`). It
is the first release whose records `packaging/records.py release` put
together from `changes/` (decision REC-1). The space weather is not
refreshed: no package carries it since #440.

2.27.0 was published on 2026-12-16. Its release pull request #466 was
merged at 05:41:29 UTC as `7fb5fe2`. CI on `7fb5fe2`
([run 49728498120](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49728498120)) passed at the third
attempt, at 07:31; each failed attempt stopped on one Windows test race.
The tag workflow
([run 49746984030](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49746984030)) passed the release
check and tagged `7fb5fe2` at 07:48:45. The release workflow
([run 49747163107](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49747163107)) passed at the first
attempt, attached the 11 files and published the release at 08:33:50.
The record of the publication sets the front-page `README.md` to
2.27.0.

2.28.0 was prepared on 2026-12-17 by this checklist, on the release
pull request's branch from `develop` at `69bdf97`: the work since the
2.27.0 tag, #467 to #480 (the detailed templates and template 48, the
new Home, the visual sweep fixes, the UX/UI polish and the theme-switch
crash). It is a minor release because it adds features. The scenario
file stays at schema version 10. The golden files of 14 templates
changed by the owner's decision to detail the templates
(`docs/changes.md`). The space weather is not refreshed: no package
carries it since #440.

2.28.0 was published on 2026-12-17. Its release pull request #481 was
merged at 02:41:56 UTC as `aa49263`. CI on `aa49263`
([run 49961454150](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49961454150)) passed at the first
attempt, at 03:36. The tag workflow
([run 49969580515](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49969580515)) passed the release
check and tagged `aa49263` at 03:41:27. The release workflow
([run 49969704698](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/49969704698)) passed at the first
attempt, attached the 11 files and published the release at 04:17:27.
The record of the publication sets the front-page `README.md` to
2.28.0.

2.29.0 was prepared on 2026-12-18 by this checklist, on the release
pull request's branch from `develop` at `cc7ffd5`: the work since the
2.28.0 tag, #482 to #499 (meshed thermal models and the Generate dialog,
thermal wave 2, the 3D model editor slices S5 to S12, the flight
software and SIL slices, Home in about 1 s, the template
recreatability fixes and the lifetime against altitude). It is a minor release
because it adds features. The scenario file stays at schema version 10;
the thermal section goes up to its own version 5. The golden files of
templates 33, 34 and 48 changed by the owner's decision to mesh them
(`docs/changes.md`). The space weather is not refreshed: no package
carries it since #440.

2.29.0 was published on 2026-12-18. Its release pull request #497 was
merged at 13:54:01 UTC as `6c8a70a`, after #495, #496, #498 and #499
were folded in. CI on `6c8a70a`
([run 50309441501](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50309441501)) passed at the first
attempt, at 14:56. The tag workflow
([run 50324600240](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50324600240)) passed the release
check and tagged `6c8a70a` at 15:17:45. The release workflow
([run 50324798096](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50324798096)) passed at the first
attempt, attached the 11 files and published the release at 16:37:01.
The record of the publication sets the front-page `README.md` to
2.29.0.

2.30.0 was prepared on 2026-12-19 by this checklist, on the release
pull request's branch from `develop` at `3c31c87`: the work since the
2.29.0 tag, #500 to #519 and the Comms and Attitude areas, #521 and
#523 (the thermal coherence slices, ideas from the review of NASA's 42,
the workspace kit and the Model area, and CI shards by measured time). It is a minor release because it adds
features. The scenario file goes from schema version 10 to 14; the
thermal section goes up to its own version 6. The golden files of the
existing templates are unchanged, apart from new outputs in template 32
(`docs/changes.md`); templates 49 and 50 are new. The space weather is
not refreshed: no package carries it since #440.

2.30.0 was published on 2026-12-19. Its release pull request #525 was
merged at 21:29:07 UTC as `c445c89`, after #521 and #523 were folded
in. CI on `c445c89`
([run 50542017036](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50542017036)) passed at the first
attempt, at 22:02. The tag workflow
([run 50545380354](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50545380354)) passed the release
check and tagged `c445c89` at 22:04:11. The release workflow
([run 50545488387](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/50545488387)) passed at the first
attempt, attached the 11 files and published the release at 22:44:03.
The record of the publication sets the front-page `README.md` to
2.30.0.

2.31.0 was prepared on 2026-12-25 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.30.0 tag,
#520, #522, #524, #526 to #538, #541, #542 and #547 (the `dp87`
integrator, the mid-step environment for rkf78 and rkf45, attitude gains
from a bandwidth, the Orbit and Power areas, the Model area's Overview,
the 3D view tools, plot frames, the thermal plots and the Monte Carlo
later items). It is a minor release because it adds features. The
scenario file goes from schema version 14 to 16. Results of existing
rkf78 and rkf45 runs can change, and the golden files of 41 templates
are recorded again (`docs/changes.md`). The space weather is not
refreshed: no package carries it since #440.

2.31.0 was published on 2026-12-25. Its release pull request #550 was
merged at 10:00:56 UTC as `60ef1bd`. The tag workflow
([run 51778878876](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51778878876)) refused that commit:
the merge had brought back three record files that the release had
deleted. #553 deleted them again, as `b071b6c`. CI on `b071b6c`
([run 51779380283](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51779380283)) passed at 12:21. The tag workflow
([run 51784320558](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51784320558)) passed the release
check and tagged `b071b6c` at 12:22:55. The release workflow
([run 51784429953](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51784429953)) passed at the first
attempt, attached the 11 files and published the release at 13:10:19.
The record of the publication sets the front-page `README.md` to
2.31.0.

2.32.0 was prepared on 2026-12-26 by this checklist, on the release
pull request's branch from `develop` at `c4dfc7f`: the work since the
2.31.0 tag, #539, #540, #543 to #546, #548, #549, #551, #552, #554, #555, #557, #558 and #560 to #568 (firmware in the loop, the debug run,
the script export, the ideas from NASA's 42, the thermal roadmap, 3D
model joints and the workspaces). It is a minor release because it adds
features. The scenario file goes from schema version 16 to 28, and the
thermal section goes up to its own version 11. Results of existing rkf45
runs change slightly (`docs/changes.md`). The space weather is not
refreshed: no package carries it since #440.

2.32.0 was published on 2026-12-26. Its release pull request #569 was
merged at 12:26:26 UTC as `2270b6f`, with the tree of its tested head. CI
on `2270b6f` ([run 51947526253](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51947526253)) passed at 13:13. The tag
workflow ([run 51952779758](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51952779758)) passed the release check and tagged
`2270b6f` at 13:14:31. The release workflow
([run 51952873270](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/51952873270)) passed at the first attempt, attached the 11 files and
published the release at 14:00:09. The record of the
publication sets the front-page `README.md` to 2.32.0 and replaces 15
pictures of the documentation.

2.33.0 was prepared on 2026-12-26 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.32.0 tag,
#570 to #573, #575 to #580, #582, #586 and #587 (the lag fixes, the parameter sweep, solving for values, overrides and the DE440 ephemeris). It is a minor release
because it adds features. The scenario file goes from schema version 28
to 33, and no result changes. The space weather is not refreshed: no
package carries it since #440.

2.33.0 was published on 2026-12-26. Its release pull request #590 was
merged at 19:46:58 UTC as `f4e36c9`. The new pictures then showed a
fault: the firmware page opened the Tests tab after a test run, not the
Report. #591 corrected it before the tag, and was merged at 20:41:31 as
`4ee1a22`. CI on `4ee1a22` ([run 52005785642](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52005785642)) passed at 21:31. The tag
workflow ([run 52011881254](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52011881254)) passed the release check and tagged
`4ee1a22` at 21:34:47. The release workflow
([run 52012006074](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52012006074)) passed at the first attempt, attached the 11 files and
published the release at 22:27:20. The record of the publication sets the
front-page `README.md` to 2.33.0 and replaces six pictures of the
documentation. Capture the pictures before the last head of the release
branch: they show faults that the tests miss.

2.34.0 was prepared on 2026-12-27 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.33.0 tag.
#581, #583, #584, #585, #588 and #589 landed together with the
integration pull request #592, and #594 brought the documents and
pictures up to date. It is a minor release because it adds features. The
scenario file goes from schema version 33 to 36, the budgets section to 4
and the thermal section to 12. One result changes: ray-traced **Arrays**
on a 3D model with drawn fixed wings (SRelD K-57, corrected). The space
weather is not refreshed: no package carries it since #440.

2.34.0 was published on 2026-12-27 for Linux only, by the owner's
choice (decision WIN-1). Its release pull request #595 was merged at
01:56:46 UTC on 2026-12-27 as `8de74d5`, and #594 landed with it. CI on
`8de74d5` ([run 52041085980](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52041085980)) passed at 02:39. The tag
workflow ([run 52046090097](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52046090097)) passed the release check and tagged
`8de74d5` at 02:44:49. The release workflow
([run 52046181081](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52046181081)) passed at the first attempt, attached the 8 files and
published the release at 03:28:17. The Windows installer
workflow ([run 52187130377](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52187130377)) added the Windows setup
program at 23:47. The record of the publication sets the front-page
`README.md` to 2.34.0. Run the installed `.deb` on more than template 01
before the last head: a run around the Moon showed a fault that the
tests missed.

2.35.0 was prepared on 2026-12-28 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.34.0 tag, #596
to #612 and #614 to #619. It is a minor release because it adds features.
The scenario file goes from schema version 36 to 38. Runs with pulsed
thrusters give other results (SRelD K-59). It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. #613 (Basilisk
2.13.0) waits for a later release. The space weather is not refreshed: no
package carries it since #440.

2.35.0 was published on 2026-12-28 for Linux and Windows. Its release pull
request #620 was merged at 03:24:49 UTC as `d9cc93e`. CI on that commit
failed twice in the Windows shard 5/5 (the Earth picture of the app icon),
so #622 was merged as `1bf506f` before the tag. A test caused it, not the
app (QAPP-1). CI on `1bf506f`
([run 52234446556](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52234446556)) passed at 06:39. The tag
workflow ([run 52245176646](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52245176646)) passed the release check and tagged
`1bf506f` at 07:09:02. The release workflow
([run 52245320236](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52245320236)) passed on its second attempt, attached the 11 files and
published the release at 08:38:50. The record of the publication sets the
front-page `README.md` to 2.35.0. Take the pictures with the C++ libraries
(`SMS_VIEW3D_LIBRARY` and the others, `cpp/README.md`) and look at each
one before the last head: they showed two faults that the tests missed.

2.36.0 was prepared on 2026-12-29 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.35.0 tag,
#613 and #623 to #636. It is a minor release because it adds features. The
scenario file goes from schema version 38 to 44. It is the first release
on Basilisk 2.13.0, so some results move a little (`docs/changes.md`). It
is for Linux and Windows: `packaging/releases_without_windows.txt` lists
no version. #637 (the design of the ground link) is not in it. The space
weather is not refreshed: no package carries it since #440.

2.36.0 was published on 2026-12-29 for Linux and Windows. Its release pull
request #638 was merged at 06:06:55 UTC as `7823428`. CI on that commit
([run 52461677530](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52461677530)) passed at 07:20. The tag
workflow ([run 52472942267](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52472942267)) passed the release check and tagged
`7823428` at 07:28:37. The release workflow
([run 52473086977](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52473086977)) passed, attached the 11 files and
published the release at 08:36:41. The record of the publication sets the
front-page `README.md` to 2.36.0. In a shallow clone, fetch the history
before `metrics.py`: it counts the corrective commits from it.

2.37.0 was prepared on 2026-12-29 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.36.0 tag,
#637, #640 to #646 and #648 to #653. It is a minor release because it adds
features. The scenario file goes from schema version 44 to 46. No result of
a run changes. It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. Its new pictures
showed two faults that the tests missed (LIVE-1, LBL-1). It is the first
release with the ground link, so the release workflow receives packets from
each installed package (GL-67). The pull request changes that workflow, so
CI built both installers before the merge. The try of the how-to by a
person who is new to Yamcs comes after the release (GL-68).
The release then waited for the correction of form fields that moved by
themselves (FORM-2), so the CHANGELOG heading has the date 2026-12-30.

2.37.0 was published on 2026-12-30 for Linux and Windows. Its release pull
request #654 was merged at 01:20:59 UTC as `50bf473`. CI on that commit
([run 52653744733](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52653744733)) passed at 02:34. The tag
workflow ([run 52664024466](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52664024466)) passed the release check and tagged
`50bf473` at 02:36:17. The release workflow
([run 52664168007](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52664168007)) passed, attached the 11 files and
published the release at 04:25:48. The record of the publication sets the
front-page `README.md` to 2.37.0.

2.38.0 was prepared on 2026-12-30 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.37.0 tag,
#647, #655 to #658 and #660 to #665. It is a minor release because it adds
features. The scenario file goes from schema version 46 to 49. Results
change by rounding only, but for a formation with the continuous control law
(`docs/changes.md`, SRelD K-69). It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. The tries of the
cFS how-to by a person, and of cFS in WSL, come after the release (CFS-77).

2.38.0 was published on 2026-12-30 for Linux and Windows. Its release pull
request #666 was merged at 16:49:38 UTC as `5d2b203`. CI on that commit
([run 52795621487](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52795621487)) passed at 17:55. The tag
workflow ([run 52807576699](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52807576699)) passed the release check and tagged
`5d2b203` at 17:57:47. The release workflow
([run 52807787424](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52807787424)) passed, attached the 11 files and
published the release at 18:58:50. The record of the publication sets the
front-page `README.md` to 2.38.0.

2.39.0 was prepared on 2026-12-31 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.38.0 tag,
#668 to #679. It is a minor release because it adds features. The
scenario file stays at schema version 49. No simulation result changes
(`docs/changes.md`). It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. The pictures are
those of #679, taken from the same app.

2.39.0 was published on 2026-12-31 for Linux and Windows. Its release pull
request #680 was merged at 08:21:55 UTC as `82d169e`. CI on that commit
([run 52930605314](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52930605314)) passed at 09:31. The tag
workflow ([run 52941200555](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52941200555)) passed the release check and tagged
`82d169e` at 09:39:48. The release workflow
([run 52941342713](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52941342713)) passed, attached the 11 files and
published the release at 10:50:59. The record of the publication sets the
front-page `README.md` to 2.39.0.

2.40.0 was prepared on 2027-01-01 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.39.0 tag,
#682 to #687. It is a minor release because it adds features. The
scenario file stays at schema version 49. The results of every scenario
change a little (`docs/changes.md`), and the owner accepted the list before
#683 was merged. It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. The pictures in
`docs/images/` are new, because #686 changed the look.

2.40.0 was published on 2027-01-01 for Linux and Windows. Its release pull
request #688 was merged at 20:10:57 UTC as `5fed5df`. CI on that commit
([run 53193037752](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53193037752)) passed at 21:13. The tag
workflow ([run 53200723428](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53200723428)) passed the release check and tagged
`5fed5df` at 21:17:29. The release workflow
([run 53201031865](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53201031865)) passed, attached the 11 files and
published the release at 22:20:55. The record of the publication sets the
front-page `README.md` to 2.40.0.

2.41.0 was prepared on 2027-01-02 by this checklist, on the release
pull request's branch from `develop`: the work since the 2.40.0 tag,
#690 to #695. It is a minor release because it adds features. The
scenario file stays at schema version 49. Six corrections change results
(`docs/changes.md`, SRelD K-79 to K-83), and the owner accepted them before
#690 was merged. It is for Linux and Windows:
`packaging/releases_without_windows.txt` lists no version. The three
pictures of the flight software in C are new. The other 38 were taken again and
compared with those in `docs/images/`, which are up to date.

2.41.0 was published on 2027-01-02 for Linux and Windows. Its release pull
request #696 was merged at 06:42:53 UTC as `b747d85`. CI on that commit
([run 53261702696](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53261702696)) passed at 07:48. The tag
workflow ([run 53268680644](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53268680644)) passed the release check and tagged
`b747d85` at 07:53:49. The release workflow
([run 53268784866](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/53268784866)) passed at the first attempt, attached the 11 files and
published the release at 08:49:23. The record of the publication sets the
front-page `README.md` to 2.41.0.

<!-- check-writing: on -->

---

**Next:** [Syncing with upstream Basilisk](upstream-sync.md) ·
[Developer guide](README.md)
