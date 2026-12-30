## 2026-12-30: cFS, commands before the connection (CFS-78)

- **CFS-78. The first SMS_HK of a run turns the command buttons on.** The
  window got its first report when the simulation was built, before cFS was
  asked to send the commands to the run. A command in this gap was lost. A
  test on Windows found it. The version of cFE in the report is not enough:
  TO_LAB may still have the request for the commands in its queue. The first
  step sends SMS_HK, and it comes after the time of cFS was set, with answers
  that TO_LAB sent on after that request.
