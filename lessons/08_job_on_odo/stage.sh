#!/usr/bin/env bash
# Copy what the job needs to the cluster, in ONE ssh connection (one password prompt).
#
#   export ODO_LOGIN=<your user>@login1.odo.olcf.ornl.gov
#   export ODO_SHARED_ROOT=/gpfs/wolf2/olcf/<project>/proj-shared      # a folder your project group can reach
#   export ODO_WORKDIR=$ODO_SHARED_ROOT/<your user>/s3m-tutorial    # must be inside ODO_SHARED_ROOT
#   lessons/08_job_on_odo/stage.sh <cluster name>
#
# What it copies into ODO_WORKDIR:  s3m_client/ (3 small files), job_consumer.py, run_job.sh, wheels/*.whl,
# and your cluster credentials as .valkey-creds.json with mode 640.
#
# Why the permissions: the job does NOT run as you but as <project>_auser, a shared account of your project.
# It reaches your files through the PROJECT GROUP, so every folder from the shared root down to the workdir needs
# group read+execute+write (g+rwx) and the files group read (g+r). That is what this script sets.
# The credentials file therefore holds your cluster password readable by your project's group: delete it
# when you are done (lesson 09). Do not put the password in the job's environment: S3M stores job
# environments in the job record, which others can see.
set -euo pipefail
CLUSTER=${1:?usage: stage.sh <cluster name>}
: "${ODO_LOGIN:?set ODO_LOGIN (see the top of this script)}" "${ODO_SHARED_ROOT:?set ODO_SHARED_ROOT}" "${ODO_WORKDIR:?set ODO_WORKDIR}"
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
CREDS="${S3M_CONFIG_DIR:-$HOME/.config/olcf}/valkey-$CLUSTER.json"
[ -r "$CREDS" ] || { echo "no credentials at $CREDS (lesson 04 creates them)" >&2; exit 1; }
case "$ODO_WORKDIR/" in "$ODO_SHARED_ROOT"/*) ;; *) echo "ODO_WORKDIR must be inside ODO_SHARED_ROOT" >&2; exit 1 ;; esac
ls "$ROOT"/wheels/*.whl >/dev/null 2>&1 || { echo "no wheels yet: run scripts/get_wheels.sh first" >&2; exit 1; }

# Every directory from ODO_SHARED_ROOT down to ODO_WORKDIR needs g+rwx.
CHAIN=$(python3 - "$ODO_WORKDIR" "$ODO_SHARED_ROOT" <<'PY'
import sys
w = sys.argv[1].rstrip("/").split("/"); r = sys.argv[2].rstrip("/").split("/")
print(" ".join("/".join(w[:i]) for i in range(len(r) + 1, len(w) + 1)))
PY
)
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/s3m_client" "$STAGE/wheels"
cp "$ROOT"/s3m_client/{__init__,conn,streams}.py "$STAGE/s3m_client/"
cp "$HERE"/job_consumer.py "$HERE"/run_job.sh "$STAGE/"
cp "$ROOT"/wheels/*.whl "$STAGE/wheels/"
(umask 027; cp "$CREDS" "$STAGE/.valkey-creds.json")

echo "== copying to $ODO_LOGIN:$ODO_WORKDIR"
# What runs on Odo. It only changes permissions of what YOU own: a folder or file created by someone else (for example by an
# earlier job, which runs as <project>_auser) cannot be chmod-ed by you ("Operation not permitted"); that is reported, not fatal.
REMOTE="set -e; mkdir -p '$ODO_WORKDIR'
[ -w '$ODO_WORKDIR' ] || { echo 'ERROR: you cannot write in $ODO_WORKDIR (it belongs to someone else). Use another ODO_WORKDIR, or ask its owner to open it to your group.' >&2; exit 1; }
tar xf - -C '$ODO_WORKDIR'
find '$ODO_WORKDIR' -user \"\$(id -un)\" -exec chmod g+rX {} +
chmod 640 '$ODO_WORKDIR/.valkey-creds.json'
for d in $CHAIN; do
  if [ -O \"\$d\" ]; then chmod g+rwx \"\$d\"
  else echo \"note: \$d is owned by \$(ls -ld \"\$d\" | awk '{print \$3}'), not by you: its permissions are left as they are\"; fi
done
ls -la '$ODO_WORKDIR'"
# The folders are opened to the group AFTER unpacking, and the archive has no entry for '.' itself (ls -A lists the names):
# an archive entry for '.' would reset the workdir's permissions, and the job, which runs as <project>_auser, could not write its output there.
(cd "$STAGE" && COPYFILE_DISABLE=1 tar cf - $(ls -A)) | ssh "$ODO_LOGIN" "$REMOTE"
echo "== done. Next: python lessons/08_job_on_odo/submit_job.py --help"
