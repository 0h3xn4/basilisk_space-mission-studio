# Payload: weather profiles from GNSS (radio occultation)

The occultation receiver is a kind of payload of the scenario's `payloads`
section. It hears navigation satellites (GNSS) that rise or set behind the
Earth. The air bends their signals, and the bending gives a profile of the
temperature, the pressure and the humidity. This page tells how the app
computes when, where and how many profiles the receiver measures.

Code: `payloads/occultation.py`. Decisions: PAY-18 to PAY-20. Template 55
has one. [Payloads](payloads.md) has what all kinds of payload share.

## Contents

- [The navigation satellites](#the-navigation-satellites)
- [When a profile begins and ends](#when-a-profile-begins-and-ends)
- [Where a profile is](#where-a-profile-is)
- [Which profiles count](#which-profiles-count)
- [The design case](#the-design-case)
- [Along a run](#along-a-run)
- [Resolution and data](#resolution-and-data)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## The navigation satellites

Each system has 24 satellites on circular orbits, in its published slots:

| System | Planes | Inclination | Radius of the orbit | The slots are from |
|---|---|---|---|---|
| GPS | 6 | 55 deg | 26 559.7 km | The GPS performance standard, at the start of 2017 |
| Galileo | 3 | 56 deg | 29 599.8 km | The service definition document, 21 November 2016 |
| GLONASS | 3 | 64.8 deg | 25 508 km | The interface document, 1 January 1983 |
| BeiDou | 3 | 55 deg | 27 906 km | A Walker 24/3/1 pattern. Its first node is put at 0 deg |

The node and the place in the orbit drift from these dates to the time of
the run. For Galileo and GLONASS, the drift is the published one. For the
others, the app computes it from the flattening of the Earth (J2).

## When a profile begins and ends

The air has an exponential refractivity, the world's mean of Recommendation
ITU-R P.453:

    N(h) = 315e-6 e^(-h / 7.35 km)

A ray whose lowest point is at the height `h` bends by:

    a = (R + h) (1 + N(h))
    α = √(2π a / H) N(h)

The two satellites see each other along this ray when the angle between
them at the center of the Earth is:

    θ(h) = arccos(a / r1) + arccos(a / r2) + α

| Symbol | Unit | Meaning |
|---|---|---|
| `N` | - | The refractive index minus 1. |
| `R` | m | The radius of the Earth's ellipsoid at the lowest point. |
| `H` | m | The scale height of the air, 7.35 km. |
| `a`, `α` | m, rad | The impact parameter and the bending of the ray. |
| `r1`, `r2` | m | The distances of the receiver and the navigation satellite from the center. |

A satellite sets when `θ` goes from the angle of `top_km` to the angle of
`bottom_km`. It rises in the opposite direction. A satellite that turns
back between the two heights gives no profile. The app compares the
satellites every 20 s and interpolates the crossings.

## Where a profile is

The lowest point of the ray is at the angle `arccos(a / r1) + α / 2` from
the receiver, towards the navigation satellite. The place and the time of a
profile are those at the height of 10 km. The lowest point moves during a
profile, mostly for a satellite far to the side. The page gives this
movement over the turning Earth.

## Which profiles count

The antennas look along the flight direction (`along_b`): ahead, behind, or
both. A profile counts when the navigation satellite is within
`azimuth_deg` of this axis, seen from above. Ahead, satellites rise. Behind,
they set.

## The design case

The design case is one day on a circular orbit at the design altitude. The
inclination is that of the first spacecraft that carries the receiver. The
navigation satellites start in their published slots. The numbers of
profiles have the duty cycle in them.

## Along a run

After a run, the app uses the recorded position and attitude and the time of
the scenario. It shows:

- a map with a dot for each profile, in one colour for each system;
- a table with the profiles by latitude, and the mean distance between the
  places of one day;
- the number of profiles over the time.

**Save CSV...** writes one row for each profile: the time, the satellite,
the place, the direction, the duration and the movement.

## Resolution and data

A ray blurs the height by the diameter of its first Fresnel zone. In thin
air, with the distances `L1` and `L2` from the lowest point to the two
satellites and the wavelength `λ` of GPS L1:

    ΔZ = 2 √(λ L1 L2 / (L1 + L2))
    ΔL = 2 √(2 R ΔZ)

`ΔL` is the length of the ray in the lowest layer of this height. In the
lowest air, the vertical resolution is about three times finer.

The receiver makes `rate_kbps` for each profile that it measures. The data
rate on the page is the mean over the time.

## How it was checked

`tests/test_payload_occultation.py` compares the model with published
numbers.

| Source | Value | Model | Published |
|---|---|---|---|
| Foelsche et al., 2011 | Profiles in a day of MetOp, 24 GPS satellites, 70 deg | 641 | 636 |
| Foelsche et al., 2011 | Time of a profile, 0 to 10 deg from the flight | 48 s | 43 s |
| Foelsche et al., 2011 | The same, 60 to 70 deg | 125 s | 100 s |
| Foelsche et al., 2011 | Movement, 0 to 10 deg | 96 km | 81 km |
| Foelsche et al., 2011 | The same, 60 to 70 deg | 770 km | 556 km |
| Kursinski et al., 1997 | Profiles in a day, polar orbit, 800 km, GPS | 683 | over 500 |
| Kursinski et al., 1997 | Bending at the ground | 1.3 deg | 1 to 2 deg |
| Kursinski et al., 1997 | Vertical and horizontal resolution | 1.5 and 275 km | 1.4 and 270 km |
| Galileo | Drift along the orbit in a day, with J2 | 613.734 deg | 613.723 deg |

The rays of the published simulation end before the ground, where the air is
too dense for them. Their profiles are thus shorter than those of the app.

Other tests compare the bending with Bouguer's integral over the same air.
It agrees within 8 % above 5 km and within 25 % near the ground. A run on
the orbit of the design case must have the same profiles.

## Assumptions and limits

- **The satellites are in their nominal slots.** The number of profiles and
  their spread are thus right. The time and the place of a single profile
  are an example. Real GPS has about 30 satellites.
- **Every satellite sends, and every signal is heard to the lowest point.**
  Real receivers lose some of them, mostly in the wet air of the tropics.
  The six satellites of COSMIC-2 have about 5000 profiles a day. For their
  orbits, with GPS and GLONASS, the app gives 6200.
- **One kind of air for the whole Earth**, without water vapour and without
  weather. It changes the duration by some seconds, not the number.
- **The ionosphere is not in the numbers.**
- **The antenna has a hard edge** and no gain in the model.
- **Only the Earth** has navigation satellites.

## Sources

- GPS: *Global Positioning System Standard Positioning Service Performance
  Standard*, 5th edition, 2020
  ([document](https://www.gps.gov/technical/ps/2020-SPS-performance-standard.pdf)).
- Galileo: *Galileo Open Service Service Definition Document*, issue 1.3
  ([document](https://www.gsc-europa.eu/sites/default/files/sites/all/files/Galileo-OS-SDD_v1.3.pdf)),
  and the [orbital parameters](https://www.gsc-europa.eu/node/502) of the
  European GNSS Service Centre.
- GLONASS: *Interface Control Document*, edition 5.1, 2008
  ([document](https://www.unavco.org/help/glossary/docs/ICD_GLONASS_5.1_(2008)_en.pdf)).
- BeiDou: a report to the International Committee on GNSS, 2023
  ([slides](https://www.unoosa.org/documents/pdf/icg/2023/ICG-17/icg17_wgb_07.pdf)).
- The air: Recommendation ITU-R P.453, *The radio refractive index*
  ([document](https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.453-13-201712-S!!PDF-E.pdf)).
- The method and the resolution: E. R. Kursinski et al., *Journal of
  Geophysical Research* 102, 1997
  ([paper](https://radiometrics.com/wp-content/uploads/2022/05/Kursinski_JGR_1997.pdf)).
- The published simulation: U. Foelsche et al., *Atmospheric Measurement
  Techniques* 4, 2011
  ([paper](https://amt.copernicus.org/articles/4/189/2011/amt-4-189-2011.pdf)).
- COSMIC-2: a paper in the repository of NOAA
  ([paper](https://repository.library.noaa.gov/view/noaa/43215/noaa_43215_DS1.pdf)).

The numbers are facts from these documents. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real receiver beyond the comparison on this page. Do not
use them alone to buy or build a receiver, or for a weather forecast. Check
them with the maker of the receiver and with your own analysis. The app
comes without any warranty, as its licence says.
