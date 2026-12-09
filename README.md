# SCRATCH: NEPTUNE prototypes (never merge)

**This branch is scratch work. Never merge it.** It is an orphan branch
with no history in common with `develop`. It holds the Phase 1
prototype code of the NEPTUNE investigation, so that the numbers in
`SpaceMissionStudio/docs/neptune/NEPTUNE_PLAN.md` (branch
`docs/neptune-plan`) can be traced and run again. None of this code is
production code. Phase 2 writes the production code from scratch, under
the plan's rules.

## Contents

| Path | What it is |
|---|---|
| `wrapper/sms_neptune_c.f90` | The thin Fortran wrapper with C bindings (`bind(C)`) around the unmodified NEPTUNE library |
| `wrapper/nep_driver.py` | A `ctypes` driver: one case (JSON) in, one `.npz` out |
| `scripts/build_tag.sh` | Builds libslam and NEPTUNE at the tag `v2026-06-30` (Linux, Release, OPI off) |
| `scripts/build_win_cross.sh`, `build_win_cross2.sh` | Cross-compile libslam, NEPTUNE and the wrapper for Windows x86_64 (mingw-w64) |
| `scripts/mkcase.py` | Writes a simple LEO case |
| `scripts/kepler_check.py` | Two-body against the analytical Kepler solution |
| `scripts/bsk_case.py` | Runs a Basilisk `orbit_only` case through the SMS API and writes the matching NEPTUNE case |
| `scripts/run_pair.sh`, `compare.py`, `ggm_coeffs.py` | Basilisk against NEPTUNE in radial, along-track, cross-track; GGM03S coefficients for NEPTUNE |
| `scripts/fid_feature.sh`, `fid_sw.sh` | Wrapper fidelity against `neptune-sa`, force by force |
| `scripts/cov_check.py`, `mc_cov.py` | Covariance against the analytical STM and against a Monte Carlo batch |
| `scripts/crash_test.py` | A forced Fortran `stop` in a spawned worker process |
| `scripts/dbg_chunks.py` | The stored-table behaviour across consecutive calls |
| `scripts/build_fork.sh` | Builds the owner's fork `0h3xn4/neptune_forked` at `9c4b4ca` (the pinned commit, owner decision OD-3) |
| `scripts/run_pair_fork.sh` | `run_pair.sh` against the fork build (set `NEP_LIB` and `NEP_DATA`) |
| `scripts/build_win_cross_fork.sh`, `build_win_cross2_fork.sh` | The Windows cross-build of the fork |
| `scripts/build_arm_cross.sh` | The Linux aarch64 cross-build of the fork (run `neptune-sa` with `qemu-aarch64`) |

## How to run it again

The scripts use fixed paths under `/tmp/neptune-build` and the SMS
environment `/opt/sms-venv`, as in the Phase 1 session.

1. `git clone https://github.com/Space-Systems/neptune.git /tmp/neptune-build/src`
2. `git clone /tmp/neptune-build/src /tmp/neptune-build/neptune-tag`, check out `v2026-06-30`, and fetch the submodules OPI and libslam.
3. `scripts/build_tag.sh`
4. Compile the wrapper:
   `gfortran -O2 -fPIC -shared -I$T/include/NEPTUNE -I$T/include/SLAM -o libsms_neptune.so sms_neptune_c.f90 -L$T/lib -L$T/libslam/lib -lneptune -lslam-Fortran -Wl,-rpath,$T/lib:$T/libslam/lib`
   with `T=/tmp/neptune-build/neptune-tag`, into `/tmp/neptune-build/proto/`.
5. Run a script, for example `scripts/run_pair.sh j2g 2 nobias` from `/tmp/neptune-build`.

The licence findings in the plan apply to this code too: the NEPTUNE
build compiles `alt2gph.f90`, which carries the NRLMSIS 2.0 licence
(academic, non-commercial use only).
