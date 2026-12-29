# Payload: camera for reflected sunlight

The camera is a kind of payload of the scenario's `payloads` section. This
page tells how the app computes its ground resolution, its strip on the
ground, its signal, its sharpness and its data. Code: `payloads/optical.py`.
Decisions: PAY-1 to PAY-6. Template 55 has a camera.

[Payloads](payloads.md) has what all kinds of payload share, for example
the design case and the way along a run. The symbols `θ`, `d` and `v` are
from there.

## Contents

- [One band of the camera](#one-band-of-the-camera)
- [The whole camera](#the-whole-camera)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## One band of the camera

The pixel has the pitch `p`, the telescope the focal length `f`, the
aperture `D` and a central obstruction of the diameter `ε D`. The f-number
is `N = f / D`.

**Ground resolution.** Along the flight `d p / f`. Across it, the same
over `cos θ`. The line time is the resolution along the flight over `v`.

**Signal.** In electrons, for the radiance `L` that arrives at the camera
in the band of the width `Δλ` around `λ`:

    S = L Δλ π T (1 - ε²) / (4 N² + 1) · p² t n · QE · λ / (h c)

| Symbol | Unit | Meaning |
|---|---|---|
| `T` | - | The transmission of the optics with the filter. |
| `QE` | - | The quantum efficiency of the detector. |
| `t` | s | The integration time of one stage. When you give none, it is the line time. |
| `n` | - | The number of stages. |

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
  in pixels. Along the flight, it is `t` over the line time. The rate error
  of the pointing adds a motion over all stages, in both directions.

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

The page gives a note in these cases:

- The light fills more than the full well.
- The integration time is longer than the line time.
- The image moves too far while the camera takes light.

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

Another test checks the MTF of the telescope against an overlap of two
rings that is counted on a grid.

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
