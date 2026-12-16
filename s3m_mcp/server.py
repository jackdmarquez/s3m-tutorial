"""The tutorial's S3M operations as MCP tools. One tool per thing the lessons teach, nothing more.

Scope (see SCOPE.md): status and tokens, jobs in Open (Odo) and Moderate (Lux, Frontier), and streaming in the OPEN enclave only.
Not here, on purpose: storing tokens, ssh, file transfer, anything the tutorial does not teach.

Rules built in
  * Tools that change something (submit, cancel, create/extend/delete a cluster, send a message) are PREVIEWS until the caller
    passes ``confirm=True``. The agent must show the preview to the user first.
  * No tool returns a token or a cluster password; answers go through ``api.redact``. Tokens and credentials stay in their files.
  * Streaming tools read only the credentials file of a cluster you name (``~/.config/olcf/valkey-<name>.json``).
  * A job runs ONE node, at most ``MAX_MINUTES``; a cluster at most ``MAX_CPUS`` CPUs and ``MAX_RAM_GB`` GB.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

import redis
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

from s3m_client import api, auth, conn, iri, status, streams
from s3m_client.cli import token_report

MAX_MINUTES = 120
MAX_CPUS = 4
MAX_RAM_GB = 16

Enclave = Annotated[Literal["open", "moderate"], Field(description="open = Odo (and Defiant, Wombat, Quokka); moderate = Lux and Frontier")]
Resource = Annotated[str | None, Field(description="odo (default), defiant, wombat, quokka in open; lux (default) or frontier in moderate")]
ClusterName = Annotated[str, Field(description="your cluster name: 2-21 characters, lowercase letters, digits, dashes")]
Confirm = Annotated[bool, Field(description="False (default) only previews. True does it for real, so show the preview to the user first")]

mcp = FastMCP(
    "s3m-tutorial",
    instructions=(
        "Tools for the S3M tutorial: public status, token check, jobs on Odo, Lux and Frontier, and streaming clusters (Open only). "
        "Anything that changes something returns a PREVIEW until confirm=True: show the preview to the user, say what it costs "
        "(jobs spend allocation) and call again with confirm=True only after they agree. "
        "Frontier has four queues and no default: ask the user which one. Lux needs a GPU request (gpus=1..8). "
        "Never ask for or print a token or a cluster password: the tools read their files themselves. "
        "Streaming exists only in the Open enclave. Output of a job is on the cluster (out.<jobid>, err.<jobid>): there is no file tool."
    ),
)

READ = {"readOnlyHint": True, "openWorldHint": True}
WRITE = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True}
DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True}


def _guard(fn):
    """Turn the client's own errors into messages the agent can show, without a traceback."""
    import functools

    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except ToolError:
            raise
        except (auth.TokenError, api.APIError, ValueError, FileExistsError, FileNotFoundError, TimeoutError) as exc:
            raise ToolError(api.redact_text(str(exc))) from None
        except redis.RedisError as exc:
            raise ToolError(api.redact_text(f"{type(exc).__name__}: {exc}")) from None
        except OSError as exc:
            raise ToolError(api.redact_text(f"{type(exc).__name__}: {exc}")) from None

    return wrapper


def _tool(annotations):
    def deco(fn):
        return mcp.tool(_guard(fn), annotations=annotations)
    return deco


def _resource(enclave: str, resource: str | None) -> str:
    default = {"open": "odo", "moderate": "lux"}[enclave]
    res = resource or default
    if res not in iri.RESOURCES[enclave]:
        raise ValueError(f"in the {enclave} enclave the resources are {', '.join(iri.RESOURCES[enclave])}, not {res!r}")
    return res


def _iri(enclave: str, resource: str | None) -> iri.IRIClient:
    return iri.IRIClient(enclave, _resource(enclave, resource))


def _creds(cluster: str):
    p = api.creds_path(cluster)
    if not p.exists():
        raise ValueError(f"no credentials file for cluster {cluster!r}: create it with cluster_provision, or rebuild it with cluster_creds")
    return p


