## The flight software in C and template 58 (2027-01-01, CFT-1 to CFT-5)

Burki asked for a template with proper C flight software (2027-01-01,
19:48 UTC), before the tutorial videos.

- **CFT-1: a program that the app builds can read the sensors.** Before,
  a program of the user's got only the inputs of the app's own modules:
  the navigation, not the star tracker, the gyro or the Sun sensors. So
  nobody could write an attitude filter. The capture of a spacecraft now
  lists its sensors apart (`FswCapture.sensors`), and the adapter of a
  project built in the app has them as further inputs, after the others.
  The program names those that it reads in its HELLO. An exported project,
  the protocol's version, the packet identifiers and programs from before
  do not change. A fault on a sensor that the program does not read is
  named in the report. Not taken: new inputs for the exports too, which
  would change each exported interface for modules that do not read them.
- **CFT-2: the app writes the files; the repository has no second copy
  for one template.** The C files are in
  `fsw_export/templates/flight_software/`, and `mission_config.h` and
  `fsw_adapter.c` are filled for the spacecraft. So the code of template
  58 is the code that a user gets in a new scenario (TRC-1). It is offered
  only for a spacecraft that has the hardware; else the wizard says what is
  missing. The torque rods, the Sun sensors and the magnetometer are
  optional. The code is written from published equations, which each file
  and `docs/sources.md` name. Basilisk's modules are not in it.
- **CFT-3: Create Starter Files is also on the Firmware page.** A
  template is one file, so the C files of its project are not there when
  it is opened. The button writes them next to the saved scenario, and
  never over a file.
- **CFT-4: template 58 flies the satellite of template 07** with three
  torque rods of 15 A·m², on an orbit over the line between day and night.
  There, the solar cells see the Sun in the safe mode and in Earth
  pointing. Its Sun sensors see 170 deg, because with 110 deg the
  direction of the Sun was up to 35 deg wrong. A normal run uses the app's
  flight software, which is the reference of the pointing error.
- **CFT-5: a shorter copy of a scenario drops the SIL entries past its
  end** (`schema.firmware.cut_to_duration`). The rule that a window ends
  inside the run stays for the scenario itself.
