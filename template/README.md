<!-- Reviewer-facing. Never reaches the agent or the verifier. Delete the hints in angle brackets. -->

# <Task title>

<One paragraph: the scientific problem and what the agent must produce.>

## Data and pins

- Source: <database, accession, URL, version, license>
- Subset: <how it was made, and the command that reproduces it>
- Tools in the image: <name and version of each>
- Input digests: <sha256 of each input>

## What the agent sees

<instruction.md summary, the container layout and what the agent can run.>

## How it is graded

<What tests/test.sh does step by step, what earns 1 and what earns 0, and when the attempt is left ungraded.>

## Checks

| Check | What it verifies | Tolerance and why | Traced to |
|---|---|---|---|
| | | | |

## Reference and alternative solutions

<What solution/solve.sh does. What the independent valid solution does differently.>

## Wrong and partial solutions

| Configuration | What it does | Checks passed | Reward | Instruction sentence that rules it out |
|---|---|---|---|---|
| no-op | Does nothing | | 0 | |

## Verification and calibration

<Summary of authoring/evidence/: digest, oracle, no-op, controls, Gemini Neon x/8.>

## Reading a graded attempt

<Where the verifier writes reward.txt and per-check results, and how to see why an attempt failed.>
