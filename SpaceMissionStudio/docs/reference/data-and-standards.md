# Data, standards and the offline policy

This page tells:

- the Basilisk version that the app is qualified against;
- the standards of its orbit files and its Earth model;
- the sources of its reference data;
- when it uses the network.

## Contents

- [Qualified Basilisk version](#qualified-basilisk-version)
- [Installing Basilisk: wheel or source](#installing-basilisk-wheel-or-source)
- [CCSDS orbit data messages](#ccsds-orbit-data-messages)
- [IDM-CIC models](#idm-cic-models)
- [Earth orientation](#earth-orientation)
- [Space weather](#space-weather)
- [The offline policy](#the-offline-policy)

## Qualified Basilisk version

SpaceMissionStudio is verified against **Basilisk 2.13.0**
(`spacemissionstudio.dependencies.QUALIFIED_BASILISK_VERSION`; ECSS
compliance decision D5). The two installers (the `.deb` and the Windows
setup program) contain `bsk[all]==2.13.0`.

The app also runs with another Basilisk version. Then the status bar of
the GUI and `spacemissionstudio run` tell you so. The `provenance.json`
of each run records these items:

- the Basilisk version, and whether it is the qualified one;
- the versions of the other dependencies;
- a SHA-256 of the scenario;
- a SHA-256 of each reference data file that the run used. These are
  the SPICE kernels, gravity field, magnetic model, atmosphere table,
  space weather, Earth orientation, small-body and ITU files.

The Basilisk sources in this repository (the root `src/`, at present
2.13.0b0) are not the qualified version. The app does not use them.

## Installing Basilisk: wheel or source

A build of Basilisk from source is fragile in an automatic, CI or
sandboxed environment. Thus the default installation uses a prebuilt
wheel, and a build from source is an option for developers only.

| Installation | Where Basilisk comes from |
|---|---|
| The installers (the `.deb`, the Windows setup program) | They contain `bsk[all]==2.13.0`. The Windows one is compiled from the same source release with GCC. |
| [Getting started](../getting-started.md), from source | Basilisk's prebuilt wheels on PyPI (`pip install "bsk[all]"`) |
| `packaging/install.sh --basilisk-wheel` (Linux) | The Basilisk that you name: a specific older release for reproducibility, a wheel that you built with your own modules, or a wheel file on disk for an offline installation |

`--basilisk-wheel` accepts each value that `pip install` accepts: a
path, a URL or a requirement such as `"bsk[all]==2.13.0"`. It is not
only for a `.whl` file. Without `--basilisk-wheel`, the install scripts
install SpaceMissionStudio without Basilisk. Then a run needs a Basilisk
that you install in the same environment.
[`packaging/README.md`](../../packaging/README.md) tells what was run
where. [`HISTORY.md`](../../HISTORY.md) has the reasons for this
choice.

## CCSDS orbit data messages

SpaceMissionStudio reads, validates and writes CCSDS 502.0-B-3 (April
2023) Orbit Parameter, Mean-Elements and Ephemeris Messages in KVN
(`spacemissionstudio/engine/ccsds_odm.py`). It does not support the OCM
and the XML form.

* `spacemissionstudio ccsds-validate FILE...` checks files against the
  standard. Each breach of a "shall" is an error, and each breach of a
  "should" is a warning. Each has its clause.
* `spacemissionstudio run SCENARIO --oem` also writes the ephemeris of
  each spacecraft as an OEM (EME2000, UTC; `--oem-stride N` thins it).
* `spacemissionstudio ccsds-export SCENARIO --out DIR` writes the
  initial state of each spacecraft as an OPM (with osculating elements
  and GM for Earth). For a TLE spacecraft, it writes the elements as an
  OMM.
* `spacemissionstudio ccsds-import FILE SCENARIO --spacecraft NAME` sets
  the orbit of a spacecraft from an OPM or from a TLE-based OMM. An OPM
  can be in EME2000, ICRF or GCRF, and in UTC, TAI, TT or TDB.
  `--set-epoch` moves the scenario epoch to the epoch of the OPM. An OMM
  becomes the TLE that it represents.

The app uses the same module (`spacemissionstudio/ccsds_files.py`).
Thus the app and the command line write the same bytes:

| Task | In the app |
|---|---|
| Import an orbit | **Import CCSDS OPM/OMM...** on the **Orbit** page of a spacecraft |
| Export the starting orbits | **File › Export orbits as CCSDS...** |
| Check a file | **Tools › Check a CCSDS file...** |
| Export the ephemeris of a run | **Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...** |

The command palette (`Ctrl+K`) also has each of these commands.
[`compliance/ics_ccsds_502.csv`](../../compliance/ics_ccsds_502.csv) is
the Implementation Conformance Statement (Annex A) for the three
messages.

How to use them: [Orbit files](../user-manual/orbit-files.md).

## IDM-CIC models

SpaceMissionStudio reads IDM-CIC model files (`.idm`, IDM-CIC is © CNES)
of model versions 3.4 and 3.5 with its own reader:

- The reader is written from the published description of the format,
  and checked against example models.
- It reads other versions with a note.
- It reads only the `model.xml` of the archive. It does not run or
  download CNES software, and it does not write `.idm` files.
- SpaceMissionStudio is not affiliated with or endorsed by CNES.

From the model, the reader takes the elements, configurations, shapes
and masses. For the sensors, actuators and power budget, it takes the
equipment's names, its power in each system mode and a team's
properties. Section 14 of the
[design note](../developer/idm-cic-integration.md) gives the conventions
that it uses (rotation order, shape origins) and what it leaves out.

How to use them: [Import a spacecraft from IDM-CIC](../user-manual/idm-cic.md).

## Earth orientation

| Earth orientation files | The Earth-fixed frame of a run |
|---|---|
| Installed (NAIF's IERS-based Earth PCKs) | **ITRF93** (precession, nutation with IERS corrections, UT1, polar motion) |
| Not installed | SPICE's `IAU_EARTH` rotation model: about 1.5 mrad (roughly 10 km at the surface) from ITRF93 in 2026. Each Earth run tells you so |

The files are about 36 MB, from naif.jpl.nasa.gov. They come in these
ways:

- The installers include them.
- The reference-data card on **Home** downloads them when you agree.
- `spacemissionstudio earth-orientation --fetch` downloads them.
- `--import FILE` installs them from disk. `--rollback` restores the
  previous set.

After the last measured data of the files plus about ten weeks, the
orientation is NAIF's long-term prediction. Explain
(**Scenario › Overview**) tells you so.

## Space weather

`engine.spaceweather.resolve()` is the function that a run calls. It
does not use the network. Space weather is real data only. `source` has
two values:

| `source` | The data |
|---|---|
| `"bundled"` (the default) | CelesTrak's SW-All file that the reference-data card on **Home**, **Download...** or `spaceweather-download` got. A source checkout also has a copy in `spacemissionstudio/data/spaceweather/` |
| `"local_file"` | Your own CelesTrak file |

The file (<https://celestrak.org/SpaceData/>) holds the observed daily
F10.7 and Ap from 1957-10-01, and CelesTrak's 45-day forecast. The
packages do not carry it, because its licence does not clearly permit
redistribution (audit 2026-12 Q-02). On the first start, the app asks
to download it. The copy in a source checkout is from 2026-11-19.

After that, solar activity comes from NASA MSFC's December 2026
prediction, as ESA's AD10 guideline (EOP-FM/2024-07-177, Sec. 5.9)
specifies. The prediction gives F10.7 and Ap at the 95th, 50th and 5th
percentiles, from 2026-06 to 2041-10. After 2041-10, the last 132
months repeat. The packages do not carry it either: the space-weather
download also gets the newest issue from NASA's page.

"Solar activity" selects the column:

| Level | Percentile | Use |
|---|---|---|
| Nominal (the default) | 50th | The end of life |
| Conservative | 95th | The operations budgets, as AD10 asks |
| Low | 5th | |

For the months before the first month of MSFC, a run uses NOAA's
monthly F10.7, with Ap at the observed mean (12.8). The warnings of a
run tell which data it used.

An older scenario file with the `"synthetic"` profile opens with
`"bundled"`. An older file with the "conservative" margin (a constant
percentile of the observed record) opens with the 95th percentile
(schema v4).

## The offline policy

SpaceMissionStudio makes **no network calls implicitly**. It downloads
nothing without your request, and a run never downloads. The network is
used only in these places, and you start each one:

| Where | What it fetches | How it asks |
|---|---|---|
| A source installation | Basilisk and the Python packages (PyPI). The install scripts then download the support data and the Earth orientation files once. The installers contain most of the data. The data whose licence does not clearly permit redistribution (the space weather, two gravity fields, the albedo maps and the atmosphere tables) comes from the start-up card | You run `pip` or the install script |
| The **Fetch or update reference data?** card on Home at each GUI start (`gui.startup_fetch_dialog.ReferenceDataCard`) | Support data, CelesTrak space weather, Earth orientation files: what you tick | Shown every time; **Not now** touches no network; no "don't ask again" |
| **Download...** in the **Reference data** window (**Settings › Reference data**, or the status bar) | Support data, space weather, Earth orientation, small bodies (433 Eros), gaseous attenuation (ITU-R P.676-13 Part 1) or the trapped electron maps (NASA AE8) | Names the source, the files and the size, and the licence of the electron maps; default No |
| Commands you type | `kernels-status` (missing support data), `earth-orientation --fetch`, `small-bodies --fetch`, `gaseous-attenuation --fetch`, `radiation-maps --fetch`, `spaceweather-download` | Running the command is the request. `radiation-maps --fetch` also shows the licence and asks |

The app keeps each downloaded file on the computer. You can also install
each file from disk:

- **Import file...** in the **Reference data** window;
- `earth-orientation --import`;
- `small-bodies --import`;
- `gaseous-attenuation --import`;
- `radiation-maps --import`.

Thus a computer can stay offline for good.
[`packaging/README.md`](../../packaging/README.md) tells what the
installers do. In CI, `tests/test_offline.py` runs with all network
access blocked.

Offline mode stops all downloads. You can set it for yourself, or an
administrator's policy file sets it for all users of a computer. A guard
on all Python code and a filter on the web views enforce the rules
above. The app logs each network use. See
[Network use, offline mode and telemetry](network.md).

---

**Next:** [Reference data](../user-manual/reference-data.md) ·
[Known limitations](limitations.md) ·
[Documentation index](../README.md)
