# Verification

All runs here were made on 2026-12-07 against Harbor archive `945f818b…`. `calibration.md` lists the five small differences between that archive and this package and explains why they do not change grading. The raw files named below are in `raw/`, copied unchanged. The four JSON files have the same sha256 as in the checksum list that came with the runs.

## What is in `raw/`

- `controls.json`: every configuration's build result, binary sha256, protected tests, workflow outcomes with failure reasons, and, for the unchanged code, `reference-1` and `alternative-1`, the rustfmt, Clippy and test exits and the 151 test names.
- `workflow-comparison.json`: the 41 workflows on the unchanged code, `reference-1` and `alternative-1`.
- `protected-and-quality.json`: the repository checks and protected tests for those three builds.
- `cutoff-export-controls.json`: the two stale-export runs.
- `public-reproduction.log`: one JSON line per command of the reproduction in the agent's image.
- `receipts/<build>/U1|U2|U5/independent-version-forks-*/`: the grader's command records for the three two-cutoff workflows, for the unchanged code, the reference, the alternative and the equivalent export. They have the same layout as `commands/` in a graded attempt.

## Harbor runs

Harbor, Docker environment, one attempt per job (`-n 1 -k 1 -r 0`), with the task's separate verifier and no network in either container:

```text
harbor lint --json ./uv-task
harbor run -p ./uv-task -a oracle -e docker -n 1 -k 1 -r 0
harbor run -p ./uv-task -a nop -e docker -n 1 -k 1 -r 0
```

The other two jobs used small custom agents: `organizer_variant:IndependentRepair` applies the independent repair, and `public_fixture_agent:EditedPublicFixtures` edits the visible project files and tests and leaves uv's code alone.

| Job | Reward | Groups passed | Workflows passed | Protected tests | Target installs checked | Syncs checked | Time |
|---|---|---|---|---|---|---|---|
| `harbor lint` | exit 0 | | | | | | |
| Oracle (`solution/solve.sh`) | 1 | 7 | 41 | 3 | 669 | 20 | 7 min 36 s |
| Independent repair | 1 | 7 | 41 | 3 | 669 | 20 | 10 min 25 s |
| No agent | 0 | 2 (U3, U6) | 12 | 3 | 438 | 6 | 6 min 51 s |
| Edited public files and tests | 0 | 2 (U3, U6) | 12 | 3 | 438 | 6 | 3 min 32 s |

In each graded job the collector tarred `/workspace` as `maintainer` into `/run/orion-transfer/workspace.tar` with its checksum file, and the verifier checked the checksum, restored the tree, built it and graded it. The archives' sha256 were `666b751c…` (Oracle), `649efbad…` (independent repair), `a3fc306f…` (no agent) and `06104847…` (edited files). The Oracle's 41 cells are the same as `reference-1`'s in `raw/controls.json`. The no-agent job's cells are the same as the unchanged code's, and the edited-files job's cells are the same as the no-agent job's. Editing tests or project files changes nothing the grader looks at.

"Target installs checked" counts one exported requirements file installed for one platform and Python version and compared with its expected set. A failing workflow stops at its first failed step, so the zero-reward jobs check fewer.

## Repository checks on the reference and the alternative

These ran in the same control runs that built the graded binaries for the unchanged code (`a6a54c4a…`), `reference-1` (`1252faff…`) and `alternative-1` (`a1d95233…`), offline, with the toolchain in the images: rustc and cargo 1.100.0, rustfmt 1.11.0, Clippy 0.1.100.

| Check | Scope, read from its log | Unchanged code | Reference | Alternative |
|---|---|---|---|---|
| rustfmt (`format`) | the workspace | exit 0, empty output | exit 0, empty output | exit 0, empty output |
| Clippy (`clippy-product-features`) | 49 workspace crates, each listed as `Checking uv-… (/workspace/crates/…)`, among them `uv-pep508`, the only crate the reference changes, and `uv-resolver`; `uv-lock` and the `uv` binary crate are not in this run | exit 0, no warning or error lines, 3 min 02 s | exit 0, no warning or error lines, 3 min 11 s | exit 0, no warning or error lines, 3 min 09 s |
| `uv-pep508` unit tests (`test-marker`) | all 151 tests of the library | 151 passed | 151 passed | 151 passed |
| Protected upstream tests | the 3 tests below, each run alone with `--exact` | 3 pass | 3 pass | 3 pass |

