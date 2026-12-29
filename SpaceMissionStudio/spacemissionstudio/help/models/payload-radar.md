# Payload: imaging radar (SAR)

The radar is a kind of payload of the scenario's `payloads` section. It
makes images with its own radio pulses, so it works at night and through
clouds. This page tells how the app computes its resolution, its noise,
its false images, its pulse repetition and its data. Code:
`payloads/radar.py`. Decisions: PAY-10 to PAY-12. Template 55 has a radar.

[Payloads](payloads.md) has what all kinds of payload share. The symbols
`θ` (incidence), `R` (slant range, `d` there) and `v` (ground speed) are
from there. `V` is the speed in the orbit.

## Contents

- [The beam and its strip](#the-beam-and-its-strip)
- [Resolution](#resolution)
- [Noise](#noise)
- [False images](#false-images)
- [Pulse repetition](#pulse-repetition)
- [Data, power and heat](#data-power-and-heat)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## The beam and its strip

The antenna is a rectangle with the length `L` along the flight and the
height `H` across it. Its beam is `0.886 λ / H` wide across the flight
(3 dB, one way). The strip on the ground is what this beam covers.

The radar looks to one side. A beam that contains the point straight below
has two places at each distance, so the app refuses it.

## Resolution

**Across the flight**, on the ground:

    δ = 0.886 b c / (2 B sin θ)

`B` is the bandwidth of a pulse. `b` is the broadening by the window of the
processing, which lowers the side lobes. The window is
`a + (1 - a) cos`, with `a` in `weighting`. `b` is 1 without a window and
1.32 for `a` = 0.6. The app measures it on the image of a point.

**Along the flight**, in a strip:

    δ = 0.886 b v / B_d

`B_d` is the Doppler bandwidth that is processed. When you give none, it is
the one of the whole beam, `2 · 0.886 V / L`. Then the resolution is a
little less than half the length of the antenna, times `b`.

**In the spotlight mode**, the beam turns back while the spacecraft flies
past a scene. It turns by `steering_deg` on each side. The scene has the
length `W` and the beam on the ground the length `F`. With the full turn
`S`, a place stays in the beam longer by

    k = (W + F + S R) / (W + F)

The resolution along the flight is that of a strip over `k`. The scene
takes the time `(W + F + S R) / v`. Then the beam turns forward again, so
the scenes do not touch each other. The area rate counts this gap.

## Noise

The noise-equivalent backscatter (NESZ) is the backscatter of ground that
gives as much signal as noise:

    NESZ = 256 π³ R³ V sin θ · k T F l B / (P G² λ³ c)

| Symbol | Unit | Meaning |
|---|---|---|
| `P` | W | The mean radiated power: the peak power times the pulse duty. |
| `G` | - | The gain of the antenna: `4 π L H η / λ²`, with its efficiency `η`, less at the edges of the beam. |
| `T` | K | The noise temperature. |
| `F`, `l` | - | The noise figure and the losses, both typed in dB. |

A lower number is better. Calm water or a runway scatters little, often
less than -20 dB. The page shows the middle of the beam and its worst edge.

## False images

A radar cannot tell echoes apart that arrive at the same time or with the
same Doppler shift modulo the pulse repetition. They make faint copies of
other places. The app adds up the two-way pattern of the antenna for 20
copies on each side:

- **Azimuth ambiguities** come from places ahead and behind.
- **Range ambiguities** come from places that are nearer or farther on the
  same side. The page shows the middle of the beam.

Both are the power of the copies over that of the true image, for the same
backscatter everywhere. A lower number is better. Bright targets on dark
ground look worse.

## Pulse repetition

When you give no pulse repetition, the app takes the lowest one that has
clear echoes. It starts at 1.1 times the Doppler bandwidth of the antenna.
Echoes are clear when all echoes of the strip arrive:

- while the radar does not send;
- apart from the strong echo from straight below, which takes two pulse
  lengths.

When there is none up to 2.5 times the Doppler bandwidth, the page says
so. A higher antenna, a shorter pulse or another angle can help.

## Data, power and heat

**Data rate.** The radar samples each echo from the near edge to the far
edge of the strip, plus one pulse length. The rate is `2 · bits` for each
sample and channel, times the pulse repetition, over the compression.

**Heat.** The radiated power leaves the spacecraft. When you pass the heat
on to the thermal model, it is the power less the radiated part.

## How it was checked

`tests/test_payload_radar.py` compares the model with two real radars. The
published pages do not give all values, so some are assumptions of the
test. These are a pulse duty of 15 % and a noise figure of 4 dB for
TerraSAR-X. The losses are 3 dB for both. The bandwidth of Sentinel-1 is
50 MHz, without a window.

| Radar | Value | Model | Published |
|---|---|---|---|
| TerraSAR-X, strip | Resolution along the flight | 2.97 m | 3.3 m |
| TerraSAR-X, strip | Resolution across, at 45 and 20 deg | 1.65 and 3.42 m | 1.70 and 3.49 m |
| TerraSAR-X, strip | Width of the strip | 28 km | 30 km |
| TerraSAR-X, strip | NESZ, middle of the beam | -20.7 dB | -19 to -26 dB |
| TerraSAR-X, strip | Ambiguities | -25 and -33 dB | below -17 dB |
| TerraSAR-X, 5 km scene | Resolution along the flight | 1.04 m | 1.1 m |
| TerraSAR-X, 10 km scene | Resolution along the flight | 1.37 m | 1.7 m |
| Sentinel-1, strip | Resolution along the flight | 5.5 m | 5 m |
| Sentinel-1, strip | Width of the strip, far beam | 75 km | 80 km |
| Sentinel-1, strip | NESZ, worst edge | -21.4 dB | -22 dB or better |

The 10 km scene of TerraSAR-X is 20 % finer in the model. Its real beam
does not use the full turn there, as far as the published values show.

Other tests time each echo of a strip against each pulse. They also compare
the broadening with the published ones of the Hamming and the Hann window.

## Assumptions and limits

- **One beam.** There is no wide mode with several beams (ScanSAR, TOPS),
  no interferometry and no second antenna.
- **The strip is the 3 dB beam.** A real radar shapes its beam and can use
  a wider or narrower part of it. At the edges, the noise is about 6 dB
  worse than in the middle.
- **One look.** The resolution is that of one look. An image with several
  looks has less speckle and is less sharp.
- **An ideal antenna and an ideal processing.** The pattern is that of an
  even rectangle. Errors of the phase, the orbit and the pointing are not
  in the numbers.
- **The app does not make an image.** The backscatter of the ground, rain
  and the ionosphere are not in the model.
- **The rotation of the body is left out** in the Doppler bandwidth.

## Sources

- Resolution, noise, ambiguities and pulse repetition: J. C. Curlander and
  R. N. McDonough, *Synthetic Aperture Radar: Systems and Signal
  Processing*, 1991; M. Villano, *Staggered Synthetic Aperture Radar*,
  dissertation, 2016
  ([paper](https://elib.dlr.de/103543/1/villano_genehmigte_dissertation_2016.pdf)).
- Windows: F. J. Harris, "On the use of windows for harmonic analysis with
  the discrete Fourier transform", *Proceedings of the IEEE* 66(1), 1978.
- TerraSAR-X: *TerraSAR-X Ground Segment Basic Product Specification
  Document*, German Aerospace Center (DLR)
  ([document](https://www.dlr.de/en/media/publications/miscellaneous/2011/basic-product-specification_44/@@download/file)).
- Sentinel-1:
  [Copernicus SentiWiki](https://sentiwiki.copernicus.eu/web/s1-mission)
  (European Union, ESA) and
  [eoPortal](https://eoportal.org/satellite-missions/copernicus-sentinel-1).

The numbers are facts from these pages. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real radar beyond the comparison on this page. Do not
use them alone to buy or build a radar, or to promise an image quality. A
radar also needs a licence for its frequency. Check the numbers with the
maker of the radar and with your own analysis. The app comes without any
warranty, as its licence says.
