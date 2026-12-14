"""Lesson 06: a producer: pretends to be an instrument and sends one reading every --interval seconds.

    python lessons/06_live/producer.py --cluster mycluster --count 30 --interval 1

It prints the RUN NAME it uses; give the same name to consumer.py. A run name groups the two streams
of one experiment: <run>:data (the readings) and <run>:done (one message when the producer finishes).
Streams cannot be deleted on an S3M cluster, so every run gets a new name unless you pass --run.
"""

import argparse
import getpass
import math
import random
import time

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lessons/, where _common.py lives
from _common import add_cluster_args, connect, streams

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
add_cluster_args(p)
p.add_argument("--run", default=None, help="run name (default: a new one, live-<user>-<date>-<time>)")
p.add_argument("--count", type=int, default=30, help="how many readings to send")
p.add_argument("--interval", type=float, default=1.0, help="seconds between readings")
args = p.parse_args()

run = args.run or streams.new_run_name(f"live-{getpass.getuser()}")
r = connect(args)
producer = streams.Producer(r, run)
print(f"run name: {run}     <- use it in consumer.py:  --run {run}")

for i in range(args.count):
    value = 20 + 5 * math.sin(i / 5) + random.gauss(0, 0.5)  # a slow wave plus noise: a stand-in for real data
    msg_id = producer.send({"seq": i, "sensor": "temp-1", "value": f"{value:.3f}"})
    print(f"sent {msg_id}  seq={i}  value={value:.3f}", flush=True)
    time.sleep(args.interval)

producer.finish()
print(f"finished: {args.count} readings; the consumer will stop by itself")
