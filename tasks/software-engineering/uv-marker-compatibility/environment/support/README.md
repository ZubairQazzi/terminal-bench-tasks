# CI reproduction

The examples include their local wheels and committed lockfiles. `telemetry-rollout` shows the CI failure. `telemetry-base` is a smaller rollout that already verifies successfully. Both use the same console package.

To reproduce the write, check and export in separate processes, first copy a project to a writable directory.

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

To check the supplied committed lock, copy `committed.lock` back to `uv.lock` in that temporary directory and repeat the locked command. The working rollout can be exercised using a fresh copy of `/support/telemetry-base`.

The editable uv checkout is in `/workspace`. Build product changes there with `cargo build --locked --offline -p uv --bin uv`, then repeat the commands with `uvbin=/opt/uv-target/debug/uv`.
