# Payloads

A payload is an instrument that a mission is flown for. A scenario can hold
some in its `payloads` section. This page tells what all kinds of payload
share: the design case, the way along a run, and how the values go to a
run. Code: `payloads/` and `schema/payloads.py`. Decisions: PAY-1 to PAY-31.
Template 55 shows it.

| Kind | Page |
|---|---|
| Camera for reflected sunlight | [Payload: camera for reflected sunlight](payload-camera.md) |
| Thermal infrared camera | [Payload: thermal infrared camera](payload-infrared.md) |
| Imaging radar (SAR) | [Payload: imaging radar (SAR)](payload-radar.md) |
| Signal receiver (AIS, ADS-B, IoT) | [Payload: signal receiver](payload-receiver.md) |
| Weather profiles from GNSS (radio occultation) | [Payload: weather profiles from GNSS](payload-occultation.md) |
| Radar or laser altimeter | [Payload: radar or laser altimeter](payload-altimeter.md) |
| Camera for other satellites and debris | [Payload: camera for other satellites and debris](payload-surveillance.md) |
| Broadband antenna with several beams | [Payload: broadband antenna with several beams](payload-broadband.md) |

A payload is beside the run. By itself it changes nothing in a run: no
mass, no power, no data and no attitude.

## Contents

- [The design case](#the-design-case)
- [Along a run](#along-a-run)
- [Pass the values on to a run](#pass-the-values-on-to-a-run)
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
pixels, or of the beam. Past the horizon there is no ground, and the page
says so.

A payload that makes no images has no swath and no resolution. The page of
its kind tells what it gives in their place.

## Along a run

After a run, the app follows the payload at each recorded time:

1. It takes the recorded position and attitude. In a run without attitude,
   the payload looks straight down, turned to the right of the flight by
   `off_nadir_deg`.
2. It finds where the look direction and the two ends of the strip meet the
   ground. The ground is the WGS-84 ellipsoid of the Earth, and a
   sphere for another body.
3. It computes the slant range, the incidence, the resolution, the swath
   and the area rate there. The area rate is the swath times the part of
   the ground speed that is across the strip.
4. It computes the elevation of the Sun at the place. Under
   `min_sun_elevation_deg`, a camera for sunlight cannot work. A radar
   cannot work when it looks down, because it needs an angle to the side.

**Orbit › Coverage** uses the same payload to tell how often it sees each
place on the Earth ([Coverage and revisit](coverage.md#a-payload-of-the-scenario)).

The payload works for its duty cycle, or less when it cannot work so long.
The area in a day counts a place twice when the payload sees it twice.

## Pass the values on to a run

A run or an operations plan can count with the values of a payload. You
pass them on, for one spacecraft, to parts that the app has already:

| Part | What it gets | Where it counts |
|---|---|---|
| Instrument | The data rate and the power | The memory, the downlink and the battery of a run |
| Heat source | The power, as heat in one node | The thermal model |
| Detector | The pixel pitch, the focal length and the field of view | The resolution and the coverage in an operations plan |

- **The instrument has the mean of an orbit.** An instrument of a run works
  all the time. Thus it gets the data rate times the duty cycle, and the
  mean of the power at work and in standby.
- **With an operations plan, it has the values at work.** This holds when
  an activity of the plan switches the instrument. The plan then gives the
  time.
- **The heat follows the instrument** when both have the same power. All
  the power becomes heat in the node that you choose. A radar radiates a
  part of its power, so its heat is less and has its own number.
- **The spacecraft must have the part.** Without a battery, the instrument
  has no power. Without a memory, a thermal model or a place in the plan,
  the page says what is missing.

The instrument and the heat source get the name of the payload. When you
edit the payload later, the app compares them by this name. A warning tells
when they have other values. Then pass them on again. The app does not
change them by itself, because that would change your next run.

## How it was checked

- The geometry against the sine rule and the sum of the angles.
- A run on a sphere without rotation against the design case.
- The side of a positive angle: right of an eastward flight is south.
- A run with an instrument that has the values of a payload: the data grow
  by the rate times the time.

The tests are in `tests/test_payloads.py` and
`tests/test_payload_pass_on.py`, with one file for each further kind.

## Assumptions and limits

- **No clouds and no terrain.**
- **The design case has a circular orbit and no rotation of the body.** The
  numbers along a run do not have these limits.
- **The rates of a run are between its samples.** With more than 60 s
  between them, the page says that the area is a rough one.
- **The payload has no mass.** Give its mass to the spacecraft or its 3D
  model.
- **The mean of an orbit hides the peaks.** The largest power and the
  largest data rate are those of the design case. Check them against the
  battery and the memory bus by hand.

## Sources

- Geometry: J. R. Wertz, D. F. Everett and J. J. Puschell (eds.), *Space
  Mission Engineering: The New SMAD*, 2011, chapter 10.
- Ground and rotation of the Earth: as in the rest of the app
  ([Environment data](environment-and-data.md)).

This page is written in this project's own words.

## Disclaimer

The numbers of a payload are a design aid for an early phase. Do not use
them alone to buy, build or operate a payload. Check them with its maker
and with your own analysis. The app comes without any warranty, as its
licence says.
