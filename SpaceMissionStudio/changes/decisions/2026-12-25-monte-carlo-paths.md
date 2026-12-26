## The paths each Monte Carlo dispersion writes (transparency R6-20)

| ID | Decision | Rationale |
|---|---|---|
| MCP-1 | The dispersion form on **Scenario › Monte Carlo** has a read-only **Writes** row: the Controller paths that the selected dispersion writes in each run, as each run's `runN.json` names them. The app takes them from the dispersions the batch builds (`engine.monte_carlo.written_paths`), not from a second table. A dispersion that the batch refuses shows "Not drawn:" and the reason. | One source for the paths keeps the page and the batch in step; the refusal shows before the user runs the batch. |
| MCP-2 | The row lists at most six paths, then how many more. Its tooltip says what each accessor gives, for example "the drag effector of sat-1". The text can be selected and copied. | A spacecraft with many thrusters or wheels would fill the page; the accessor names are the app's, so the tooltip says what each one stands for. |
