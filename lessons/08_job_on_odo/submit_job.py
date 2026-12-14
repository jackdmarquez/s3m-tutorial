"""Lesson 8: submit the consumer job to Odo (Open enclave) through S3M (IRI API v2), and follow it.

    python lessons/08_job_on_odo/submit_job.py --project abc123 --workdir /gpfs/.../s3m-tutorial --run RUN
    python lessons/08_job_on_odo/submit_job.py ... --yes --wait       # really submit, then follow it

Without --yes it only PRINTS what it would send (a dry run). Submitting uses allocation of your project:
Odo gives out whole nodes, so a 10-minute job costs one node for up to 10 minutes.
Streaming is Open-enclave only: this lesson runs on Odo, never on Frontier or Lux (SCOPE.md).
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from s3m_client import api, auth, conn, iri  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--project", required=True, help="your project id, e.g. abc123 (the Slurm account)")
p.add_argument("--workdir", required=True, help="the folder stage.sh filled on Odo (absolute path)")
p.add_argument("--run", required=True, help="the run name your producer uses")
p.add_argument("--workers", type=int, default=4, help="consumer processes in the job (default 4)")
p.add_argument("--minutes", type=int, default=10, help="walltime limit (default 10)")
p.add_argument("--yes", action="store_true", help="really submit (spends allocation)")
p.add_argument("--wait", action="store_true", help="after submitting, poll the job until it ends")
args = p.parse_args()

for label, val in (("--workdir", args.workdir), ("--run", args.run)):
    if any(ch in val for ch in (" ", "\t", "'", '"')):
        sys.exit(f"ERROR: {label} must not contain spaces or quotes: {val!r}")

env = {}
if os.environ.get(conn.IGNORE_EXPIRY_ENV) == "1":
    env[conn.IGNORE_EXPIRY_ENV] = "1"
    print(f"note: forwarding {conn.IGNORE_EXPIRY_ENV}=1 to the Odo job (expired cluster TLS cert workaround)")

# No single quotes in the command: S3M wraps arguments in single quotes when it builds the batch script.
spec = iri.build_jobspec(f"cd {args.workdir} && bash run_job.sh {args.run} {args.workers}", name="s3m-tutorial-consumer",
                         account=args.project, workdir=args.workdir, minutes=args.minutes, environment=env)
try:
    c = iri.IRIClient("open", "odo")  # fixed: streaming consumers run in the Open enclave only
    result = c.submit(spec, confirm=args.yes)
    if result.get("dry_run"):
        print("DRY RUN: nothing was sent. This is what --yes would POST:\n")
        print(json.dumps(result, indent=2))
        sys.exit(0)
    job_id = result["id"]
    print(f"submitted: {json.dumps(iri.summarize(result))}")
    print(f"output will be in {args.workdir}/out.{job_id} and err.{job_id}, results in results-{job_id}/")
    if args.wait:
        final = c.wait(job_id, poll=20, on_state=lambda s: print(f"  state: {s}", flush=True))
        print(json.dumps({k: final.get(k) for k in ("state", "exit_code", "message")}))
        sys.exit(0 if final.get("state") in ("completed", "completed?") else 1)
except (auth.TokenError, api.APIError, TimeoutError) as exc:
    sys.exit(f"ERROR: {exc}")
