"""Lesson 05a: your first message, with the raw Redis commands (no helpers).

    python lessons/05_hello/send.py --cluster mycluster
    python lessons/05_hello/send.py --cluster mycluster --text "my second message"

A STREAM is a log that only grows: XADD appends an entry, XRANGE reads entries back, and
every entry keeps its place. Each entry has an ID ("<milliseconds>-<sequence>", made by the
server) and a set of field/value pairs.
"""

import argparse
import getpass
import socket
import time

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lessons/, where _common.py lives
from _common import add_cluster_args, connect

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
add_cluster_args(p)
p.add_argument("--stream", default=f"hello-{getpass.getuser()}:data", help="stream (key) name; default hello-<your user>:data")
p.add_argument("--text", default="hello from my laptop")
args = p.parse_args()

r = connect(args)

# XADD <stream> * field value ...     ("*" = let the server pick the ID)
entry_id = r.xadd(args.stream, {"text": args.text, "host": socket.gethostname(), "t_sent": f"{time.time():.3f}"})
print(f"XADD   {args.stream}  ->  new entry {entry_id.decode()}")

# XLEN <stream>
print(f"XLEN   {args.stream}  ->  {r.xlen(args.stream)} entries")

# XRANGE <stream> - +   (everything, oldest first). count= limits it.
print("XRANGE (the last 5):")
for eid, fields in r.xrevrange(args.stream, count=5)[::-1]:
    print("  ", eid.decode(), {k.decode(): v.decode() for k, v in fields.items()})
