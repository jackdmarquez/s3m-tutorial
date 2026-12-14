#!/bin/bash -l
# Runs inside the Odo job. Starts N consumer processes that share one consumer group, waits for them,
# and exits non-zero if any failed (so a failure is visible in the job's state, not hidden).
#
#   bash run_job.sh <run name> [workers=4]
#
# Why plain background processes and not `srun`: a job from the S3M API may have a single task, and
# `srun -n4` is then refused ("More processors requested than permitted").
set -u
RUN=${1:?usage: run_job.sh <run name> [workers]}
WORKERS=${2:-4}
cd "$(dirname "$0")"

# Python with `redis`: try the site's module; the redis wheels staged in ./wheels are added to PYTHONPATH
# (pure-Python wheels are zip files Python can import directly).
module load miniforge3 2>/dev/null || true
export PYTHONPATH="$PWD:$(ls -d "$PWD"/wheels/*.whl 2>/dev/null | tr '\n' ':')${PYTHONPATH:-}"
export HOME=${HOME:-/tmp}

echo "job ${SLURM_JOB_ID:-?} on $(hostname) as $(id -un); python $(python3 --version 2>&1); run=$RUN workers=$WORKERS"
python3 -c "import redis; print('redis-py', redis.__version__)" || { echo "no redis module: run scripts/get_wheels.sh and stage again"; exit 2; }

pids=()
for i in $(seq 1 "$WORKERS"); do
  python3 job_consumer.py --creds .valkey-creds.json --run "$RUN" --name "w$i-${SLURM_JOB_ID:-local}" --out "results-${SLURM_JOB_ID:-local}" &
  pids+=($!)
done
rc=0
for pid in "${pids[@]}"; do wait "$pid" || rc=$?; done
echo "all consumers ended, worst exit code $rc"
exit $rc