# -- status and tokens --------------------------------------------------------------------------------
@_tool(READ)
def get_status(resource: Annotated[str | None, Field(description="one resource, e.g. odo, lux, frontier; omit for all")] = None) -> dict:
    """Public status of every S3M resource and any scheduled downtime. No token needed. Check it before a session."""
    lines = status.summary_lines(status.resources(), resource)
    if not lines:
        raise ValueError(f"no resource named {resource!r}")
    return {"resources": lines}


@_tool(READ)
def token_check(enclave: Enclave = "open") -> dict:
    """What your token of this enclave allows and when it expires. Shows no secret."""
    info = api.StreamingAPI(token=auth.read_token(None, enclave)).whoami().get("token", {})
    lines, ok = token_report(info, enclave)
    return {"ok": ok, "report": [x for x in lines if x]}


# -- jobs ---------------------------------------------------------------------------------------------
@_tool(READ)
def job_queues(enclave: Enclave = "open", resource: Resource = None) -> dict:
    """The queues you can ask for and their limits. Odo and Lux have only batch; Frontier has batch, extended, debug, develop. No token needed."""
    resources = [_resource(enclave, resource)] if resource else list(iri.RESOURCES[enclave])
    return {res: {q: {"queue_name": qn, "custom_attributes": extra, "limits": limits} for q, (qn, extra, limits) in iri.QUEUES[res].items()}
            for res in resources}


@_tool(READ)
def job_whoami(enclave: Enclave = "open") -> dict:
    """Your account as S3M sees it. Jobs run as <project>_auser, not as you."""
    return api.redact(_iri(enclave, None).whoami())


@_tool(READ)
def job_resources(enclave: Enclave = "open") -> list[dict]:
    """Status of this enclave's resources as the job API reports it."""
    return [{k: r.get(k) for k in ("id", "current_status")} for r in _iri(enclave, None).resources()]


@_tool(READ)
def job_list(enclave: Enclave = "open", resource: Resource = None, limit: Annotated[int, Field(ge=1, le=100)] = 20) -> list[dict]:
    """Your recent jobs on one resource (only jobs Slurm still holds): id, state, exit code, elapsed seconds."""
    return [iri.summarize(j) for j in _iri(enclave, resource).jobs(limit=limit)]


@_tool(READ)
def job_status(job_id: str, enclave: Enclave = "open", resource: Resource = None) -> dict:
    """One job: state (queued, running, completed, failed, canceled), Slurm state, exit code, node, elapsed seconds.
    Exit code 127 within seconds = the script was not found in the workdir. 'failed' with no exit code in 1-2 s = the workdir is not group-writable."""
    return iri.summarize(_iri(enclave, resource).status(job_id))


