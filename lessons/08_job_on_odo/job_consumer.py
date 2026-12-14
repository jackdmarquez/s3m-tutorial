"""Lesson 08: the consumer that runs INSIDE the Odo job (one process; run_job.sh starts several).

It is lesson 07's worker with real output: one JSON line per message in results-<jobid>/<name>.jsonl,
with the delay between "sent" (on your laptop) and "processed" (on the compute node).

It only needs s3m_client/conn.py and streams.py, which are copied next to it, plus the `redis`
package (provided as a wheel, see scripts/get_wheels.sh).
"""

import argparse
import json
import os
import socket
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # the staged copy of s3m_client/ sits next to this file
sys.path.insert(0, str(HERE.parent.parent))  # ... or, in the repo, two levels up

from s3m_client import conn, streams  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--creds", required=True, help="credentials file (staged next to this script)")
p.add_argument("--run", required=True, help="run name the producer uses")
p.add_argument("--group", default="odo-job")
p.add_argument("--name", default=None, help="consumer name (default <host>-<jobid>-<n>)")
p.add_argument("--out", default=None, help="results folder (default results-<jobid>)")
p.add_argument("--batch", type=int, default=1, help="messages per read (default 1: workers share fairly)")
p.add_argument("--max-wait", type=float, default=600, help="give up after this many seconds without messages (default 600)")
args = p.parse_args()

job_id = os.environ.get("SLURM_JOB_ID", "local")
name = args.name or f"{socket.gethostname()}-{job_id}"
out_dir = Path(args.out or f"results-{job_id}")
out_dir.mkdir(parents=True, exist_ok=True)

consumer = streams.Consumer(conn.connect(args.creds), args.run, args.group, name)
print(f"[{name}] connected to {conn.describe(json.loads(Path(args.creds).read_text())['url'])}, reading {consumer.stream}", flush=True)

values = []
t0 = time.time()
with (out_dir / f"{name}.jsonl").open("a") as log:
    for msg in consumer.messages(count=args.batch, max_wait_s=args.max_wait):
        value = float(msg.fields["value"])  # <- the "work"
        values.append(value)
        log.write(json.dumps({"id": msg.id, "seq": int(msg.fields["seq"]), "value": value,
                              "delay_s": round(msg.age_s, 3), "consumer": name}) + "\n")
        log.flush()
        msg.ack()  # only after the result is written

mean = f", mean {statistics.fmean(values):.3f}" if values else ""
print(f"[{name}] processed {len(values)} messages in {time.time() - t0:.0f} s{mean}", flush=True)
# A worker that got no messages is fine if the producer finished (the others took them all).
# Exit 3 means we gave up waiting and the producer never said it was done: wrong run name, or no producer.
sys.exit(0 if consumer.is_done() else 3)
