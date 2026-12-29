# Payload: signal receiver (AIS, ADS-B, IoT)

The receiver is a kind of payload of the scenario's `payloads` section. It
listens to short radio messages from many transmitters. These are ships
(AIS), aircraft (ADS-B) or devices on the ground (IoT). This page tells how
the app computes who is in reach, how many messages collide, and how surely
a transmitter is noticed.

Code: `payloads/receiver.py`. Decisions: PAY-15 to PAY-17. Template 55 has
one. [Payloads](payloads.md) has what all kinds of payload share.

## Contents

- [Who is in reach](#who-is-in-reach)
- [Collisions](#collisions)
- [Noticed](#noticed)
- [Along a run](#along-a-run)
- [The three entries of the Add menu](#the-three-entries-of-the-add-menu)
- [How it was checked](#how-it-was-checked)
- [Assumptions and limits](#assumptions-and-limits)
- [Sources](#sources)
- [Disclaimer](#disclaimer)

## Who is in reach

A transmitter is in reach when all three of these are true:

1. The spacecraft is at least `min_elevation_deg` above its horizon.
2. It is in the beam. The beam is a cone around the look direction.
3. Its signal is strong enough.

The received power is that of the free-space link:

    P = P_t + G_t + G_r - L - 20 log10(4 π d f / c)
    S = 10 log10(k T B) + SNR

| Symbol | Unit | Meaning |
|---|---|---|
| `P`, `S` | dBm | The received power, and the weakest one that is read (the sensitivity). |
| `P_t`, `G_t` | dBm, dBi | The power of the transmitter and the gain of its antenna. |
| `G_r`, `L` | dBi, dB | The gain of the receiver's antenna, and the losses. |
| `d`, `f` | m, Hz | The distance and the frequency. |
| `T`, `B` | K, Hz | The noise temperature of the system, and its bandwidth. |
| `SNR` | dB | The signal over the noise that a message needs. |

The page gives the longest range, at which `P` is equal to `S`. It also
gives the margin for the farthest place that the beam and the elevation
allow. A note tells when signals from there are too weak.

The app puts 1440 places evenly on the ground that the beam sees. The area
in reach is the sum of their shares. The number of transmitters in reach is
this area times `density_per_mkm2`, and those of the regions along a run.

## Collisions

Two messages on one channel at the same time overlap. With `N` transmitters
in reach, the others that overlap one message are in the mean:

    G = k τ (N - 1) / (ΔT c)

| Symbol | Unit | Meaning |
|---|---|---|
| `k` | - | The overlap: 1 for messages in common slots, 2 for messages at any time (ALOHA). |
| `τ`, `ΔT` | s | The length of a message, and the time between two messages of one transmitter. |
| `c` | - | The channels that the transmitters share. |

Ships keep to common slots, but their signals arrive in orbit with different
delays. Report ITU-R M.2084 found 1.6 for them.

The number of others is a Poisson number. A receiver that can tell `K`
messages apart (`separable`) reads a message when fewer than `K` others
overlap it:

    p = e^(-G) (1 + G + G²/2 + ... + G^(K-1) / (K-1)!)

## Noticed

A transmitter is noticed when one message or more arrives while it is in
reach. In the time `T` it sends `M = T / ΔT` messages:

    noticed = 1 - (1 - p)^M

`M` is seldom a whole number. The app then counts the whole messages, and
one more for a part of the transmitters. A device that sends once an hour is
thus seldom noticed in one pass, also without a collision.

In the design case, `T` is the pass of a place under the flight, without the
rotation of the body. **Most in reach for 90 % noticed** is the largest `N`
that still gives 90 % in this pass.

## Along a run

A region is a circle on the ground with a number of transmitters. The app
adds them to the even spread. It puts 37 places in each region and tests at
each time which of them are in reach. The times are at least 20 s apart.

For each region the page gives:

- the minutes in a day that a transmitter in it is in reach;
- the part of its transmitters that was noticed in the run;
- the longest time in which its middle was not in reach.

All transmitters in reach collide with each other, also those of another
region. A crowded sea thus hides the ships of the next one.

## The three entries of the Add menu

The values are a start for a design. Those of ships and aircraft come from
the ITU reports. The gain, the noise and the density of devices are
assumptions.

| Entry | Signal | Receiver |
|---|---|---|
| Ships (AIS) | 162 MHz, 12.5 W, 26.7 ms every 7 s, 2 channels, `k` = 1.6 | Sees everything below, -118 dBm |
| Aircraft (ADS-B) | 1090 MHz, 125 W, 0.12 ms every 0.16 s, 1 channel, `k` = 2 | A beam of 33 deg with 11 dBi at its edge, 400 K |
| Devices (IoT) | 868 MHz, 25 mW, 682 ms every hour, 8 channels, `k` = 2 | A beam of 90 deg, -20 dB (LoRa, spreading factor 12) |

## How it was checked

`tests/test_payload_receiver.py` compares the model with published numbers.

| Source | Value | Model | Published |
|---|---|---|---|
| ITU-R M.2084 | Messages read with 1000 ships | 4.7 % | 4.8 % |
| ITU-R M.2084 | 1000 ships noticed with 100 messages | 99.2 % | 99.3 % |
| ITU-R M.2084 | Most ships for 80 % in 818 s | 1408 | 1420 |
| ITU-R M.2084 | Most ships for all of them in 818 s | 727 | 738 |
| ITU-R M.2084 | Radius in reach from 950 km | 3282 km | 3281 km |
| ITU-R M.2084 | Overhead pass from 950 km | 17.0 min | 16.8 min |
| ITU-R M.2413 | Signal over noise of an aircraft, 500 km | 25.7 dB | 25.7 dB |
| ITU-R M.2413 | The same, 1500 km | 16.1 dB | 16.2 dB |
| ITU-R M.2413 | The same, 4600 km at the edge of the beam | 3.5 dB | 3.5 dB |

The sensitivity of -118 dBm is not a check. The signal over the noise of
9.6 dB is chosen so that 500 K gives it.

Other tests compare the area of a round beam with the closed formula of a
cap. They compare the collisions with the formulas of ALOHA. A straight
flight over a small region must give the numbers of the design case.

## Assumptions and limits

- **The same gain in the whole beam, and none outside.** A real antenna is
  weaker at its edge. Type the gain at the edge to be safe.
- **All transmitters are alike.** Real ships send every 2 s to 3 minutes,
  and small ones (Class B) are weaker.
- **A collision loses the message, however strong it is.** A real receiver
  often reads the stronger of two. The numbers are thus on the safe side.
- **No other radio users.** Land stations and radars on the same frequency
  are not in the numbers. They can hide most messages over some coasts.
- **No air, no rain and no scintillation.** Put them in the losses.
- **Aircraft are on the ground.** At 10 km they are in reach a little
  longer.
- **The places are evenly spread.** The regions are circles of your own. The
  app has no map of ships or aircraft.
- **The duty cycle** lowers the messages along a run evenly.

## Sources

- Ships: Report ITU-R M.2084, *Satellite detection of automatic
  identification system messages*, 2007
  ([report](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-M.2084-2007-PDF-E.pdf)).
- Aircraft: Report ITU-R M.2413, *Reception of automatic dependent
  surveillance broadcast via satellite*, 2017
  ([report](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-M.2413-2017-PDF-E.pdf)).
- Devices: the time of a LoRa message and the signal that it needs are from
  [arXiv:1610.04793](https://arxiv.org/abs/1610.04793).
- Collisions of messages at any time: N. Abramson, "The ALOHA System", AFIPS
  Fall Joint Computer Conference, 1970.

The numbers are facts from these reports. This page is written in this
project's own words. The people and organisations did not check or approve
it.

## Disclaimer

The numbers of a payload are a design aid for an early phase. They are not
validated against a real receiver beyond the comparison on this page. Do not
use them alone to buy or build a receiver, or for the safety of ships,
aircraft or people. Check them with the maker of the receiver and with your
own analysis. The app comes without any warranty, as its licence says.
