# Calibration

## What was graded

Graded-content digest: `<sha256>`

```bash
find task.toml instruction.md environment tests solution -type f -print0 \
  | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum
```

Date of runs: <YYYY-MM-DD>. Harbor version: <version>.

## Scores of every configuration (local controls)

| Configuration | What it is | Checks passed | Reward |
|---|---|---|---|
| oracle | solution/solve.sh | | 1 |
| alternative | Independent valid solution | | 1 |
| no-op | Does nothing | | 0 |

## Gemini Neon trials (client calibration)

| Attempt | Status | Checks passed | Reward | Failed checks |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |
| 8 | | | | |

Passed: <x>/8. Accepted range: 1 to 3.
