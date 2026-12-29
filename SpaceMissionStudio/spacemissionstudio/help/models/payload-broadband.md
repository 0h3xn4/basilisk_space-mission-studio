# Payload: broadband antenna with several beams

The broadband antenna is a kind of payload of the scenario's `payloads`
section. It sends data to users on the ground through several narrow beams.
This page tells how the app computes where the beams are and how much data
they can send.

Code: `payloads/broadband.py`. Decisions: PAY-27 to PAY-30. Template 55 has
one. [Payloads](payloads.md) has what all kinds of payload share.

## Contents

- [The beams](#the-beams)
- [The pattern of a beam](#the-pattern-of-a-beam)
- [Colours](#colours)
- [The link](#the-link)
- [The speed](#the-speed)
- [The capacity in the design case](#the-capacity-in-the-design-case)
- [Along a run](#along-a-run)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## The beams

The beams are a honeycomb around the look direction. `rings` gives their
number: 0 is one beam, 1 is 7, 2 is 19, 3 is 37 and 6 is 127. The angle
between neighbours is `spacing` times the width of a beam. At 0.866, three
neighbours meet where their gain is 3 dB down.

The beams are fixed to the antenna, so their pattern moves over the ground
with the spacecraft.

## The pattern of a beam

Each beam has the reference pattern of Recommendation ITU-R S.1528
(recommends 1.2) for a round beam. With half of its width `ψb` and the
angle `ψ` from its middle:

    G = Gm - 3 (ψ/ψb)^1.5            for ψ up to 2.58 ψb
    G = Gm + LN                      up to 6.32 ψb
    G = Gm + LN - 25 log10(ψ / 6.32 ψb)   up to 0 dBi
    G = 0 dBi                        up to 90 deg
    G = 15 + LN + Gm/4, or 0 dBi if that is more      behind

The same Recommendation gives the antenna that has such a beam. The peak
gain is that of its area:

    D = λ √1200 / ψb   (ψb in deg)
    Gm = 10 log10( η (π D/λ)² )

| Symbol | Unit | Meaning |
|---|---|---|
| `Gm` | dBi | The peak gain. |
| `LN` | dB | The first side lobes over the peak gain, `sidelobe_db`. |
| `D`, `λ` | m | The diameter of the antenna, and the wavelength. |
| `η` | - | The efficiency of the antenna. |

## Colours

The band is cut into 1, 3, 4 or 7 parts, the colours. Neighbouring beams
have different colours, so they do not disturb each other. A beam has:

    B = band · polarisations / colours

Beams of the same colour are `√colours` times the distance of neighbours
apart. All of them send at the same time.

## The link

In a place on the ground, the strongest beam gives the signal:

    C/N = P + G - losses - 20 log10(4π d/λ) - air/sin(el) + G/T - 10 log10(k B/(1 + roll-off))

The other beams of the same colour disturb it with their gains towards the
same place:

    I/C = Σ 10^((Gi - G)/10) + 10^(-other/10)
    C/(N+I) = 1 / ( 1/(C/N) + I/C )

`other` is for what does not come from the beams: the amplifier, the other
polarisation and other satellites.

## The speed

The modem takes the fastest modulation and coding that `C/(N+I)` allows,
after the margin is taken off. The table has 38 of them, from QPSK 1/4 at
-2.3 dB to 64APSK 5/6 at 16.55 dB. They are the best ones of DVB-S2 and
DVB-S2X in Recommendation ITU-R BO.1784. The speed of a beam is:

    speed = bit/s for each symbol/s · B / (1 + roll-off)

## The capacity in the design case

The app cuts the cell of each beam into 72 parts. It computes the link in
each of them on a round Earth, and takes the mean speed by the area on the
ground. Parts without a link do not count, as those below the lowest
elevation. The capacity is the sum of the beams.

It is the capacity for users that are spread evenly and take turns of the
same length. The
number of users at a time is the capacity over the speed of one user.

The drawing has the outline of each beam on the ground, where its gain is
3 dB down.

## Along a run

After a run, the app uses the recorded position and attitude. For each
place of your table, it computes the speed each 10 s, or at each sample
when they are further apart. A place is served when it is in the cell of a
beam, over the lowest elevation, and the link works. The table gives:

- how often and how long the place is served;
- the longest wait without a link;
- the mean and the fastest speed of the beam.

The map has the ground track and the places. All users of a beam share its
speed.

## How it was checked

`tests/test_payload_broadband.py` compares the model with published
numbers.

| Source | Value | Model | Published |
|---|---|---|---|
| Del Portillo et al., 2019: OneWeb | Modulation and coding for its `C/(N+I)` and margin | 16APSK 2/3, 600 Mbit/s | 16APSK 2/3, 599 Mbit/s |
| The same: Telesat | The same | 16APSK 28/45, 559 Mbit/s | 16APSK 28/45, 559 Mbit/s |
| The same: SpaceX | The same | 16APSK 3/4, 675 Mbit/s | 16APSK 3/4, 674 Mbit/s |
| The same: OneWeb, SpaceX, Telesat | Free-space loss | 178.6, 179.6, 185.5 dB | 178.6, 179.6, 185.5 dB |
| The same: OneWeb, SpaceX, Telesat | `C/N` with 2.5 dB of losses | 11.0, 11.2, 10.0 dB | 10.5, 12.0, 9.6 dB |
| ITU-R S.1528, Table 1 | The gain at `ψb` and at `2.58 ψb` | -3, -12.4 dB | -3, -12.4 dB |
| Geometry | Distance of beams of one colour | √3, 2, √7 | √3, 2, √7 |

The losses of 2.5 dB were chosen. The paper lets the amplifier work below
its full power, but gives no number for that.

## Assumptions and limits

- **All beams of a colour send at the same time at full power.** This is
  the worst disturbance. Beams that hop, or beams that are turned off, are
  not in the model.
- **The beams are fixed to the antenna.** Electronic beams that follow a
  place on the ground are not in the model. The table along a run is then
  too low.
- **All beams are round and alike.** A flat antenna has wider beams far
  from its middle. The gain there is lower than in the model.
- **Only the way to the users counts.** The way from the ground into the
  spacecraft must be at least as fast.
- **Rain is only a margin.** For a place, compute it with Recommendation
  ITU-R P.618.
- **The radio rules are not checked:** the limits of the power on the
  ground, and the protection of geostationary satellites.

## Sources

- The pattern: Recommendation ITU-R S.1528-1, 2026
  ([document](https://www.itu.int/dms_pubrec/itu-r/rec/s/R-REC-S.1528-1-202608-I!!PDF-E.pdf)).
- The modulations and codings: Recommendation ITU-R BO.1784-1, 2016, Table 3
  ([document](https://www.itu.int/dms_pubrec/itu-r/rec/bo/R-REC-BO.1784-1-201612-I!!PDF-E.pdf)).
  They come from the standards ETSI EN 302 307-1 and EN 302 307-2.
- The published links: I. del Portillo, B. G. Cameron and E. F. Crawley,
  *Acta Astronautica* 159, 2019
  ([A technical comparison of three low earth orbit satellite constellation systems to provide global broadband](https://bpb-us-e1.wpmucdn.com/sites.mit.edu/dist/e/1448/files/2025/02/delportillo19a.pdf)).

The numbers are facts from these documents. This page is written in this
project's own words. The people and organisations did not check or approve
it. OneWeb, SpaceX and Telesat are names of their owners.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real system beyond the comparison on this page. Do not
use them alone to buy an antenna, to promise a service, or to ask for a
radio licence. Check them with the maker of the antenna and with your
own analysis. The app comes without any warranty, as its licence says.
