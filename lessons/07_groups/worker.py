"""Lesson 07: several workers share one stream through a consumer group; one of them can "crash".

    python lessons/07_groups/worker.py --cluster mycluster --run RUN --name w1 --work 1.0
    python lessons/07_groups/worker.py --cluster mycluster --run RUN --name w2 --work 1.0 --crash-after 3
    python lessons/07_groups/worker.py --cluster mycluster --run RUN --name w3 --work 1.0 --reclaim

* Every message goes to ONE worker of the group (they split the work).
* --work SECONDS    pretend each message takes that long to process.
* --crash-after N   after reading its Nth message the worker dies BEFORE acknowledging it
                    (like a node failing). That message stays "pending".
* --reclaim         at start, take over messages that other workers read and never acknowledged
                    (those idle for at least --reclaim-idle seconds).
"""

import argparse
import os
import time

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lessons/, where _common.py lives
from _common import add_cluster_args, connect, streams

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
add_cluster_args(p)
p.add_argument("--run", required=True)
p.add_argument("--group", default="workers")
p.add_argument("--name", required=True, help="this worker's name (unique inside the group)")
p.add_argument("--work", type=float, default=1.0, help="seconds of 'work' per message")
p.add_argument("--crash-after", type=int, default=0, help="die after reading this many messages, without acknowledging the last")
p.add_argument("--reclaim", action="store_true", help="first take over messages left pending by dead workers")
p.add_argument("--reclaim-idle", type=float, default=10, help="only take messages idle at least this long (default 10 s)")
p.add_argument("--batch", type=int, default=1, help="messages taken per read (default 1: fair sharing when work is slow)")
p.add_argument("--max-wait", type=float, default=120)
args = p.parse_args()

consumer = streams.Consumer(connect(args), args.run, args.group, args.name)
done = 0


def process(msg, how=""):
    global done
    time.sleep(args.work)  # <- your real work here
    msg.ack()
    done += 1
    print(f"[{args.name}] {how}processed seq={msg.fields.get('seq')} ({msg.id}); total {done}", flush=True)


if args.reclaim:
    time.sleep(args.reclaim_idle)  # give the crashed worker's messages time to become "idle"
    stolen = consumer.reclaim(min_idle_s=args.reclaim_idle)
    print(f"[{args.name}] reclaimed {len(stolen)} pending message(s) from dead workers", flush=True)
    for m in stolen:
        process(m, "(reclaimed) ")

read = 0
for msg in consumer.messages(count=args.batch, max_wait_s=args.max_wait):
    read += 1
    if args.crash_after and read == args.crash_after:
        print(f"[{args.name}] CRASH: dying with {msg.id} read but not acknowledged", flush=True)
        os._exit(1)  # no cleanup, no ack: exactly what a failed node does
    process(msg)

print(f"[{args.name}] finished: {done} messages", flush=True)
