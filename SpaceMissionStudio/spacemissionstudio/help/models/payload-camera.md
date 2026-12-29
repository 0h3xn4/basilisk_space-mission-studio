# Payload: camera for reflected sunlight

The camera is a kind of payload of the scenario's `payloads` section. This
page tells how the app computes its ground resolution, its strip on the
ground, its signal, its sharpness and its data. It also tells how the app
looks at a payload along a run. Code: `payloads/` and
`schema/payloads.py`. Decisions: PAY-1 to PAY-6. Template 55 has a camera.

A payload is beside the run. It changes nothing in a run: no mass, no
power, no data and no attitude.

## Contents

- [The design case](#the-design-case)
- [One band of the camera](#one-band-of-the-camera)
- [The whole camera](#the-whole-camera)
- [Along a run](#along-a-run)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## The design case

The design case needs no run. The payload is at one altitude `h` over a
sphere with the equatorial radius `R` of the central body, on a circular
orbit. It looks to one side by the angle `η` from straight down
(`off_nadir_deg`). The altitude is the one that you type, or the mean
altitude of the orbit of the first spacecraft that carries the payload.

    sin θ = (R + h) / R · sin η
    β = θ - η
    d = R sin β / sin η      (d = h for η = 0)
    v = √(μ / (R + h)³) · R cos β

| Symbol | Unit | Meaning |
|---|---|---|
| `θ` | deg | The incidence: between the line of sight and the vertical at the place. |
| `β` | deg | The angle at the center of the body. |
| `d` | m | The slant range. |
| `v` | m/s | The speed of the place over the ground, without the rotation of the body. |

The swath is the arc on the sphere between the two ends of the line of
pixels. Past the horizon there is no ground, and the page says so.

## One band of the camera

The pixel has the pitch `p`, the telescope the focal length `f`, the
aperture `D` and a central obstruction of the diameter `ε D`. The f-number
is `N = f / D`.

**Ground resolution.** Along the flight `d p / f`. Across it, the same
over `cos θ`. The line time is the resolution along the flight over `v`.

**Signal.** In electrons, for the radiance `L` that arrives at the camera
in the band of the width `Δλ` around `λ`:

    S = L Δλ π T (1 - ε²) / (4 N² + 1) · p² t n · QE · λ / (h c)

`T` is the transmission of the optics with the filter, `QE` the quantum
efficiency, `t` the integration time of one stage and `n` the number of
stages. Without an integration time, `t` is the line time.

**Noise.** In electrons:

    σ = √(S + B n t + r² + q² / 12)

`B` is the dark current, `r` the read noise, and `q` the full well over
`2^bits`, one step of the converter. The signal-to-noise ratio is `S / σ`.

**Sharpness.** The MTF at the Nyquist frequency `1 / (2 p)` is the product
of three parts:

- the telescope without aberrations, with its central obstruction
  (O'Neill);
- the width of the pixel, `sinc(1/2) = 0.64`;
- the motion while the pixel takes light, `sinc(m / 2)`. `m` is the motion
  in pixels: `t` over the line time along the flight, and the rate error of
  the pointing over all stages in both directions.

The page also shows `Q = λ N / p`. When `Q` is less than 2, the pixels
limit the resolution, not the telescope.

**Data rate.** The pixels of the band, times the bits, over the line time
and the compression.

## The whole camera

| Value | How |
|---|---|
| Field of view | `2 atan(n_across p / (2 f))` |
| Area rate | Swath times ground speed |
| Data rate | The sum of the bands |
| In an orbit or a day | The rate times the duty cycle |
| Mean power | The power at work and in standby, with the duty cycle |

A camera that takes frames also has the length of a picture, its data, and
the time between two pictures that touch each other. The app takes its data
rate as pictures that touch each other.

The page gives a note when the light fills more than the full well, when
the integration time is longer than the line time, and when the image moves
too far while the camera takes light.

## Along a run

After a run, the app follows the payload at each recorded time:

1. It takes the recorded position and attitude. In a run without attitude,
   the payload looks straight down, turned to the right of the flight by
   `off_nadir_deg`.
2. It finds where the look direction and the two ends of the line of pixels
   meet the ground. The ground is the WGS-84 ellipsoid of the Earth, and a
   sphere for another body.
3. It computes the slant range, the incidence, the resolution, the swath
   and the area rate there. The area rate is the swath times the part of
   the ground speed that is across the strip.
4. It computes the elevation of the Sun at the place. Under
   `min_sun_elevation_deg`, the camera cannot work.

The payload works for its duty cycle, or less when it cannot work so long.
The area in a day counts a place twice when the payload sees it twice.

## How it was checked

`tests/test_payloads.py` compares the model with two real cameras. Their
transmission and quantum efficiency are assumptions of the test. For
Sentinel-2 they are 0.6 and 0.7, and 0.5 for the quantum efficiency of B8.

| Camera | Value | Model | Published |
|---|---|---|---|
| Sentinel-2 MSI | Swath from 786 km | within 2 % | 290 km |
| Sentinel-2 MSI | SNR of B2, B3 and B4 | 189, 147, 138 | 154, 168, 142 |
| Sentinel-2 MSI | SNR of B8 | 253 | 174 |
| Sentinel-2 MSI | Data rate without compression | 1.25 Gbit/s | 1.3 Gbit/s |
| Pléiades HiRI | Ground resolution from 694 km | 0.70 m | 0.7 m |
| Pléiades HiRI | MTF at the Nyquist frequency | above 0.07 | 0.07 |

The published SNR values are measured ones of Sentinel-2A. B8 is 45 % too
good in the model, although the test assumes a lower quantum efficiency for
it. The published pages do not give the values of the detector, so the
reason is open. Use the values of your own detector.

Other tests check the geometry against the sine rule, the MTF of the
telescope against an overlap of two rings that is counted on a grid, and a
run against the design case.

## Assumptions and limits

- **The radiance is an input.** The app does not compute the light of a
  scene from the Sun, the ground and the air. Type the radiance that your
  requirement gives.
- **The optics are perfect.** Focus, polish, stray light and vibration
  lower the sharpness of a real camera. The MTF is an upper limit.
- **No smile, no distortion, no misalignment between the stages.** All
  stages see the same place, except for the rate error.
- **One detector.** All bands share the read noise, the dark current and
  the full well. Each band has its own pitch, stages and quantum
  efficiency.
- **No clouds, no air and no terrain.**
- **The compression is a number.** The app does not say what it does to the
  image.
- **A payload uses no resources of a run.** The battery, the memory and the
  thermal model of a run do not see it.
- **The rates of a run are between its samples.** With more than 60 s
  between them, the page says that the area is a rough one.

## Sources

- Resolution, swath, signal and noise: J. R. Wertz, D. F. Everett and
  J. J. Puschell (eds.), *Space Mission Engineering: The New SMAD*, 2011;
  J. R. Schott, *Remote Sensing: The Image Chain Approach*, 2nd ed., 2007;
  R. D. Fiete and T. Tantalo, "Comparison of SNR image quality metrics for
  remote sensing systems", *Optical Engineering* 40(4), 2001.
- Telescope with a central obstruction: E. L. O'Neill, "Transfer function
  for an annular aperture", *Journal of the Optical Society of America*
  46(4), 1956.
- Sentinel-2:
  [eoPortal](https://directory.eoportal.org/web/eoportal/satellite-missions/content/-/article/sentinel2)
  and [Copernicus SentiWiki](https://sentiwiki.copernicus.eu/web/s2-mission)
  (European Union, ESA).
- Pléiades: [eoPortal](https://www.eoportal.org/satellite-missions/pleiades);
  F. de Lussy et al., "Pleiades-HR image system products and geometric
  accuracy", ISPRS Archives XXXVI-1/W3, 2005
  ([paper](https://www.isprs.org/proceedings/XXXVI/1-W3/PDF%5C075-delussy.pdf)).

The numbers are facts from these pages. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real camera beyond the comparison on this page. Do not
use them alone to buy or build a camera, or to promise an image quality.
Check them with the maker of the camera and with your own analysis. The app
comes without any warranty, as its licence says.
