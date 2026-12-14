"""Lesson 05b: wait for new messages (run this in a SECOND terminal, then run send.py in the first).

    python lessons/05_hello/read.py --cluster mycluster

XREAD with BLOCK waits until something newer than "$" (the end of the stream, right now) is added,
and returns it. Ctrl-C stops it.
"""

import argparse
import getpass

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lessons/, where _common.py lives
from _common import add_cluster_args, connect

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
add_cluster_args(p)
p.add_argument("--stream", default=f"hello-{getpass.getuser()}:data")
args = p.parse_args()

r = connect(args)
last = "$"  # "$" = only entries added after we start; after the first one we continue from its ID
print(f"waiting for new entries in {args.stream} (Ctrl-C to stop) ...")
try:
    while True:
        # XREAD BLOCK 5000 STREAMS <stream> <last-id>  -> waits up to 5 s, returns [] on timeout
        for _, entries in r.xread({args.stream: last}, block=5000) or []:
            for eid, fields in entries:
                last = eid.decode()
                print(last, {k.decode(): v.decode() for k, v in fields.items()}, flush=True)
except KeyboardInterrupt:
    print("\nstopped")
