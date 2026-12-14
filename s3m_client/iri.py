"""Jobs through the S3M IRI API v2, in the Open AND the Moderate enclave. Jobs only: no streaming here.

    Open      https://amsc-open.s3m.olcf.ornl.gov/api/v2        resources: odo, defiant, wombat, quokka
    Moderate  https://amsc-moderate.s3m.olcf.ornl.gov/api/v2    resources: frontier, lux
    header    Authorization: Bearer <token of THAT enclave>

You describe a job as a JobSpec (JSON); S3M translates it into a Slurm job. The job runs as the shared account
``<project>_auser``, not as you: the files it reads and writes must be reachable through your PROJECT GROUP
(``scripts/prepare_workdir.sh`` does that). There is no filesystem API: read job output on the cluster.

Rules built in
  * ``submit`` and ``cancel`` are DRY RUNS until ``confirm=True`` (``--yes``): submitting spends allocation.
  * They are never retried, so a flaky network cannot submit twice. Reads (GET) are retried with backoff.
  * ``wait`` treats "job not found" as finished and says so (``completed?``): check the output files.
"""

from __future__ import annotations

import time
from typing import Any

import requests

from . import ENCLAVES, auth
from .api import APIError

HOSTS = {"open": "https://amsc-open.s3m.olcf.ornl.gov", "moderate": "https://amsc-moderate.s3m.olcf.ornl.gov"}
RESOURCES = {"open": ("odo", "defiant", "wombat", "quokka"), "moderate": ("frontier", "lux")}
TERMINAL = {"completed", "failed", "canceled"}
_UNKNOWN_JOB = "did not include a job id"  # what S3M answers for an unknown job id


#: Queues you can ask for, per resource: name -> (IRI ``queue_name``, extra ``custom_attributes``, limits in words).
#: Frontier's queues are a Slurm partition plus a QOS; through S3M the QOS goes in ``custom_attributes``.
QUEUES: dict[str, dict[str, tuple[str, dict, str]]] = {  # value: (IRI queue_name, custom_attributes, limits)
    "odo": {"batch": ("batch", {}, "whole nodes; 4 running jobs per project")},
    "defiant": {"batch": ("batch", {}, "")},
    "wombat": {"batch": ("batch", {}, "")},
    "quokka": {"batch": ("batch", {}, "")},
    "lux": {"batch": ("batch", {}, "the only partition; up to 24 h; GPU slices (16 CPUs per GPU) of shared nodes; needs a GPU request")},
    "frontier": {
        "batch": ("batch", {}, "default; normal QOS; size bins (<=91 nodes: 2 h); 4 eligible jobs per user"),
        "extended": ("extended", {}, "up to 24 h, up to 64 nodes; 1 running + 1 eligible job per user"),
        "debug": ("batch", {"qos": "debug"}, "QOS debug: up to 2 h; ONE job per user in any state; no production work"),
        "develop": ("service", {"qos": "develop"}, "QOS develop: up to 2 h, 4 nodes; 1 running + 1 eligible job per user; for tests"),
    },
}


def resolve_queue(resource: str, queue: str | None = None) -> tuple[str, str, dict]:
    """Turn a queue name into ``(queue name, IRI queue_name, custom_attributes)`` for ``resource``.

    ``queue=None`` means ``batch`` everywhere except Frontier, where you must choose (it has four, with different rules).
    Raises ValueError listing the valid names.
    """
    options = QUEUES.get(resource)
    if options is None:
        raise ValueError(f"unknown resource {resource!r}")
    if queue is None:
        if resource == "frontier":
            raise ValueError("Frontier has several queues; choose one with --queue: " + ", ".join(options))
        queue = "batch"
    if queue not in options:
        raise ValueError(f"{resource} has no queue {queue!r}; valid: {', '.join(options)}")
    _, queue_name, extra, _ = (queue,) + options[queue]
    return queue, queue_name, dict(extra)


def build_jobspec(command: str, *, name: str, account: str, workdir: str, queue: str = "batch", resource: str | None = None, minutes: int = 10,
                  nodes: int = 1, gpus_per_process: int | None = None, process_count: int | None = None,
                  custom_attributes: dict | None = None, environment: dict | None = None) -> dict:
    """An IRI JobSpec that runs ``command`` (a shell command line) in ``workdir``.

    ``queue`` is the IRI ``queue_name``. Better: pass ``resource`` (``"frontier"``, ``"lux"``, ``"odo"``) and a friendly ``queue`` name
    (``"batch"``, ``"extended"``, ``"debug"``, ``"develop"``; see ``QUEUES``) and the right ``queue_name`` and QOS are filled in.
    ``account`` is your project id. Output goes to ``<workdir>/out.%j`` and ``err.%j`` (``%j`` = job id).
    ``gpus_per_process`` asks for GPUs (Lux refuses jobs without a GPU request). ``custom_attributes`` values must be strings
    (for example ``{"qos": "develop"}``).
    """
    if resource:
        _, queue, qos_attrs = resolve_queue(resource, queue)
        custom_attributes = {**qos_attrs, **(custom_attributes or {})}
    resources: dict[str, Any] = {"node_count": nodes}
    if process_count:
        resources["process_count"] = process_count
    if gpus_per_process:
        resources["gpu_cores_per_process"] = gpus_per_process
    attributes: dict[str, Any] = {"queue_name": queue, "account": account, "duration": minutes * 60}
    if custom_attributes:
        attributes["custom_attributes"] = {k: str(v) for k, v in custom_attributes.items()}
    return {
        "name": name,
        "executable": "/bin/bash",
        "arguments": ["-lc", command],
        "directory": workdir,
        "stdout_path": f"{workdir}/out.%j",
        "stderr_path": f"{workdir}/err.%j",
        "environment": environment or {},
        "resources": resources,
        "attributes": attributes,
    }


