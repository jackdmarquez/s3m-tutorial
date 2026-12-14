"""Public status of every S3M resource. No token needed.

    GET https://s3m.olcf.ornl.gov/olcf/v1alpha/status[/<resource>]

Each resource has ``name``, ``securityEnclave`` (open or moderate), ``status`` (OPERATIONAL, ...) and
``upcomingDowntimes``. Check it before a session: a resource in downtime will not run your job.
"""

from __future__ import annotations

import requests

from .api import PUBLIC_STATUS, APIError


def resources(*, timeout: float = 30) -> list[dict]:
    """All resources with their status. Raises APIError if the service does not answer."""
    try:
        r = requests.get(PUBLIC_STATUS, timeout=timeout)
    except requests.RequestException as exc:
        raise APIError(None, f"{type(exc).__name__}: {exc}", PUBLIC_STATUS) from None
    if r.status_code >= 400:
        raise APIError(r.status_code, r.text, PUBLIC_STATUS)
    return r.json().get("resources", [])


def summary_lines(items: list[dict], only: str | None = None) -> list[str]:
    """One line per resource: name, enclave, status, next downtime."""
    lines = []
    for x in sorted(items, key=lambda x: (x.get("securityEnclave") or "", x.get("name") or "")):
        if only and x.get("name") != only:
            continue
        down = x.get("upcomingDowntimes") or []
        lines.append(f"{x.get('name'):<10} {x.get('securityEnclave'):<9} {x.get('status'):<12} "
                     + (f"downtime scheduled: {down[0]}" if down else "no downtime scheduled"))
    return lines
