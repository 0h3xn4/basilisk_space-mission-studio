# Sun outages

This page tells how the app finds the Sun outages at a ground station.
The page **Comms › Sun outages** lists them, and
`spacemissionstudio sun-outages` does the same.
Code: `analyses/sun_outage.py`. Decisions: SO-1 to SO-6.

The Sun is a strong radio source. When it stands behind the spacecraft,
the ground antenna receives its noise together with the signal. The
carrier to noise ratio (C/N) falls, and a link with a small margin is
lost.

## The two questions

| Look at | What the app does | Use it for |
|---|---|---|
| The run shown | Reads the positions of each spacecraft in the run | The passes of the days that you simulate |
| A geostationary satellite | Holds a satellite over a longitude on the equator, up to ten years ahead | The two outage seasons of a year, near the equinoxes |

Both look from each ground station of the scenario. The spacecraft must
be above the **Minimum elevation** of the station.

## The noise of the Sun

- **The Sun** is a disc of 0.53 deg with one brightness temperature:
  `T = 120000 · 0.5 · f^-0.75` K, with the frequency `f` in GHz. This is
  the quiet Sun for an antenna with one polarisation, for frequencies
  below about 30 GHz. At 4 GHz it is about 21000 K.
- **The width of the beam** at half power comes from the receive gain `G`
  of the station: `70 λ / D`, with `G = 0.6 (π D / λ)²`. The app assumes a
  dish with an aperture efficiency of 60 percent.
- **The rise of the noise temperature** `ΔT` is `T` times the gain over the
  disc of the Sun, `G / 4π`, integrated over its solid angle. The main lobe
  is a Gaussian curve.
- **The loss of C/N** is `10 log10(1 + ΔT / T_sys)` dB, with the system
  noise temperature `T_sys` of the station.

The carrier is that of the **RF link** of the spacecraft. Without one, it
is that of a link of the scenario to the station. Without both, it is
12 GHz.

## What counts as an outage

- **From a loss:** the C/N is lower by at least the loss that you give.
  Give the margin of your link. The app changes the loss into a limit
  angle for each station and shows it below the table.
- **Below an angle:** the angle between the spacecraft and the centre of
  the Sun, as the station sees them, is below the one that you give.
  Deep-space stations plan with such an angle.

An antenna with a wide beam receives little of the Sun. When the loss
never reaches the limit, the app says that there is no outage.

## The geometry

- **The Sun** is from ERFA (`epv00`).
- **The rotation of the Earth** is the one that the run recorded, or else
  the one that the run used. For a geostationary satellite it is the ITRS
  (IAU 2006/2000A).
- **The spacecraft** between two samples of the run comes from the position
  and the velocity of the four nearest samples.
- **The search** first looks each 20 s, or each 10 min for a geostationary
  satellite. It then looks finely at each step in which the two directions
  can come close enough. A spacecraft in a low orbit crosses the beam in
  seconds, and the search does not miss it.

## Checked against

- **Recommendation ITU-R S.1525-1.** With a limit angle of 2 deg, its
  formulas give 10 days in a season and at most 16 min in a day. The app
  gives 11 days and 16.1 min.
- **A search each second** (geostationary) and each 0.25 s (low orbit): the
  same outages, with their times within 1 s and 0.5 s.
- **Recommendation ITU-R BO.1506**, for a dish of 45 cm at 12.5 GHz: the
  app gives a rise of 100 K, and the recommendation 92 K. For a dish of
  60 cm, 177 K and 147 K. For larger dishes the app gives a much larger
  rise than its table, for example 1440 K and 529 K for 1.8 m. Take the
  loss of a large antenna as an upper estimate.

## What it leaves out

- **The active Sun.** Near a solar maximum and in a flare, the Sun is
  several times brighter.
- **The side lobes** of the antenna.
- **The pointing error** of the station's antenna.
- **The inclination and the movement** of a geostationary satellite in its
  box. An inclination of 0.1 deg moves the season by some hours.
- **Other links:** a spacecraft that looks at the Sun, and an uplink.
- **Ground stations on other bodies.**

## Sources

- Recommendation ITU-R S.1525-1, *Impact of interference from the Sun into
  a geostationary-satellite orbit fixed-satellite service link*, 2002.
- Recommendation ITU-R BO.1506, *A methodology to evaluate the impact of
  solar interference on GSO BSS link performance*, 2000.
- The idea is from the event locators of NASA's GMAT. The code is not
  GMAT's.
