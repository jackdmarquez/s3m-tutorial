"""``python -m s3m_mcp`` starts the server; ``--print-config`` prints ready-to-paste client settings."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def print_config(cert_workaround: bool) -> None:
    env = {"PYTHONPATH": str(ROOT)}
    if cert_workaround:
        env["REDIS_TLS_IGNORE_EXPIRY"] = "1"  # the clusters' certificate expired on 2026-10-07; skips ONLY the expiry date
    entry = {"command": sys.executable, "args": ["-m", "s3m_mcp"], "env": env}
    cmd = ["claude", "mcp", "add", "s3m-tutorial"]
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += ["--", sys.executable, "-m", "s3m_mcp"]
    print("== Claude Code: run this once in a terminal ==\n" + shlex.join(cmd))
    print("\n== Antigravity (and any client that reads an mcpServers JSON): add this entry ==")
    print(json.dumps({"mcpServers": {"s3m-tutorial": entry}}, indent=2))
    print("\nNo token appears here: the server reads your token files itself (~/.config/olcf/s3m-<enclave>.token).")


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m s3m_mcp", description=__doc__)
    p.add_argument("--print-config", action="store_true", help="print the client settings for this clone and exit")
    p.add_argument("--no-cert-workaround", action="store_true", help="with --print-config: leave REDIS_TLS_IGNORE_EXPIRY out")
    args = p.parse_args()
    if args.print_config:
        print_config(not args.no_cert_workaround)
        return
    try:
        from .server import mcp
    except ImportError as exc:
        sys.exit(f"{exc}\nThe MCP server needs Python 3.10+ and:  pip install -r requirements-mcp.txt")
    mcp.run(show_banner=False)


if __name__ == "__main__":
    main()
