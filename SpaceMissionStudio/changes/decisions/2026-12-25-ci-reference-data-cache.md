## CI takes the reference data from the Actions cache first (CI-9, 2026-12-25)

- **Decision CI-9: the test jobs restore the support data, the Earth
  orientation files and the 433 Eros files from this repository's
  Actions cache.** The action `.github/actions/sms-reference-data` does
  it. `scripts/ci_reference_data.py verify` then checks each restored
  file and deletes a file that differs. The download commands run after
  it, through `scripts/retry_download.py`, and fetch only what is
  missing. A job whose exact cache key missed saves the cache at once.
- **The checksums.** Basilisk's registry gives one for its own files
  (MD5). `engine/kernels.py` `KNOWN_SHA256` gives one for the four NAIF
  kernels. The Earth orientation and small-body manifests give the
  SHA-256 of each file at its installation.
- **The key.** It holds the runner OS, a hash of `engine/kernels.py`,
  `engine/small_bodies.py` and `packaging/constraints.txt`, and the ISO
  week. NAIF updates the Earth orientation files, so a cached copy is at
  most a week old. In a new week the job restores the files of the week
  before and downloads new Earth orientation files. When NAIF does not
  answer, the job uses the older files with a warning.
- **The case.** On 2026-12-25 two test jobs stopped before any test.
  raw.githubusercontent.com answered HTTP 503, and naif.jpl.nasa.gov did
  not answer. Each job downloaded the same files again.
- **Not changed.** The installer jobs (`install.sh`, `install.ps1`) still
  download: they test the installers' own download. The SIL stress
  workflow still downloads, because it runs only by hand. Nothing goes
  into the repository, and only this repository's workflow runs read the
  cache.
