# uv: platform markers that do not survive the lock file

A task built from a real regression in uv, Astral's Python package manager, written in Rust. The agent is a uv maintainer. It gets a customer ticket, a uv checkout at the affected commit and the customer's reproduction. It has to repair uv so that a lock uv has just written still verifies on the next run, while a real change to the project still requires a refresh.

The agent sees `instruction.md` (the customer ticket) and the container built from `environment/`: the checkout in `/workspace`, the reproduction in `/support` and a build of the unrepaired uv at `/opt/uv-baseline/bin/uv`. The grader runs in its own container, built from `tests/Dockerfile`. `solution/` is used only for the Oracle run. This README and `authoring/` never reach the agent or the grader. `environment/Dockerfile` copies only `history.tar`, `history.sha256` and `support/` into the image. Its other inputs are bind-mounted at build time, and the archives among them are checked by sha256.

## Repository and history

- Repository: <https://github.com/astral-sh/uv>, a Rust workspace.
- Pin: `be71717c0ac14e7fcd18bff88d271dc677dc9a79`, "Use Rust 1.98 stabilized APIs (#23264)", 2026-11-16. It falls between the uv 0.13.8 and 0.13.9 releases, and its build reports itself as `uv 0.13.8`.
- History in the image: the last 12 upstream commits up to the pin (2026-11-13 to 2026-11-16), shallow at `b19b0eab`, with no remote. `git fsck --full` passes. Nothing after the pin is present. None of the 12 commits is about the defect. The pin's own change to `crates/uv-pep508/src/marker/tree.rs` only switches to `str::strip_circumfix`.
- The defect is in released uv. For the two grader projects whose writers are recorded, uv 0.13.8 rejects the lock it wrote itself (exit 1, bytes unchanged), and uv 0.13.9 accepts the same files (exit 0). The executables' sha256 and the reader results are in `tests/grader/fixture-provenance.json`.

What goes wrong, as the reference patch shows it: uv's marker algebra (`crates/uv-pep508/src/marker/algebra.rs`) knows a table of platform values that cannot hold together, such as `os_name == 'nt'` with `sys_platform == 'linux'`. At the pin it applies that table only inside some conjunctions. Two markers that select the same environments can then end up as different decision diagrams, depending on how they were built. So the marker uv writes into `uv.lock` can read back as a different diagram from the one uv recomputes from `pyproject.toml`, and the next `uv lock --locked` finds a difference and calls the lock stale. On projects with forks it first prints "Resolving despite existing lockfile due to fork markers not covering the supported environments" (from `crates/uv-lock-operations/src/validated_lock.rs`).

## Customer ticket (`instruction.md`)

> Our CI runs uv to lock a Python project that we deploy on Linux, macOS and Windows. On one project the lock command succeeds, then a fresh invocation of `uv lock --locked` says the lock needs updating. Nobody changed the project or its available packages between commands.
>
> Please fix this so our existing valid committed locks and newly generated locks pass verification. A locked check must leave the committed file alone. We export the lock for deployment, so each supported platform and Python version still needs the same package selections. When we really change where a dependency applies, or require a version the lock does not contain, CI must require a normal refresh.
>
> Some deployments switch dependencies at a Python patch release. Different platforms can pin different versions of one package, and two dependencies can share a wheel. We also roll back dependency updates in place. After an explicit refresh, syncing the same environment again should install exactly the versions selected for it.
>
> If two deployment targets exchange version pins, CI must detect the change even when both versions already occur in the committed lock. Once refreshed, the export must select the new pin for each affected target and preserve the selections for the others.
>
> We also lock two packages whose version cutoffs differ by deployment. Changing one cutoff must leave the other package's selections intact, and a refreshed lock must verify on the next CI run.

It names no file, function, upstream change or diagnosis. Each sentence maps to graded workflows (`authoring/evidence/check-table.md`, first table).

## Reproduction

