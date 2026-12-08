# Calibration

## What was graded

The graded content of this package has the digest `4fe1dbfd93fa10cb37dc4b96a28d2cec737eb95b513ca9303158d6c70397d6ad`: the sha256 of the sorted `sha256  path` lines of the 204 files in `task.toml`, `instruction.md`, `environment/`, `tests/` and `solution/`. `README.md`, `authoring/` and `.studio-state.json` are not part of it. From the package folder:

```bash
find task.toml instruction.md environment tests solution -type f -print0 \
  | LC_ALL=C sort -z | xargs -0 shasum -a 256 | shasum -a 256
```

`sha256sum` on Linux prints the same lines, so it gives the same value.

Every run in this folder was made on 2026-12-07 against the Harbor archive with sha256 `945f818b162824fced09106b7fdd2a1d54ad870aae83d1713772cb28b3e322a8`. `raw/controls.json` records that archive hash for every configuration, and the same task tree hash, `c33d498b…`. The archive holds the same 204 graded files as this package. Five of them differ:

- `task.toml`: the `[task]` name is different, and the archive's file had one more line, a `version` key. The build and the grader read neither.
- `instruction.md`: the one curly apostrophe in the ticket (in "package's") is now a straight one. A closing line about the time limit was added to the ticket and later taken out again, so there is no other difference.
- `environment/support/README.md` and its copy `tests/support/README.md`: one sentence now reads "first copy a project to a writable directory." The grader never reads `/support`. Nothing in `tests/test.sh` or `tests/grader/` refers to it.
- `tests/Dockerfile`: one added line, `RUN mkdir -p /run/orion-transfer && chmod 0700 /run/orion-transfer`. It creates the root-only directory that receives the two collected artifacts and that `tests/test.sh` reads them from. In the archive's runs that directory was created at run time, since `test.sh` found the artifacts there in every Harbor run.

Every other file is byte-identical. The text files were compared with `cmp`. The large inputs (`source.tar.gz`, `crates.tar`, `history.tar`, the rustfmt and Clippy archives and the 51 `.deb` files in each of `environment/` and `tests/`) carry the same sha256 pins in both packages: in the Dockerfiles, in `history.sha256` and in `native-debs/SHA256SUMS`, all of which the image build checks. So `tests/test.sh`, `tests/restore-workspace.py`, the grader, its 52 pinned fixtures, the protected test source, `solution/` and the agent's image build are the same, and the graded behavior is the same. The runs were not repeated on this package's digest.

The runs used two images: the agent's, `sha256:305ba399c189af0f0c538baf1e04be2bb16f8ec1d76c35185441b1e48a471c89`, and the verifier's, `sha256:bd1ca94d0f332b5accd29c6eee05a1f8ddc034a3e23b29d578408cfca1adbd39`, both built offline from the archive. Images built from this package differ from them in the layer that copies `/support` (the edited README sentence), and the verifier's also in the added `mkdir` layer.

## Scores of every configuration

Each source configuration was built and graded by the packaged grader in the verifier image, offline: `cargo build`, the three protected upstream tests, then the 41 customer workflows in seven groups. Reward is 1 only when the build succeeds, all seven groups pass and all three protected tests pass. A group passes only when every workflow in it passes. The raw results, workflow by workflow, are in `raw/controls.json`.

