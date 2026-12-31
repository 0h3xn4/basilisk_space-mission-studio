# See the pipeline

See the Basilisk modules that a scenario builds: their order, their
links, and where each setting came from.

## Open the Pipeline page

1. Open a scenario.
2. Open **Run › Pipeline**. The command palette (`Ctrl+K`) has it as
   **Go to › Run › Pipeline**.

Before a run, the page builds the scenario without a run. This takes a
few seconds. The line under the bar says what the page shows:

| Line | What the page shows |
|---|---|
| Building the scenario without a run... | A build is going. **Cancel** stops it. |
| Before a run: the scenario as built, not run. | The modules of the scenario in the editor, with the parameters as built. |
| From the last run. | The modules of the last run. |
| The scenario could not be built before a run: ... | The reason. Correct the scenario, or run it. |

The page builds again after each change of the scenario. A run replaces
the build with the run's own modules.

## Read the table

The table lists one module a row, in the order that the modules run.

| Column | What it shows |
|---|---|
| # | The execution index: the order in which the modules run |
| Spacecraft | The spacecraft that the module belongs to, or `shared` |
| Class | The Basilisk class of the module |
| Tag | The module's name in Basilisk |
| Task | The task that runs the module |
| Rate [Hz] | How often the task runs the module |
| Priority | The module's priority in its task: the higher one runs first |

1. To sort, click a column header.
2. To find a module, type in **Filter**: a spacecraft, class, tag or
   task.
3. To copy rows, select them and press `Ctrl+C`, or click **Copy**.

## Read the graph

1. Click **Graph** above the table.

You should see one lane for each spacecraft and task, with the modules
in the order that they run. An arrow is a message from one module to
another.

![Run › Pipeline as a graph for template 07: the attitude controller selected, its messages in blue, and its parameters as built on the right](../images/pipeline.png)

- **Select a module:** click it. Its connections show in the accent
  colour.
- **Zoom:** `Ctrl` and the mouse wheel, `Ctrl+=` and `Ctrl+-`. `Ctrl+0`
  shows the whole graph.
- **One spacecraft:** choose it in the spacecraft list. The graph keeps
  the shared modules.

A pipeline of more than 300 modules shows one spacecraft at a time.
**All spacecraft** is then off. The table still lists every module.

## Inspect a module

1. Click a module in the graph, or a row of the table.

The module inspector opens beside the page. It shows:

| Part | What it shows |
|---|---|
| **Module** | The class, the spacecraft and device, the task, the rate, the priority and the execution index |
| **Parameters as built** | Each attribute that the build set, with its value, its unit and its source |
| **Messages** | Each input and output message, with its payload and the modules that it is connected to |

The source of a parameter is one of these:

| Source | What it means |
|---|---|
| Scenario field | A field of the scenario set the value. **From** gives the field. |
| Parameter | A named parameter set the value. **From** gives its name. |
| Engine default | SpaceMissionStudio chose the value. **From** says how. |
| Basilisk default | The build did not set the value. It is Basilisk's own. |

- **Open model page** opens the page that describes the module's model,
  when there is one.
- The × button at the top closes the inspector.

A Monte Carlo case and a run over 100 days keep no build journal.
For them, **Parameters as built** says so. Open the page before the
run, or use the command below.

## See which modules use a field

1. Click into a field of the scenario.

The **Inspector** shows **Used by**: the module attributes that the
field sets, with their unit and the templates that use it.

## Print the pipeline from the command line

The command builds the scenario without a run, then prints the pipeline.

```
spacemissionstudio pipeline scenario.json
spacemissionstudio pipeline scenario.json --format json
spacemissionstudio pipeline scenario.json --format dot
```

| Format | What it prints |
|---|---|
| `text` (the default) | The tasks, then the modules in execution order, the connections and the inputs without a source module |
| `json` | The record of `pipeline.json`, with the build journal |
| `dot` | A Graphviz graph: one cluster for each spacecraft |

For example, template 01 prints this start:

```
Pipeline of '01 - Two-body circular orbit': 3 modules in 1 task(s), 1 spacecraft, 0 flight software module(s), 2 connection(s), 1 input(s) without a source module
```

`spacemissionstudio run --out-dir DIR` writes the same record as
`pipeline.json` in each run folder.

## Learn more

- [The pipeline](../models/dynamics-run-control.md#the-pipeline): the
  order of the modules, the build journal and `pipeline.json`.
- [Trace a number](trace-a-number.md): how a number of a run was
  computed.
- [Use the command line](command-line.md).

**Next:** [Trace a number](trace-a-number.md) ·
[Documentation index](../README.md)
