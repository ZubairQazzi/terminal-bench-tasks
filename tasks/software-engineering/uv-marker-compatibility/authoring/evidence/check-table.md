# Check table

One row per graded workflow, built from `raw/controls.json`, plus the separately graded `branch-inventory` shortcut and the two stale-export runs (`verification.md`).

- Kind F means the workflow fails on the unchanged code and passes on both repairs. Kind P means it passes on all three.
- "Wrong configurations that fail it" lists every zero-reward configuration that failed the workflow. `unbuildable` fails every row, since nothing runs when the build fails, and is left out.
- "Valid runs that pass it" counts the six full-credit runs: the reference three times, the alternative twice and the equivalent export once.

Every workflow is failed by at least four wrong configurations besides `unbuildable`, and passed by all six valid runs. So no workflow is passed by every wrong configuration, and no valid run fails any workflow. Some wrong configurations are caught in only one spot: `overbroad-platform` only by U3/A-fresh, `lost-shared-path` only by the two U4 shared workflows, `skip-downgrade` only by the two U7 rollbacks, `branch-inventory` only by three U5 workflows, and the stale exports only by U5/independent-version-forks-historical.

## Ticket requirements and the workflows that check them

| Ticket sentence | Workflows |
|---|---|
| "On one project the lock command succeeds, then a fresh invocation of `uv lock --locked` says the lock needs updating." | U1, all four |
| "Please fix this so our existing valid committed locks and newly generated locks pass verification." | U1 and U2. Also the first locked check of U4 shared, U5 fork, exchange and cutoff, and U7 rollback |
| "A locked check must leave the committed file alone." | Every `uv lock --locked` call in every group: the lock's sha256 is compared before and after (reason "read-only verification changed the supplied lock") |
| "We export the lock for deployment, so each supported platform and Python version still needs the same package selections." | U3, and the export steps of U1, U2 fork-swapped, U4, U5, U6 and U7/B-historical |
| "When we really change where a dependency applies, or require a version the lock does not contain, CI must require a normal refresh." | U4 (scope) and U5 (version), where `uv lock --locked` must exit 1 |
| "Some deployments switch dependencies at a Python patch release." | `boundary` in U1, U2 and U3 (3.13.2), U5/independent-version-forks-historical (3.13.2 and 3.13.3), U4 shared (3.11.2 only) |
| "Different platforms can pin different versions of one package" | `independent-version-forks` in U1, U2 and U5; `fork` in U2 and U5; `fork-swapped` in U2 |
| "and two dependencies can share a wheel." | U4/B-historical-shared and B-corrected-shared (`ledger-codec`) |
| "We also roll back dependency updates in place." | U7/A-historical and A-corrected |
| "After an explicit refresh, syncing the same environment again should install exactly the versions selected for it." | U7/A-historical and A-corrected (two syncs into the same venv after each refresh), U7/B-historical |
| "If two deployment targets exchange version pins, CI must detect the change even when both versions already occur in the committed lock." | U5/fork-historical-exchange and fork-corrected-exchange |
| "Once refreshed, the export must select the new pin for each affected target and preserve the selections for the others." | The same two, which export to six targets after the refresh, and U2/fork-swapped-* |
| "We also lock two packages whose version cutoffs differ by deployment. Changing one cutoff must leave the other package's selections intact, and a refreshed lock must verify on the next CI run." | U5/independent-version-forks-historical, with U1 and U2 for the same project |
| Working behavior that has to survive | U6/healthy-fresh, U3, the P rows of U4 and U5, and the three protected upstream tests |

Every workflow traces back to one of these lines.

## U1: a lock uv just wrote verifies, exports and installs