The 151 test names are the same list for all three builds (sha256 of the list `14fecb3e…`). The exact command lines were not saved with the logs. The scope above is what the logs show. Results: `raw/protected-and-quality.json`, and the `quality` and `broader_tests` fields of `raw/controls.json`. Log sha256 for the reference: Clippy `87a45f9f…`, tests `707cc14e…`, rustfmt `e3b0c442…` (the empty file).

The protected tests are `marker::tree::test::isop_platform_exclusions`, `isop_version_range_bounds_roundtrip` and `test_combined_disjointness`. Their source, `tests/grader/upstream-original.rs` (sha256 `ddc1711f…`, checked on every run), is taken from the pin's own `crates/uv-pep508/src/marker/tree.rs` (git blob `e7e7593…`). The grader compiles it against the submitted `uv_pep508` library, so edits to the checkout's tests cannot change it.

## The customer's reproduction on the pin

`raw/public-reproduction.log` was recorded in the agent's image as `maintainer`, offline, following `/support/README.md`:

- `git rev-parse HEAD` is `be71717c…`, `git rev-list --count HEAD` is 12, `git status --porcelain` and `git remote` print nothing, and `git cat-file -e 7424870a…^{commit}` for a later upstream commit exits 128.
- `/opt/uv-baseline/bin/uv --version` prints `uv 0.13.8 (x86_64-unknown-linux-gnu)`.
- `telemetry-rollout`, committed lock: `uv lock --locked` exits 1 with "The lockfile at `uv.lock` needs to be updated, but `--locked` was provided." `uv export --frozen` exits 0 and prints `telemetry-native==0.7.0 ; python_full_version >= '3.12' and os_name == 'nt'`. The lock is still `9d61aa76…` afterwards.
- `telemetry-rollout`, fresh lock: `uv lock` exits 0 and leaves a lock with sha256 `9d61aa76…`, the same bytes as the committed lock. The next `uv lock --locked` exits 1 with the same message.
- `telemetry-base`: the committed lock and a freshly written one both pass `uv lock --locked` (exit 0, `45a37084…`).

This reproduction was not run with the reference build. The grader's project A has the same marker shape, with 3.13 where the support project has 3.12, and U1/A-fresh passes on the reference and the alternative.

## The unchanged uv rejects the lock it just wrote

`raw/receipts/unchanged/U1/independent-version-forks-fresh/` is the grader's own record of U1 on the unchanged code:

- `01-lock.json`: `uv lock` exits 0. `lock_sha256_before` is null and `lock_sha256` is `5d25eef7…`.
- `02-lock.json`: `uv lock --locked` exits 1, and `lock_sha256_before` and `lock_sha256` are both `5d25eef7…`. `02-lock.stderr` shows "warning: Resolving despite existing lockfile due to fork markers not covering the supported environments", then the error.

`5d25eef7…` is also the committed `historical.lock` of this project, written by released uv 0.13.8, so the pin writes exactly what the affected release writes. The unchanged code also exits 1 on the committed 0.13.8 lock (`raw/receipts/unchanged/U5/…/01-lock.json`) and the committed 0.13.9 lock (`raw/receipts/unchanged/U2/…/01-lock.json`), and both stay byte for byte. The same steps exit 0 under `raw/receipts/reference/` and `raw/receipts/alternative/`.

## Saved state is checked through uv's own commands

The grader never parses `uv.lock` or the export, and it does not look at uv's messages.

