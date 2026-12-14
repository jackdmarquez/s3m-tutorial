"""Connect to a streaming cluster with the credentials file saved when you provisioned it.

The credentials file is JSON with at least ``url`` (``rediss://user:password@host:443``). It is the
provision response, saved with mode 600 by ``python -m s3m_client cluster provision``.

TLS
    The server certificate of ``*.streamio.s3m.olcf.ornl.gov`` EXPIRED on 2026-10-07 and, when this
    tutorial was written (2026-12-10), had not been renewed. Until OLCF renews it, connections fail
    with "certificate has expired". Setting ``REDIS_TLS_IGNORE_EXPIRY=1`` skips ONLY the expiry date:
    the certificate chain and the host name are still verified, so you still know you are talking
    to the right server. Verification is never switched off completely. Remove the variable once the
    certificate is renewed (check:  python -m s3m_client cluster tls).
"""

from __future__ import annotations

import json
import os
import socket
import ssl
from pathlib import Path
from urllib.parse import urlsplit

import redis

IGNORE_EXPIRY_ENV = "REDIS_TLS_IGNORE_EXPIRY"
NO_CHECK_TIME = ssl.VerifyFlags(0x200000)  # OpenSSL's X509_V_FLAG_NO_CHECK_TIME


def load_credentials(path: str | os.PathLike) -> dict:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"no credentials file at {p}. Provision a cluster first:  python -m s3m_client cluster provision NAME --yes")
    return json.loads(p.read_text())


def tls_options(url: str) -> dict:
    """Keyword arguments for redis-py: use certifi's CA bundle; optionally ignore only the expiry date."""
    if not url.startswith("rediss://"):
        return {}
    opts: dict = {}
    try:
        import certifi  # python.org builds on macOS have no system CA certificates

        opts["ssl_ca_certs"] = certifi.where()
    except ImportError:
        pass
    if os.environ.get(IGNORE_EXPIRY_ENV) == "1":
        opts["ssl_include_verify_flags"] = [NO_CHECK_TIME]
    return opts


def describe(url: str) -> str:
    """``host:port`` of a URL, without its user and password. Safe to print."""
    u = urlsplit(url)
    return f"{u.hostname}:{u.port}"


def connect(creds: str | os.PathLike | dict, *, timeout: float = 30, check: bool = True) -> redis.Redis:
    """A connected redis-py client. ``check=True`` does a PING so problems show up here, not later.

    Errors raised by redis-py name the host and never the password.
    """
    data = creds if isinstance(creds, dict) else load_credentials(creds)
    url = data["url"]
    client = redis.Redis.from_url(url, socket_timeout=timeout, socket_connect_timeout=15, **tls_options(url))
    if check:
        client.ping()
    return client


def tls_check(host: str, port: int = 443) -> tuple[str, str]:
    """Does a normal, fully verified TLS handshake with the cluster and report the result. No login involved.

    Returns ``(state, detail)``: ``("ok", "valid until <date>")``, ``("expired", ...)`` or ``("failed", reason)``.
    Nothing secret is sent: the handshake happens before any password.
    """
    try:
        import certifi

        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=15) as raw, ctx.wrap_socket(raw, server_hostname=host) as s:
            return "ok", f"valid until {s.getpeercert()['notAfter']}"
    except ssl.SSLCertVerificationError as exc:
        reason = exc.verify_message or str(exc)
        return ("expired" if "expired" in reason else "failed"), reason
    except OSError as exc:
        return "failed", f"{type(exc).__name__}: {exc}"