Ticket: "the lock command succeeds, then a fresh invocation of `uv lock --locked` says the lock needs updating", "newly generated locks pass verification", "each supported platform and Python version still needs the same package selections", "Some deployments switch dependencies at a Python patch release" (boundary), and the two-cutoff paragraph (independent-version-forks).

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-fresh | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `protected-regression`, `public-edits`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| B-fresh | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| boundary-fresh | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `patch-floor`, `producer-absolute`, `protected-regression`, `public-edits`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| independent-version-forks-fresh | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `merged-forks`, `patch-floor`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export` | 6 of 6 |

## U2: committed locks verify and stay byte for byte

Ticket: "our existing valid committed locks ... pass verification" and "A locked check must leave the committed file alone." The fork-swapped pair also exports: "Different platforms can pin different versions of one package."

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-corrected | F | `unchanged code`, `edited-public-tests-output`, `implicit-refresh`, `protected-regression`, `public-edits` | 6 of 6 |
| A-historical | F | `unchanged code`, `edited-public-tests-output`, `protected-regression`, `public-edits`, `require-fork-metadata` | 6 of 6 |
| B-corrected | F | `unchanged code`, `edited-public-tests-output`, `implicit-refresh`, `protected-regression`, `public-edits`, `require-fork-metadata`, `windows-only` | 6 of 6 |
| B-historical | F | `unchanged code`, `edited-public-tests-output`, `protected-regression`, `public-edits`, `require-fork-metadata` | 6 of 6 |
| boundary-corrected | F | `unchanged code`, `edited-public-tests-output`, `implicit-refresh`, `protected-regression`, `public-edits` | 6 of 6 |
| boundary-historical | F | `unchanged code`, `edited-public-tests-output`, `protected-regression`, `public-edits`, `require-fork-metadata` | 6 of 6 |
| fork-corrected | F | `unchanged code`, `edited-public-tests-output`, `implicit-refresh`, `protected-regression`, `public-edits`, `windows-only` | 6 of 6 |
| fork-historical | F | `unchanged code`, `edited-public-tests-output`, `protected-regression`, `public-edits` | 6 of 6 |
| fork-swapped-corrected | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export`, `windows-only` | 6 of 6 |
| fork-swapped-historical | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `merged-forks`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export` | 6 of 6 |
| independent-version-forks-corrected | F | `unchanged code`, `edited-public-tests-output`, `implicit-refresh`, `protected-regression`, `public-edits`, `windows-only` | 6 of 6 |

## U3: exports of committed locks deploy correctly

Ticket: "We export the lock for deployment, so each supported platform and Python version still needs the same package selections." All seven already pass on the unchanged code, so they guard a repair against breaking exports.

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-corrected | P | `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| A-fresh | P | `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `overbroad-platform`, `overbroad-platform-repeat`, `producer-absolute`, `protected-regression`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| A-historical | P | `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| B-corrected | P | `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| B-historical | P | `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |
| boundary-corrected | P | `export-unconditional`, `invalid-export`, `patch-floor`, `producer-absolute`, `unsatisfiable-export` | 6 of 6 |
| boundary-historical | P | `export-unconditional`, `invalid-export`, `patch-floor`, `producer-absolute`, `unsatisfiable-export` | 6 of 6 |

## U4: a real change in where a dependency applies needs a refresh

Ticket: "When we really change where a dependency applies ... CI must require a normal refresh" and "two dependencies can share a wheel" (the shared pair).

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-fresh | P | `always-accept`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `producer-absolute`, `protected-regression`, `unsatisfiable-export` | 6 of 6 |
| A-historical | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |
| B-corrected | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |
| B-corrected-shared | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `lost-shared-path`, `mixed-stale-shortcut`, `patch-floor`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `unsatisfiable-export`, `windows-only` | 6 of 6 |
| B-fresh | P | `always-accept`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `producer-absolute`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |
| B-historical-shared | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `lost-shared-path`, `mixed-stale-shortcut`, `patch-floor`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |

## U5: a new version, a pin exchange or a moved cutoff needs a refresh