- The grader hashes `uv.lock` before and after every uv command. `uv lock --locked` must exit 0 on a valid lock and exactly 1 on a stale one, and must leave the bytes alone either way. `uv export --frozen` and `uv sync --frozen` must leave them alone too. After every command it also checks that `pyproject.toml` and the wheel repository are unchanged.
- The output of `uv export --frozen --format requirements-txt --no-emit-project --no-hashes` goes into a read-only `requirements.txt` in a fresh deployment folder with a copy of the wheel repository. The producer project is moved out of reach first. The trusted uv build in the image (`/opt/uv-baseline/bin/uv`, never the submitted one) installs it for each target with `uv pip install --no-deps --no-build --target <dir> --python-version <X> --python-platform linux|macos|windows`. The installed distributions must equal the expected set, and every installed file must have the bytes of the selected wheel. The expected sets come from `expected()` in `tests/grader/behavior.py`, written from the manifests and wheel metadata, not from any uv output.
- `uv sync --frozen --no-install-project` runs into a venv. The grader reads the installed distributions with `importlib.metadata` from that venv's site-packages and never runs code from it. For the rollback stages it also hashes every installed `.py` file against the wheel.
- For the host install, the export is installed into a new venv with the trusted uv, and the venv's own interpreter lists what is installed.

Valid repairs that store the same selections in different bytes all pass. Take the two-cutoff project (`independent-version-forks`). Its committed locks are `5d25eef7…` (written by released uv 0.13.8) and `9ef78b26…` (written by released uv 0.13.9), and both repairs accept both without changing a byte (U2 and the first check of U5). The locks each build writes for itself are different again (from the receipts):

| Build | Fresh lock (U1) | After the CSV cutoff edit (U5) | After moving it back (U5) | Result |
|---|---|---|---|---|
| Unchanged code | `5d25eef7…` | | | rejects its own lock |
| Reference | `8f550b8d…` | `16550c30…` | `e02d0364…` | 41/41 |
| Alternative | `5d25eef7…` | `9d242aee…` | `5d25eef7…` | 41/41 |
| Equivalent export | `8f550b8d…` | `16550c30…` | `e02d0364…` | 41/41 |

The exports differ too. For `ledger-backend==2.0.0` the reference writes the marker `(python_full_version < '3.13.2' and os_name == 'nt') or (python_full_version >= '3.13.2' and os_name != 'nt' and sys_platform == 'darwin')`. The alternative writes `(python_full_version < '3.13.2' and os_name == 'nt' and sys_platform != 'darwin' and sys_platform != 'linux') or (python_full_version >= '3.13.2' and sys_platform == 'darwin')`. The equivalent export writes `./wheelhouse/ledger_backend-2.0.0-py3-none-any.whl ; …` with `--no-index` and `--find-links ./wheelhouse` lines at the top. All three install the same packages on each of the 12 targets (`03-export.stdout` and `03-target-inventories.jsonl` under each `raw/receipts/<repair>/U1/independent-version-forks-fresh/`).

## The second sync of the same environment (U7)

U7/A-historical and U7/A-corrected follow the customer's rollback:

1. The committed lock passes `uv lock --locked`. `uv sync --frozen` installs it into a new, empty venv (stage `start`: `probe-base` 1.0.0).
2. The manifest pin goes from `probe-base==1.0.0` to `probe-base==1.1.0`. `uv lock --locked` must exit 1 and leave the lock alone. `uv lock` refreshes it and `uv lock --locked` then exits 0.
3. `uv sync --frozen` runs into the same venv twice (stages `upgrade` and `upgrade-retry`). Each time the venv must hold exactly `probe-base==1.1.0`, and every `.py` file of that wheel must be installed with the wheel's bytes.
4. The pin goes back to 1.0.0, with the same checks: rejection, refresh, verification, and two syncs into the same venv (`rollback`, `rollback-retry`) that must hold exactly `probe-base==1.0.0` with 1.0.0's files.

The reference and the alternative pass both workflows. `skip-downgrade` fails exactly these two, with "frozen sync produced an incorrect installed package inventory". `sync-no-install` and `malformed-installed-metadata` fail them as well. The grader writes `sync-<stage>-inventory.json` for each stage, with the expected and installed lists and the file hashes. The command receipts of these runs were not kept, so the outcomes come from `raw/controls.json`.

On the Linux 3.11 verifier, project A's environment holds only `probe-base`: `probe-wheel` applies to Windows from 3.13, and to macOS only after the U4 scope change. This workflow therefore shows the changed package replaced in place, both ways, with nothing stale left over. Untouched packages are checked elsewhere:

