# Monte Carlo statistics

This page tells how a Monte Carlo batch:

- measures its spread: the offset of each run from the mean of all runs,
  and the 1-sigma of those offsets;
- judges a requirement on the outcomes of its runs: the probability of
  not meeting it, with an exact upper bound;
- describes its outcomes (minimum, percentiles, maximum, the empirical
  distribution), and which drawn values go with them (the sensitivity).

**Code:** `spacemissionstudio/engine/monte_carlo_results.py`,
`spacemissionstudio/engine/monte_carlo_requirements.py` and
`spacemissionstudio/engine/monte_carlo_statistics.py`. The models are
declared in `spacemissionstudio/config/models.py` (see
[Selectable models](README.md#selectable-models)).

## The offsets

At each sample, three directions:

- R points from the central body to the mean position of the runs;
- W is along the angular momentum of the mean orbit;
- S = W x R.

The offsets of a run, in metres:

- **radial:** its distance from the central body, minus the mean
  distance of the runs;
- **along-track:** the arc, at that mean distance, by which it leads (+)
  or trails (-) R in the R-S plane;
- **cross-track:** the arc out of that plane.

**Arcs, not straight lines.** As the orbit curves away from the chord, a
straight-line frame would turn a large along-track spread into a false
radial one.

## The spread: `spread_statistic`

The spread is the standard deviation of each offset over the N runs that
succeeded, at each sample. Which standard deviation is a choice,
`monte_carlo.spread_statistic`. A project configuration file sets it, as
it sets any parameter:

```yaml
parameters:
  monte_carlo.spread_statistic: sample   # [-] population (default) or sample
```

| Model | Name | Formula | Use it when |
|---|---|---|---|
| Population standard deviation | `population` (default) | sqrt(sum((x_k - mean)^2) / N) | the spread should describe these runs |
| Sample standard deviation | `sample` | sqrt(sum((x_k - mean)^2) / (N - 1)) | the runs stand for the distribution the dispersions describe |

The sample standard deviation is sqrt(N / (N - 1)) times the population
one: 1.22 times for 3 runs, 1.05 for 10, 1.005 for 100. The difference is
important only for small batches.

### Population standard deviation (`population`)

- **Inputs:** the radial, along-track and cross-track offset of each
  successful run from the mean of the batch [m], at each sample; N, the
  number of runs that succeeded.
- **Outputs:** the `<spacecraft>.monte_carlo.spread` series [m], the
  spread tiles of **Results › Monte Carlo**, the line "1-sigma at the end"
  of the command line.
- **Assumptions:** the spread describes these N runs only, not the
  distribution that they were drawn from. One run gives a spread of 0.
- **Reference:** NumPy reference, `numpy.std`: the `ddof` argument (0,
  the default, divides by N).
- **Checked against:** `tests/test_monte_carlo_results.py` (the spread is
  `numpy.std` of the offsets of the runs), `tests/test_model_registry.py`
  (the formula for three runs).
- **Why it is the default:** the tool used it before it had the choice,
  so every batch reads as it did. No derivation recorded.

### Sample standard deviation (`sample`)

- **Inputs and outputs:** as for the population standard deviation.
- **Assumptions:** the runs are a random sample of the distribution that
  the dispersions describe.
  - The division by N - 1 (Bessel's correction) makes the variance an
    unbiased estimate of the variance of that distribution.
  - The standard deviation itself is still slightly low for few runs.
  - One run gives a spread of 0, because N - 1 would be 0.
- **Reference:** NumPy reference, `numpy.std`: the `ddof` argument (1
  divides by N - 1).
- **Checked against:** `tests/test_model_registry.py` (the formula, and
  the sqrt(3/2) ratio for three runs), `tests/test_monte_carlo.py` (a
  batch run with it keeps and records it).

## Where the choice shows

- **The batch keeps it.** `batch_results.json` records the statistic
  that the batch was run with (`spread_statistic`). Thus a batch opened
  later reads the same, whatever the project file says by then. A summary
  without the key reads as `population`.
- **The provenance of the batch** (`archive.provenance.json`) records it
  under `models`: the name, title, method and references of the model.
- **Results › Monte Carlo** names it in the line under the title ("...
  1-sigma offsets from the mean of all runs (population standard
  deviation) ..."). Its tooltip gives the formula.
- **The command line** prints it after the spread:
  `1-sigma: the population standard deviation of the 20 run(s)
  (monte_carlo.spread_statistic: population)`.

## The outcomes of each run

Each run of a batch keeps its headline figures (`engine/run_summary.py`,
`overview_figures`). They are the same as **Results › Overview** shows
for a single run:

- the run length;
- for each spacecraft:
  - the orbital period, the lowest and the highest altitude;
  - delta-V, propellant used, the mean semi-major axis change;
  - the lowest link margin, the lowest battery charge;
  - passes, contact time, eclipses, eclipse time and data downlinked.

A figure is there only when the run recorded what it is read from.

When the altitude of a run does not change, **Overview** shows one
altitude. The batch then keeps that value as both the lowest and the
highest altitude, so that every run has the same outcomes. The list and
each unit are `MONTE_CARLO_OUTCOMES` in `schema/scenario.py`.

## The probability of not meeting a requirement: `probability_bound`

A requirement (`monte_carlo.requirements` in the scenario) limits one
outcome of one spacecraft: `at_least` or `at_most`, in the unit of the
outcome. For each requirement:

- **N**, the runs evaluated: the successful runs that recorded the
  outcome, and the crashed runs. A successful run without the outcome is
  *not evaluated* and is not in N.
- **k**, the runs that do not meet it. A crashed run has no outcome and
  counts as not meeting every requirement: the conservative reading
  (decision MC-6). The table shows how many of the k crashed.
- **The estimate** k/N.
- **The upper bound** at the confidence C of the requirement: the
  one-sided Clopper-Pearson bound, the choice
  `monte_carlo.probability_bound`.
- **The verdict**, with an allowed probability (`max_probability`):
  *met* when the upper bound is at or below it, else *not shown*.

There is one model. The choice is there so that a later model can be
added.

| Model | Name | Formula |
|---|---|---|
| Clopper-Pearson exact upper bound | `clopper_pearson` (default) | the p at which sum over i = 0..k of C(N, i) p^i (1 - p)^(N - i) = 1 - C |

### Clopper-Pearson exact upper bound (`clopper_pearson`)

- **Inputs:** N, the runs evaluated; k, the runs that do not meet the
  requirement (crashed runs included); C, the confidence of the
  requirement. C has no default: each requirement states it (decision
  MC-5).
- **Method.** The bound is the probability p at which the binomial
  probability of k or fewer failures in N runs equals 1 - C.
  - The app finds it by bisection on that sum.
  - It computes the largest term of the sum with `math.lgamma`, so no
    factorial overflows. No table and no SciPy.
  - For k = 0, the bound is 1 - (1 - C)^(1/N). For k = N, it is 1.
- **Outputs:** the estimate, upper bound and verdict of the Requirements
  table (**Results › Monte Carlo › Requirements**, and the table of the
  command line). The exit status of `monte-carlo` is 5 when a requirement
  with an allowed probability is not shown met.
- **Assumptions:**
  - The runs are independent, and each fails with the same probability
    (a binomial count). Basilisk's controller draws the dispersions and
    seeds of each run independently.
  - One-sided: an upper bound only.
  - Exact, thus conservative: the true coverage is at least C, and more
    for small N.
- **Reference.** C. J. Clopper and E. S. Pearson, "The use of confidence
  or fiducial limits illustrated in the case of the binomial",
  Biometrika 26(4), 1934, pp. 404-413.
- **Checked against:** `tests/test_monte_carlo_requirements.py`:
  - the closed form for k = 0;
  - the regularized incomplete beta function I_p(k + 1, N - k) = C, the
    other form of the bound, computed exactly in rational numbers (an
    independent method);
  - monotonic in k and C; 1 for k = N.

**Read the bound, not only the estimate.** With 20 runs and no failure,
the estimate is 0. But the bound at C = 0.95 is
1 - 0.05^(1/20) = 0.139. Thus 20 runs cannot show a probability of
failure below 0.139 at that confidence.

**The batch keeps it.** `batch_results.json` records the requirements
that the batch was run with (`requirements`) and the model of the bound
(`probability_bound`). The app computes the verdicts when it reads the
batch, from the outcomes that the batch keeps. The provenance of the batch
records the model under `models`.

## A thermal batch against its nodes' limits

The thermal Monte Carlo (`thermal.monte_carlo`) uses the same bound. It
bounds the probability that a run leaves the operating or survival range
of a node (Monte Carlo plan B4, decisions MC-22 and MC-23):

- **Inputs:**
  - N, the runs evaluated: the runs solved, and the runs whose draw the
    model refused;
  - k, the runs whose own solved temperature is below the low end of the
    range, or above its high end, at any time step. A refused run counts
    as outside every range;
  - C, the `confidence` of the thermal Monte Carlo: optional, with no
    default.
- **Outputs:**
  - per node and range, k/N and, with C, the Clopper-Pearson upper bound
    above (the model in effect for `probability_bound`);
  - the **Node limits** tab of **Results › Monte Carlo**, and the table of
    `thermal --monte-carlo` on the command line;
  - the thermal summary keeps the rows (`node_limits`), counted when the
    batch is solved.
- **Assumptions:** as above (independent runs, one probability each),
  and the ranges of the case solved (with its overrides).
- **Checked against:** `tests/test_monte_carlo_requirements.py` (a
  synthetic batch with known exceedances) and
  `tests/test_thermal_studies.py` (template 33: the counts equal those
  read from the kept temperatures).

## The band of a thermal or operations batch

The plots of a thermal batch and of an operations batch draw three lines
at each sample:

- the mean of the runs;
- "mean - 3 standard deviations (not a probability bound)";
- "mean + 3 standard deviations (not a probability bound)".

The lines are the mean plus or minus three standard deviations of the
runs at that sample, by the `spread_statistic` of the batch. The label
says what they are.

- The lines assume no distribution. Thus they are no bound on a
  probability.
- For a normal distribution, about 0.27 % of the runs would be outside.
  For another distribution, any share can be outside.
- For a probability, use the outcome statistics below, a requirement, or
  the **Node limits** tab of a thermal batch (decision MC-27).

## Outcome statistics: `percentile_method` and `percentiles`

For each outcome of a batch, over the successful runs that recorded it,
the app gives (Monte Carlo plan B3):

- N, the minimum, the percentiles and the maximum;
- the empirical distribution.

The outcomes:

- where each run ended against the mean of the batch: the radial,
  along-track and cross-track offsets of the Runs table, in km;
- its **Overview** figures;
- for a thermal batch, the lowest and the highest temperature of each
  node;
- for an operations batch, its drawn outcomes and the lowest and the
  highest value of each profile.

A crashed run has no outcome and is not in N.

- **The percentiles** shown are a parameter, `monte_carlo.percentiles`
  [%]. The default is 1, 5, 50, 95 and 99 %, the owner's answer to plan
  Q8 (decision MC-27, confirmed 2026-11-24). A project file changes them:

  ```yaml
  parameters:
    monte_carlo.percentiles: [10, 50, 90]   # [%]
  ```

- **The method** is a choice, `monte_carlo.percentile_method`, with one
  model. The choice is there so that a later model can be added.
- **The empirical distribution function** F(x) is the fraction of the N
  runs whose value is at or below x.
  - The **Statistics** tab draws it as a step plot.
  - It is 0 below the smallest value, and 1 from the largest value on. At
    each value, it steps up by the share of runs that have that value.
  - No method is chosen for it: it is the runs themselves.

| Model | Name | Formula |
|---|---|---|
| Linear interpolation (Hyndman and Fan's definition 7) | `linear` (default) | h = (N - 1) p / 100 + 1; x_j + (h - j)(x_(j+1) - x_j), j = floor(h) |

### Linear interpolation (Hyndman and Fan's definition 7) (`linear`)

- **Inputs:** the value of the outcome for each successful run (a run
  without it is left out); the percentiles to show,
  `monte_carlo.percentiles`.
- **Method:** for the p-th percentile of the N values sorted,
  x_1 <= ... <= x_N: h = (N - 1) p / 100 + 1, and the percentile is
  x_j + (h - j)(x_(j+1) - x_j) with j = floor(h).
  - The 0th percentile is the minimum and the 100th the maximum.
  - It is `numpy.percentile` with `method="linear"`, NumPy's default.
    Thus a percentile that NumPy computes from the CSV of the Runs table
    is the same number.
- **Outputs:** the Statistics table of **Results › Monte Carlo**.
- **Assumptions:** the percentiles describe these N runs, not the
  distribution that they were drawn from. They are no confidence bound.
  With few runs, the 1st and 99th percentiles are between the two most
  extreme runs.
- **References:** R. J. Hyndman and Y. Fan, "Sample quantiles in
  statistical packages", The American Statistician 50(4), 1996,
  pp. 361-365, definition 7; NumPy reference, `numpy.percentile`.
- **Checked against:** `tests/test_monte_carlo_statistics.py`: the
  percentiles equal `numpy.percentile` with the method, for every model;
  the last value of the step function is exactly 1.

## Sensitivity: `sensitivity_measure`

The sensitivity shows which drawn values go with which outcomes (Monte
Carlo plan B2).

- It is the correlation of each drawn value (the value of each dispersion
  in each run) with each outcome above.
- The table is sorted by the size of the correlation, whatever its sign.
- A scatter plot shows the pair that you select.

The measure is a choice, `monte_carlo.sensitivity_measure`.

- **Pairwise:** a run counts for a pair when it recorded the two values.
  A crashed run (no outcome) and a run without that outcome are left out
  of that pair only. The table shows N for each pair.
- **No value:** some columns and pairs have no correlation. The table
  shows "—" for them, never NaN:
  - a column that does not change over those runs (template 09's
    drag-free orbit: the mass changes no outcome);
  - a pair of fewer than 3 runs.
- **Not a cause:** a correlation says which drawn values go with which
  outcomes in these runs. Basilisk's controller draws each dispersion
  independently, so two drawn values do not share a correlation by their
  draw.

| Model | Name | Formula |
|---|---|---|
| Spearman's rank correlation | `spearman` (default) | Pearson's correlation of the ranks, tied values at their mean rank |
| Pearson's correlation | `pearson` | sum((x_k - mean x)(y_k - mean y)) / sqrt(sum((x_k - mean x)^2) sum((y_k - mean y)^2)) |

```yaml
parameters:
  monte_carlo.sensitivity_measure: pearson   # [-] spearman (default) or pearson
```

### Spearman's rank correlation (`spearman`)

- **Inputs:** the drawn value and the outcome of each run, pairwise; N.
- **Method:**
  1. Each column is replaced by its ranks, 1 for the smallest. Tied
     values get the mean of the ranks that they share: 10, 20, 20, 30
     rank 1, 2.5, 2.5, 4.
  2. Then the app computes Pearson's correlation of the ranks.

  NumPy only, no SciPy.
- **Outputs:** the Sensitivity table and its scatter plot.
- **How to read it.** +1 when the outcome always increases with the drawn
  value. -1 when it always decreases. Near 0 when they are not related.
  Any monotonic relation counts, not only a straight line. A few extreme
  runs move it little: thus it is the default.
- **Reference:** C. Spearman, "The proof and measurement of association
  between two things", American Journal of Psychology 15(1), 1904,
  pp. 72-101.
- **Checked against:** `tests/test_monte_carlo_statistics.py`:
  - inputs that make the outcome increase, decrease or not change give
    +1, -1 and about 0;
  - ties take their mean rank (a case of four values computed by hand
    gives sqrt(0.9));
  - a case of five values computed by hand.

### Pearson's correlation (`pearson`)

- **Inputs, outputs, assumptions:** as for Spearman's.
- **Method:** the correlation of the values themselves. It is +1 or -1
  only when the outcome is a straight-line function of the drawn value.
- **Reference:** K. Pearson, "Mathematical contributions to the theory of
  evolution. III. Regression, heredity, and panmixia", Philosophical
  Transactions of the Royal Society of London A 187, 1896, pp. 253-318.
- **Checked against:** `tests/test_monte_carlo_statistics.py`: a straight
  line gives 1; x = 1..5 against (1, 2, 3, 4, 100) gives 20 / sqrt(761),
  computed by hand.

## Where these choices show

- **The batch keeps them.** `batch_results.json` records
  `sensitivity_measure`, `percentile_method` and `percentiles` as the
  batch was run. They are optional keys, and the format is still 1. Thus
  a batch opened later reads the same. A summary without them reads with
  the defaults. The provenance of the batch records the two models under
  `models`.
- **Results › Monte Carlo** names the model in the heading of the
  Sensitivity table. The hint of each tab gives the method and its
  reference in its tooltip. The app computes the statistics and
  correlations off the GUI thread, when the **Statistics** or
  **Sensitivity** tab first shows.
- **The batch report** (**Export report...**, `monte-carlo --report`;
  `engine.monte_carlo_report`) writes the same numbers, from the same
  functions, with the record of each model (name, title, method and
  references).
- **The command line** (`monte-carlo`, and `--summarize`) prints the
  statistics table and the ten strongest correlations.
- **Convergence** (plan C3, decision MC-49;
  `monte_carlo_statistics.requirement_convergence`). Each requirement
  is judged on the first n cases, in case order, for each n up to the
  number of cases. The
  rules are those of `evaluate`: a crashed case counts as not met, and
  a case without the outcome is not evaluated. The command line prints
  the points at a quarter, a half, three quarters and all of the cases.
  `runs_to_show(p, c, k)` is the fewest evaluated runs whose exact
  bound with k runs not met is at or below p. Without a failure it is
  ceil(ln(1 - c) / ln(1 - p)): 299 runs for c = 0.95 and p = 0.01.

- **Envelopes over time** (plan C4, decision MC-50;
  `monte_carlo_results.percentile_envelope`). For a thermal node or an
  operations profile, the same percentiles by the same method, over the
  runs at each sample. The series is `<node>.envelope` (thermal) or
  `<profile>.envelope` (operations). An orbit batch has none yet.

## Sampling: `monte_carlo.sampling`

`random` (the default): Basilisk draws each value. `latin_hypercube`
(plan C5, decisions MC-51 and MC-52;
`engine.monte_carlo.latin_hypercube`): a Latin hypercube of the N runs
(M. D. McKay, R. J. Beckman and W. J. Conover, Technometrics 21(2),
1979, pp. 239-245) gives each one-number uniform or normal dispersion
its values. On each dispersion, run k falls in stratum pi(k) of N equal
strata, at a uniform place in it:

    u = (pi(k) + v) / N,  v uniform in [0, 1)

A uniform value is low + (high - low) u. A normal value is mean +
sigma Phi^-1(u), clipped to its bounds as Basilisk clips its draw. The
design comes from the batch seed (0 without one). The vector and
per-device dispersions stay random.

A design spreads the values more evenly than random draws. The
statistics of this page still treat the runs as independent draws: the
bounds of a requirement do not take the design into account.

## How each statistic was computed

Each statistic of **Results › Monte Carlo** has a trace (slice
TR-R1b-11, decision TR-70): **How was this computed?** on a cell of the
Statistics tab, or on a 1-sigma tile, opens it in the Trace panel.

- **The inputs** are the value of each run, one row per successful run
  that recorded the outcome, in the order of the runs. Each row names
  its run and links to the run's `run<N>.json`: the values it drew and
  the seeds that Basilisk gave it. **Go to** on the row opens those
  values and offers **Run This Case**.
- **The runs left out** are named by number in the notes: a successful
  run without the outcome, and each failed run.
- **N** (`monte_carlo.count`): the number of runs with a value.
- **Minimum and maximum** (`monte_carlo.extreme`): the lowest and the
  highest of those values.
- **A percentile** (`monte_carlo.percentile`): p and the model of
  `percentile_method`, as the batch was run, are in the trace. The
  value is `numpy.percentile(x, p, method)`, the same call as the
  Statistics tab.
- **A 1-sigma tile** (`monte_carlo.spread`): the standard deviation of
  the values over the runs, with the divisor N - ddof of
  `spread_statistic`. In an orbit batch, the values are each run's
  final offset from the batch mean, in metres. In a thermal or
  operations batch, they are each run's lowest or highest value of a
  node or a profile. Below two runs the spread is 0.

The test computes each statistic again from its trace's inputs alone
(`tests/test_monte_carlo_statistics.py`).

## Not covered

- No confidence interval on the spread, on a percentile or on a
  correlation.
- No two-sided interval on a probability, and no requirement on a
  combination of outcomes.
- No partial correlation and no variance-based sensitivity index. The
  correlation of one drawn value with one outcome does not separate the
  effects of several drawn values.

The drawn values, final offsets and outcomes of the runs are in the Runs
table, and in its CSV export, for any other statistic.
