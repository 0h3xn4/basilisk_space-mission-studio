## No JSON boxes in the forms (2026-12-30)

- **NJ-1: the forms have no box for JSON.** The owner, 2026-12-29: "the
  users would have no clue what that field is for anyway so off with it".
  The parameters without a field (`fsw_params`, `control_params` and the
  `params` of a device are open records) stay as the file has them. One
  line under the fields names them and points to the JSON page, because a
  value that acts in a run must not be hidden. No template has one.
  **Reset to template** and **Apply device values** still drop them, as
  before.
- **NJ-2: no controls without parameters.** The note about ticks and
  **Reset to template** are hidden for a mode or a kind without fields. For
  a device kind of a newer version, the button would only drop what the file
  has.
- **NJ-3: two parameters get a field.** `rWB_B` of a wheel: the jitter
  estimate and its check run use it. `useMinPulseTime` of a thruster:
  Basilisk sets `MinOnTime` to 0 without it, so the field **Minimum on-time**
  had no effect alone. Its default stays off, so no result changes.
- **NJ-4: these stay on the JSON page.** The harmonics of a wheel
  (`U_harmonics`) need a table in both forms. `RWModel` needs a step far
  shorter than a mission run has. No page or manual text needs the others:
  `P_max`, `u_min`, `useMinTorque`, `useMaxTorque` and `label` of a wheel;
  `areaNozzle`, `MaxSwirlTorque`, `cutoffFrequency`, `thrBlowDownCoeff`,
  `ispBlowDownCoeff` and `label` of a thruster.
