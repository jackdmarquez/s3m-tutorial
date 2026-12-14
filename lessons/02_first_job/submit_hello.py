"""Lessons 2 and 3: submit a small "hello" job through S3M (IRI API v2) and follow it.

    python lessons/02_first_job/submit_hello.py --project abc123 --workdir /gpfs/.../me/s3m-tutorial                  # Odo (Open)

    # Moderate enclave (lesson 3), Lux first:
    python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --project abc123 --workdir /lustre/orion/.../s3m-tutorial
    python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --gpus 4 ...      # 4 GPUs, one task each; prints each task's GPU
    python lessons/02_first_job/submit_hello.py --enclave moderate --resource frontier --queue develop ...   # Frontier: you MUST pick the queue

Without --yes it only PRINTS the JobSpec it would send (a dry run). Submitting spends allocation of your project.
The job prints who it runs as, where, and its Slurm job id, sleeps 20 s, and ends.
Queues: `python -m s3m_client --enclave moderate job queues`.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from s3m_client import api, auth, iri  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--enclave", choices=("open", "moderate"), default="open")
p.add_argument("--resource", help="odo (default in open), frontier or lux (moderate)")
p.add_argument("--project", required=True, help="your project id (the Slurm account), e.g. abc123")
p.add_argument("--workdir", required=True, help="absolute path of the folder prepared by scripts/prepare_workdir.sh")
p.add_argument("--queue", help="batch (default; the only one on Odo and Lux) or, on Frontier, one of batch, extended, debug, develop. REQUIRED on Frontier: "
               "each has different limits (python -m s3m_client --enclave moderate job queues)")
p.add_argument("--gpus", type=int, default=1, help="Lux only: GPUs to ask for, 1-8 (default 1); with more than 1, one task per GPU and the job prints each task's GPU")
p.add_argument("--minutes", type=int, default=5, help="walltime limit (default 5)")
p.add_argument("--yes", action="store_true", help="really submit (spends allocation)")
p.add_argument("--wait", action="store_true", help="after submitting, poll until the job ends")
args = p.parse_args()

command = ("echo hello from S3M; date; hostname; echo user=$(id -un); id; pwd; echo SLURM_JOB_ID=$SLURM_JOB_ID; "
           "echo HOME=[$HOME]; sleep 20; echo done")
resource = args.resource or iri.RESOURCES[args.enclave][0]
extra = {}
if resource == "lux":
    if not 1 <= args.gpus <= 8:
        sys.exit("--gpus must be between 1 and 8")
    extra["gpus_per_process"] = 1  # Lux refuses a job with no GPU request; one GPU per task
    if args.gpus > 1:
        extra["process_count"] = args.gpus  # one task per GPU
        command = ("module load rocm 2>/dev/null; hostname; echo user=$(id -un); echo SLURM_JOB_ID=$SLURM_JOB_ID; "
                   "srun --gpu-bind=closest bash -c \"echo task \\$SLURM_PROCID cpus \\$(taskset -cp \\$\\$ | cut -d: -f2) ROCR_VISIBLE_DEVICES=\\$ROCR_VISIBLE_DEVICES\"; sleep 10; echo done")
        # no single quotes in the command: S3M wraps the arguments in single quotes when it builds the batch script
elif args.gpus != 1:
    sys.exit("--gpus is only for Lux")
try:
    qname, _, _ = iri.resolve_queue(resource, args.queue)
    spec = iri.build_jobspec(command, name="s3m-tutorial-hello", account=args.project, workdir=args.workdir, minutes=args.minutes,
                             resource=resource, queue=args.queue, **extra)
except ValueError as exc:
    sys.exit(f"ERROR: {exc}")

qos = spec["attributes"].get("custom_attributes", {}).get("qos")
print(f"enclave={args.enclave} resource={resource} queue={qname} (queue_name={spec['attributes']['queue_name']}"
      + (f", QOS {qos}" if qos else ", normal QOS") + f") project={args.project} walltime={args.minutes} min")
try:
    c = iri.IRIClient(args.enclave, resource)
    result = c.submit(spec, confirm=args.yes)
    if result.get("dry_run"):
        print("DRY RUN: nothing was sent. This is what --yes would POST:\n")
        print(json.dumps(result, indent=2))
        sys.exit(0)
    job_id = result["id"]
    print(f"submitted: {json.dumps(iri.summarize(result))}")
    print(f"output: {args.workdir}/out.{job_id} and err.{job_id} (read them on the cluster; there is no file API)")
    if args.wait:
        final = c.wait(job_id, poll=15, on_state=lambda s: print(f"  state: {s}", flush=True))
        print(json.dumps({k: final.get(k) for k in ("state", "exit_code", "message")}))
        sys.exit(0 if final.get("state") in ("completed", "completed?") else 1)
except (auth.TokenError, api.APIError, TimeoutError) as exc:
    sys.exit(f"ERROR: {exc}")
