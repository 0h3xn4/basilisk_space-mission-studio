# Trapped radiation belts

The Earth's magnetic field holds protons and electrons in two belts, the
Van Allen belts. This page tells how the app finds the flux of these
particles along the orbit of a run. The app shows it on **Orbit ›
Radiation belts**. `spacemissionstudio radiation-belts` prints it. Code:
`engine/radiation_belts.py`, `engine/magnetic_shell.py` and
`analyses/trapped_radiation.py`. Decisions: RAD-1 to RAD-9.

The analysis reads the positions of a finished run. It changes nothing in
the run and nothing in the scenario. It is for the Earth only.

## The maps

| Map | Particles | Solar activity | Energies [MeV] | Magnetic field of the map | In the app |
|---|---|---|---|---|---|
| AP8 MIN | Protons | Minimum | 0.1 to 400 | 1960 | Yes |
| AP8 MAX | Protons | Maximum | 0.1 to 400 | 1970 | Yes |
| AE8 MIN | Electrons | Minimum | 0.04 to 7 | 1960 | After your download |
| AE8 MAX | Electrons | Maximum | 0.04 to 7 | 1960 | After your download |

AP8 is from Sawyer and Vette, 1976 (NSSDC/WDC-A-R&S 76-06). The app has
the data of NASA's archive tape. AE8 is from Vette, 1991 (NSSDC/WDC-A-R&S
91-24).

**The electron maps are not in the app.** NASA's public archive does not
have them. NASA's own package `radbelt` has them, but its licence (NOSA
1.3) does not let the app contain them. You can download the two files:

- on the page, click **Get electron maps...**;
- or run `spacemissionstudio radiation-maps --fetch`.

The app first shows the source and the licence, and asks. It downloads
only the two data files, and no code. It accepts them only with the
SHA-256 that it knows. Without them the protons still work, and the page,
the command and the record say that the electrons are missing.

## The method

A map gives the flux of the particles above an energy, from all
directions. It gives it at two magnetic coordinates, `B/B0` and `L`. The
app finds them for each position of the run:

1. **The magnetic field.** `B` comes from the International Geomagnetic
   Reference Field IGRF-14, to degree 10, at the year of the map.
2. **The shell `L`.** The app follows the field line from the position, to the
   other point where the field is as strong. It uses Runge-Kutta 4 with
   steps of 0.04 Earth radii. This gives the integral invariant `I` of McIlwain:

       I = integral sqrt(1 - B(s) / B) ds

   The fit of Hilton (1971) gives `L`, with the dipole moment `M`:

       X = I^3 B / M
       L^3 B / M = 1 + 1.35047 X^(1/3) + 0.465380 X^(2/3) + 0.0475455 X

3. **The field at the equator** of the shell is `B0 = M / L^3`. In the
   field of the map, `M` is 0.311653 gauss, the value that the maps were
   made with.
4. **The flux.** The app reads the map as NASA's routines TRARA1 and
   TRARA2 do. The logarithm of the flux is linear between two energies.
   Between two shells, the app interpolates along rays. A flux below 1
   particle/(cm² s) is 0.

A field line that goes beyond 16 Earth radii has no flux.

## The choices

| Choice | Values | Default | Why |
|---|---|---|---|
| **Solar activity** | Worst case, solar minimum, solar maximum | Worst case | It takes the map with more flux: AP8 MIN for protons, AE8 MAX for electrons |
| **Magnetic field** | The maps' own, the run's date | The maps' own | See below |

**The maps' own field gives the right flux in a low orbit.** The Earth's
field is weaker now than in 1960. In the field of today, the maps put
their belts lower. But the atmosphere stops the real particles there, and
the maps do not know this. In a 500 km orbit, the field of 2030 gives 3.4
times too many protons above 10 MeV. ECSS-E-ST-10-04C also tells you to
use the field of the map.

**The price is the place of the South Atlantic Anomaly.** The map shows it
where it was in 1960 or 1970. It moves west by about 0.3° each year. To
see where it is now, choose **The run's date**, and use only the place.

## The results

For each energy of the map:

| Result | Unit | What it is |
|---|---|---|
| Mean flux | 1/(cm² s) | The average over the time of the run |
| Peak flux | 1/(cm² s) | The largest value of a sample |
| Time with flux | % | The part of the run with a flux of 1 or more |
| Fluence of the run | 1/cm² | The mean flux multiplied by the time of the run |
| Fluence of a year | 1/cm² | The mean flux multiplied by 365.25 days |

The world map gives the flux at the mean altitude of the run, on a grid
of 5°. The notes under the table tell you when a result needs care:

- **A run shorter than a day.** An orbit meets all the longitudes in
  about a day. Fly at least one day for the means and the yearly fluence.
- **An output interval that is too long.** More than 9° around the Earth
  between two samples can miss a pass through a belt's edge.

A run with more than 8000 samples is thinned. The app takes one sample
from each of 8000 equal groups, and each stands for the time of its
group.

## Checks

| Check | Result |
|---|---|
| The flux against a direct transcription of TRARA1 and TRARA2 | No difference in 120,000 points of AP8 |
| The two AP8 maps against those in NASA's package `radbelt` | The same, value for value |
| The field code against NOAA's test values of the World Magnetic Model 2025 | 0.01 nT |
| `L` in a dipole field, where it is known | 0.1 % |
| The worked example in the documentation of `radbelt` (protons above 20 MeV over the South Atlantic at 500 km), with the `B0` of that package | 0.3 % to 1.2 % |
| The same example, with the `B0` of the app | 10 % lower |

**The 10 % comes from the definition of `B0`.** The app uses `M / L^3`, as
TRARA1 in NASA's archive does. NASA's package `radbelt` uses the smallest field on the real field
line. In a dipole field, the two are the same. In the real field at that
point, they differ by 0.9 %, and the flux changes very fast with `B/B0`.
With the `B0` of the package, the app gives the result of the package.

The epoch, the degree of the field, the step of the trace and the energy
unit do not explain the difference.

At other points of the South Atlantic Anomaly at 500 km, the app gives 2 %
to 15 % less than with the `B0` of the package. At 1500 km, the two agree
to 2 %. This is small beside the accuracy of the maps.

The tests are `tests/test_radiation_belts.py`,
`tests/test_magnetic_shell.py` and `tests/test_trapped_radiation.py`.

## Not covered

- **Dose.** The app gives flux and fluence, not dose. Dose needs the
  shielding of the spacecraft and a transport model, for example
  SHIELDOSE-2 in SPENVIS.
- **An accuracy better than about a factor of 2.** The maps are averages
  of measurements from 1958 to 1978. At the edges of the belts and in
  low orbits, the error can be larger.
- **Magnetic storms, solar particles and cosmic rays.**
- **The change of the flux through the solar cycle.** There is one map
  for the minimum and one for the maximum.
- **The direction of the particles.** Low-orbit protons come more from
  the west than from the east. The maps give one value for all
  directions.
- **Other planets.**
