## Orbit knowledge (OK-1 to OK-9, GMAT review GM-05, 2026-12-27)

- **OK-1 (a covariance, not an estimator):** the question of a design is how
  well the orbit can be known. The covariance answers it without made-up
  measurements. An estimator for real tracking data is another feature.
- **OK-2 (choices of the page, not of the scenario):** the noise and the model
  errors change no run, so the file format stays as it is. The stations and
  their lowest elevation are those of the scenario.
- **OK-3 (a filter forward in time):** the estimate at a time uses the
  measurements up to then, as in operations. A smoother would show less.
- **OK-4 (the central term and J2, about the true pole):** the matrix needs
  the gradient, not the full field. J2 about the inertial axis gave a false
  drift of 19 m in two days for a start 100 m to the side. With the true pole
  it is about 1 m. Two runs in the full field agree within 1 %.
- **OK-5 (the error of the drag as one factor):** it is estimated, and it
  changes in a day. The density comes from the atmosphere model of the
  scenario at 16 points of each revolution, because a run does not record
  it. Without the density the page says that the error is missing.
- **OK-6 (15 % at the start):** the usual error of the density models, after
  F. A. Marcos, AIAA 2006-470.
- **OK-7 (three standard deviations on the page, one in the file):** the page
  and the table say 3 sigma, as an operator reads them. The file goes into
  other calculations, which expect one.
- **OK-8 (the limits beside the numbers):** the page and the command say that
  this is not an orbit determination and what is left out.
- **OK-9 (one chart for the flux and for this):** the logarithmic chart of
  the radiation belts moved to `gui/log_time_chart.py`, and both pages use it.
