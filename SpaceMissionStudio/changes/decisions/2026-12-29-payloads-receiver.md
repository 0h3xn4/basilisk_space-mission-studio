## Signal receiver as a payload (PAY-15 to PAY-17, 2026-12-29)

- **PAY-15 (one kind, three entries in the Add menu):** a receiver for
  ships, aircraft or devices is one kind, `receiver`. The three entries of
  the menu differ only in their first values, and the file does not hold
  which one it was. **Why:** the model is the same for all three. A user can
  thus also describe a signal that is not in the menu.
- **PAY-16 (a collision loses the message):** a message is lost when
  `separable` others or more overlap it, however strong it is. **Why:** the
  ITU report on ships counts so, and its numbers can be checked. Reading the
  stronger one of two needs the power of each transmitter, which the user
  seldom knows.
- **PAY-17 (regions of the user, no map of ships):** the transmitters are
  spread evenly, with circles of more transmitters that the user types.
  **Why:** the app bundles only data with a licence that allows it, and the
  numbers of a sea or an airspace change with the season and the year.
