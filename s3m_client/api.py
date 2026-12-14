"""The S3M streaming management API (Open enclave): create, list, inspect, extend and delete clusters.

    base URL  https://s3m.olcf.ornl.gov/olcf/open/v1alpha/streaming
    header    Authorization: <token>          (the raw token, no "Bearer")
    kind      valkey-general                  (a Valkey cluster, Redis-compatible)

Rules built in
  * Anything that changes something (provision, extend, delete) is a DRY RUN until you pass
    ``confirm=True`` (``--yes`` on the command line). A dry run sends nothing.
  * Reads (GET) are retried a few times on network errors, 429 and 5xx. Changes are never retried,
    so a flaky network cannot create or delete twice.
  * Secrets are hidden in everything this module returns for display (``redact``). The one place a
    password is kept is the credentials file written by ``save_credentials`` (mode 600).
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import requests

from . import auth

HOST = "https://s3m.olcf.ornl.gov"
STREAMING = f"{HOST}/olcf/open/v1alpha/streaming"
INTROSPECT = f"{HOST}/olcf/v1/token/ctls/introspect"
PUBLIC_STATUS = f"{HOST}/olcf/v1alpha/status"
KIND = "valkey-general"
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,20}$")  # what the API accepts for a cluster name (as tested)


class APIError(Exception):
    """The S3M API answered with an error (or not at all)."""

    def __init__(self, status: int | None, body: str, url: str = ""):
        self.status, self.body, self.url = status, body, url
        hint = ""
        if status == 401:
            hint = "  -> token expired, wrong enclave, or missing the required permission (docs/04-troubleshooting.md)"
        elif status == 403:
            hint = "  -> your token lacks the required permission for this call (docs/01-tokens.md)"
        super().__init__(f"HTTP {status} from {url}: {redact_text(body)[:400]}{hint}")


_URL_CRED = re.compile(r"(\w+://)[^/@\s]+@")


def redact_text(text: str) -> str:
    """Hide ``user:password@`` inside URLs."""
    return _URL_CRED.sub(r"\1<hidden>@", text)


def redact(obj: Any) -> Any:
    """Copy of a JSON value with every password/secret/token field and URL credential hidden."""
    if isinstance(obj, dict):
        return {k: ("<hidden>" if re.search(r"pass|secret|token", k, re.I) else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return redact_text(obj)
    return obj


def check_name(name: str) -> str:
    if not NAME_RE.match(name):
        raise ValueError("cluster name: 2-21 characters, lowercase letters, digits or dashes, starting with a letter")
    return name


class StreamingAPI:
    def __init__(self, token: str | None = None, *, token_file: str | os.PathLike | None = None, timeout: float = 30):
        self._token = token if token is not None else auth.read_token(token_file)
        self.timeout = timeout
        self.session = requests.Session()

    # -- plumbing --------------------------------------------------------------------------------
    def _request(self, method: str, url: str, body: dict | None = None, *, retry: bool) -> Any:
        headers = {"Authorization": self._token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        attempts = 5 if retry else 1
        for attempt in range(attempts):
            try:
                r = self.session.request(method, url, headers=headers, json=body, timeout=self.timeout)
            except requests.RequestException as exc:
                if attempt + 1 == attempts:
                    raise APIError(None, f"{type(exc).__name__}: {exc}", url) from None
            else:
                if r.status_code in (429, 500, 502, 503, 504) and attempt + 1 < attempts:
                    pass  # retry below
                elif r.status_code >= 400:
                    raise APIError(r.status_code, r.text, url)
                else:
                    return r.json() if r.content else {}
            time.sleep(2 * 2**attempt)  # 2, 4, 8, 16 s
        raise APIError(None, "no answer", url)  # unreachable; keeps type checkers calm

    def _get(self, url: str) -> Any:
        return self._request("GET", url, retry=True)

    # -- reads -----------------------------------------------------------------------------------
    def whoami(self) -> dict:
        """Token introspection: its permissions, enclave, project and expiry (no secrets in it)."""
        return self._get(INTROSPECT)

    def backends(self) -> Any:
        """The kinds and sizes of streaming service S3M offers."""
        return self._get(f"{STREAMING}/list_backends")

    def list_clusters(self) -> Any:
        """Your project's Valkey clusters."""
        return self._get(f"{STREAMING}/redis/list_clusters")

    def cluster(self, name: str) -> dict:
        """One cluster: health, resources, time left. Contains the password: use ``redact`` to show it."""
        return self._get(f"{STREAMING}/redis/cluster/{check_name(name)}")

    def wait_healthy(self, name: str, timeout: float = 300, poll: float = 5) -> dict:
        """Poll ``cluster(name)`` until ``healthStatus`` is ``healthy``; raise TimeoutError after ``timeout`` s."""
        deadline = time.time() + timeout
        while True:
            try:
                info = self.cluster(name).get("cluster", {})
            except APIError as exc:
                if exc.status != 404:  # right after provisioning the cluster may not be listed yet
                    raise
                info = {}
            if info.get("healthStatus") == "healthy":
                return info
            if time.time() > deadline:
                raise TimeoutError(f"cluster {name} not healthy after {timeout:.0f} s (last status: {info.get('healthStatus')})")
            time.sleep(poll)

    # -- changes (dry run unless confirm=True) ----------------------------------------------------
    def provision(self, name: str, *, cpus: int = 1, ram_gbs: int = 1, confirm: bool = False) -> dict:
        """Create a cluster. Returns the API's answer (which holds the credentials) or, in a dry run, the request."""
        body = {"kind": KIND, "name": check_name(name), "resourceSettings": {"cpus": cpus, "ram-gbs": ram_gbs}}
        url = f"{STREAMING}/redis/provision_cluster"
        if not confirm:
            return {"dry_run": True, "POST": url, "body": body}
        return self._request("POST", url, body, retry=False)

    def extend(self, name: str, *, confirm: bool = False) -> dict:
        """Restart the cluster's 7-day countdown."""
        url = f"{STREAMING}/redis/extend/{check_name(name)}"
        if not confirm:
            return {"dry_run": True, "POST": url}
        return self._request("POST", url, retry=False)

    def delete(self, name: str, *, confirm: bool = False) -> dict:
        """Delete the cluster and everything in it, now. Cannot be undone."""
        url = f"{STREAMING}/redis/cluster/{check_name(name)}"
        if not confirm:
            return {"dry_run": True, "DELETE": url}
        return self._request("DELETE", url, retry=False)


