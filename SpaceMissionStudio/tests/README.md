# Tests

The tests of SpaceMissionStudio. To prepare your computer for them, see
the [developer guide](../docs/developer/README.md#1-prepare-the-environment).

## Run them

Type these commands in the `SpaceMissionStudio` folder:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_cli.py -q          # one file
QT_QPA_PLATFORM=offscreen python -m pytest tests -q -k lifetime          # the tests with a word in their name
QT_QPA_PLATFORM=offscreen python -m pytest tests -q -n auto              # all tests, on all CPU cores
```

Run the files that test your change first. CI runs all tests on Linux and
Windows for each pull request.

## What is where

| Path | What it holds |
|---|---|
| `test_*.py` | The tests of the engine, the scenario, the command line and the documents. The name tells the subject. |
| [`gui/`](gui/) | The tests of the app's windows. They need no display. |
| [`validation/`](validation/) | Comparisons with reference values from GMAT, IERS, SOFA and other outside programs (`test_external_*.py`; [how the values are made](../compliance/validation/external/README.md)) |
| [`golden/`](golden/) | The stored outputs of each template. A test fails when a result changes. |
| [`data/`](data/) | Input files of the tests |
| `conftest.py` | The shared fixtures, and the markers that skip what your computer cannot run |
| `*_fixtures.py` | Example spacecraft and runs that several tests use |
| `shards.py`, `shard_durations.json` | The split of the tests over the CI computers |

## Rules

- A change in behaviour has a test that fails without the change.
- Each test has a docstring that tells what it checks.
- Do not skip or weaken a test to make CI pass.

The [developer guide](../docs/developer/README.md#2-run-the-tests) has the
markers, the stored outputs, the offline tests and the coverage.

---

**Next:** [Developer guide](../docs/developer/README.md) ·
[Code map](../spacemissionstudio/README.md) ·
[Contributing](../CONTRIBUTING.md)
