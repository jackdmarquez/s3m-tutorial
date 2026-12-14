#!/usr/bin/env bash
# Create a working directory on a cluster that the job's account (<project>_auser) can use, in ONE ssh connection.
#
#   scripts/prepare_workdir.sh <login> <shared_root> <workdir>
#   scripts/prepare_workdir.sh me@login1.odo.olcf.ornl.gov  /gpfs/wolf2/olcf/abc123/proj-shared  /gpfs/wolf2/olcf/abc123/proj-shared/me/s3m-tutorial
#   scripts/prepare_workdir.sh me@frontier.olcf.ornl.gov    /lustre/orion/abc123/proj-shared     /lustre/orion/abc123/proj-shared/me/s3m-tutorial
#
# Why: S3M jobs do NOT run as you but as <project>_auser, a shared account of your project. It reaches your files
# through the PROJECT GROUP, so every folder from <shared_root> down to <workdir> needs group read+write+execute (g+rwx).
# One ssh connection means one password (Odo) or one RSA passcode (Frontier: a tokencode works only once).
# Lux mounts Orion: prepare its workdir through a Frontier login node.
set -euo pipefail
LOGIN=${1:?usage: prepare_workdir.sh <login> <shared_root> <workdir>}; ROOT=${2:?shared_root}; DIR=${3:?workdir}
case "$DIR/" in "${ROOT%/}"/*) ;; *) echo "workdir must be inside the shared root" >&2; exit 1 ;; esac
CHAIN=$(python3 - "$DIR" "$ROOT" <<'PY'
import sys
w = sys.argv[1].rstrip("/").split("/"); r = sys.argv[2].rstrip("/").split("/")
print(" ".join("/".join(w[:i]) for i in range(len(r) + 1, len(w) + 1)))
PY
)
ssh "$LOGIN" "set -e; mkdir -p '$DIR'; chmod g+rwx $CHAIN; ls -ld $CHAIN"
echo "ready: $DIR (group-writable)"