def summarize(job: dict) -> dict:
    """The useful fields of a submit or status answer."""
    status = job.get("status") or {}
    record = (status.get("meta_data") or {}).get("s3m") or {}
    return {
        "id": job.get("id"),
        "state": status.get("state"),
        # the API calls a TIMEOUT "failed" with exit code 0; Slurm's own state tells such cases apart
        "slurm_state": ((record.get("state") or {}).get("current") or [None])[0],
        "exit_code": status.get("exit_code"),
        "name": record.get("name") or (job.get("job_spec") or {}).get("name"),
        "nodes": record.get("nodes"),
        "elapsed_s": (record.get("time") or {}).get("elapsed"),
    }


class IRIClient:
    def __init__(self, enclave: str = "open", resource: str | None = None, *, token: str | None = None, token_file=None,
                 timeout: float = 30):
        if enclave not in ENCLAVES:
            raise ValueError(f"enclave must be one of {ENCLAVES}")
        self.enclave = enclave
        self.resource = resource or RESOURCES[enclave][0]
        if self.resource not in RESOURCES[enclave]:
            raise ValueError(f"in the {enclave} enclave the resources are {RESOURCES[enclave]}, not {self.resource!r}")
        self.base = HOSTS[enclave] + "/api/v2"
        self.timeout = timeout
        self._token = token if token is not None else auth.read_token(token_file, enclave)

    def __repr__(self) -> str:  # never show the token
        return f"IRIClient(enclave={self.enclave!r}, resource={self.resource!r})"

    def _request(self, method: str, path: str, *, retry: bool, **kw) -> Any:
        url = self.base + path
        headers = {"Authorization": f"Bearer {self._token}", "Accept": "application/json"}
        attempts = 5 if retry else 1
        for attempt in range(attempts):
            try:
                r = requests.request(method, url, headers=headers, timeout=self.timeout, **kw)
            except requests.RequestException as exc:
                if attempt + 1 == attempts:
                    raise APIError(None, f"{type(exc).__name__}: {exc}", url) from None
            else:
                if r.status_code in (429, 500, 502, 503, 504) and attempt + 1 < attempts and _UNKNOWN_JOB not in r.text:
                    pass
                elif r.status_code >= 400:
                    raise APIError(r.status_code, r.text, url)
                else:
                    return r.json() if r.content else None
            time.sleep(2 * 2**attempt)
        raise APIError(None, "no answer", url)

    # reads
    def whoami(self) -> dict:
        """Your account as S3M sees it: ``{"username": "<project>_auser", "attributes": {"project":..., "enclave":...}}``."""
        return self._request("GET", "/account/whoami", retry=True)

    def resources(self) -> list[dict]:
        """Every resource of this enclave and its current status."""
        return self._request("GET", "/status/resources", retry=True)

    def jobs(self, *, limit: int = 20, offset: int = 0) -> list[dict]:
        """Your recent jobs on this client's resource (only jobs Slurm still holds)."""
        return self._request("POST", f"/compute/status/{self.resource}", retry=True, params={"limit": limit, "offset": offset}, json={})

    def status(self, job_id: int | str, *, historical: bool = True) -> dict:
        """One job; ``historical=True`` also finds jobs that already left the queue."""
        return self._request("GET", f"/compute/status/{self.resource}/{job_id}", retry=True,
                             params={"historical": str(historical).lower()})

    # changes
    def submit(self, spec: dict, *, confirm: bool = False) -> dict:
        """Submit a JobSpec. Dry run (returns the request, sends nothing) unless ``confirm=True``. SPENDS ALLOCATION."""
        if not confirm:
            return {"dry_run": True, "POST": f"{self.base}/compute/job/{self.resource}", "job_spec": spec}
        return self._request("POST", f"/compute/job/{self.resource}", retry=False, json=spec)

    def cancel(self, job_id: int | str, *, confirm: bool = False) -> dict:
        """Cancel a job. Dry run unless ``confirm=True``."""
        if not confirm:
            return {"dry_run": True, "DELETE": f"{self.base}/compute/cancel/{self.resource}/{job_id}"}
        self._request("DELETE", f"/compute/cancel/{self.resource}/{job_id}", retry=False)
        return {"canceled": str(job_id)}

    def wait(self, job_id: int | str, *, timeout: float = 1800, poll: float = 15, on_state=None) -> dict:
        """Poll until completed/failed/canceled; return the last status. ``{"state": "completed?"}`` if the job vanished."""
        deadline = time.time() + timeout
        while True:
            try:
                status = self.status(job_id)["status"]
            except APIError as exc:
                if exc.status in (400, 404) or _UNKNOWN_JOB in exc.body:
                    return {"state": "completed?", "message": f"job not found (HTTP {exc.status}); check the output files"}
                raise
            if on_state:
                on_state(status["state"])
            if status["state"] in TERMINAL:
                return status
            if time.time() > deadline:
                raise TimeoutError(f"job {job_id} still {status['state']} after {timeout:.0f} s")
            time.sleep(poll)
