## Coverage of the ground by a payload (CV-8 to CV-12, 2027-01-02)

Orbit › Coverage had the cameras and antennas of the 3D model, each with a
round field of view. The payloads of a scenario know more about themselves.

- **Decision CV-8: a payload is one more choice of Field of view.** There is
  no new page and no new setting of the scenario. So there is no schema
  step, and the results of a run do not change. The numbers of the other
  choices are identical to the bit.
- **Decision CV-9: the limits of the design count, and a note names them.**
  The stricter of the payload and the page holds. Without this, a camera for
  sunlight would see at night, and the page Payloads would say another
  thing for the same payload.
- **Decision CV-10: each side of a rectangle has its own crossing.** A line
  of pixels passes a place in a millisecond. Samples so close would take
  hours. The sides are planes, so their crossings are found from samples
  that are some seconds apart.
- **Decision CV-11: altimeters, weather profiles and surveillance cameras are
  not in the list.** They do not cover an area of the ground. The page
  Payloads has the distance between tracks and the places of the profiles.
- **Decision CV-12: a run without an attitude has the payload look down**, as
  on the page Payloads. A study of many days then needs no attitude
  control in the run. A note says so.

This is an analysis after a run, so it is not time-critical (NP-1) and
stays in Python with NumPy. Five days of a camera over 41,000 places take
1.6 s in a worker.

Left out: the duty cycle, and a spacecraft that turns to its targets. The
operations plan has those.
