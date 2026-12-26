## Pointing error budget scope D: the indices over a Monte Carlo batch (2026-12-20)

Backlog item PEB-D. The owner's six questions (Q1 to Q6) were answered
with the recommended option under the standing permission (2026-12-13).
The scenario file does not change. The batch summary gains optional
fields: a summary without them still loads (its batch gives "not
measured"). The golden files are byte-identical.

- **Decision PE-38: the batch summary keeps each run's attitude error
  angle (Q1).**
  - Only when the scenario has a pointing budget, per spacecraft with
    one, from `<sc>.plan.pointing_error_deg` or
    `<sc>.comms_pointing.pointing_error_deg` (as PE-27). Each run
    retains every k-th sample so that at most `MAX_SAMPLES` (2000)
    stay, the stride of the orbits. The summary's npz holds `et_<i>` and
    `e_<i>`; its JSON names the spacecraft and series. **Why:** the
    run files are pickles that a received batch never loads (S-04);
    2000 samples a run is the size the orbits already take.
  - Added cases (`add_cases`) keep the samples at the summary's own
    times, so they join it; a side without a spacecraft's series gets
    rows of NaN. **Why:** the indices compare runs sample by sample.
- **Decision PE-39: the requirement's interpretation decides how the
  runs combine (Q2).** Temporal: each run's own value at the
  probability over its time, the batch shows the worst run. Ensemble:
  at each time, the value at the probability over the runs, the batch
  shows the largest over time. Mixed: every sample of every run
  together. Within a run the values are those of PE-30, PE-34 and
  PE-35. **Why:** ECSS-E-ST-60-10's three interpretations, read
  literally; the worst run and the largest over time are the
  conservative summaries.
- **Decision PE-40: a crashed run counts as not meeting the requirement
  (Q3).** For ensemble and mixed it enters as an error larger than any
  limit; when the crashed runs are more than the probability allows,
  the status is "not met". A run that did not record the series is not
  judged. **Why:** a run that did not finish did not meet the pointing;
  leaving it out would make a batch with crashes look better.
- **Decision PE-41: a temporal requirement also gives k of N and a
  Clopper-Pearson upper bound (Q4).** k runs of the N judged exceed the
  limit; the upper bound on that share uses the requirement's
  probability as confidence (`clopper_pearson_upper`, as the Monte
  Carlo requirements, MC-5). **Why:** the empirical value says how
  bad the worst run is; the bound says how sure the batch is that few
  runs miss.
- **Decision PE-42: `budgets --pointing --batch DIR` (Q5).** The table
  follows the budget (and `--run`'s table) as text, or as CSV rows after
  a blank row. A folder without a summary is an input error (exit 1).
  `--batch` without `--pointing` is refused. **Why:** the same shape as
  `--run` (PE-33).
- **Decision PE-43: Attitude › Pointing budget shows the batch below
  "Measured from Run N" (Q5, Q6).** The batch is the one that Results ›
  Monte Carlo shows (orbit batches); its folder names it. The page's
  minimum height grows from 1040 to 1240 px. The limits of one run
  carry over: the angle of the whole error is an upper bound about an
  axis (PE-29) and the relative value is not a bound (PE-36); the
  notes say so. **Why:** the batch sits next to the run it extends; the
  page already scrolls.
