#!/usr/bin/env sh
set -eu
cd /workspace
git apply --whitespace=nowarn /solution/reference.patch
