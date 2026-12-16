## Detailed templates, wave 2 (2026-12-16)

Wave 2 of Burki's "Enrich in place, in waves" (template detail review,
`/mnt/project-files/reviews/templates-detail-2026-12.md`). It covers the
showcases 04, 26, 27, 28, 32, 35, 36, 38, 41 and 43. Every low-orbit
showcase with solar pressure now uses degree-80 gravity (TD-W1-2). 03 at
GEO keeps degree 10, where the field beyond it is negligible.

- **Decision TD-W2-1: 41 flies the presets' flight detail.** Its
  illustrative errors (0.02 deg, 0.001 deg/s) become those of the
  datasheet sensors: 8 arcsec and 1.5e-6 rad/s, bounded at 3 sigma. Six
  sun sensors give a Sun vector, and four wheels sit in a pyramid. The
  pointing stays within what the errors imply: about 0.015 deg against
  0.07 deg before. 41 has no solar pressure and keeps degree 10.
- **Decision TD-W2-2: 27 flies the true attitude.** It takes the presets'
  sensors and four wheels but no navigation errors. The sun sensors'
  errors move the pointing by about a degree, which would bury the
  wings' 0.001 deg ringing, the template's lesson.
- **Decision TD-W2-3: 26's equipment list is 23's platform with the
  camera and a mass memory.** Its items are marked `mass_in_model`: the
  3D model's parts already hold the 150 kg, so the list adds no second
  mass. Of 23's 49.5 kg payload allocation, 6 kg is the camera, 0.5 kg
  the memory, and 43 kg stays an allocation.
- **Decision TD-W2-4: 35 and 36 fly 26's detailed spacecraft.** They get
  its sensors, wheels and navigation errors, but not its equipment list:
  their camera draws 25 W, not 26's 15 W. Their plans keep every number
  their descriptions give.

Not in this wave: 03's propellant budget and equipment list, and the
sensor mounts of 28, 32 and 43. Mounts change no result (only the design
checks read them), and 03 needs the generator to reproduce it first.
