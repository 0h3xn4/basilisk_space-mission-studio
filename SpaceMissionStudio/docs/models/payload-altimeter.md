# Payload: radar or laser altimeter

The altimeter is a kind of payload of the scenario's `payloads` section. It
measures the height of the sea, the ice or the ground below the spacecraft.
It sends radar or laser pulses and measures how long they take. This page
tells how the app computes the error of the height and the ground track.

Code: `payloads/altimeter.py`. Decisions: PAY-21 to PAY-23. Template 55 has
one. [Payloads](payloads.md) has what all kinds of payload share.

## Contents

- [Radar or laser](#radar-or-laser)
- [The radar altimeter](#the-radar-altimeter)
- [The laser altimeter](#the-laser-altimeter)
- [The error of the height](#the-error-of-the-height)
- [The ground track](#the-ground-track)
- [Along a run](#along-a-run)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## Radar or laser

| | Radar | Laser |
|---|---|---|
| It is for | the sea, by day and night, through clouds | ice, land and trees, without clouds |
| The place that one pulse measures | some kilometres wide | some metres wide |
| It must point | at nadir, within half of its beam | to a known place |

**Add** has an entry for each. The defaults of the radar are those of
Poseidon-3B on Jason-3. Those of the laser are close to a strong beam of
ATLAS on ICESat-2.

## The radar altimeter

A pulse of the bandwidth `B` is `1/B` long after the compression. The waves
of the sea make the front of the echo longer:

    t = √( (1/B)² + (2.355 · SWH/4 · 2/c)² )

The first echo comes from the nearest place. The part of the sea that makes
the front of the echo is a disc with the diameter:

    d = 2 √( c t h / (1 + h/R) )

When the beam is narrower than this disc, its width counts. The beam is
`70 deg · λ/D` wide.

One pulse has an error of `c t / 2`. With `N` pulses for each height:

    σ = (c t / 2) (1 + 1/SNR) / √N

The signal over the noise is that of the radar equation, for the disc of
the length `1/B`:

    SNR = P τ G² λ² σ0 A / ((4π)³ h⁴ k 290 K · F L)
    A = π c h / (B (1 + h/R))

A radar that looks `ξ` off nadir loses `24 (ξ/θ)²` dB of this echo, with the
beam `θ`.

| Symbol | Unit | Meaning |
|---|---|---|
| `SWH` | m | The significant wave height. The heights of the sea have a standard deviation of a quarter of it. |
| `h`, `R` | m | The altitude, and the radius of the Earth. |
| `c`, `λ` | m/s, m | The speed of light, and the wavelength. |
| `P`, `τ` | W, s | The peak power, and the length of a pulse as it is sent. |
| `G`, `D` | -, m | The gain of the antenna, and its diameter. |
| `σ0` | - | The backscatter of the sea from straight above. |
| `F`, `L` | - | The noise figure, and the losses. |

## The laser altimeter

The ground scatters the light evenly into all directions. The detector
counts, for one pulse:

    n = E λ/(h_P c) · ρ · (D/2)²/s² · T² · η_optics · η_detector

One photon gives the height with the error:

    σ1 = (c/2) √( σ_timing² + (t_pulse/2.355)² + (2 w tan(slope) / c)² )

`w` is a quarter of the spot, whose diameter is the range times the beam's
divergence. The last part is the slope of the ground inside the spot. A
height from the photons of `N` pulses has the error `σ1 / √(n N)`.

| Symbol | Unit | Meaning |
|---|---|---|
| `E`, `h_P` | J, J s | The energy of a pulse of one beam, and the Planck constant. |
| `ρ`, `T` | - | The reflectance of the ground, and the transmission of the air, one way. |
| `D`, `s` | m | The diameter of the telescope, and the distance to the ground. |
| `η` | - | The transmission of the optics, and the part of the photons that the detector counts. |

The laser's pointing error moves the spot by the distance times the angle.
On a slope, this is also an error of the height: the movement times the
tangent of the slope.

## The error of the height

The height error on the page is the root of the sum of the squares of:

- the noise, from above;
- the pointing error on the slope, for a laser;
- the error of the orbit's height (`orbit_error_cm`);
- the error of the corrections for the air, the tides and the waves
  (`other_error_cm`).

You give the last two. They come from the orbit determination and from the
processing on the ground, not from the instrument.

## The ground track

The orbit's plane turns slowly, because the Earth is flattened (J2). `repeat_turns` is a number of turns of the Earth under this plane. One
turn takes about a day. In these turns, the spacecraft makes about this
number of orbits, from node to node:

    q = turns · (M' + ω') / (ω_Earth - Ω')

The app rounds `q` to a whole number of orbits. It gives:

- the time of the repeat;
- the distance between neighbouring tracks of one direction at the equator:
  the Earth's circumference over the number of orbits;
- the change of the mean altitude for which the repeat is exact.

`M'`, `ω'` and `Ω'` are the rates of the mean anomaly, the perigee and the
node with J2. The orbit's axis is its mean one. It is up to 10 km from the
one at a single time. A typed altitude counts as the mean one.

If the numbers of orbits and turns have a common divisor, the track is the
same sooner. The distance on the page has this in it.

## Along a run

After a run, the app shows:

- a map with the ground track, and a dot where it crosses the equator,
  northward or southward;
- a table for five latitudes, with the northward crossings, the mean
  distance between the tracks and the widest gap;
- the height over the ellipsoid WGS-84, and how fast it changes. The
  altimeter must follow this change.

A radar altimeter can work while it looks at nadir within half of its beam.
A laser can work while it sees the ground.

## How it was checked

`tests/test_payload_altimeter.py` compares the model with published
numbers.

| Source | Value | Model | Published |
|---|---|---|---|
| Jason-3 handbook | Repeat: orbits and time | 127 in 9.9156 days | 127 in 9.9156 days |
| Jason-3 handbook | Distance between tracks | 315.55 km | 315.55 km |
| Poseidon-3B | Beam in Ku band | 1.29 deg | 1.28 deg |
| Sandwell's notes | Radius of the disc, flat sea, 3 ns, 800 km | 849 m | 0.85 km |
| Sandwell's notes | Front of the echo, waves of 2 m | 8.5 ns | about 8 ns |
| Sandwell's notes | Noise of 1000 pulses | 4.1 cm | about 4 cm |
| ICESat-2 | Repeat: orbits and time | 1387 in 90.8 days | 1387 in 91 days |
| ICESat-2 | Diameter of the spot | 17.4 m | under 17.4 m |
| ICESat-2 | Photons of one pulse, strong beam | 7.2 | 7 measured on ice, 12 designed |
| ICESat-2 | Error of one photon, flat ground | 803 ps | 800 ps |
| ICESat-2 | Error of the place, 2.7 arcsec | 6.5 m | 6.5 m required |

The timing error of 480 ps was chosen so that one photon has the published
800 ps. The pointing error of 2.7 arcsec was chosen so that the place has
the required 6.5 m.

Jason-3 must give the height of the sea to 3.4 cm in one second. With the
defaults, the model gives 4.1 cm for its orbit. The real processing fits the
whole echo, and not only its front, so its noise is lower.

## Assumptions and limits

- **Each pulse counts as an independent look.** Above some 2000 pulses in a
  second, the echoes of a radar become alike. More pulses then help less
  than the model says.
- **No delay-Doppler (SAR) altimeter** and no interferometer. Their
  footprints are smaller along the track.
- **The radar is for the sea.** Over land and ice, the nearest place is not
  the one below, and the error is much larger.
- **The laser has no background light** of the Sun, and no clouds. Trees
  and rough ground are not in the model.
- **The error of the orbit and of the corrections are your numbers.**
- **The repeat has only J2**, a nearly round orbit and no drag. A real
  mission holds its track with small burns.
- **Only the Earth.** For another body, the app gives the reason and no
  numbers.

## Sources

- Jason-3: *Jason-3 Products Handbook*, NOAA, EUMETSAT, CNES
  ([document](https://ospo.noaa.gov/resources/documents/pdf/Jason3_handbook.pdf)),
  and [Poseidon-3B](https://www.aviso.altimetry.fr/en/missions/current-missions/jason-3/instruments/poseidon-3b.html)
  on the pages of AVISO.
- The method of the radar: D. Sandwell, *Radar altimetry*, lecture notes,
  Scripps Institution of Oceanography
  ([notes](https://topex.ucsd.edu/rs/altimetry.pdf)).
- ICESat-2: T. A. Neumann et al., "The Ice, Cloud, and Land Elevation
  Satellite-2 mission", *Remote Sensing of Environment* 233, 2019
  ([paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC6839705)).
- ATLAS in orbit: A. J. Martino et al., NASA, 2023
  ([paper](https://ntrs.nasa.gov/api/citations/20230010087/downloads/Martino_12512-17v2.pdf)).
- The mean axis: D. Brouwer, "Solution of the problem of artificial
  satellite theory without drag", *The Astronomical Journal* 64, 1959.

The numbers are facts from these documents. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real altimeter beyond the comparison on this page. Do
not use them alone to buy or build an altimeter, for navigation, or for the
safety of people. Check them with the maker of the altimeter and with your
own analysis. The app comes without any warranty, as its licence says.