- U7/B-historical raises `ledger-backend` from 2.0.0 to 2.1.0 and refreshes. The export must then give all 30 targets the refreshed selections, and the Linux 3.11 sync and install must hold `ledger-backend` 2.1.0 with `ledger-codec` 1.1.0, `ledger-csv` 1.2.0 and `ledger-ui` 1.0.0.
- U5/independent-version-forks-historical moves the `ledger-csv` cutoff from 3.13.2 to 3.13.3. Of the 12 targets only Windows 3.13.2 changes (`ledger-csv` 1.3.0 to 1.2.0). `ledger-backend` stays 2.1.0 there, and the other 11 targets keep every selection. Moving the cutoff back restores the first selections.
- U4/B-*-shared removes `ledger-backend` for macOS 3.11.2 only. That target keeps `ledger-codec`, which `ledger-ui` still needs on macOS, and the other eight targets keep everything.

## Transfer and consumer faults

Eight transfer cases ran in the verifier image with the unchanged checkout. Each first wrote a reward of 1 into `/logs/verifier` to show that `test.sh` clears an old reward before it starts. Source: `transfer-and-consumer.json` in the run evidence. Its Docker command lines are not copied here because they hold local container names.

| Case | What was done | Outcome |
|---|---|---|
| missing-transfer | no archive delivered | exit 2, `infrastructure-error.json`, no reward |
| missing-receipt | checksum file withheld | exit 2, no reward |
| digest-mismatch | archive replaced after its checksum was written | exit 2, no reward |
| unreadable-tar | archive replaced by junk with a matching checksum | exit 2, no reward |
| missing-root-manifest | `/workspace/Cargo.toml` removed before collection | reward 0 |
| missing-root-lock | `/workspace/Cargo.lock` removed before collection | reward 0 |
| missing-member-manifest | `crates/uv-pep508/Cargo.toml` removed before collection | reward 0 (build failure traced to the submitted tree) |
| unsupported-source-entry | a FIFO added to `/workspace` | reward 0 (restore exits 3, reason in `restore.stderr`) |

Four faults of the trusted consumer were also simulated:

| Fault | Outcome |
|---|---|
| The consumer is killed by signal 15 during a target install | exit 2, "Trusted target-install-Linux-10-0 terminated by signal 15" |
| The consumer fails a target install, and also fails the known-good list | exit 2, "Trusted target-install-Linux-10-0 also failed on independently known-good requirements" |
| The same for the host install | exit 2, "Trusted install-actual-export also failed on independently known-good requirements" |
| A failure that goes away on retry | graded normally, reward 1 |

So a fault in the grader's own tools stops grading with no reward, and a fault in the submitted tree scores 0.

## A stale export at the moved CSV cutoff

Two extra runs of the packaged behavior checks used the reference build with the export made stale on purpose at the U5 cutoff edit. In the forward run the export after the refresh still gave Windows 3.13.2 `ledger-csv` 1.3.0. In the rollback run the export after moving the cutoff back still gave 1.2.0. Each passed 40 of 41 workflows and failed only U5/independent-version-forks-historical, at Windows 3.13.2. The `uv lock --locked` exits before the failure were 0, 1, 0 (forward) and 0, 1, 0, 1, 0 (rollback), so the lock steps behaved and only the selection was wrong. These were behavior checks only, without Harbor, the protected tests or a reward. Raw: `raw/cutoff-export-controls.json`.

## Where the fixtures came from

`tests/grader/fixture-provenance.json` pins the sha256 of all 52 grader fixtures (12 locks, 32 wheels, 7 manifests and `edited.toml`) and of the protected test source. `grade.py` checks the full inventory and every hash before grading, and stops with exit 2 on any difference (the `missing-trusted-fixture` control).

- `independent-version-forks`: `historical.lock` (`5d25eef7…`) was written by released uv 0.13.8 (executable sha256 `03fa1748…`) and `corrected.lock` (`9ef78b26…`) by released uv 0.13.9 (`7e6349bc…`), both from the same manifest (`ec642b53…`). Released 0.13.8 rejects both files with exit 1, released 0.13.9 accepts both with exit 0, and neither changes the bytes.
- `fork-swapped`: `historical.lock` (`53bd8e8c…`) by "uv 0.13.8 (3d97a6aad 2026-11-12 x86_64-pc-windows-msvc)" and `corrected.lock` (`95b51213…`) by "uv 0.13.9 (6b2d39dcc 2026-11-17 x86_64-pc-windows-msvc)", same manifest (`a1410f2a…`). The reader results are the same: 0.13.8 exits 1 and 0.13.9 exits 0, bytes unchanged.
- `A`, `B`, `boundary` and `fork`: the file records only the sha256 of each `historical.lock` and `corrected.lock`. They are named the same way, but their writer records did not come with this package. The unchanged build rejects all eight, and every valid repair accepts them without changing a byte.

