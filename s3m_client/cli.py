"""Command line for S3M.   python -m s3m_client --help

    status                                           public status of every resource (no token)
    token   store | check                            one token per enclave (--enclave open|moderate)
    job     whoami | resources | queues | jobs | status | submit | cancel      Open (odo...) and Moderate (frontier, lux)
    cluster backends | list | status | creds | provision | extend | delete | tls     streaming: Open ONLY
    stream  ping | send | tail | info                                               streaming: Open ONLY

Changing commands (job submit/cancel, cluster provision/extend/delete) are dry runs until you add --yes.
Passwords and tokens are never printed.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import redis

from . import ENCLAVE, ENCLAVES, __version__, api, auth, conn, iri, status, streams


def show(obj) -> None:
    print(json.dumps(api.redact(obj), indent=2))


def _creds_for(args) -> Path:
    return Path(args.creds).expanduser() if args.creds else api.creds_path(args.cluster)


def _client(args) -> "api.StreamingAPI":
    return api.StreamingAPI(token_file=args.token_file)


# -- token -------------------------------------------------------------------------------------------
def cmd_token_store(args) -> int:
    if args.from_clipboard:
        raw = auth.read_clipboard()
        if not raw.strip():
            print("The clipboard is empty (or has no clipboard tool). Copy the token in myOLCF first, or run without --from-clipboard.")
            return 1
    else:
        raw = auth.prompt_token()
    path = auth.store_token(raw, args.token_file, args.enclave)
    del raw
    if args.from_clipboard:
        auth.clear_clipboard()
        print("clipboard cleared")
    print(f"stored in {path} (mode 600). Checking it ...")
    return cmd_token_check(args)


def token_report(info: dict, enclave: str = ENCLAVE) -> tuple[list[str], bool]:
    """Human-readable lines about a token's introspection record (the ``token`` object), and whether it is usable.

    The record holds no secret: user, project, permissions, enclave, planned expiry.
    """
    perms = info.get("permissions") or []
    lines = [
        f"user        {info.get('username')}",
        f"project     {info.get('project')}",
        f"enclave     {info.get('securityEnclave')}",
        f"permissions {', '.join(perms) or '(none)'}",
        f"description {info.get('description')}",
        f"expires     {info.get('plannedExpiration')}" + ("   (ONE-TIME token: it stops after one request!)" if info.get("oneTimeToken") else ""),
        "",
    ]
    ok = True
    if info.get("securityEnclave") == enclave:
        lines.append(f"OK       enclave: {enclave}")
    else:
        ok = False
        lines.append(f"PROBLEM  you asked for the {enclave} enclave but this token is for '{info.get('securityEnclave')}': one token per enclave")
    need = f"iri-frontend-{enclave}"  # the permission the job API (IRI) checks
    if need in perms:
        lines.append(f"OK       it has {need} (needed to run jobs through this client)")
    else:
        lines.append(f"NOTE     no '{need}' permission: you cannot run jobs with it (create a token that includes it)")
    if enclave == "open":
        if "data-streaming" in perms:
            lines.append("OK       it has the streaming permission (data-streaming)")
        else:
            lines.append("NOTE     no 'data-streaming' permission: fine for jobs; the streaming lessons need it")
    else:
        lines.append("NOTE     streaming is not part of this tutorial in the Moderate enclave (see SCOPE.md)")
    if info.get("oneTimeToken"):
        ok = False
        lines.append("PROBLEM  one-time token: create a new one without that option")
    return lines, ok


def cmd_token_check(args) -> int:
    try:
        info = api.StreamingAPI(token=auth.read_token(args.token_file, args.enclave)).whoami().get("token", {})
    except (auth.TokenError, api.APIError) as exc:
        print(f"FAILED: {exc}")
        return 1
    lines, ok = token_report(info, args.enclave)
    print("\n".join(lines))
    return 0 if ok else 1


# -- status ------------------------------------------------------------------------------------------
def cmd_status(args) -> int:
    lines = status.summary_lines(status.resources(), args.resource)
    print("\n".join(lines) if lines else f"no resource named {args.resource}")
    return 0 if lines else 1


# -- cluster -----------------------------------------------------------------------------------------
def cmd_cluster(args) -> int:
    a = args.action
    if a == "tls":
        if args.cluster or args.creds:
            host = urlsplit(json.loads(_creds_for(args).read_text())["url"]).hostname
        elif args.host:
            host = args.host
        else:
            print("give --cluster NAME, --creds FILE, or --host HOST")
            return 2
        state, detail = conn.tls_check(host)
        print(f"{host}: {state}: {detail}")
        if state == "expired":
            print(f"Known issue (docs/04-troubleshooting.md). Until OLCF renews the certificate, set {conn.IGNORE_EXPIRY_ENV}=1 "
                  "(skips ONLY the expiry date; chain and host name are still checked).")
        return 0 if state == "ok" else 2
    s = _client(args)
    if a == "backends":
        show(s.backends())
    elif a == "list":
        show(s.list_clusters())
    elif a == "status":
        show(s.cluster(args.name))
    elif a == "provision":
        r = s.provision(args.name, cpus=args.cpus, ram_gbs=args.ram, confirm=args.yes)
        if r.get("dry_run"):
            print("DRY RUN (nothing sent). Add --yes to create the cluster:")
            show(r)
            return 0
        p = api.save_credentials(args.name, r)
        saved = json.loads(p.read_text())
        u = urlsplit(saved["url"])
        print(f"cluster {args.name} requested. Credentials saved to {p} (mode 600).")
        print(f"  host {u.hostname}  port {u.port}  user {saved.get('username')}  (password not shown)")
        if args.wait:
            print("waiting for it to become healthy ...")
            info = s.wait_healthy(args.name)
            print(f"healthy. {json.dumps(api.redact({k: info.get(k) for k in ('healthStatus', 'resourceSettings')}))}")
        else:
            print(f"It may take a minute. Check:  python -m s3m_client cluster status {args.name}")
    elif a == "creds":
        p = api.save_credentials(args.name, s.cluster(args.name), overwrite=args.force)
        u = urlsplit(json.loads(p.read_text())["url"])
        print(f"credentials of {args.name} saved to {p} (mode 600): host {u.hostname}, port {u.port} (password not shown)")
    elif a == "extend":
        show(s.extend(args.name, confirm=args.yes))
    elif a == "delete":
        r = s.delete(args.name, confirm=args.yes)
        show(r)
        if not r.get("dry_run"):
            print(f"Deleted. The credentials file is still there; remove it yourself:  rm {api.creds_path(args.name)}")
    return 0


# -- job ---------------------------------------------------------------------------------------------
def cmd_job(args) -> int:
    a = args.action
    if a == "queues":
        if args.resource and args.resource not in iri.RESOURCES[args.enclave]:
            raise ValueError(f"in the {args.enclave} enclave the resources are {iri.RESOURCES[args.enclave]}, not {args.resource!r}")
        for res in ([args.resource] if args.resource else iri.RESOURCES[args.enclave]):
            print(f"{res}:")
            for q, (qname, extra, limits) in iri.QUEUES[res].items():
                print(f"  {q:<9} queue_name={qname:<9} {('custom_attributes=' + str(extra)) if extra else '':<34} {limits}")
        return 0
    c = iri.IRIClient(args.enclave, args.resource, token_file=args.token_file)
    if a == "whoami":
        show(c.whoami())
    elif a == "resources":
        show([{k: r.get(k) for k in ("id", "current_status")} for r in c.resources()])
    elif a == "jobs":
        show([iri.summarize(j) for j in c.jobs(limit=args.limit)])
    elif a == "status":
        show(iri.summarize(c.status(args.job_id)))
    elif a == "cancel":
        show(c.cancel(args.job_id, confirm=args.yes))
    elif a == "submit":
        spec = json.loads(Path(args.spec).read_text())
        if isinstance(spec, dict) and spec.get("dry_run") and isinstance(spec.get("job_spec"), dict):
            spec = spec["job_spec"]
        r = c.submit(spec, confirm=args.yes)
        if r.get("dry_run"):
            print("DRY RUN: nothing was sent. This is what --yes would POST:")
            show(r)
            return 0
        print(json.dumps(iri.summarize(r)))
        if args.wait:
            final = c.wait(r["id"], poll=args.poll, on_state=lambda s: print(f"  state: {s}", flush=True))
            show({k: final.get(k) for k in ("state", "exit_code", "message")})
            return 0 if final.get("state") in ("completed", "completed?") else 1
    return 0


# -- stream ------------------------------------------------------------------------------------------
def cmd_stream(args) -> int:
    a = args.action
    r = conn.connect(_creds_for(args), check=(a != "ping"))
    if a == "ping":
        t0 = time.perf_counter()
        r.ping()
        t1 = time.perf_counter()
        r.ping()
        t2 = time.perf_counter()
        print(f"PING ok: {1000 * (t1 - t0):.0f} ms with connection + TLS + login, {1000 * (t2 - t1):.0f} ms on the open connection")
    elif a == "send":
        fields = dict(kv.split("=", 1) for kv in args.fields)
        print(streams.Producer(r, args.run).send(fields))
    elif a == "info":
        print(json.dumps(streams.stream_info(r, args.run), indent=2))
    elif a == "tail":
        stream, _ = streams.keys(args.run)
        last = "0-0" if args.from_start else "$"
        shown = 0
        if not args.from_start:  # show the newest N first, then follow
            for mid, f in reversed(r.xrevrange(stream, count=args.count)):
                print(mid.decode(), {k.decode(): v.decode() for k, v in f.items()})
                last = mid.decode()
        while True:
            for _, entries in r.xread({stream: last}, count=100, block=5000 if args.follow else None) or []:
                for mid, f in entries:
                    last = mid.decode()
                    print(last, {k.decode(): v.decode() for k, v in f.items()}, flush=True)
                    shown += 1
            if not args.follow:
                break
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m s3m_client", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"s3m_client {__version__} (streaming enclave: {ENCLAVE})")
    p.add_argument("--token-file", help="token file (default ~/.config/olcf/s3m-<enclave>.token)")
    p.add_argument("--enclave", choices=ENCLAVES, default=ENCLAVE, help="for `token` and `job`: open (odo...) or moderate (frontier, lux). Streaming is always open")
    p.add_argument("--resource", default=None, help="for `job`: odo (default), defiant, wombat, quokka in open; frontier, lux in moderate")
    sub = p.add_subparsers(dest="group", required=True)
    st = sub.add_parser("status", help="public status of every resource (no token needed)")
    st.add_argument("resource", nargs="?")
    st.set_defaults(func=cmd_status)

    t = sub.add_parser("token", help="store and check your S3M token").add_subparsers(dest="action", required=True)
    ts = t.add_parser("store", help="save a token you copied from myOLCF (mode 600) and check it")
    ts.add_argument("--from-clipboard", action="store_true", help="read it from the clipboard, then clear the clipboard (otherwise: hidden prompt)")
    ts.set_defaults(func=cmd_token_store)
    t.add_parser("check", help="ask S3M what the token allows and when it expires").set_defaults(func=cmd_token_check)

    c = sub.add_parser("cluster", help="manage your Valkey clusters").add_subparsers(dest="action", required=True)
    c.add_parser("backends", help="kinds and sizes S3M offers")
    c.add_parser("list", help="your project's clusters")
    for name, helptext in (("status", "one cluster's health and time left"), ("provision", "create a cluster (dry run without --yes)"),
                           ("creds", "rebuild the credentials file of an existing cluster"),
                           ("extend", "restart its 7-day countdown"), ("delete", "delete it now")):
        sp = c.add_parser(name, help=helptext)
        sp.add_argument("name", help="cluster name: 2-21 chars, lowercase letters, digits, dashes")
        if name in ("provision", "extend", "delete"):
            sp.add_argument("--yes", action="store_true", help="really do it (otherwise a dry run)")
        if name == "creds":
            sp.add_argument("--force", action="store_true", help="overwrite an existing credentials file")
        if name == "provision":
            sp.add_argument("--cpus", type=int, default=1)
            sp.add_argument("--ram", type=int, default=1, help="GB of memory (default 1)")
            sp.add_argument("--wait", action="store_true", help="wait until the cluster is healthy")
    tl = c.add_parser("tls", help="is the cluster's TLS certificate valid? (no login)")
    tl.add_argument("--host", help="cluster host, if you have no credentials file yet")
    tl.add_argument("--cluster", help="cluster name (host taken from its credentials file)")
    tl.add_argument("--creds")
    for sp in c.choices.values():
        sp.set_defaults(func=cmd_cluster)

    jb = sub.add_parser("job", help="jobs on Open and Moderate systems (IRI API v2)").add_subparsers(dest="action", required=True)
    for name, helptext in (("whoami", "your account as S3M sees it"), ("resources", "status of this enclave's resources"),
                           ("jobs", "your recent jobs on --resource"), ("status", "one job"),
                           ("queues", "the queues you can ask for on this enclave's resources"), ("submit", "submit a JobSpec file (dry run without --yes)"), ("cancel", "cancel a job (dry run without --yes)")):
        sp = jb.add_parser(name, help=helptext)
        sp.add_argument("--resource", default=argparse.SUPPRESS, help="odo (default), defiant, wombat, quokka in open; frontier, lux in moderate")
        if name == "jobs":
            sp.add_argument("--limit", type=int, default=20)
        if name in ("status", "cancel"):
            sp.add_argument("job_id")
        if name == "submit":
            sp.add_argument("spec", help="JobSpec JSON file")
            sp.add_argument("--wait", action="store_true")
            sp.add_argument("--poll", type=float, default=15)
        if name in ("submit", "cancel"):
            sp.add_argument("--yes", action="store_true", help="really do it (spends allocation)")
        sp.set_defaults(func=cmd_job)

    s = sub.add_parser("stream", help="talk to a cluster: ping, send, tail, info").add_subparsers(dest="action", required=True)
    for name, helptext in (("ping", "connect, log in, PING, time it"), ("send", "send one message to <run>:data"),
                           ("tail", "print the last messages of <run>:data (--follow to keep watching)"),
                           ("info", "length, groups, consumers, pending")):
        sp = s.add_parser(name, help=helptext)
        sp.add_argument("--cluster", help="cluster name: credentials from ~/.config/olcf/valkey-<name>.json")
        sp.add_argument("--creds", help="credentials file (instead of --cluster)")
        if name != "ping":
            sp.add_argument("run", help="run name (keys <run>:data and <run>:done)")
        if name == "send":
            sp.add_argument("fields", nargs="+", metavar="key=value")
        if name == "tail":
            sp.add_argument("--follow", "-f", action="store_true")
            sp.add_argument("--from-start", action="store_true")
            sp.add_argument("--count", type=int, default=5, help="how many recent messages to show first")
        sp.set_defaults(func=cmd_stream)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.group in ("cluster", "stream") and args.enclave != ENCLAVE:
        print("streaming is Open-enclave only in this tutorial (SCOPE.md): drop --enclave")
        return 2
    if args.group == "cluster" and args.action not in ("backends", "list", "tls") and not getattr(args, "name", None):
        print("cluster name needed")
        return 2
    if args.group == "stream" and not (args.cluster or args.creds):
        print("give --cluster NAME (or --creds FILE)")
        return 2
    try:
        return args.func(args)
    except (auth.TokenError, api.APIError, FileNotFoundError, FileExistsError, ValueError, TimeoutError) as exc:
        print(f"ERROR: {exc}")
        return 1
    except redis.RedisError as exc:  # redis-py messages name the host, never the password
        print(f"ERROR: {type(exc).__name__}: {exc}")
        if "expired" in str(exc).lower():
            print(f"  -> the cluster's TLS certificate expired; see docs/04-troubleshooting.md (REDIS_TLS_IGNORE_EXPIRY=1)")
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
