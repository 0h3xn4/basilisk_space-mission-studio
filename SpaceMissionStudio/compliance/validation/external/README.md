# The reference programs of the external validation

This folder makes the results that SpaceMissionStudio is compared with.
The page for readers is
[Validation against other programs](../../../docs/validation.md).

The makers of these programs did not check or approve SpaceMissionStudio.
The [disclaimer](../../../docs/disclaimer.md) applies.

## What is where

| File | What it does |
|---|---|
| `../../../tests/validation/external_cases.py` | The inputs of each case, as plain numbers |
| `*_refs.py` in this folder | Gives the inputs to an outside program and stores its results |
| `reference_file.py` | The format of a stored result |
| `../../../tests/data/validation/external/` | The stored results, each with its program, version, date and inputs |
| `../../../tests/validation/test_external_*.py` | Runs SpaceMissionStudio with the same inputs and measures the difference |
| `registry.py` | The answer for each setting that no comparison uses, and the tests with published values |
| `catalogue.py` | The names of the cases, the programs with their licences, the features and the faults |
| `results.json` | The measured differences, and the settings that the comparisons used |
| `../../tools/build_validation_report.py` | Makes the two pages from all of these |

## Run the comparisons

You need only the app's own environment, because the results of the other
programs are stored.

```bash
cd SpaceMissionStudio
python -m pytest tests/validation
```

## Make the pages again

```bash
rm -f /tmp/results.jsonl
PYTHONPATH=compliance/tools SMS_VALIDATION_RESULTS=/tmp/results.jsonl \
  python -m pytest -p validation_recorder tests/validation \
  $(python compliance/tools/build_validation_report.py --tests)
python compliance/tools/build_validation_report.py /tmp/results.jsonl
```

After a change of the texts alone, the last command without the file is
enough. `tests/test_validation_report.py` fails if a page is out of date, or
if a new setting has no answer.

## Install the outside programs

They are needed only to make their results again. None of them is in this
repository or in the app. Each has its own licence, and the page names it.

| Programs | How to get them |
|---|---|
| GMAT R2026a | `gmat-ubuntu-x64-R2026a.tar.gz` from [SourceForge](https://sourceforge.net/projects/gmat/). Its SHA-256 is in `../../phase3_log.md` |
| The Python packages | The command below, in an environment of their own with Python 3.12 |
| CalculiX 2.24, ngspice 41, R 4.6.2 | `micromamba create -n fe -c conda-forge calculix=2.24 ngspice=41 r-base=4.6.2` |
| Tudat 1.1.0 | `micromamba create -n tudat -c conda-forge -c tudat-team tudatpy=1.1.0` |

```bash
pip install orekit-jpype==13.1.9.1 jdk4py==25.0.5.1 pin==4.1.0 mujoco==4.2.0 tatc==3.13.0 \
  control==0.10.2 itur==0.5.1 ppigrf==2.2.0 pymsis==0.13.0 spacepy==0.8.0 pyviewfactor==1.1.1 \
  vtk==9.7.3 pyvista==0.49.3 oem==1.0.1 space_packet_parser==6.2.0 sgp4==2.27 \
  polyhedral_gravity==3.4.1 spiceypy==8.5.0 scipy==1.18.1 numpy==2.5.5
```

Orekit reads its data from a folder. GMAT brings most of the files:

| File for Orekit | From |
|---|---|
| `tai-utc.dat` | GMAT, `data/time` |
| `eop/eopc04.62` | GMAT, `data/planetary_coeff/eopc04_08.62-now` |
| `de/lnxp1800.424` | GMAT, `data/planetary_ephem/de/leDE18002100.424` |
| `atm/SW-All.txt` | The app's space weather file, from CelesTrak |
| `atm/SpaceWeather-All-v1.2.txt` | GMAT, `data/atmosphere/earth` |
| `WMM2025.COF` | NOAA's file of the World Magnetic Model |

## Make a result again

Each script tells its own options with `--help`. For example:

```bash
python compliance/validation/external/gmat_refs.py --gmat /path/to/GMAT/R2026a/bin --only eclipses
python compliance/validation/external/orekit_refs.py --data /path/to/orekit-data --only station
```

## Add a comparison

1. Add the inputs to `external_cases.py`.
2. Add a function to the script of the outside program, and run it.
3. Write the test. Set its limit from what the two programs should differ
   by, before you look at the result.
4. Add the case to `catalogue.py`, then make the pages again.
5. If the setting was in `registry.py`, take it out there.

A comparison with Basilisk does not count, because the app runs on it.
