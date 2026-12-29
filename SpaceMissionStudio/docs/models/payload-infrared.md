# Payload: thermal infrared camera

The infrared camera is a kind of payload of the scenario's `payloads`
section. It sees the heat that the ground radiates, by day and night. This
page tells how the app computes the temperature differences and the fires
that it sees, its sharpness and its data. It also has the power of the
cooler.

Code: `payloads/infrared.py`. Decisions: PAY-13 and PAY-14. Template 55 has
one. [Payloads](payloads.md) has what all kinds of payload share. The
optics, the strip and the sharpness are those of the
[camera for reflected sunlight](payload-camera.md).

## Contents

- [Two kinds of detector](#two-kinds-of-detector)
- [A cooled detector](#a-cooled-detector)
- [The cooler](#the-cooler)
- [An uncooled detector](#an-uncooled-detector)
- [The smallest fire](#the-smallest-fire)
- [Sharpness and data](#sharpness-and-data)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## Two kinds of detector

- **Cooled:** the detector counts photons, as a camera for sunlight does.
  It must be cold, or its own dark current hides the signal.
- **Uncooled:** a microbolometer warms up in the light. It needs no cooler,
  but it is less sensitive and slower.

For both, the page gives the noise-equivalent temperature difference
(NEdT). Two places whose temperatures differ by less look alike. A lower
number is better.

## A cooled detector

The number of photons follows from Planck's law. For a black body of the
temperature `T_s` in a band, `M(T_s)` is the photon radiance in the band.
The electrons for each second in a pixel are:

    n = A π (1 - ε²) / (4 N² + 1) · QE · [ T M(T_s) + (1 - T) M(T_o) ] + D

| Symbol | Unit | Meaning |
|---|---|---|
| `A` | m² | The area of the pixel. |
| `N`, `ε` | - | The f-number and the central obstruction. |
| `QE` | - | The quantum efficiency of the band. |
| `T` | - | The transmission of the optics. |
| `T_s`, `T_o` | K | The temperatures of the ground and of the optics. |
| `D` | 1/s | The dark current. |

**Integration time.** When you give none, the app takes the time that fills
half of the full well. For a line scanner, it is at most the line time.

**NEdT.** The noise is `√(n t + r² + q² / 12)`, with the read noise `r` and
the step `q` of the converter. The app divides it by the change of the
signal for one kelvin of the ground. `reads` values of one place that are
averaged lower the noise by `√reads`.

**Dark current.** When you give none, the app takes "Rule 07". It is the
dark current of a good HgCdTe detector, from its temperature and its
longest wavelength. Another detector can have more. The one of Landsat, for
example, is a QWIP detector, so its test uses a given value.

**Saturation.** The page gives the temperature of a scene that fills the
pixel. A fire is hotter, so such a pixel shows that there is a fire, but
not how hot it is.

## The cooler

The cooler takes the heat `Q` from the detector at `T_c` to a radiator at
`T_h`. It draws all the time, also between the images:

    P = Q (T_h - T_c) / (T_c · η)

`η` is its efficiency as a part of Carnot's limit. Small coolers reach 0.03
to 0.15. The page gives a note when the power of the payload, at work or in
standby, is less than that of its cooler.

All electrical power becomes heat. **Pass on** gives it to a node of the
thermal model, for example the node of the radiator. After **Solve** in the
Thermal area, type the temperature of this node as **Radiator of the
cooler**. The cooler then needs more or less power. Pass the values on
again.

## An uncooled detector

A datasheet gives the NEdT of a microbolometer for one f-number. It holds
for ground of 300 K and the light from 8 to 14 µm. The app scales it with the light that reaches the
pixel. This light depends on the band, the optics and the ground.

The detector follows the light with a delay, the time constant `τ`. The
image moves on in this time, which lowers the sharpness along the flight.
With the line time `t`, the factor is:

    1 / √(1 + (π τ / t)²)

## The smallest fire

A fire that fills a small part of a pixel makes the full pixel brighter.
The app gives the area at which this is 5 times the noise. Two parts make
this noise, as the root of the sum of their squares. They are the NEdT and
the variation of the ground from pixel to pixel (`background_k`).

A fire is far brighter than the ground at 4 µm, so a band there sees the
smallest fires.

## Sharpness and data

The sharpness (MTF) is that of the telescope, the pixel and the motion, as
for the [camera for reflected sunlight](payload-camera.md). The data rate
is the pixels of all bands, times the bits, over the line time and the
compression. Values that are averaged count once.

## How it was checked

`tests/test_payload_infrared.py` compares the model with two real cameras.

| Camera | Value | Model | Published |
|---|---|---|---|
| Landsat 8 TIRS | Pixel from 705 km | 99 m | 100 m |
| Landsat 8 TIRS | Strip | 184 km | 185 km |
| Landsat 8 TIRS | NEdT at 300 K, 10.9 µm | 0.079 K | 0.049 K in orbit |
| Landsat 8 TIRS | NEdT at 300 K, 12 µm | 0.062 K | 0.052 K in orbit; 0.16 K computed by its makers |
| Landsat 8 TIRS | Cooler for each watt, at 7.5 % of Carnot | 80 W | 80 W |
| CIRC | Pixel from 600 km | 192 m | below 200 m |
| CIRC | Field of view | 11.7 x 8.8 deg | 12 x 9 deg |
| CIRC | NEdT at 300 K | 0.13 K | 0.19 K |

The test of TIRS assumes the read noise and the bits, which matter little.
The efficiency of its cooler is fitted. For CIRC, 50 mK at f/1 and a
transmission of 0.7 are assumptions. The real camera is less sensitive by
half.

Other tests compare Planck's law with its known sum over all wavelengths.
They also put the saturation temperature in as the scene, which must fill
the pixel.

## Assumptions and limits

- **The ground is a black body.** Real ground radiates a little less.
- **No air and no clouds.** Air absorbs and radiates too. Clouds hide the
  ground.
- **No sunlight.** By day, a band near 4 µm also sees reflected sunlight.
  It raises the noise and can look like a fire.
- **The NEdT is the noise from one value to the next.** Fixed differences
  between the pixels and errors of the calibration are not in it. An
  absolute temperature is far less exact.
- **The optics are perfect and the fire falls into one pixel.** A fire on
  the edge of two pixels must be larger.
- **The heat load of the cooler is an input.** The app does not compute
  what the cables, the mounts and the warm walls add to it.
- **Each band has its own integration time**, and all bands share one kind
  of pixel.

## Sources

- Radiance, signal and noise: J. R. Schott, *Remote Sensing: The Image
  Chain Approach*, 2nd ed., 2007.
- Dark current: Tennant et al., "MBE HgCdTe technology: a very general
  solution to IR detection, described by 'Rule 07'", *Journal of Electronic
  Materials* 37, 2008. Its
  constants are in the documentation of
  [Lentil](https://andykee.github.io/lentil/ref/generated/lentil.detector.rule07_dark_current.html).
- Coolers: R. Radebaugh, *Review of Refrigeration Methods*, NIST, 2020
  ([paper](https://trc.nist.gov/cryogenics/Papers/Review/2020-Review_of_Refrigeration_Methods.pdf)).
- TIRS: D. Reuter et al., "The Thermal Infrared Sensor on the Landsat Data
  Continuity Mission", IGARSS, 2010
  ([paper](https://ntrs.nasa.gov/citations/20100031999)); M. Jhabvala et
  al., "The QWIP focal plane assembly for NASA's Landsat Data Continuity
  Mission", SPIE, 2011
  ([paper](https://ntrs.nasa.gov/citations/20110015428)); V. Otero et al.,
  "Thermal Infrared Sensor (TIRS) Instrument Thermal Subsystem Design and
  Lessons Learned", 2013
  ([paper](https://ntrs.nasa.gov/citations/20130010968)); M. Montanaro,
  R. Levy and B. Markham, "On-Orbit Radiometric Performance of the Landsat
  8 Thermal Infrared Sensor", *Remote Sensing* 6(12), 2014
  ([paper](https://www.mdpi.com/2072-4292/6/12/11753)).
- CIRC: M. Harada et al., "Development of the Compact Infrared Camera
  (CIRC) for Earth Observation", ICSO, 2010
  ([paper](https://circgs.tksc.jaxa.jp/documents/2010/ICSO_proc_CIRC_submit_b.pdf)),
  and [its page](https://circgs.tksc.jaxa.jp/about_circ_e.html) (JAXA).

The numbers are facts from these pages. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real camera beyond the comparison on this page. Do not
use them alone to buy or build a camera, or to detect fires for the safety
of people. Check them with the maker of the camera and with your own
analysis. The app comes without any warranty, as its licence says.
