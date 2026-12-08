#!/usr/bin/env bash
# Verifier entry point. Harbor copies tests/ to /tests and runs this script.
# Score 0 for an invalid answer. If the verifier's own tools or fixtures are
# broken, exit non-zero WITHOUT writing a reward so the attempt is ungraded.
set -euo pipefail

LOG_DIR=/logs/verifier
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR/reward.txt"

# 1. Check grader fixtures against their recorded digests (infrastructure check).
# sha256sum -c /tests/fixtures.sha256 || { echo "fixture check failed" >&2; exit 2; }

# 2. Run the checks. Write per-check results to $LOG_DIR/checks.json.
# python3 /tests/grade.py --out "$LOG_DIR/checks.json"

# 3. Write the reward last, in one step.
# reward=$(python3 -c 'import json;print(json.load(open("/logs/verifier/checks.json"))["reward"])')
reward=0
echo "$reward" > "$LOG_DIR/reward.txt.partial"
mv "$LOG_DIR/reward.txt.partial" "$LOG_DIR/reward.txt"
