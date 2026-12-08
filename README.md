# Terminal-Bench science tasks

A shared repository of scientific benchmark tasks in the [Harbor](https://harborframework.com/docs/tasks) task format. Each task gives an agent a real scientific problem, built on an open dataset or open-source tool, inside a container. A hidden verifier then grades the agent's result.

Tasks are grouped by scientific domain, with one folder per task.

## Layout

```
terminal-bench-science-tasks/
├── README.md               this file
├── CONTRIBUTING.md         how to add a task, and the QC gates it must pass
├── template/               copy this to start a new task
├── tasks/
│   ├── biology/
│   │   ├── genomics/
│   │   └── transcriptomics/
│   ├── chemistry/
│   ├── physics/
│   ├── earth-sciences/
│   └── software-engineering/   reference packages, e.g. the uv golden task
└── .github/pull_request_template.md
```

A task lives at `tasks/<domain>/[<subfield>/]<task-name>/`, for example `tasks/biology/transcriptomics/<task-name>/`. To add a domain or subfield that does not exist yet, create the folder in the same pull request as its first task.

## Reference task

[`tasks/software-engineering/uv-marker-compatibility`](tasks/software-engineering/uv-marker-compatibility) is a client-approved golden task. Use it as a worked example of a complete package: its README, grader and `authoring/evidence/`. Its large archives are stored in Git LFS, and its own `.gitattributes` keeps every file byte-identical to the calibrated package (graded-content digest `4fe1dbfd93fa10cb37dc4b96a28d2cec737eb95b513ca9303158d6c70397d6ad`).

## What a task folder contains

| Path | Who sees it | Purpose |
|---|---|---|
| `instruction.md` | Agent | The problem statement, written the way a scientist or customer would ask. No hints about the answer or the grader. |
| `task.toml` | Harbor | Task name, metadata, resources and timeouts for the agent and verifier. |
| `environment/` | Agent | `Dockerfile` and inputs for the agent's container: pinned tools and the dataset (or a pinned, checksummed subset). |
| `tests/` | Verifier only | `test.sh` writes the reward to `/logs/verifier/reward.txt`. Grader code and private fixtures live here. |
| `solution/` | Oracle run only | `solve.sh`, the reference solution. Never copied into the agent's environment. |
| `README.md` | Reviewers only | The task's story: data source, what is graded, and where each check comes from. |
| `authoring/evidence/` | Reviewers only | Calibration and verification records: digests, per-check outcomes, control runs and model trials. |

`README.md` and `authoring/` never reach the agent or the verifier.

## Adding a task

Read [CONTRIBUTING.md](CONTRIBUTING.md). In short:

1. Copy `template/` to `tasks/<domain>/<task-name>/` on a new branch.
2. Build the task, then run the QC gates: the oracle passes, a no-op agent scores 0, and the calibration model (Gemini Neon) passes 1 to 3 of 8 valid attempts.
3. Record the evidence in `authoring/evidence/` and open a pull request using the template.

## Requirements

- Docker
- [Harbor](https://harborframework.com) CLI (`harbor --help` lists the commands your version supports)
- Git with Git LFS if a task ships large data files (see `.gitattributes`)
