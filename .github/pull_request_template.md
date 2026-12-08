## Task

- Path: `tasks/<domain>/<subfield>/<task-name>`
- Scientific question (one sentence):
- Dataset or tool, with accession, version and license:
- Graded-content digest:

## What is graded

<!-- One line per check, and the instruction sentence or data it comes from. Or link the task README table. -->

## QC gates

- [ ] Environment builds from pinned, checksummed inputs on a clean machine
- [ ] Oracle passes (full reward), on a second fixture or seed where there is one
- [ ] No-op agent scores 0
- [ ] Shortcut and partial solutions score 0, each failing for the expected reason
- [ ] An independent valid solution passes
- [ ] At least four distinct counts of passed checks across no-op, partial and full solutions
- [ ] A verifier-side fault leaves the attempt ungraded (no reward), not 0
- [ ] Gemini Neon passes 1, 2 or 3 of 8 completed attempts on the frozen task
- [ ] Every failed model attempt traces to a real mistake, not to a choice the instruction left open
- [ ] `solution/` and `tests/` are not visible to the agent
- [ ] Data license allows redistribution; large files use Git LFS or a pinned download

## Calibration result

| Run | Reward | Checks passed | Notes |
|---|---|---|---|
| Oracle | | | |
| No-op | | | |
| Gemini Neon (x/8) | | | |

## Evidence

<!-- Link the files in authoring/evidence/ -->