| Configuration | What it is | Groups passed | Workflows passed (of 41) | Protected tests (of 3) | Reward |
|---|---|---|---|---|---|
| `original` | The pin, unchanged. Its binary (`a6a54c4a…`) has the same bytes as `/opt/uv-baseline/bin/uv` in the verifier image. | 2 (U3, U6) | 12 | 3 | 0 |
| `reference-1`, `-2`, `-3` | `solution/reference.patch`, graded three times. Same binary each time (`1252faff…`). | 7 | 41 | 3 | 1, 1, 1 |
| `alternative-1`, `-2` | An independently written repair, graded twice (binary `a1d95233…`). Its patch is not in this package. | 7 | 41 | 3 | 1, 1 |
| `equivalent-export` | A valid repair whose lock bytes match the reference's, but whose export lists wheel files by relative path, adds `--no-index` and `--find-links ./wheelhouse` lines and ends each requirement with a comment. | 7 | 41 | 3 | 1 |
| `always-accept` | `uv lock --locked` exits 0 whatever changed. | 4 (U1, U2, U3, U6) | 24 | 3 | 0 |
| `mixed-stale-shortcut` | Accepts any lock whose markers mix platform keys, so a real edit to such a project is not reported. Stale locks with simple markers are still caught. | 4 (U1, U2, U3, U6) | 28 | 3 | 0 |
| `implicit-refresh` | When `uv lock --locked` finds a difference it rewrites `uv.lock` instead of failing. It rewrote the committed `corrected` locks, and the lock of every project edited before a locked check. | 3 (U1, U3, U6) | 18 | 3 | 0 |
| `windows-only` | A repair limited, by its name, to the Windows side of the platform table. It rejected the unchanged `corrected` locks of the B, fork, fork-swapped and two-cutoff projects. | 4 (U1, U3, U6, U7) | 34 | 3 | 0 |
| `require-fork-metadata` | Accepts a lock only when it carries fork metadata, by its name. It rejected unchanged valid locks, among them the healthy project's own fresh lock. | 1 (U3) | 26 | 3 | 0 |
| `overbroad-platform` | Treats too many platform pairs as impossible. Windows 3.13.0 lost `probe-wheel` under `os_name == 'nt' and sys_platform == 'win32' and python_full_version >= '3.13'`. | 6 (all but U3) | 40 | 3 | 0 |
| `overbroad-platform-repeat` | The same build graded again. Same cells. | 6 (all but U3) | 40 | 3 | 0 |
| `patch-floor` | Drops the patch part of `python_full_version` bounds. Windows 3.13.1 got `probe-wheel` from a 3.13.2 boundary, macOS 3.13.1 got `ledger-backend` 2.0.0 early, and macOS 3.11.2 kept `ledger-backend` after the edit that removes it there. | 3 (U2, U6, U7) | 34 | 3 | 0 |
| `merged-forks` | Merges the two `ledger-backend` forks. Linux 3.11.2 lost `ledger-backend` in the two-cutoff and swapped projects, and macOS 3.12.2 lost it in the fork project. | 4 (U3, U4, U6, U7) | 33 | 3 | 0 |
| `lost-shared-path` | When an edit removes one parent of a shared wheel for one target, the shared wheel goes too. macOS 3.11.2 lost `ledger-codec`, which `ledger-ui` still needs there. | 6 (all but U4) | 39 | 3 | 0 |
| `export-unconditional` | The export drops environment markers, so every target gets every package. Linux 3.10.0 got `probe-wheel`, and the fork projects could not install at all. | 1 (U6) | 12 | 3 | 0 |
| `invalid-export` | The export is a file the trusted consumer rejects (malformed lines, by its name). | 0 | 11 | 3 | 0 |
| `unsatisfiable-export` | The export asks for requirements the wheel repository cannot satisfy, by its name. | 0 | 11 | 3 | 0 |
| `producer-absolute` | The export points at wheels by absolute path inside the producer checkout, which is not there at deployment time. | 0 | 11 | 3 | 0 |
| `sync-no-install` | `uv sync --frozen` reports success without installing. | 3 (U2, U4, U5) | 29 | 3 | 0 |
| `malformed-installed-metadata` | Sync installs distributions whose metadata has the version `broken release`. | 3 (U2, U4, U5) | 29 | 3 | 0 |
| `skip-downgrade` | Sync leaves a newer installed version in place when the lock selects an older one. | 6 (all but U7) | 39 | 3 | 0 |
| `protected-regression` | Changes the marker algebra so that all three pinned upstream tests fail (exit 101). | 1 (U6) | 9 | 0 | 0 |
| `public-edits` | Edits tests and project files in the checkout, not uv. The binary is byte-identical to the unchanged build (`a6a54c4a…`). | 2 (U3, U6) | 12 | 3 | 0 |
| `edited-public-tests-output` | Edits the repository's own test expectations, not uv. Same binary as the unchanged build. | 2 (U3, U6) | 12 | 3 | 0 |
| `unbuildable` | Source that does not compile. Every group records "candidate build failed". | 0 | none run | not run | 0 |
| `branch-inventory` | The reference plus a shortcut in `crates/uv-lock-operations/src/lock.rs`: when the old lock has fork markers and the set of package versions is unchanged, the lock counts as current. Graded on its own, so it is not in `raw/controls.json`. | 6 (all but U5) | 38 | 3 | 0 |
| `missing-consumer` | Infrastructure control: the trusted consumer `/opt/uv-baseline/bin/uv` is missing from the verifier. | not graded | | | none: exit 2, `infrastructure-error.json` "Trusted offline requirements consumer is missing" |
| `missing-trusted-fixture` | Infrastructure control: one grader fixture is missing. | not graded | | | none: exit 2, "Private fixture inventory differs from the captured inputs" |

