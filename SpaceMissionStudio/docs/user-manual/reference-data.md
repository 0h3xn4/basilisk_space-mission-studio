# Manage the reference data, and work offline

See which data files the app uses, and update them. Install them from
disk on a computer without internet, and undo an update.

## What the app needs

| Data | Used for | Comes from | Size |
|---|---|---|---|
| SPICE kernels (leap seconds, planet positions, masses, orientations) | Time, Sun and Moon positions | NAIF | about 116 MB with the next three |
| Gravity fields (GGM03S, GGM2B) | The detailed gravity of Earth and Mars | the Basilisk repository | |
| Gravity fields of the Moon, Venus, Mercury and Jupiter | The detailed gravity of these bodies | in the app (NASA's GMAT and Planetary Data System, NAIF) | about 1.3 MB |
| Magnetic model (WMM2025) | Torque rods, magnetometers around the Earth | the Basilisk repository | |
| Albedo maps (Earth CERES, Mars TES) | Reflected sunlight on the sun sensors | the Basilisk repository | |
| Atmosphere profiles (U.S. Standard Atmosphere 1976, Earth-GRAM 2016 and NRLMSISE-00 nominal profiles) | The tabular atmosphere (`atmosphere_model` "tabular") | the Basilisk repository | |
| Space weather (observed F10.7 and Ap) | Atmospheric density, and so drag | CelesTrak | about 3 MB |
| Solar-activity prediction | Drag after the end of the observed record | NASA MSFC; downloaded with the space weather | small |
| Earth orientation (IERS-based NAIF Earth PCKs) | The measured rotation of the Earth | NAIF | about 36 MB |
| 433 Eros ephemeris and shape model | A run around Eros ([small bodies](small-body-navigation.md)) | NAIF and the Basilisk repository; downloaded when you ask | about 5 MB |
| ITU-R P.676-13, data file Part 1 | The attenuation of the radio link by the gases of the atmosphere, when a project chooses it (`link.atmospheric_loss`) | the ITU; downloaded when you ask | 44 kB |
| Trapped proton maps AP8 and magnetic field IGRF-14 | The protons of **Orbit › Radiation belts** | in the app (NASA, IAGA) | |
| Depth-dose tables of SHIELDOSE-2 | **Orbit › Radiation belts › Dose** | in the app (NIST) | |
| Trapped electron maps AE8 | The electrons of **Orbit › Radiation belts** | NASA's package `radbelt` on PyPI; downloaded when you ask | 29 kB |

A run never downloads data. The space weather is always real data: the
observed record, then the MSFC prediction. The app has no synthetic
profile.

The installers do not include the ITU file: the ITU permits its
reproduction only with permission. They also leave out the files whose
providers do not state that we may pass them on (owner decision Q-02).
These are the gravity fields of Earth and Mars, the albedo maps, the atmosphere profiles,
the space weather and the solar-activity prediction. Download them once,
on the first start. A run that needs one of them before then stops and
tells you how to get it.

## Check what you have

1. Click **Tools › Reference Data...**.
   You should see the **Reference data** window.

   | Other ways to open it |
   |---|
   | **Settings › Reference data › Reference Data...** |
   | **Tools › Check reference data**, or **Check reference data** in the **Run** area |
   | The reference data entry of the status bar (**View › Status bar: all details** shows it always) |

2. Read the status of each file:

   | Status | Meaning |
   |---|---|
   | **Present** | The file is installed |
   | **Missing** | The file is not installed, or the app cannot read it |
   | **Out of date** | The data of the file end too long ago. Download a newer file |
   | **Not downloaded** | An optional file that the app gets only when you ask: the Eros files, the ITU-R P.676-13 file and the electron maps |

A **Not downloaded** file is not a problem. Nothing needs it until a
scenario runs around Eros, or a project sets
`link.atmospheric_loss: itu_r_p676`. Put the pointer on its status to see
what it is for.

The window also gives the dates that each file covers, where it came
from and its SHA-256.

From the command line:

```bash
spacemissionstudio kernels-status        # downloads each missing support file, then lists them
spacemissionstudio earth-orientation     # lists the Earth orientation files
spacemissionstudio spaceweather-resolve scenario.json   # which space-weather data a run uses
```

In the app, **Scenario › Environment** shows the space-weather file that
the run will read. It is under the space-weather fields: the file and
its days, the data file and its days, and the MSFC prediction. **Tools ›
Space-weather file of the run** opens it. It changes when you change the
source, a file, the solar activity, the duration or the epoch.

## Update

Each time that the app starts, **Home** shows the card
**Fetch or update reference data?**. It offers the support data, the
latest CelesTrak space weather and the Earth orientation files.

1. Tick the data that you want.
2. Click **Fetch now**, or **Not now** to download nothing.

At any time, use the **Reference data** window:

1. Click **Download...**.
2. Choose one of the six downloads:

   | Download | What it gets |
   |---|---|
   | **Support data** | SPICE kernels, gravity fields, magnetic model, albedo maps |
   | **Space weather** | Observed F10.7 and Ap, and the 45-day forecast |
   | **Earth orientation** | The IERS-based NAIF Earth PCKs |
   | **Small bodies** | 433 Eros: the ephemeris and the shape model |
   | **Planetary ephemeris DE440** | JPL's DE440 (`de440.bsp`, 114 MiB), for runs with **Ephemeris** DE440 |
   | **Gaseous attenuation** | ITU-R P.676-13, data file Part 1 |
   | **Trapped electron maps** | NASA AE8 MIN and AE8 MAX. The question also shows their licence |

   The app asks first. It names the source, the files and their size.
   The default answer is **No**.
3. Click **Yes**.
   After the download, the app tells what changed.

| On the command line | Downloads |
|---|---|
| `spacemissionstudio kernels-status` | The support data |
| `spacemissionstudio earth-orientation --fetch` | The Earth orientation files |
| `spacemissionstudio small-bodies --fetch` | The Eros files |
| `spacemissionstudio ephemeris --fetch` | The planetary ephemeris DE440 |
| `spacemissionstudio gaseous-attenuation --fetch` | The ITU-R P.676-13 Part 1 file |
| `spacemissionstudio radiation-maps --fetch` | The electron maps AE8, after you accept their licence |
| `spacemissionstudio spaceweather-download` | The CelesTrak space weather |

The app installs the ITU file only if it is the ITU's file, byte for
byte. Its size and SHA-256 are in the code. The same is true of the
electron maps, the Eros ephemeris and DE440 (NAIF's files).

To let the downloads through a firewall, allow these hosts:

- `naif.jpl.nasa.gov`, `raw.githubusercontent.com`, `celestrak.org` and
  `www.itu.int`;
- `www.nasa.gov`, for the solar-activity prediction;
- `files.pythonhosted.org`, for the electron maps and the install;
- `pypi.org`, for the install.

**Settings › Network** lists each host with its purpose.

## Work offline

1. On a computer with internet, install the app and get the data
   (above).
2. Copy the files that you need, for example from
   `~/.cache/SpaceMissionStudio/earth_orientation/`, or a CelesTrak
   `SW-All.csv`.
3. On the offline computer, open the **Reference data** window.
4. Click **Import file...** and choose the kind of file. The kinds are
   space weather, Earth orientation, the Eros ephemeris, DE440, ITU-R
   P.676-13 Part 1 and the trapped electron maps.
5. Choose the file.
6. For the support data (SPICE kernels, gravity, magnetic model, albedo
   maps, atmosphere profiles), copy the folder of Basilisk's own cache.
   `spacemissionstudio kernels-status` prints where it is.

On the command line, step 4 is one of these:
`spacemissionstudio earth-orientation --import FILE.bpc`,
`spacemissionstudio small-bodies --import FILE`,
`spacemissionstudio ephemeris --import de440.bsp`,
`spacemissionstudio gaseous-attenuation --import FILE.txt` or
`spacemissionstudio radiation-maps --import ae8min.asc ae8max.asc`.

Without Earth orientation files, a run uses a simpler model of the
Earth's rotation, and tells you so. Without the support data, the run
stops and names the missing file.

To stop all downloads, tick **Work offline: no downloads** in
**Settings › Network** ([Network use and offline mode](../reference/network.md)).

## Undo an update

1. In the **Reference data** window, click **Roll back...**.
2. Choose **Space weather** or **Earth orientation**.
   The app puts back the version that the last download or import
   replaced.

On the command line: `spacemissionstudio earth-orientation --rollback`.

## Where the files are

| What | Where |
|---|---|
| Support data | With the `.deb` or the setup program: in the install folder (`.../site-packages/supportData/`). Else in Basilisk's cache, for example `~/.cache/bsk_support_data/` |
| Space-weather downloads | `~/.cache/SpaceMissionStudio/spaceweather/` |
| Earth orientation | Downloads and imports: `~/.cache/SpaceMissionStudio/earth_orientation/`, used first. The installers also put a copy in the install folder, as new as the installer |
| ITU-R P.676-13 Part 1 | Downloads and imports: `~/.cache/SpaceMissionStudio/itu_p676/`. The installers do not include it. Get it with **Download...** or `gaseous-attenuation --fetch` |
| Trapped electron maps AE8 | Downloads and imports: `~/.cache/SpaceMissionStudio/ae8/`. The installers do not include them, because their licence does not permit it |
| Eros ephemeris | `~/.cache/SpaceMissionStudio/small_bodies/`. The shape model goes in Basilisk's cache, with the support data |
| Planetary ephemeris DE440 | `~/.cache/SpaceMissionStudio/ephemerides/`. The installers do not include it. DE430 comes with the support data |

**More detail:** User Manual chapter 2,
[Fetch or update the reference data](../../USER_MANUAL.md#fetch-or-update-the-reference-data).

---

**Next:** [Troubleshooting](../troubleshooting.md) ·
[FAQ](../faq.md)
