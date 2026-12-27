# Contributing to SpaceMissionStudio

This page tells how to propose a change and get a pull request merged. It is for SpaceMissionStudio, the tool in this folder.
Basilisk's own guide is the repository root's
[`CONTRIBUTING.md`](../CONTRIBUTING.md).

## Where to start

| You want to | Do this |
|---|---|
| Report a problem | Read [Troubleshooting](docs/troubleshooting.md) first. Then [use the form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose). If you know the fix, you can propose it as a change (below). |
| Report a wrong number, suggest an idea or get help with a mission | [Use the form](https://github.com/0h3xn4/basilisk_space-mission-studio/issues/new/choose) |
| Report a security problem | Use the private report of the [security policy](../SECURITY.md) |
| Correct a document | Click the pencil on the page on GitHub, and propose the change. You need no development environment. End the commit message with your `Signed-off-by:` line ([Sign-off](#sign-off)). |
| Change the code | Follow the steps below. The [code map](spacemissionstudio/README.md) tells which folder holds what. |
| See what is planned | [`BACKLOG.md`](BACKLOG.md) |
| Ask about Basilisk itself | [Basilisk's discussions](https://github.com/AVSLab/basilisk/discussions) |

## Propose a change, step by step

1. Prepare a development environment and run the tests:
   [Developer guide](docs/developer/README.md).
2. Make a branch from `develop` (the default branch).
3. Make one logical change in each commit.
4. Start a code commit with the requirement that it addresses (for
   example `SRS-F-19: ...`). Start a documentation commit with `docs:`.
5. Sign off each commit with `git commit -s` (see [Sign-off](#sign-off)).
6. Before you push, run the checks of CI:

   ```bash
   python -m ruff check spacemissionstudio tests scripts compliance/tools
   QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto
   for t in build_icd_schema build_sdd_components build_test_specs check_drds; do
     python compliance/tools/$t.py
   done
   git diff --exit-code -- compliance/docs ':!compliance/docs/SUITP_test_cases.md' \
     ':!compliance/docs/SVS_test_cases.md' ':!compliance/docs/SDD_components.md'
   python packaging/records.py check
   ```

   Do not commit the changes of `SUITP_test_cases.md`,
   `SVS_test_cases.md` and `SDD_components.md`: the release refreshes
   them (decision REC-4). `git checkout -- compliance/docs` drops them.

7. Run `pre-commit run --files <changed files>` from the repository
   root. CI runs the same hooks on the changed files.
8. Run `python scripts/sync_help.py` after a change to `USER_MANUAL.md`.
9. Run `python scripts/build_field_help.py` after a change to the comment
   of a scenario field.
   Run `python scripts/build_field_usage.py` after a change to a field
   entry of the build journal.
10. Open a pull request into `develop` with the
    [pull request template](../.github/pull_request_template.md).

## Sign-off

Each commit that changes `SpaceMissionStudio/` ends with a
`Signed-off-by:` line with the e-mail address of its author. The command
`git commit -s` writes this line. With it you make the statement of the
[Developer's Certificate of Origin 1.1](https://github.com/torvalds/linux/blob/master/Documentation/process/submitting-patches.rst).

The workflow `spacemissionstudio-signoff.yml` checks the commits of a pull
request from a fork (`scripts/check_signoff.py`). It does not check the
branches of this repository.

## What a change needs

- **Tests.** New behaviour has a test, and each test has a docstring.
  Do not skip, disable or remove a test to make CI green.
- **Units.** Each physical number in code has a unit comment, for
  example `1.2  # [s]` (see the repository's [`AGENTS.md`](../AGENTS.md)).
- **The licence.** SpaceMissionStudio has the EUPL-1.2 licence
  ([`LICENSE`](LICENSE)). We accept contributions under the EUPL-1.2.
  Each new source file starts with the licence header of
  `spacemissionstudio/legal.py`: the licensor, "Licensed under the EUPL",
  and `SPDX-License-Identifier: EUPL-1.2`, with no copyright notice.
  `tests/test_legal.py` checks it. Code from Basilisk keeps Basilisk's
  ISC notice.
- **No changes to Basilisk.** Do not edit `../src`, patch it, or
  monkey-patch its internals. Work around a limit of Basilisk in the
  tool's own code, and document it.
- **Real data only.** No synthetic space weather and no made-up
  reference data.
- **No silent network access.** A download asks first.
- **Documentation.** A change that a user can see updates the
  [User Manual](USER_MANUAL.md) or the
  [how-to pages](docs/user-manual/README.md). It also adds a CHANGELOG entry
  as a new file in [`changes/changelog/`](changes/README.md), not in
  `CHANGELOG.md` itself: the release moves it there.
- **Records as new files.** Decisions and test changes are new files in
  `changes/decisions/` and `changes/test-changes/` in the same way
  ([`changes/README.md`](changes/README.md)), so that two pull requests
  do not conflict.
  Write the text by the [writing style](docs/developer/writing-style.md).
  The command `python scripts/check_writing.py <file>` checks a page.
  A larger change also gets a [`HISTORY.md`](HISTORY.md) entry: what we
  found, why, what changed, and how we verified it.
- **Compliance records.** When the change touches a requirement, update
  the related documents in [`compliance/`](compliance/README.md).

## Code of conduct

The [code of conduct](../CODE_OF_CONDUCT.md) of the repository applies.

---

**Next:** [Developer guide](docs/developer/README.md) ·
[Architecture](docs/developer/architecture.md) ·
[Documentation index](docs/README.md)
