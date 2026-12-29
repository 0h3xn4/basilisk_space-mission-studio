# The ground link

A run can send its telemetry to a ground tool. This page describes the
packets, the limits and the file that describes them. The design is in
[A neutral ground link](../ground-link/GROUND_LINK_PLAN.md).

SpaceMissionStudio knows no ground tool. The packets are CCSDS space
packets (CCSDS 133.0-B). Their description is a file in XTCE 1.2, a
standard of the OMG and of CCSDS. Each tool that reads both can show a run.

## The packets

Modules in C++ make the packets in the run (`cpp/ground_link`). They read
Basilisk's messages and change no result.

A packet exists only when the run has its part. A spacecraft without
wheels has no packet of wheels.

| APID | Packet | Values |
|---|---|---|
| `0x100` and up | One for each port of the flight software | All values of the port's message |
| `0x200` | `ORBIT_AND_ATTITUDE` | Position, velocity, attitude (MRPs), body rate |
| `0x201` | `WHEELS` | Speed and motor torque of each reaction wheel |
| `0x202` | `POWER` | Charge and capacity of the battery, net power, power of each solar array |
| `0x203` | `SUN` | Illumination (1 in full sunlight, 0 in the umbra), direction of the Sun in the body frame |
| `0x204` | `DATA_STORAGE` | Data in the memory, its capacity, net rate |
| `0x205` | `TANKS_AND_THRUSTERS` | Propellant and its change, thrust of each thruster |
| `0x206` | `CONTACTS` | For each ground station: visible or not, elevation, distance |
| `0x207` | `JOINTS` | Position and rate of each array drive and of each joint of an arm or a boom |

- **Names.** A value has the name `<packet>__<value>_<index>`, for example
  `WHEELS__speed_0`. The index starts at 0, as in the results. The
  description of the value names the part.
- **Units.** The units are SI units. The charge of the battery is in
  joules, and the data in the memory is in bits.
- **Quaternions.** A quaternion is `q1` to `q4` as Markley and Crassidis
  write it: the vector part first, the scalar last. Basilisk's messages have
  the scalar first, so a packet has another order than the message. The
  attitude of the spacecraft is in MRPs.
- **Ports.** The packets of the ports are those of the flight software
  export. Some flight software cannot be exported, for example a detumble.
  Then there are no packets of ports. The other packets exist.

## The bytes of a packet

This is layout 2. Layout 1 is the one of the flight software export.

| Bytes | Content |
|---|---|
| 0 to 5 | The primary header of a space packet |
| 6 | `0x1F`: a CCSDS unsegmented time code follows, from 1958 in TAI |
| 7 to 13 | The time: 4 bytes of seconds, 3 bytes of the fraction |
| 14 to 21 | The simulation time in nanoseconds |
| 22 | 1 when the simulation has written all values of the packet, else 0 |
| 23 and up | The values, big-endian, without gaps |

**The description's identifier** is 32 bits of a SHA-256 hash of the
layout, the packets, the names, the kinds of number and the units. It is in
the XTCE file. Two scenarios with the same packets have the same identifier.

## The time of a value

- The time code is TAI. It has a step of 60 ns. The simulation time after
  it is exact.
- The simulation counts in TDB. The packet adds the simulated seconds to
  the TAI time of the start. The two clocks differ by at most 3.4 ms.
- Some models run before the spacecraft moves in a step: the sunlight, the
  net power and the torque of the wheels. Their values are for the start of
  the step. The results give them the time of the start. The packet has the
  time of its step, so the two times differ by one step.

## The limits

A ground tool shows an alarm when a value is outside its limits. The limits
come from the scenario. A limit that the scenario does not have is not made
up.

| Value | Warning | Critical | Source |
|---|---|---|---|
| Speed of a wheel | At `warning_fraction` of the largest speed | At the largest speed | The wheel |
| Data in the memory | At `warning_fraction` of the capacity | At the capacity | The memory |
| Charge of the battery | None | Below the lowest planned charge | `min_soc` of the operations inputs |
| Propellant | None | 0 kg | The empty tank |

| Parameter (`ground_link.*`) | Default | Unit | What it controls | Source |
|---|---|---|---|---|
| `warning_fraction` | 0.9 | [-] | The packets warn at this fraction of a wheel's largest speed and of the memory's capacity. | SpaceMissionStudio's own choice: 90 % leaves time to act and is not reached in quiet operation |

## How it is checked

- `tests/test_ground_link_description.py` makes the file of every template.
  It reads packets with the file alone and compares each value with the
  results of the run. All values are the same bits.
- The file is valid against the XTCE 1.2 schema for every template.

## Disclaimer

The packets and limits are for a simulation. They are not a specification
for a real spacecraft or a real ground segment. The app comes without any
warranty, as its licence says.
