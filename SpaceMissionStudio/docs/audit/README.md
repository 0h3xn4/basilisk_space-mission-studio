# Audits

| Folder | Audit | State |
|---|---|---|
| [`2026-10/`](2026-10/AUDIT.md) | Pre-release audit at `f2f0ce140` (2026-10-12) | Superseded, kept as a record. It used to be `SpaceMissionStudio/AUDIT.md`. |
| [`2026-12/`](2026-12/AUDIT.md) | The December 2026 audit: 81 findings from five areas (simulation, GUI, code quality, build and documentation, human factors), fixed in pull requests that name its finding IDs. Released in 2.26.0: 79 findings fixed in full and 2 in part | Current |
| [`2026-12/visual-sweep.md`](2026-12/visual-sweep.md) | Visual sweep of the whole GUI after 2.27.0 (2026-12-16): 17 findings (VS-01 to VS-17) from about 2,300 screenshots, fixed in one pull request | Current |

An audit's file and line references are from the commit it names; they are
not updated as the code changes. A fix records the finding ID in its pull
request, `CHANGELOG.md` and, where a decision was made, `docs/DECISIONS.md`.
