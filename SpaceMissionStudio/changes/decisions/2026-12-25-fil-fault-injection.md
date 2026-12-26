## Firmware fault injection (slice FIL-42)

- **BF-1 Faults belong to a bench case, in its `faults` list.** A
  closed-loop case refuses them for now. **Why:** the bench owns the
  sensors and the wheel. In the closed loop, the SIL faults (slice
  SW-14) act on the flight software's side.
- **BF-2 Encoder faults follow Basilisk's signal states.** Off reads 0
  speed, stuck keeps the speed of the first faulty step, and the count
  stops in both. **Why:** these are the states Basilisk's encoder model
  knows, so a user meets the same words there.
- **BF-3 A seized wheel is held at 0 rad/s by setting its state.**
  **Why:** Basilisk holds a wheel's torque to its limit, so no torque
  could stop a fast wheel within a step.
- **BF-4 Friction acts against the motion and never reverses the
  wheel.** The wheel's torque limit applies to the sum. **Why:** a
  friction torque larger than what stops the wheel would turn it back.
- **BF-5 A bit flip flips the 32-bit word the firmware reads, for one
  step.** Integers flip as `uint32_t`, the others in their `float`
  bits. **Why:** that is the word in the interface's struct. A single
  upset is the case the review named.
- **BF-6 RW-13 to RW-16 join the standard cases.** Each checks that the
  firmware keeps the current and the wheel speed within their limits,
  or the torque on its command. **Why:** a project without cases then
  meets the faults too. The reference firmware passes each.
- **BF-7 The motor drive's recorded torque stays the drive's own.** The
  report lists each fault with the steps it acted. **Why:** the series
  then show what the firmware asked for. The fault rows show what the
  bench did to it.
