### Added

- **Solar panels that turn on eight more satellites** (decisions SM-12 and
  SAD-13). The satellites of templates 03, 06, 26, 35, 36, 48 and 52 and
  the relay of template 49 have solar array drive mechanisms. You can see
  the drives in the 3D model, and Results › 3D View turns the panels to
  the Sun. Satellites that point their body at the Sun keep fixed panels.

### Changed

- **The results of templates 06, 26, 35, 36, 48 and 52 change** (decision
  SM-12). Their panels follow the Sun now, so they make more power, and
  they flex a little. `docs/changes.md` has the numbers. Your own
  scenarios do not change.
- **A satellite without attitude faces the Earth in the 3D view when its
  panels are on drives** (decision SAD-13). Templates 03 and 49 are drawn
  like this. Their runs give the same results. The power budget of 03
  has 10 W more for the drives.
- **Explain warns less about flexing solar arrays** (decision SM-12). When
  all arrays follow the Sun, a recording too slow to show the flexing is
  a plain note now. Arrays without such a drive keep the warning.

### Fixed

- **Run › Plan works for a satellite whose panels are on drives.** It
  stopped with "is not a solar array of the spacecraft", when a joint of
  the 3D model held a solar array. The spacecraft form refused such a
  satellite in an orbit-only scenario with the same message.
- **Run › Plan counts the power of the solar arrays** (decision SAD-14).
  It took only the panel of the power budget, so the planned battery was
  too low for a satellite with solar arrays. Such a plan can change. The
  load of the array drives counts too. A satellite without solar arrays
  gets the same plan as before.
- **Template 51 depends less on the processor.** The drive's Sun angle
  came from small matrix products. Their last digits depend on the
  processor, and a wheel speed moved by up to 6e-5 rad/s. The angle comes
  from plain numbers now. The golden test of 51 failed on a runner
  without AVX-512 (`develop`, run 52370686760), and passes there now.
- **The checks after an edit stay fast when many models are open.** The
  design checks keep 16 models that they have built. The oldest one went
  first, even while you edited it. Now the one used longest ago goes first.
