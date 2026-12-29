# Syncing with upstream Basilisk

This repository is a fork of [AVSLab/basilisk](https://github.com/AVSLab/basilisk).
This page tells how to do three things:

- take new upstream commits;
- move the tool to a new Basilisk release;
- refresh the upstream part of the root `README.md`.

## Two different things

- **The Basilisk sources in this repository** (`src/`, `docs/`,
  `examples/`, ...) are upstream's. The tool does not build or import
  them.
- **The Basilisk the tool runs** is the `bsk` wheel from PyPI, pinned to
  the verified version (`QUALIFIED_BASILISK_VERSION` in
  `spacemissionstudio/dependencies.py`, currently 2.13.0).

So merging upstream commits changes nothing the tool runs. Moving the
tool to a new Basilisk is a separate, deliberate step.

## Take new upstream commits

```bash
git remote add upstream https://github.com/AVSLab/basilisk.git   # once
git fetch upstream develop
git switch develop
git switch -c sync-upstream
git merge upstream/develop
```

Conflicts can only occur in the few files that the fork changed outside
`SpaceMissionStudio/`: `README.md`, `.gitignore`,
`.github/pull_request_template.md`, `.github/actions/` and
`.github/workflows/`. Take upstream's new steps there, and keep the
fork's choices:

- Every action is pinned to a full commit, with its version in a comment.
  This command must print nothing:
  `grep -rnE "uses: .*@" .github | grep -vE "@[0-9a-f]{40}"`.
- No job of this fork uses a macOS runner.
- A new upstream workflow starts here as soon as it is merged. Read what
  starts it (`git diff --stat develop -- .github`). If the fork has no use
  for it, give its jobs the condition
  `if: github.repository == 'AVSLab/basilisk'` (decision CI-11).

The forms in `.github/ISSUE_TEMPLATE/` replace Basilisk's two templates,
`bug_report.md` and `feature_request.md`. If a merge brings these back,
delete them again.
One upstream test differs in the fork:
`src/simulation/environment/spiceInterface/_UnitTest/test_multipleInterfaces.py`
counts the SPICE kernels loaded before it instead of asserting none
(decision KRN-1). If a merge brings back `countKernelsLoaded() == 0` at its
start, keep the fork's version.

`.github/CONTRIBUTING.md` and `.github/SUPPORT.md` are the fork's own.
GitHub shows them before the `CONTRIBUTING.md` of the root, which stays
Basilisk's.

Then open a pull request. Merge it with a merge commit, not a
squash. A squash loses the link to upstream's history, and the next sync
would meet every conflict again.

## Refresh the upstream README

The root `README.md` has the tool's part at the top and upstream's
README below it, between these two markers:

```
<!-- BEGIN UPSTREAM README -->
...
<!-- END UPSTREAM README -->
```

The markers are in a `<details>` block, so GitHub shows the text only
after a click.

An untouched copy of the same upstream text is kept in
`docs/upstream/README.upstream.md` (in the repository root's `docs/`
folder). To see whether upstream changed its README since the last sync:

```bash
git fetch upstream develop
git show upstream/develop:README.md > /tmp/README.upstream.new
diff -u docs/upstream/README.upstream.md /tmp/README.upstream.new
```

If it did:

1. Copy the new text over the copy, unchanged:
   `cp /tmp/README.upstream.new docs/upstream/README.upstream.md`.
   The copy stays byte-for-byte upstream's; it has no header of its own.
2. Replace everything between the two markers in `README.md` with the
   same text, every heading one level lower (outside code blocks):

   ```bash
   python3 - <<'PY'
   up = open("docs/upstream/README.upstream.md").read().split("\n")
   out, fence = [], False
   for line in up:
       if line.startswith("```"):
           fence = not fence
       out.append("#" + line if (not fence and line.startswith("#")) else line)
   readme = open("README.md").read()
   begin, end = "<!-- BEGIN UPSTREAM README -->\n", "<!-- END UPSTREAM README -->"
   head, rest = readme.split(begin)
   _, tail = rest.split(end)
   open("README.md", "w").write(head + begin + "\n".join(out).rstrip("\n") + "\n" + end + tail)
   PY
   ```

   Change nothing else. Relative links still work, because the README
   stays at the repository root where upstream has it. One upstream link,
   `docs/source/examples/index.rst`, points at a page Sphinx generates;
   it is broken on GitHub upstream too, and stays as it is.
3. Update the commit named under "Original Basilisk README" in
   `README.md`.
4. Note what changed in `SpaceMissionStudio/docs/DOCS_AUDIT.md` section 5.

## Move the tool to a new Basilisk release

This is a requalification, described in
[`compliance/docs/SMP.md`](../../compliance/docs/SMP.md) section 8
("Requalify a new Basilisk release"):

1. Install the new release in a fresh environment:
   `pip install "bsk[all]==X.Y.Z"`.
2. Run the full suite and the validation cases against it.
3. Only after these checks, change the version in these places:

   | Place | What to change |
   |---|---|
   | `spacemissionstudio/dependencies.py` | `QUALIFIED_BASILISK_VERSION` |
   | `packaging/bundle_python.py` | The `bsk[all]==` pin of the installers (`BASILISK_REQUIREMENT`) |
   | `packaging/constraints.txt` | `bsk==` and `bsk-opnav==`; then run `python packaging/hash_constraints.py` to rewrite `constraints-hashes.txt` (it also names a new dependency that has no pin) |
   | `packaging/constraints-extension.txt` | `bsk-sdk==`, the same version as Basilisk, and the `swig==` it asks for; then run `python packaging/hash_constraints.py --extension-tools`. Without it the ground link is left out at run time |
   | `.github/workflows/spacemissionstudio.yml`, `spacemissionstudio-sil-stress.yml` | The `bsk==` of the install steps |
   | The documentation | The `bsk[all]==` commands (`grep -rn "bsk\[all\]==" --include=*.md .`) |

4. Vendor again the flight-software sources that the export uses
   (`spacemissionstudio/fsw_export/basilisk_fsw_sources.*`, from the
   sources of the new release):
   1. Set `BASILISK_VERSION` and `BASILISK_REVISION` (the commit of the
      release tag) in `spacemissionstudio/fsw_export/catalog.py`.
   2. From `SpaceMissionStudio/`, run
      `python scripts/vendor_basilisk_fsw.py --repo <a Basilisk clone with that tag>`.
   3. Run `tests/test_fsw_vendored_sources.py`.
5. Check the points of Basilisk's Monte Carlo framework that the batch
   uses (risk R1 of `docs/developer/monte-carlo-plan.md`). The table
   below gives each point and the tests that fail if it changes.

   | Point | What the batch uses | Tests |
   |---|---|---|
   | The outcomes | `RetentionPolicy.addRetentionFunction` and the `custom` data that it puts in each `run<N>.data`; the file of the data writer for each custom key (`spacemissionstudio_outcome*.data`, in `monte_carlo_results.BATCH_FILE_PATTERNS`) | `tests/test_monte_carlo.py` |
   | A case run again | The order of the entries in `run<N>.json`, and `SimulationExecutor.applyModification`, which applies them when a case runs again (`engine.monte_carlo.prepare_case`; the RNG seeds are entries too) | `test_a_case_run_again_is_the_batchs_case` (a case run again against the batch, to 1e-6 m) |
   | The batch seed (decision MC-20) | The order of `SimulationExecutor.__call__`: `np.random.seed(index * 10)` and `random.seed(index * 10)`, then the creation function, then the RNG seeds (`random`) and the dispersions (NumPy). `engine.monte_carlo.basilisk_run_index` reads the index back from the new seeded state of NumPy | `test_without_a_seed_the_creation_function_leaves_basilisks_seeding_alone`, `test_a_batch_seed_gives_other_draws_and_the_same_draws_again` |
   | The density scale (decision MC-37), message | The atmosphere models write `AtmoPropsMsg` (`neutralDensity`, `localTemp`), and the sphere and facet drag read it through `atmoDensInMsg`. Thus `engine.density_scale` can sit between them | `test_the_density_that_drag_reads_is_the_models_times_the_scale` |
   | The density scale, no model scale | No model has its own density scale. If a new Basilisk adds one to `AtmosphereBase`, use it and remove the module | `test_the_density_that_drag_reads_is_the_models_times_the_scale` |
   | The density scale, the draw | `UniformDispersion.generate` draws `random.uniform(lo, hi)` once and divides by the half-width (`engine.monte_carlo._UniformDensityScale` repeats that draw for equal bounds) | `test_a_uniform_density_scale_with_equal_bounds_gives_that_scale` |

---

**Next:** [Releasing](releasing.md) · [Developer guide](README.md)