# -- the credentials file ------------------------------------------------------------------------
def creds_path(name: str) -> Path:
    """Where the credentials of cluster ``name`` are kept: <config dir>/valkey-<name>.json."""
    return auth.config_dir() / f"valkey-{check_name(name)}.json"


def normalize_credentials(answer: dict) -> dict:
    """Make the credentials dict the lessons read: ``url`` (``rediss://user:password@host:443``), ``username``, ``password``.

    The provision answer has ``url``; the cluster status answer (``{"cluster": {...}}``) has ``redisUrl``.
    Both are accepted, so a lost credentials file can be rebuilt from ``cluster status`` (``cluster creds``).
    """
    info = answer.get("cluster", answer)
    url = info.get("url") or info.get("redisUrl")
    if not url:
        raise APIError(None, f"no 'url' or 'redisUrl' in the answer; keys: {sorted(info)}", STREAMING)
    out = {"url": url}
    for k in ("username", "password"):
        if k in info:
            out[k] = info[k]
    return out


def save_credentials(name: str, provision_response: dict, *, overwrite: bool = False) -> Path:
    """Save a provision response (it has url, username, password) with mode 600. Refuses to overwrite."""
    provision_response = normalize_credentials(provision_response)
    p = creds_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | (os.O_TRUNC if overwrite else os.O_EXCL)
    try:
        fd = os.open(p, flags, 0o600)
    except FileExistsError:
        raise FileExistsError(f"{p} already exists; move it away first (or rebuild with: python -m s3m_client cluster creds {name} --force)") from None
    with os.fdopen(fd, "w") as f:
        json.dump(provision_response, f)
    return p
