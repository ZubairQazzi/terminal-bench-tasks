Our CI runs uv to lock a Python project that we deploy on Linux, macOS and Windows. On one project the lock command succeeds, then a fresh invocation of `uv lock --locked` says the lock needs updating. Nobody changed the project or its available packages between commands.

Please fix this so our existing valid committed locks and newly generated locks pass verification. A locked check must leave the committed file alone. We export the lock for deployment, so each supported platform and Python version still needs the same package selections. When we really change where a dependency applies, or require a version the lock does not contain, CI must require a normal refresh.

Some deployments switch dependencies at a Python patch release. Different platforms can pin different versions of one package, and two dependencies can share a wheel. We also roll back dependency updates in place. After an explicit refresh, syncing the same environment again should install exactly the versions selected for it.

If two deployment targets exchange version pins, CI must detect the change even when both versions already occur in the committed lock. Once refreshed, the export must select the new pin for each affected target and preserve the selections for the others.

We also lock two packages whose version cutoffs differ by deployment. Changing one cutoff must leave the other package's selections intact, and a refreshed lock must verify on the next CI run.
