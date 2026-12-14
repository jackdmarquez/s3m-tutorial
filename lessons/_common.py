"""Shared by the lesson scripts: find the repo, pick the cluster, connect. Not a lesson itself."""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the repo root, so `s3m_client` imports

from s3m_client import api, conn, streams  # noqa: E402,F401


def add_cluster_args(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("which cluster")
    g.add_argument("--cluster", default=os.environ.get("STREAM_CLUSTER"),
                   help="cluster name; credentials are read from ~/.config/olcf/valkey-<name>.json "
                        "(default: $STREAM_CLUSTER)")
    g.add_argument("--creds", help="a credentials file, instead of --cluster")


def connect(args):
    """Connect with --creds, or with the file of --cluster / $STREAM_CLUSTER. Exits with advice if neither is given."""
    if args.creds:
        path = Path(args.creds).expanduser()
    elif args.cluster:
        path = api.creds_path(args.cluster)
    else:
        sys.exit("Say which cluster: --cluster NAME, or  export STREAM_CLUSTER=NAME  (the name you gave in lesson 04).")
    try:
        return conn.connect(path)
    except FileNotFoundError as exc:
        sys.exit(str(exc))
    except Exception as exc:  # redis errors name the host, never the password
        msg = f"could not connect: {type(exc).__name__}: {exc}"
        if "expired" in str(exc).lower():
            msg += "\n  The cluster's TLS certificate has expired (known issue). Run:  export REDIS_TLS_IGNORE_EXPIRY=1   (docs/04-troubleshooting.md)"
        sys.exit(msg)