@_tool(WRITE)
def job_submit(
    command: Annotated[str, Field(description="a shell command line run with bash -lc; no single quotes (S3M wraps it in single quotes)")],
    project: Annotated[str, Field(description="your project id (the Slurm account), e.g. abc123")],
    workdir: Annotated[str, Field(description="absolute path of a folder the project group can write (output goes to out.<jobid> and err.<jobid> there)")],
    enclave: Enclave = "open",
    resource: Resource = None,
    queue: Annotated[str | None, Field(description="batch, or on Frontier one of batch, extended, debug, develop (required there)")] = None,
    minutes: Annotated[int, Field(ge=1, le=MAX_MINUTES, description="walltime limit")] = 5,
    gpus: Annotated[int, Field(ge=1, le=8, description="Lux only: GPUs, one task per GPU")] = 1,
    name: Annotated[str, Field(description="job name")] = "s3m-tutorial-job",
    confirm: Confirm = False,
) -> dict:
    """Submit one job of ONE node through the IRI API. SPENDS ALLOCATION: without confirm=True it only returns the JobSpec that would be sent.
    Lux needs a GPU request (gpus). Never retried, so a flaky network cannot submit twice."""
    if "'" in command:
        raise ValueError("the command must not contain single quotes: S3M wraps the arguments in single quotes when it builds the batch script")
    if not workdir.startswith("/"):
        raise ValueError("workdir must be an absolute path")
    if any(ch in project for ch in " /'\""):
        raise ValueError("project looks wrong: it is the project id, like abc123")
    res = _resource(enclave, resource)
    extra: dict = {}
    if res == "lux":
        extra["gpus_per_process"] = 1  # Lux refuses a job with no GPU request; one GPU per task
        if gpus > 1:
            extra["process_count"] = gpus
    elif gpus != 1:
        raise ValueError("gpus is only for Lux")
    spec = iri.build_jobspec(command, name=name, account=project, workdir=workdir, minutes=minutes, resource=res, queue=queue, **extra)
    qname, _, _ = iri.resolve_queue(res, queue)
    result = _iri(enclave, res).submit(spec, confirm=confirm)
    if result.get("dry_run"):
        return {"dry_run": True, "note": "nothing was sent; call again with confirm=True to submit (this spends allocation)",
                "resource": res, "queue": qname, "walltime_minutes": minutes, "request": result}
    return {"submitted": iri.summarize(result),
            "output": f"{workdir}/out.{result.get('id')} and err.{result.get('id')} on the cluster (there is no file API)"}


@_tool(DESTRUCTIVE)
def job_cancel(job_id: str, enclave: Enclave = "open", resource: Resource = None, confirm: Confirm = False) -> dict:
    """Cancel a job. Without confirm=True it only previews."""
    return _iri(enclave, resource).cancel(job_id, confirm=confirm)


# -- clusters (Open only) ----------------------------------------------------------------------------
@_tool(READ)
def cluster_backends() -> dict:
    """The kinds and sizes of streaming cluster S3M offers (Open enclave)."""
    return api.redact(api.StreamingAPI(token=auth.read_token(None, "open")).backends())


@_tool(READ)
def cluster_list() -> dict:
    """Your project's streaming clusters (Open enclave)."""
    return api.redact(api.StreamingAPI(token=auth.read_token(None, "open")).list_clusters())


@_tool(READ)
def cluster_status(name: ClusterName) -> dict:
    """One cluster's health and time left. The password is hidden."""
    return api.redact(api.StreamingAPI(token=auth.read_token(None, "open")).cluster(name))


@_tool(READ)
def cluster_tls(
    cluster: Annotated[str | None, Field(description="cluster name (its host is read from your credentials file)")] = None,
    host: Annotated[str | None, Field(description="a cluster host, if you have no credentials file yet")] = None,
) -> dict:
    """Is the cluster's TLS certificate valid? No login. The certificate expired on 2026-10-07: while it is expired, clients need REDIS_TLS_IGNORE_EXPIRY=1 (skips only the expiry date)."""
    from urllib.parse import urlsplit

    if cluster:
        host = urlsplit(json.loads(_creds(cluster).read_text())["url"]).hostname
    if not host:
        raise ValueError("give cluster or host")
    state, detail = conn.tls_check(host)
    return {"host": host, "state": state, "detail": detail}


@_tool(WRITE)
def cluster_provision(
    name: ClusterName,
    cpus: Annotated[int, Field(ge=1, le=MAX_CPUS)] = 1,
    ram_gbs: Annotated[int, Field(ge=1, le=MAX_RAM_GB)] = 1,
    confirm: Confirm = False,
) -> dict:
    """Create a Valkey cluster (it lives 7 days unless extended). Without confirm=True only previews. The credentials go to a file (mode 600); the password is never shown."""
    s = api.StreamingAPI(token=auth.read_token(None, "open"))
    r = s.provision(name, cpus=cpus, ram_gbs=ram_gbs, confirm=confirm)
    if r.get("dry_run"):
        return {"dry_run": True, "note": "nothing was sent; call again with confirm=True to create it", "request": r}
    p = api.save_credentials(name, r)
    return {"created": name, "credentials_file": str(p), "note": "the password is only in that file. It may take a minute: check cluster_status until healthy"}