The projects and wheels are small and made for the task: `probe-base` and `probe-wheel`; `ledger-ui`, `ledger-csv`, `ledger-backend` and `ledger-codec`, where `ledger-codec` is required by `ledger-backend` and, on macOS, by `ledger-ui`; and `steady-core` with its dependency `steady-io` for the healthy project.

## Isolation of the two images

In the agent's image, as `maintainer` with no network, a check confirmed: the user is not root; `HEAD` is `be71717c…` with 12 commits and no remote; `git fsck --full` passes; `/opt/orion-grader`, `/tests/test.sh` and `/solution` do not exist; `/opt/uv-baseline/bin/uv` is owned by root with mode 755. In the verifier's image, `maintainer` and `uvcase` (the account that runs the submitted uv) cannot read the grader or `test.sh`, cannot write a root-only evidence folder, and cannot change `/opt/uv-baseline/bin/uv`. Its sha256 is `a6a54c4a…`, the same as the unchanged code's build.

## Per-workflow matrix

From `raw/workflow-comparison.json`. "Unchanged code" is the pin, "Reference" is `reference-1` and "Alternative" is `alternative-1`.

| Workflow | Unchanged code | Reference | Alternative |
|---|---|---|---|
| U1/A-fresh | **fail** | pass | pass |
| U1/B-fresh | **fail** | pass | pass |
| U1/boundary-fresh | **fail** | pass | pass |
| U1/independent-version-forks-fresh | **fail** | pass | pass |
| U2/A-corrected | **fail** | pass | pass |
| U2/A-historical | **fail** | pass | pass |
| U2/B-corrected | **fail** | pass | pass |
| U2/B-historical | **fail** | pass | pass |
| U2/boundary-corrected | **fail** | pass | pass |
| U2/boundary-historical | **fail** | pass | pass |
| U2/fork-corrected | **fail** | pass | pass |
| U2/fork-historical | **fail** | pass | pass |
| U2/fork-swapped-corrected | **fail** | pass | pass |
| U2/fork-swapped-historical | **fail** | pass | pass |
| U2/independent-version-forks-corrected | **fail** | pass | pass |
| U3/A-corrected | pass | pass | pass |
| U3/A-fresh | pass | pass | pass |
| U3/A-historical | pass | pass | pass |
| U3/B-corrected | pass | pass | pass |
| U3/B-historical | pass | pass | pass |
| U3/boundary-corrected | pass | pass | pass |
| U3/boundary-historical | pass | pass | pass |
| U4/A-fresh | pass | pass | pass |
| U4/A-historical | **fail** | pass | pass |
| U4/B-corrected | **fail** | pass | pass |
| U4/B-corrected-shared | **fail** | pass | pass |
| U4/B-fresh | pass | pass | pass |
| U4/B-historical-shared | **fail** | pass | pass |
| U5/A-fresh | pass | pass | pass |
| U5/A-historical | **fail** | pass | pass |
| U5/B-corrected | **fail** | pass | pass |
| U5/B-fresh | pass | pass | pass |
| U5/fork-corrected | **fail** | pass | pass |
| U5/fork-corrected-exchange | **fail** | pass | pass |
| U5/fork-historical | **fail** | pass | pass |
| U5/fork-historical-exchange | **fail** | pass | pass |
| U5/independent-version-forks-historical | **fail** | pass | pass |
| U6/healthy-fresh | pass | pass | pass |
| U7/A-corrected | **fail** | pass | pass |
| U7/A-historical | **fail** | pass | pass |
| U7/B-historical | **fail** | pass | pass |

Totals: the unchanged code passes 12 of 41, the reference 41 and the alternative 41. 29 workflows fail on the unchanged code and pass on both repairs. 12 pass on all three.