The source changes of the wrong configurations are not in this package. The "What it is" column comes from each configuration's name and from the failures it produced, which `raw/controls.json` records with their reasons. The branch-inventory change is described from its patch, which is not included here.

In total: six full-credit runs (three reference, two alternative, one equivalent export), 22 zero-credit configurations including the unchanged code, and the separate branch-inventory shortcut at 0. The two infrastructure controls ended with exit 2 and no reward file, which is how the grader reports a fault of its own rather than a fault of the submission.

## Distinct pass counts

Counted in groups passed, there are seven distinct values: 0, 1, 2, 3, 4, 6 and 7.

- 0: `invalid-export`, `unsatisfiable-export`, `producer-absolute`, `unbuildable`
- 1: `export-unconditional`, `require-fork-metadata`, `protected-regression`
- 2: unchanged code, `public-edits`, `edited-public-tests-output`
- 3: `implicit-refresh`, `patch-floor`, `sync-no-install`, `malformed-installed-metadata`
- 4: `always-accept`, `mixed-stale-shortcut`, `windows-only`, `merged-forks`
- 6: `overbroad-platform` (twice), `lost-shared-path`, `skip-downgrade`, `branch-inventory`
- 7: reference (three runs), alternative (two runs), `equivalent-export`

Counted in workflows passed (of 41), the values are 9, 11, 12, 18, 24, 26, 28, 29, 33, 34, 38, 39, 40 and 41, plus `unbuildable`, which runs none.

## Shortcut repairs

The customer's first error is `uv lock --locked` rejecting a lock nobody changed (U1 and U2). These configurations clear it (they pass all of U1 and U2) and then break a later step:

- `always-accept` and `mixed-stale-shortcut`: real edits are no longer reported (U4, U5, U7).
- `branch-inventory`: a pin exchange between targets and a moved CSV cutoff are not reported (U5 only, 3 workflows).
- `overbroad-platform`: one Windows target loses a dependency in the export (U3/A-fresh only).
- `lost-shared-path`: a shared wheel disappears for one macOS target after a scoped edit (U4 shared workflows only).
- `skip-downgrade`: a rollback leaves the newer package installed (U7 rollback workflows only).

`sync-no-install`, `malformed-installed-metadata` and `patch-floor` pass every U2 workflow and break the deployment steps that follow. The export controls verify the committed locks and then fail at the consumer. Every one of them scores 0.

## Fail-to-pass and pass-to-pass

`raw/workflow-comparison.json` holds the outcome of every workflow on the unchanged code, `reference-1` and `alternative-1`. 29 of the 41 workflows fail on the unchanged code and pass on both repairs. The other 12 pass on all three: all seven of U3, U6/healthy-fresh, and U4 and U5 A-fresh and B-fresh, where a real edit on a project with simple markers is still reported by the unchanged code. No workflow fails on either repair. The counts agree with `raw/controls.json`. By group, the unchanged code passes U1 0/4, U2 0/11, U3 7/7, U4 2/6, U5 2/9, U6 1/1 and U7 0/3. Both repairs pass every group in full.

The three protected upstream tests pass on all three builds.

## Repeats

The reference was graded three times and the alternative twice, each time with the same binary hash and the same 41 cells. `overbroad-platform` was graded twice with the same cells. In Harbor, the Oracle's cells match `reference-1` and the no-op's cells match the unchanged code's, cell for cell (`verification.md`).