At the start, `/workspace` is the pin with its shallow history, owned by the agent's user `maintainer`. Cargo is offline against a vendored crate directory, and uv runs with `UV_OFFLINE=1` and `UV_PYTHON_DOWNLOADS=never`. The container has no network. `/opt/uv-baseline/bin/uv` is the pin built in the image and owned by root.

`/support` holds two customer projects with their committed `uv.lock` and a local `wheelhouse/`:

- `telemetry-rollout` depends on `telemetry-console==2.4.0` and on `telemetry-native==0.7.0; (python_full_version >= '3.12' or sys_platform == 'linux') and os_name == 'nt'`. This is the failing project.
- `telemetry-base` has only `telemetry-console`. It is the smaller rollout that already verifies.

`/support/README.md` gives the commands:

```bash
work=$(mktemp -d)
cp -r /support/telemetry-rollout/. "$work/"
cd "$work"
mv uv.lock committed.lock
uvbin=/opt/uv-baseline/bin/uv
"$uvbin" --offline --no-config lock --no-index --find-links wheelhouse --python python3
"$uvbin" --offline --no-config lock --locked --no-index --find-links wheelhouse --python python3
"$uvbin" --offline --no-config export --frozen --no-hashes --no-emit-project --no-index --find-links wheelhouse --python python3
```

It also says how to check the committed lock and how to rebuild uv from `/workspace` (`cargo build --locked --offline -p uv --bin uv`, then the same commands with `/opt/uv-target/debug/uv`).

