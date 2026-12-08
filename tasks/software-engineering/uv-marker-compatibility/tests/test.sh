#!/bin/bash
# The collected source archive is the only solver artifact. Build from a new path
# so Cargo tracks the submitted sources independently of its image-build cache.
set -euo pipefail
umask 022
logs=/logs/verifier
install -d -m 0700 "$logs"
rm -f -- "$logs/reward.txt" "$logs/reward.ready" "$logs/checks.json" "$logs/infrastructure-error.json"
chmod 0700 "$logs" /tests /opt/orion-grader
infra() {
    printf '%s\n' "$1" >&2
    python3 -I -B -c 'import json,sys; print(json.dumps({"error":sys.argv[1]}))' "$1" > "$logs/infrastructure-error.json"
    exit 2
}
archive=/run/orion-transfer/workspace.tar
if [[ ! -s "$archive" ]]; then
    infra 'The separate verifier did not receive the collected workspace archive.'
fi
receipt=/run/orion-transfer/workspace.sha256
if [[ ! -f "$receipt" ]]; then
    infra 'The separate verifier did not receive the trusted workspace checksum.'
fi
IFS= read -r expected < "$receipt" || infra 'The trusted workspace checksum is unreadable.'
actual=$(/usr/bin/sha256sum "$archive") || infra 'Cannot read the collected workspace.'
if [[ "$expected" != "${actual%% *}  workspace.tar" ]]; then
    infra 'The collected workspace differs from its trusted checksum.'
fi
submission=$(mktemp -d /home/maintainer/uv-submission-XXXXXX)
chown maintainer:maintainer "$submission"
reason=()
if setpriv --reuid=maintainer --regid=maintainer --clear-groups -- python3 -I -B /usr/local/lib/orion-restore-workspace.py "$submission" < "$archive" 2>"$logs/restore.stderr"; then
    :
else
    code=$?
    cat "$logs/restore.stderr" >&2
    if [[ "$code" != 3 ]]; then
        infra 'The separate verifier could not restore the collected workspace.'
    fi
    reason=(--invalid-workspace "Submitted tree contains an unsupported entry; see restore.stderr")
fi
cd /
exec python3 -I -B -c 'import sys; sys.path.insert(0, "/opt/orion-grader"); from grade import main; raise SystemExit(main())' \
    --checkout "$submission" --evidence "$logs" "${reason[@]}"
