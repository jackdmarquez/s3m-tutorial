"""Lesson 06: a consumer: processes readings while they arrive and stops when the producer is finished.

    python lessons/06_live/consumer.py --cluster mycluster --run <run name printed by producer.py>

Start it BEFORE, DURING or AFTER the producer: the group starts at the beginning of the stream,
so nothing sent earlier is missed. For every message it prints the delay since it was sent and a running mean.
"""

import argparse
import socket

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lessons/, where _common.py lives
from _common import add_cluster_args, connect, streams

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
add_cluster_args(p)
p.add_argument("--run", required=True, help="the run name the producer printed")
p.add_argument("--group", default="live", help="consumer group name (default: live)")
p.add_argument("--max-wait", type=float, default=300, help="stop after this many seconds without messages (default 300)")
args = p.parse_args()

r = connect(args)
consumer = streams.Consumer(r, args.run, args.group, f"{socket.gethostname()}-main")
print(f"reading {consumer.stream} as {consumer.consumer} of group '{args.group}' ... (Ctrl-C to stop)")

n, total = 0, 0.0
try:
    for msg in consumer.messages(max_wait_s=args.max_wait):
        value = float(msg.fields["value"])  # <- the "work": replace this with your own processing
        n, total = n + 1, total + value
        print(f"{msg.id}  seq={msg.fields['seq']:>3}  value={value:7.3f}  mean so far={total / n:7.3f}  delay={msg.age_s:5.2f} s")
        msg.ack()  # tell the server this message is done, only AFTER the work
except KeyboardInterrupt:
    print()
print(f"processed {n} messages" + (f", mean {total / n:.3f}" if n else ""))