@_tool(WRITE)
def cluster_creds(name: ClusterName, overwrite: Annotated[bool, Field(description="replace an existing credentials file")] = False,
                  confirm: Confirm = False) -> dict:
    """Rebuild the credentials file of an existing cluster from its status (if you lost it). Writes a local file (mode 600); the password is never shown."""
    path = api.creds_path(name)
    if not confirm:
        return {"dry_run": True, "would_write": str(path), "overwrite": overwrite, "exists": path.exists()}
    s = api.StreamingAPI(token=auth.read_token(None, "open"))
    p = api.save_credentials(name, s.cluster(name), overwrite=overwrite)
    return {"saved": str(p)}


@_tool(WRITE)
def cluster_extend(name: ClusterName, confirm: Confirm = False) -> dict:
    """Restart the cluster's 7-day countdown. Without confirm=True only previews."""
    return api.redact(api.StreamingAPI(token=auth.read_token(None, "open")).extend(name, confirm=confirm))


@_tool(DESTRUCTIVE)
def cluster_delete(name: ClusterName, confirm: Confirm = False) -> dict:
    """Delete the cluster and everything in it, now. Cannot be undone. Without confirm=True only previews. The local credentials file stays: the user removes it."""
    return api.redact(api.StreamingAPI(token=auth.read_token(None, "open")).delete(name, confirm=confirm))


# -- streams (Open only) ------------------------------------------------------------------------------
def _connect(cluster: str, check: bool = True):
    return conn.connect(_creds(cluster), check=check)


@_tool(READ)
def stream_ping(cluster: ClusterName) -> dict:
    """Connect to the cluster, log in and PING it. Tells you if the certificate or the credentials are the problem."""
    import time

    r = _connect(cluster, check=False)
    try:
        t0 = time.perf_counter()
        r.ping()
        t1 = time.perf_counter()
        r.ping()
        t2 = time.perf_counter()
    finally:
        r.close()
    return {"ok": True, "first_ms": round(1000 * (t1 - t0)), "open_connection_ms": round(1000 * (t2 - t1))}


@_tool(READ)
def stream_info(cluster: ClusterName, run: Annotated[str, Field(description="run name (keys <run>:data and <run>:done)")]) -> dict:
    """Length of the stream, whether the producer finished, and each consumer group's pending messages and consumers."""
    r = _connect(cluster)
    try:
        return streams.stream_info(r, run)
    finally:
        r.close()


@_tool(READ)
def stream_tail(cluster: ClusterName, run: str, count: Annotated[int, Field(ge=1, le=100)] = 5,
                from_start: Annotated[bool, Field(description="read from the beginning instead of the newest messages")] = False) -> list[dict]:
    """The last messages of <run>:data (or the first 100 with from_start). Does not wait for new ones."""
    r = _connect(cluster)
    try:
        stream, _ = streams.keys(run)
        if from_start:
            batches = r.xread({stream: "0-0"}, count=count) or []
            entries = [e for _, es in batches for e in es]
        else:
            entries = list(reversed(r.xrevrange(stream, count=count)))
        return [{"id": mid.decode(), "fields": {k.decode(): v.decode() for k, v in f.items()}} for mid, f in entries]
    finally:
        r.close()


@_tool(WRITE)
def stream_send(cluster: ClusterName, run: str, fields: Annotated[dict[str, str], Field(description="key/value pairs of the message")],
                confirm: Confirm = False) -> dict:
    """Send one message to <run>:data. Streams cannot be deleted: use a fresh run name for each experiment. Without confirm=True only previews."""
    streams.keys(run)
    if not confirm:
        return {"dry_run": True, "would_send": {"cluster": cluster, "stream": f"{run}:data", "fields": fields}}
    r = _connect(cluster)
    try:
        return {"id": streams.Producer(r, run).send(fields)}
    finally:
        r.close()