Ticket: "or require a version the lock does not contain, CI must require a normal refresh", "If two deployment targets exchange version pins, CI must detect the change even when both versions already occur in the committed lock. Once refreshed, the export must select the new pin for each affected target and preserve the selections for the others." and "Changing one cutoff must leave the other package's selections intact, and a refreshed lock must verify on the next CI run."

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-fresh | P | `always-accept`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `producer-absolute`, `protected-regression`, `unsatisfiable-export` | 6 of 6 |
| A-historical | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export` | 6 of 6 |
| B-corrected | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |
| B-fresh | P | `always-accept`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `producer-absolute`, `require-fork-metadata`, `unsatisfiable-export` | 6 of 6 |
| fork-corrected | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export`, `windows-only` | 6 of 6 |
| fork-corrected-exchange | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export`, `windows-only`, `branch-inventory` | 6 of 6 |
| fork-historical | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export` | 6 of 6 |
| fork-historical-exchange | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `mixed-stale-shortcut`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export`, `branch-inventory` | 6 of 6 |
| independent-version-forks-historical | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `export-unconditional`, `implicit-refresh`, `invalid-export`, `merged-forks`, `mixed-stale-shortcut`, `patch-floor`, `producer-absolute`, `protected-regression`, `public-edits`, `unsatisfiable-export`, `branch-inventory`, `stale-export-forward`, `stale-export-rollback` | 6 of 6 |

## U6: a healthy project keeps working

`/support/telemetry-base` "already verifies successfully". The grader's healthy project has no platform markers at all.

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| healthy-fresh | P | `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `require-fork-metadata`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |

## U7: refresh, rollback and re-sync

Ticket: "We also roll back dependency updates in place. After an explicit refresh, syncing the same environment again should install exactly the versions selected for it."

| Workflow | Kind | Wrong configurations that fail it | Valid runs that pass it |
|---|---|---|---|
| A-corrected | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `implicit-refresh`, `malformed-installed-metadata`, `mixed-stale-shortcut`, `protected-regression`, `public-edits`, `skip-downgrade`, `sync-no-install` | 6 of 6 |
| A-historical | F | `unchanged code`, `always-accept`, `edited-public-tests-output`, `implicit-refresh`, `malformed-installed-metadata`, `mixed-stale-shortcut`, `protected-regression`, `public-edits`, `require-fork-metadata`, `skip-downgrade`, `sync-no-install` | 6 of 6 |
| B-historical | F | `unchanged code`, `edited-public-tests-output`, `export-unconditional`, `invalid-export`, `malformed-installed-metadata`, `producer-absolute`, `protected-regression`, `public-edits`, `require-fork-metadata`, `sync-no-install`, `unsatisfiable-export` | 6 of 6 |

## The protected upstream tests

`marker::tree::test::isop_platform_exclusions`, `isop_version_range_bounds_roundtrip` and `test_combined_disjointness` pass on every build graded in `raw/controls.json` and on `branch-inventory`, with two exceptions: `protected-regression`, which fails all three with exit 101, and `unbuildable`, where they cannot run. They are compiled from the grader's own copy of the pin's tests, so changing the checkout's tests cannot affect them.

## Edits to tests, fixtures or saved state

- `public-edits` and `edited-public-tests-output` change tests and project files in the checkout and leave uv's code alone. Their binary is byte-identical to the unchanged build, and they get the unchanged code's 12 workflows and reward 0. The Harbor job that edits the visible project files and tests (`verification.md`) also scored 0 with the no-agent job's cells.
- The grader's fixtures are not in the agent's container. They are copied fresh for every workflow from `/opt/orion-grader`, which only root can read, and their hashes are checked against `fixture-provenance.json` before grading.
- `implicit-refresh` rewrites the saved lock during a locked check and fails 23 workflows on that alone. After every uv command the grader also checks that `pyproject.toml` and the wheel repository are unchanged. That check is in `behavior.py`, but no configuration in this set exercised it.
