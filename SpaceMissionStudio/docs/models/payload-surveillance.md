# Payload: camera for other satellites and debris

The surveillance camera is a kind of payload of the scenario's `payloads`
section. It watches other satellites and pieces of debris by the sunlight
that they reflect. This page tells how the app computes which targets it
can detect.

Code: `payloads/surveillance.py`. Decisions: PAY-24 to PAY-26. Template 55
has one. [Payloads](payloads.md) has what all kinds of payload share.

## Contents

- [How bright a target is](#how-bright-a-target-is)
- [How much light a pixel gets](#how-much-light-a-pixel-gets)
- [The faintest target](#the-faintest-target)
- [The design case](#the-design-case)
- [Along a run](#along-a-run)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## How bright a target is

A target counts as a sphere that reflects the light evenly into all
directions (Lambert). Its magnitude is:

    m = -26.74 - 2.5 log10( ρ π (D/2)² f(φ) / d² )
    f(φ) = 2/(3π²) · ( sin φ + (π - φ) cos φ )

A larger magnitude is fainter. 5 magnitudes are a factor of 100.

| Symbol | Unit | Meaning |
|---|---|---|
| `m` | mag | The magnitude. -26.74 is that of the Sun. |
| `ρ` | - | The part of the light that the target reflects. 0.175 is usual for debris. |
| `D`, `d` | m | The diameter of the sphere, and its distance. |
| `φ` | rad | The angle at the target between the Sun and the camera. 0 is a full disc. |

## How much light a pixel gets

The electrons in each second from a target of the magnitude `m`, in all its
pixels:

    e = Φ 10^(-0.4 (m + 26.74)) · (π/4) A² (1 - ε²) · T · QE

`Φ` is the number of photons from the Sun in the band of the camera, for
each square meter and second at the Earth. The app takes a black body of
5772 K with the whole flux of the Sun, 1361 W/m².

A target moves over the picture, so its light falls on one pixel only for
the time:

    t = min( exposure, pixel / motion )

A camera that follows the target has the whole exposure. The brightest
pixel gets the part `energy_part` of the light. Its signal over noise is:

    S = e · energy_part · t
    SNR = √N · S / √( S + (e_sky + dark) · exposure + read² + step²/12 )

| Symbol | Unit | Meaning |
|---|---|---|
| `A`, `ε` | m, - | The aperture, and the central obstruction over it. |
| `T`, `QE` | - | The transmission of the optics, and the electrons for each photon. |
| `N` | - | The number of frames that are added along the way of the target. |
| `e_sky` | e-/s | The light of the sky on one pixel, from its magnitude for each square arcsecond. |
| `dark`, `read` | e-/s, e- | The dark current, and the read noise. |
| `step` | e- | The step of the converter: the full well over `2^bits`. |

## The faintest target

The app solves this equation for the magnitude at which the signal over
noise is the needed one (`snr`). From the difference to the target of the
design case, it gives:

- the smallest sphere at the same distance;
- the largest distance of the same sphere.

A target that is brighter than the **Brightest target** fills the full well
of its pixel. The error of a direction is the pixel over √12.

## The design case

You give one target: its size, the part of the light that it reflects and
its distance. You also give the angle of the Sun and the motion over the
stars. The motion
of a geostationary satellite is 15 arcsec/s. For a near one, it is some
hundreds of arcsec/s and more.

## Along a run

The targets of a run are:

- each other spacecraft of the scenario, with the size of the design case;
- each target of the table, on a circular orbit that drifts with the
  flattening of the Earth (J2).

The app looks at the run each second. It counts a target as **reachable**
when all of this is true:

- it is in sunlight, outside of the shadow of the Earth;
- the line of sight is over the limb of the Earth by `min_limb_deg`;
- the line of sight is `min_sun_deg` or more away from the Sun;
- it is bright enough for a camera that points at it and then holds its
  direction, or follows it.

It is **detected** when it is also in the picture of the camera, with the
attitude of the run. Its motion is then the one over the picture. A camera
on a spacecraft that always points at the Earth turns with it, and the
stars make the streaks.

The table has a row for each target, and the drawing its magnitude and its
distance over the time. **Can work** is the time in which the camera looks
over the limb and away from the Sun.

## How it was checked

`tests/test_payload_surveillance.py` compares the model with the
Space-Based Visible sensor (SBV) of the satellite MSX. It has an aperture of
150 mm, f/3, pixels of 27 µm, a quantum efficiency of 0.28 and a band from
450 to 950 nm. Its goals are for a signal over noise of 6.

| Source | Value | Model | Published |
|---|---|---|---|
| Harrison and Chow, 1996 | Follows a target, 1 s | 14.7 mag | 14.6 mag, for deep space |
| Harrison and Chow, 1996 | Holds its direction, 0.4 s, 15 arcsec/s | 13.9 mag | 13.3 mag |
| Stokes et al., 1998 | The faintest target in orbit | 14.6 mag | about 15 mag |
| Stokes et al., 1998 | A pixel is full | 6.3 mag | about 7 mag |
| Stokes et al., 1998 | Error of a direction | 3.6 arcsec | 4 arcsec, the goal |
| Stokes et al., 1998 | Picture of one detector | 1.44 deg | 1.4 deg |
| Bessell, 1979 | Photons of a star of magnitude 0 in the band V | 8.5e9 /(m² s) | 8.8e9 /(m² s) |

The transmission of 0.7 is a guess, because the papers do not give it. For
satellites in low orbits, the goals are fainter by 2 magnitudes: 12.4 and
11.0 mag. The light of the Earth that scatters in the telescope is not in
the model.

## Assumptions and limits

- **A target is a sphere without shine.** Real satellites flash, and are
  brighter or fainter by some magnitudes with their attitude.
- **Only direct sunlight counts.** The light of the Earth on a target is not
  in the model. The same is true for stray light of the Earth and the Moon
  in the telescope.
- **The sky has one brightness.** Near the Sun's path and in the Milky Way,
  it is brighter, and stars can hide a target.
- **The shadow of the Earth is a cylinder**, without the half shadow.
- **One pixel decides.** Software that adds up a streak can find fainter
  targets. `frames` gives a part of that.
- **The targets of the table are on circular orbits**, without drag. Their
  places are your numbers. The app has no catalogue of satellites or debris.
- **Not for collision warnings.** The page says what a camera can detect. It
  does not say how well an orbit is known.
- **Along a run, only for orbits around the Earth.**

## Sources

- The brightness of a sphere: M. Hostetler and H. Cowardin, NASA, 2019
  ([record](https://ntrs.nasa.gov/citations/20190033905)).
- The light on a pixel, and the reflected part of 0.175: H. Bahcivan et al.,
  2022 ([paper](https://arxiv.org/abs/2211.09789)).
- SBV: D. C. Harrison and J. C. Chow, "The Space-Based Visible Sensor",
  *Johns Hopkins APL Technical Digest* 17(2), 1996
  ([paper](https://secwww.jhuapl.edu/techdigest/Content/techdigest/pdf/V17-N02/17-02-Harrison.pdf)).
- SBV in orbit: G. H. Stokes et al., "The Space-Based Visible Program",
  *Lincoln Laboratory Journal* 11(2), 1998
  ([paper](https://archive.ll.mit.edu/publications/journal/pdf/vol11_no2/11_2space.pdf)).
- The sky: *STIS Instrument Handbook*, Space Telescope Science Institute
  ([page](https://hst-docs.stsci.edu/display/STISIHB/6.6+Tabular+Sky+Backgrounds)),
  22.1 mag for bright light of the zodiac.
- The band V: Bessell, 1979, in *Astronomical Magnitude Systems*, a page of
  G. Wirth after R. Kron and H. Spinrad
  ([page](https://www.astrouw.edu.pl/~simkoz/mags.html)).

The numbers are facts from these documents. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real camera beyond the comparison on this page. Do not
use them alone to buy or build a camera. Never use them to decide about the
safety of a spacecraft. Check them with the maker of the camera and with
your own analysis. The app comes without any warranty, as its licence says.
