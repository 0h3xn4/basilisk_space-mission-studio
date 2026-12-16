## The release guard's steps run against a stand-in gh (2026-12-16)

| Test | Before | After | Why |
|---|---|---|---|
| `test_release_guard.py::test_the_workflow_only_reads_the_repository_and_writes_issues` | the issue step ran on every event but pull requests | it also needs `steps.issues.outputs.on == 'true'` and has `continue-on-error` | GUARD-6: the issue is written only where Issues are on, and never decides the run |
| `test_release_guard.py`, four new tests (`test_with_issues_off_...`, `test_with_issues_on_...`, `test_when_github_cannot_say_...`) | none | the workflow's steps after the check run in bash `-eo pipefail` as GitHub runs them, with `if` and `continue-on-error`, against a stand-in `gh` that answers HTTP 410 under `/issues` when Issues are off | the failure of 2026-12-16 happened in the workflow's shell, which no test ran; they skip on Windows and without `bash` and `jq` |
