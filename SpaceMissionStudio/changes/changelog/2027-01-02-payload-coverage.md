### Added

- **Coverage of the ground by a payload** (CV-8 to CV-12). **Orbit ›
  Coverage** now has the payloads of the scenario in its list **Field of
  view**. It shows how often a camera, a radar, a receiver or a broadband
  antenna sees each place on the Earth, and how long the place waits in
  between:
  - The payload has the form of its own field of view, also one line of
    pixels. It looks where the attitude of the run points it.
  - The limits of its design count: the sunlight, the elevation, the range
    of a receiver, and the angle to the side of a radar. Notes under the
    map name them.
  - The command is `spacemissionstudio coverage FILE --payload NAME`.
  - Orekit gives the same accesses, within 1 s (validation case COV-02).

  You make a payload on **Scenario › Payloads**, as before. The file
  format and the results of a run do not change.
