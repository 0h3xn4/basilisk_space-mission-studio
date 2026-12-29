## Imaging radar as a payload (PAY-10 to PAY-12, 2026-12-29)

- **PAY-10 (the kind is chosen when a payload is added, and a file has the
  lowest version that it needs):** **Add** is a menu of the kinds. The
  section `payloads` is version 2 with a radar and stays 1 with cameras
  only. **Why:** the kinds share few values, so a change of the kind would
  lose the rest. An earlier app can still open a file that it understands.
- **PAY-11 (one beam, in two modes, with the published formulas):** the
  radar has a strip and a spotlight mode. The strip is the 3 dB beam of an
  even rectangle. The app chooses the pulse repetition when the user gives
  none. **Why:** these two modes show the choice between a wide and a fine
  image with values from a datasheet. Wide modes with several beams need a
  plan of the beams, which few users have in an early phase.
- **PAY-12 (the radiated power is no heat):** the heat of a radar is its
  power less the radiated part. **Why:** a radar radiates hundreds of watts
  while it works. As heat, they would make the thermal model too warm.
