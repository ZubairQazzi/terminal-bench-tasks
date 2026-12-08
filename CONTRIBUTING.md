# Contributing a task

This guide covers how to add a task, what it must contain, and the QC gates it has to pass before it is merged. The gates follow the client's Orion QC checklist and the conventions of the approved reference packages.

## 1. Pick the problem

A good science task:

- Starts from a real, public dataset or open-source tool (for example an RNA-seq study from GEO/SRA/ENA, a public crystal structure, a published simulation). Record the accession, version and license.
- Has one clear scientific question whose answer can be checked objectively, either against a known result or through properties a correct analysis must satisfy.
- Requires real domain work (choosing a method, handling a known pitfall in the data, checking assumptions), not only running one command.
- Can run fully offline inside a container within the resource limits in `task.toml`.

Trace every graded expectation to evidence the agent can see: the instruction, the data, or the tool's documentation. If a check cannot be traced, drop it or say it in the instruction.

## 2. Create the folder

```bash
git checkout -b task/<task-name>
cp -r template tasks/<domain>/<subfield>/<task-name>
```

Use lowercase, hyphenated names (`deseq2-batch-confounded-contrast`, not `Task1`). Then fill in every file. The template files explain what goes where.

## 3. Task structure

| Path | Required | Notes |
|---|---|---|
| `instruction.md` | Yes | Written as the requester would write it. States the inputs, the expected outputs (paths and formats) and any constraints. Names no method that gives away the answer, and nothing about the grader. |
| `task.toml` | Yes | Set `[task] name`, `[metadata]` (domain, subfield, dataset, license), resources and timeouts. Use `network_mode = "no-network"` unless the task truly needs network access. |
| `environment/Dockerfile` | Yes | Pin the base image by digest and every tool by version. Check every downloaded or copied input with sha256. Never copy `tests/` or `solution/` into it. |
| `tests/test.sh` | Yes | Must write `0` or `1` (or a score) to `/logs/verifier/reward.txt` as its last step. If the verifier's own tools or inputs fail, exit non-zero without writing a reward, so the attempt is ungraded rather than scored 0. |
| `tests/` (rest) | As needed | Grader code and private fixtures, with their sha256 recorded and checked at grading time. |
| `solution/solve.sh` | Yes | The reference solution the Oracle runs. It must reach the answer by doing the work, not by copying a stored answer. |
| `README.md` | Yes | Data source and pin, the scientific problem, how it is graded, a table of checks with where each comes from, wrong and partial solutions tried, and how to read a graded attempt. |
| `authoring/evidence/` | Yes | `calibration.md`, `verification.md`, `check-table.md` and unchanged raw outputs in `raw/`. |

### Data

- Prefer a small, representative subset over a full dataset. Document how the subset was made, and make that step reproducible.
- Files over 10 MB go through Git LFS (see `.gitattributes`). Files over about 100 MB should be downloaded at image build time from a stable public URL and checked by sha256, never fetched by the agent at run time.
- Check the dataset license allows redistribution before committing any data.

## 4. Grading rules

- Grade the scientific result through outputs the instruction asks for, not through log text or one exact file layout. Accept every equivalent valid answer (other file formats the instruction allows, different but correct methods, numeric tolerances justified by the data).
- Use tolerances that a correct analysis always meets and a wrong one cannot. Justify each one in the task README.
- Keep the grader and its fixtures outside anything the agent can edit. Do not trust files the agent could have changed.
- Each check must map to a requirement in the instruction, and each requirement to at least one check.

## 5. QC gates

A task is ready to merge only when all of these hold. Record each result in `authoring/evidence/`.

### Oracle and no-op

- **Oracle passes**: `solution/solve.sh` earns full reward, on more than one fixture or seed where the task has them.
- **No-op scores 0**: an agent that does nothing gets reward 0.
- **Shortcuts score 0**: try at least the obvious shortcuts (hard-coding an expected output, skipping a required step, a plausible but incomplete analysis that clears the first error). Each must fail for the reason you expect.
- **Valid alternative passes**: an independently written correct solution, using a different method or tool where possible, earns full reward.
- **Spread of scores**: across the no-op, partial solutions and full solutions, the number of checks passed takes at least four distinct values.

### Verifier integrity

- An invalid answer earns 0. A fault in the verifier's own tools, fixtures or the transfer of the agent's output leaves the attempt ungraded (no reward written). Test this with a known-good solution and a deliberately broken grader input.
- The environment builds from pinned inputs, offline where possible, on a clean machine.

### Difficulty calibration

- Freeze the task and grader first, and record the graded-content digest (below).
- Run Gemini Neon 8 times on the frozen task. **Accept the task when 1, 2 or 3 of 8 attempts pass.**
- Count only attempts that completed and were graded. Re-run any attempt that ended in `agent_failed`, `infrastructure_error` or another harness failure.
- For every failed attempt, list the checks it failed and read its final output. Each failure must come from a real scientific mistake, not from a naming, format or layout choice the instruction left open. If most failures share one check, confirm the instruction and data support it. If the grader is at fault, fix it and run all 8 again.
- Any change to graded content after calibration means recalibrating.

### Graded-content digest

From the task folder:

```bash
find task.toml instruction.md environment tests solution -type f -print0 \
  | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
```

Write this digest in `authoring/evidence/calibration.md` and in the pull request.

## 6. Running locally with Harbor

Command names change between Harbor versions, so confirm them with `harbor --help`. Typical runs from the repository root:

```bash
harbor run -p tasks/<domain>/<subfield>/<task-name> -a oracle   # Oracle must score 1
harbor run -p tasks/<domain>/<subfield>/<task-name> -a nop      # No-op must score 0
```

Keep the job outputs you rely on, unchanged, in `authoring/evidence/raw/`. Keep local control runs separate from completed client trials in your write-up.

## 7. Open a pull request

- One task per pull request, on a branch named `task/<task-name>`.
- Fill in every section of the pull request template.
- Do not commit credentials, API keys, Harbor job folders outside `authoring/evidence/raw/`, or large data outside Git LFS.
- A reviewer who did not build the task should be able to rebuild it and reproduce the oracle and no-op results from the README alone.