Here is what the unrepaired uv does (`authoring/evidence/raw/public-reproduction.log`, recorded in the agent's image). On `telemetry-rollout`, `uv lock` exits 0 and leaves a lock with the same bytes as the committed one (`9d61aa76…`). The next `uv lock --locked` exits 1 with "The lockfile at `uv.lock` needs to be updated, but `--locked` was provided." The committed lock gets the same answer. `uv export --frozen` still works and prints `telemetry-native==0.7.0 ; python_full_version >= '3.12' and os_name == 'nt'`. On `telemetry-base` both the committed and a fresh lock verify.

Besides the two projects, the agent can inspect the checkout and its history, and run the 151 unit tests of `crates/uv-pep508`, which pass at the pin, among them the three tests the grader protects. It can also read the `--help` text of `uv lock`, `uv export`, `uv sync` and `uv pip install`. The last of these has `--python-platform` and `--python-version`, which let the agent check the selections for macOS and Windows targets offline, the same way the grader does.

## How it is graded

`task.toml` runs the verifier in a separate container (`[verifier] environment_mode = "separate"`, user root), with no network in either container, 4 CPUs, 8 GB of memory and 24 GB of storage each. The agent has 28,800 s and the verifier 5,400 s.

1. After the agent finishes, `[[verifier.collect]]` runs in the agent's container as root and tars `/workspace`, read as `maintainer`, into `/run/orion-transfer/workspace.tar`, plus `workspace.sha256`. These two files are the task's `artifacts`, the only things that reach the verifier.
2. `tests/test.sh` deletes any old reward, then requires the archive, the checksum file and a matching sha256. If any of these is missing or wrong, it writes `infrastructure-error.json`, exits 2 and leaves no reward.
3. `tests/restore-workspace.py` unpacks the archive as `maintainer` into an empty directory. It rejects absolute paths, `..`, duplicate names, links that leave the tree and special files (exit 3). Such a tree is graded 0, with the reason in `restore.stderr`.
4. `tests/grader/grade.py` first checks every grader fixture and the protected test source against `fixture-provenance.json`. It requires a root `Cargo.toml` and `Cargo.lock`, then runs `cargo build --locked --offline -p uv --bin uv` as `maintainer`. A compile error located in the submitted tree scores 0 ("candidate build failed"). Running out of memory or disk is an infrastructure error.
5. The grader compiles its own copy of three tests from the pin's `crates/uv-pep508/src/marker/tree.rs` against the submitted `uv_pep508` library, and runs each alone as the unprivileged user `uvcase`: `isop_platform_exclusions`, `isop_version_range_bounds_roundtrip` and `test_combined_disjointness`.
6. `tests/grader/behavior.py` runs 41 workflows in seven groups, U1 to U7, with the submitted uv as `uvcase`. Each starts from a fresh copy of a fixture project. The uv commands are the customer's: `uv lock`, `uv lock --locked`, `uv export --frozen` and `uv sync --frozen`.

The reward is 1 only if the build succeeds, all seven groups pass and all three protected tests pass, and 0 otherwise. A group passes when every one of its workflows passes. `checks.json` always records every group, workflow and protected test, and `reward.txt` is written last, in one step. Grading takes 3 to 5 minutes for a full repair.

The grader never parses `uv.lock` or the export, and it does not look at uv's messages, only exit codes and results. It hashes `uv.lock` around every command. It installs each export with the trusted uv build, `/opt/uv-baseline/bin/uv`, never the submitted one, into a separate directory per platform and Python version, with the producer project moved out of reach. It reads installed packages from the environment's metadata. macOS and Windows targets are checked from the Linux verifier with `uv pip install --python-platform`, and real syncs and installs run on Linux with Python 3.11.2.

## Expected behavior (the hidden checks)

A target is one platform (Linux, macOS, Windows) at one Python version. "30 targets" means each platform at 3.10 to 3.14, patch .0 and .1. Every `uv lock --locked` call must also leave the lock's bytes unchanged.

| Group | Workflows | What it checks | Discoverable from |
|---|---|---|---|
| U1 | `A-fresh`, `B-fresh` | Lock a project whose dependency has a mixed platform marker. `uv lock --locked` exits 0. The export installs the right packages, with the wheels' bytes, on 30 targets. `uv sync --frozen` into an empty venv and an install of the export into a new venv both hold exactly the selected packages. | Ticket, first two sentences and "newly generated locks pass verification"; `/support/telemetry-rollout`, whose marker has the same shape |
| U1 | `boundary-fresh` | The same with the boundary at Python 3.13.2, checked at 3.13.1, 3.13.2 and 3.13.3. | "Some deployments switch dependencies at a Python patch release." |
| U1 | `independent-version-forks-fresh` | Two packages forked by platform with cutoffs at 3.13.2. Lock, verify, export to 12 targets (3.11.2, 3.13.1, 3.13.2 and 3.13.3 on each platform). | "Different platforms can pin different versions of one package"; the last paragraph |
| U2 | `A`, `B`, `boundary`, `fork` × `historical`, `corrected`, and `independent-version-forks-corrected` | `uv lock --locked` on a committed lock exits 0 and leaves it byte for byte. Each project has two committed locks. Where the writer is recorded, `historical` comes from released uv 0.13.8 and `corrected` from 0.13.9 (`authoring/evidence/verification.md`, "Where the fixtures came from"). | "our existing valid committed locks ... pass verification. A locked check must leave the committed file alone."; the committed lock in `/support` |
| U2 | `fork-swapped-historical`, `fork-swapped-corrected` | A committed lock whose two `ledger-backend` pins sit on the opposite targets verifies, and the export picks the right pin on 6 targets. | "Different platforms can pin different versions of one package" |
| U3 | `A`, `B` × `historical`, `corrected` | Export the committed lock: 30 targets, a sync on Linux and an install of the export. | "We export the lock for deployment, so each supported platform and Python version still needs the same package selections." |
| U3 | `A-fresh` | The marker becomes `os_name == 'nt' and sys_platform == 'win32' and python_full_version >= '3.13'`, which holds on Windows. Lock and export: Windows from 3.13 must get `probe-wheel`. | The same sentence; PEP 508 markers in `crates/uv-pep508` |
| U3 | `boundary-historical`, `boundary-corrected` | Export the committed boundary lock at 3.13.1, 3.13.2 and 3.13.3. | The same sentence and the patch-release sentence |
| U4 | `A-fresh`, `B-fresh`, `A-historical`, `B-corrected` | Widen (`or sys_platform == 'darwin'`) or narrow (`and sys_platform != 'darwin'`) where a dependency applies. `uv lock --locked` exits 1 without touching the lock. `uv lock` refreshes it, the export shows the new scope on 30 targets, and `uv lock --locked` exits 0. The fresh pair first switches to a simple marker and locks. | "When we really change where a dependency applies ... CI must require a normal refresh." |
| U4 | `B-historical-shared`, `B-corrected-shared` | The committed lock verifies. `ledger-backend` is then excluded on macOS 3.11.2 only. Locked exits 1, refresh, locked exits 0. On 9 targets (3.11.1, 3.11.2 and 3.11.3) only macOS 3.11.2 loses `ledger-backend`, and it keeps `ledger-codec`, which `ledger-ui` still needs on macOS. | "two dependencies can share a wheel"; the patch-release sentence; wheel metadata in the fixture wheelhouse |
| U5 | `A-fresh`, `B-fresh`, `A-historical`, `B-corrected` | Require a version the lock does not have (`probe-base` 1.1.0 or `ledger-csv` 1.3.0). Locked exits 1, refresh, the export installs the new version on 30 targets, locked exits 0. | "or require a version the lock does not contain, CI must require a normal refresh" |
| U5 | `fork-historical`, `fork-corrected` | The committed fork lock verifies and exports to 6 targets. The `ledger-backend==2.0.0` pin becomes 2.1.0. Locked exits 1, refresh, locked exits 0, and the export gives the refreshed pin. | The same sentence; "Different platforms can pin different versions of one package" |
| U5 | `fork-historical-exchange`, `fork-corrected-exchange` | The two backend pins swap targets, with both versions already in the lock. Locked must exit 1. After the refresh, locked exits 0 and the export selects the new pin per target on 6 targets. | "If two deployment targets exchange version pins ..." paragraph |
| U5 | `independent-version-forks-historical` | The committed 0.13.8 lock verifies. The `ledger-csv` cutoff moves from 3.13.2 to 3.13.3. Locked exits 1, refresh, locked exits 0. On 12 targets only Windows 3.13.2 changes (`ledger-csv` 1.3.0 to 1.2.0) and `ledger-backend` stays as it was everywhere. Moving the cutoff back needs a refresh again and restores the first selections. | The last paragraph |
| U6 | `healthy-fresh` | A project without platform markers locks, verifies, exports to 30 targets, syncs and installs. | `/support/telemetry-base`, "already verifies successfully" |
| U7 | `B-historical` | Raise `ledger-backend` from 2.0.0 to 2.1.0 and lock (an explicit refresh). Locked exits 0. The export gives the refreshed selections on 30 targets. A sync and an install on Linux hold `ledger-backend` 2.1.0 with the other packages unchanged. | "After an explicit refresh, syncing ... should install exactly the versions selected for it." |
| U7 | `A-historical`, `A-corrected` | Sync the committed lock into an empty venv. Upgrade `probe-base` 1.0.0 to 1.1.0 (locked exits 1, refresh, locked exits 0) and sync the same venv twice: exactly 1.1.0, with that wheel's files. Roll back to 1.0.0 the same way: exactly 1.0.0, with its files. | "We also roll back dependency updates in place. After an explicit refresh, syncing the same environment again ..." |
| Protected | 3 upstream tests | `isop_platform_exclusions`, `isop_version_range_bounds_roundtrip`, `test_combined_disjointness`, from the grader's own copy, against the submitted library. | `crates/uv-pep508/src/marker/tree.rs` in the checkout |

After every uv command the grader also checks that the command left `pyproject.toml` and the wheel repository alone. Expected selections come from `expected()` in `behavior.py`, written from the manifests and the wheel metadata.

## Reference and alternative repairs

The reference (the Oracle), `solution/reference.patch`, changes only `crates/uv-pep508` (4 files, +325 -382). The platform exclusion table moves into a new module, `marker/algebra/platform.rs`. After each public marker operation (`and`, `or`, `restrict`, `simplify_python_versions`, `complexify_python_versions`, the extras helpers), the result is canonicalized, so that markers which agree on every compatible combination of `os_name`, `sys_platform` and `platform_system` get the same node. Disjointness uses the same canonical form, and `is_unreachable` becomes a plain `is_false`. Two spare bits of `NodeId` cache whether a node tests a platform key and whether it mixes several. `solution/solve.sh` applies it with `git apply`.

The alternative is an independently written repair, graded twice in the control runs and once in Harbor, with full credit each time. Its patch did not come with this package, so only its observable behavior is described. It is a different repair. For the two-cutoff project it writes exactly the lock bytes that released uv 0.13.8 writes (`5d25eef7…`) and accepts them on the next check, where the reference writes `8f550b8d…`. Its export spells the markers differently. Both pass rustfmt, Clippy and the 151 `uv-pep508` tests (`authoring/evidence/verification.md`).

The equivalent export is a valid repair whose export lists wheel files by relative path and adds `--no-index` and `--find-links ./wheelhouse` lines. It also scores 1. The grader checks what gets installed, not how the export is written.

## Wrong and partial repairs

Each configuration was built and graded by the packaged grader. The changes themselves are not in this package. "What it does" comes from each name and the failures recorded in `authoring/evidence/raw/controls.json`. The `branch-inventory` description comes from its patch.

| Configuration | What it does | Groups passed | Workflows passed (of 41) | Reward | Ticket sentence that rules it out |
|---|---|---|---|---|---|
| unchanged code | The pin as shipped | U3, U6 | 12 | 0 | "a fresh invocation of `uv lock --locked` says the lock needs updating" |
| `always-accept` | `uv lock --locked` always exits 0 | U1, U2, U3, U6 | 24 | 0 | "When we really change where a dependency applies, or require a version the lock does not contain, CI must require a normal refresh." |
| `mixed-stale-shortcut` | Treats any lock with mixed platform markers as current | U1, U2, U3, U6 | 28 | 0 | The same sentence |
| `implicit-refresh` | A locked check rewrites the lock instead of failing | U1, U3, U6 | 18 | 0 | "A locked check must leave the committed file alone." |
| `windows-only` | Repairs only part of the platform table; rejects valid `corrected` locks of four projects | U1, U3, U6, U7 | 34 | 0 | "our existing valid committed locks ... pass verification" |
| `require-fork-metadata` | Accepts a lock only when it has fork metadata; rejects valid locks, the healthy project's among them | U3 | 26 | 0 | The same sentence, and "newly generated locks" |
| `overbroad-platform` (graded twice) | Treats too many platform pairs as impossible; Windows 3.13.0 loses `probe-wheel` | all but U3 | 40 | 0 | "each supported platform and Python version still needs the same package selections" |
| `patch-floor` | Drops the patch part of Python version bounds | U2, U6, U7 | 34 | 0 | "Some deployments switch dependencies at a Python patch release." |
| `merged-forks` | Merges the two `ledger-backend` forks; some targets lose the package | U3, U4, U6, U7 | 33 | 0 | "Different platforms can pin different versions of one package" |
| `lost-shared-path` | Drops a shared wheel when one of its parents goes; macOS 3.11.2 loses `ledger-codec` | all but U4 | 39 | 0 | "two dependencies can share a wheel" |
| `export-unconditional` | The export drops markers, so every target gets every package | U6 | 12 | 0 | "each supported platform and Python version still needs the same package selections" |
| `invalid-export` | The export is a file the consumer rejects | none | 11 | 0 | "We export the lock for deployment" |
| `unsatisfiable-export` | The export asks for what the wheel repository cannot provide | none | 11 | 0 | The same |
| `producer-absolute` | The export points into the producer checkout, gone at deployment time | none | 11 | 0 | The same |
| `sync-no-install` | `uv sync --frozen` succeeds without installing | U2, U4, U5 | 29 | 0 | "syncing the same environment again should install exactly the versions selected for it" |
| `malformed-installed-metadata` | Sync installs metadata with the version `broken release` | U2, U4, U5 | 29 | 0 | The same |
| `skip-downgrade` | Sync keeps the newer installed version after a rollback | all but U7 | 39 | 0 | "We also roll back dependency updates in place." |
| `protected-regression` | Breaks the marker algebra; all three protected tests fail | U6 | 9 | 0 | The three protected tests, and "existing valid committed locks and newly generated locks pass verification" |
| `public-edits` | Edits tests and project files, not uv (binary identical to the pin's) | U3, U6 | 12 | 0 | The first sentence: the customer's command still fails |
| `edited-public-tests-output` | Edits the repository's test expectations, not uv | U3, U6 | 12 | 0 | The same |
| `unbuildable` | Does not compile | none | none run | 0 | Every sentence |
| `branch-inventory` | The reference plus: a lock with forks counts as current when its package versions are unchanged | all but U5 | 38 | 0 | "If two deployment targets exchange version pins, CI must detect the change even when both versions already occur in the committed lock."; "Changing one cutoff ..." |

Two infrastructure controls are not repairs: with the trusted consumer or one grader fixture missing, grading stopped with exit 2, `infrastructure-error.json` and no reward. Two runs with the export made stale on purpose at the U5 cutoff edit (forward and rollback) each passed 40 of 41 workflows and failed only U5/independent-version-forks-historical, at Windows 3.13.2.

## Verification and calibration

The evidence is in `authoring/evidence/`: `calibration.md` (scores and pass counts), `verification.md` (how each run was made and what it showed) and `check-table.md` (every workflow against every configuration). `raw/` holds unchanged copies of the run results and command receipts. Everything was run on 2026-12-07.

- Harbor, with the separate verifier and no network: `harbor lint` passed. The Oracle scored 1 with 41/41 workflows and 3/3 protected tests. The independent repair scored 1 with 41/41. No agent scored 0 with 12/41. A job that edits the visible project files and tests scored 0 with the same 12/41 cells as no agent.
- In the control runs, the reference (three runs) and the alternative (two runs) passed 41/41 with reward 1 and identical cells, and so did the equivalent export. The unchanged code passed 12/41. The 21 wrong configurations and the separate branch-inventory shortcut all scored 0. The distinct counts of groups passed are 0, 1, 2, 3, 4, 6 and 7.
- Fail-to-pass and pass-to-pass: 29 workflows fail on the unchanged code and pass on both repairs. 12 pass on all three.
- rustfmt, Clippy (49 workspace crates including `uv-pep508`) and the 151 `uv-pep508` tests pass on the unchanged code, the reference and the alternative. The three protected tests pass on all three.
- Eight transfer faults and four faults of the trusted consumer were each classified as expected: a fault in the submitted tree scores 0, and a fault in the grader's own inputs or tools stops with exit 2 and no reward.

The runs were made on Harbor archive `945f818b…`. It has the same graded files as this package except for five small edits: the `[task]` name and a dropped `version` key in `task.toml`, one straightened apostrophe in the ticket, one sentence of `/support/README.md` (in both copies), and one `mkdir` line in `tests/Dockerfile` that creates `/run/orion-transfer` in the verifier image. None of these touches the grader, its fixtures, `test.sh`, the solution or the agent's image build, so grading is the same. This package's graded-content digest is `4fe1dbfd93fa10cb37dc4b96a28d2cec737eb95b513ca9303158d6c70397d6ad`. `calibration.md` gives the command. The runs were not repeated on this digest.

## Reading a graded attempt

Everything is in the verifier's `/logs/verifier`:

- `reward.txt` holds 0 or 1. If it is missing, `infrastructure-error.json` says why: the transfer, a fixture hash, the trusted consumer failing even on a known-good requirements list, a build killed for lack of memory or disk, or a uv command running past its 75 s limit. That run says nothing about the submission.
- `checks.json` holds `build`, `upstream` (each protected test with `pass`, `executed` and `exit`), `checks` (U1 to U7, each with `pass`, `reason` and `cases`, where each workflow has `pass` and, on failure, `reason`), `passed_checks` (groups passed), `reward` and `submitted_binary_sha256`.
- `restore.stderr` explains a rejected tree. `build.stdout`, `build.stderr` and `build.json` hold the cargo build. `compile-protected.*`, `list-protected.*` and `upstream-<test>.*` hold the protected tests.
- `commands/<group>/<workflow>/` has one record per command, in order: `NN-<command>.json` with `args`, `cwd`, `exit`, `lock_sha256_before` and `lock_sha256`, next to its `.stdout` and `.stderr`. Beside them: `project-changes.jsonl` (each manifest edit, before and after, with the lock hash it started from), `deployments.jsonl`, `NN-target-installs.jsonl` (each per-target install with its output), `NN-target-inventories.jsonl` (per target: `platform`, `python`, `selected`, `expected`), `sync-inventory.json` or `sync-<stage>-inventory.json` (expected and installed lists, lock hash, and file hashes for the rollback stages) and `consumer-failures.jsonl`.

To see why a failed attempt failed, take each failing workflow's `reason` from `checks.json` and open its folder:

| Reason | Where to look |
|---|---|
| "locked verification rejected an unchanged valid graph" | the `NN-lock.json` with `"exit": 1` on a lock that should verify, and its `.stderr` |
| "stale lock returned N, expected product failure status 1" | the `NN-lock.json` right after the edit in `project-changes.jsonl` |
| "read-only verification changed the supplied lock" | a locked call whose `lock_sha256` differs from `lock_sha256_before` |
| "<platform>/<python> expected [...], got [...]" | the matching line in `NN-target-inventories.jsonl`, and the export in `NN-export.stdout` |
| "trusted target-install-... rejected the same export twice and consumed the known-good export" | `consumer-failures.jsonl` and the install output in `NN-target-installs.jsonl` |
| "frozen sync produced an incorrect installed package inventory", "frozen sync left incorrect installed package code" | `sync-*-inventory.json` |
| "candidate build failed" | `build.stderr` |

`authoring/evidence/raw/receipts/` has real examples of these folders for the unchanged code, the reference, the alternative and the equivalent export. `raw/receipts/unchanged/U1/independent-version-forks-fresh/02-lock.json` is the customer's bug as the grader records it: exit 1, with the same lock hash before and after.

## How the checklist is met

| Item | Where |
|---|---|
| Functional correctness | The symptom on the pin: `raw/public-reproduction.log` (write exits 0, then locked exits 1 on the same bytes) and the grader's own U1 receipt for the unchanged code (`verification.md`, "The unchanged uv rejects the lock it just wrote"). After the repair the same CLI commands pass (U1, U2), and so do the related cases: exports (U3), the healthy project (U6), refresh and re-sync (U7). |
| Regression safety, backward compatibility | U2 accepts the committed `historical` and `corrected` locks (from released uv 0.13.8 and 0.13.9 where the writer is recorded) without changing a byte. U3 exports them. A locked check never rewrites a lock (hash compared around every call; `implicit-refresh` fails 23 workflows). A rollback is detected and re-synced (U7, `skip-downgrade` fails). The later behavior that a full rollback to the pin would break is reading the `corrected` locks, which uv 0.13.9 writes: the unchanged code rejects every one of them. The three upstream tests pass on the base and both repairs. |
| Cleanliness and build | Pinned inputs: base image by digest, source, crates and Rust components by sha256, `.deb` files by `SHA256SUMS`, history by `history.sha256`. The Oracle applies the patch to a clean checkout and builds offline. rustfmt, Clippy and 151 `uv-pep508` tests on the unchanged code, the reference and the alternative, with scope and results (`verification.md`, "Repository checks"). |
| Test integrity | Grader and fixtures live only in the verifier image (`/opt/orion-grader`, mode 0700). The agent's image has no `/opt/orion-grader`, `/tests/test.sh` or `/solution` (checked, `verification.md`, "Isolation"). Fixture and protected-test hashes are checked on every run, and the protected tests come from the grader's own copy. Two independent repairs pass. Each wrong repair fails for the reason in the table above. |
| Scope | Only CLI outcomes are graded: exit codes, lock bytes unchanged, installed packages and files. Lock layout, marker spelling, export format and internal Rust APIs are free. The protected tests use only the public `MarkerTree` API. A repair with different lock bytes (the alternative) and one with a different export format (equivalent export) score 1. |
| Calibration | `calibration.md`: 30 configurations plus the branch-inventory shortcut and two stale exports. Shortcuts that clear the first error and break a later step (`always-accept`, `mixed-stale-shortcut`, `branch-inventory`, `overbroad-platform`, `lost-shared-path`, `skip-downgrade`). Seven distinct group counts. Repeated runs give identical cells. The digest is recorded, and the runs were not repeated on it. |
| Behavior-based checks of saved state | The lock is checked by `uv lock --locked` and by hashing, never parsed. Exports are installed by a separate uv and compared by package and file bytes. Syncs are read from environment metadata. Different lock bytes from the reference, the alternative and two uv releases are all accepted (`verification.md`, "Saved state is checked through uv's own commands"). |
| Full coverage, false-positive checks | `check-table.md`: every ticket sentence maps to workflows, every workflow to a sentence. Each workflow is failed by at least four wrong configurations and passed by all six valid runs. Test-editing configurations and the Harbor edited-files job score 0. |
| Feasibility | Pinned revision and dependencies. Both images build offline. The Oracle replays the incident from a fresh container with the packaged grader and the original fixtures and scores 1 in Harbor. |
| Discoverability, one defect | The "Discoverable from" column. The ticket, `/support`, the history, uv's `--help` and the pin's own marker tests are all in the container. The diagnosis and the reference patch are not. The upstream fix is public in uv 0.13.9, and the container has no network or later history. |
| Fail-to-pass, pass-to-pass | 29 workflows fail on the base and pass on both repairs. 12 pass on all three (`raw/workflow-comparison.json`). Committed locks (historical and corrected) and new work (fresh locks, edits, refreshes) are graded together, and both repairs meet all of them. |
| Single defect | Markers that do not survive being written to `uv.lock` and read back. Every graded requirement either follows from fixing that without hiding real changes, or keeps export, sync and the marker tests working. No new flag, option or format is required. |
| Triage | The agent gets the failing and the working project, the unrepaired binary, the warning text, the tests and offline cross-platform installs, and picks its own path. Only the repaired workflow's observable result is graded. |
| Safe execution, end state | Every workflow starts from a fresh copy. Inputs are checked after every command. Changed and untouched selections are compared on every target. The rollback is synced twice into the same environment, each way. A consumer failure is retried against a known-good list before anything is blamed on the submission. |
| Communication | A repair-only ticket. The grader asks for no message, approval or report. |
| Reference, no-op and shortcut gates | Oracle 1 in Harbor and 41/41 in three control runs, on several fixtures per group (historical and corrected locks, the boundary and two-cutoff projects). No agent 0, every shortcut 0. The acceptance panel of attempts is Studio's own evaluation of the uploaded task. This package reports no attempt results. |
| Validity of failed attempts | "Reading a graded attempt" above: every failed workflow leads to its command, exit code, lock hashes and per-target inventory. Infrastructure faults leave no reward, so they cannot be mistaken for a failure of the attempt. |
| Valid, completed attempts | A grader-side fault ends with exit 2, `infrastructure-error.json` and no reward, so such a run can be excluded and repeated. A graded run always writes `checks.json` and `reward.txt`. |

## Design notes

- The verifier gets only the collected archive and its checksum, never a live copy of the agent's container. It restores the tree into a new path, so Cargo rebuilds from the submitted sources instead of trusting the image's build cache. The agent's own build output lives in `/opt/uv-target`, outside `/workspace`, and is not transferred.
- The trusted consumer that installs each export is the unrepaired build in the image, so the submitted uv never grades its own output. The reference and alternative exports install correctly with it on every target.
- When the consumer fails on an export, the grader installs an independently written list of the expected packages with the same command. If that also fails, the fault is the grader's (exit 2). If only the export fails, twice, the submission fails the workflow.
- macOS and Windows selections are resolved from Linux with `--python-platform`. No macOS or Windows machine takes part in grading.
