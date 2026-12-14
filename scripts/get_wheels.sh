#!/usr/bin/env bash
# Download the pure-Python wheels the job needs (the redis client and its one dependency) into ./wheels.
# Compute nodes may have no `pip` access, so lesson 08 ships these wheels with the job and Python imports them directly.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p wheels
python3 -m pip download --no-deps --only-binary=:all: --dest wheels redis==7.0.1 async_timeout==5.0.1
ls -l wheels
