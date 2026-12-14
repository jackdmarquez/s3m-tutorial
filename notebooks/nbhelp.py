"""Small helpers shared by the notebooks. Not a lesson. Nothing here ever prints or stores a token."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the repo root, so `s3m_client` imports

from s3m_client import api, auth, conn, iri, status, streams  # noqa: E402,F401


def show(obj) -> None:
    """Print a dict or list as indented JSON (the client never puts a secret in what it returns, except provision answers: use redact)."""
    print(json.dumps(obj, indent=2, default=str))


def have_token(enclave: str) -> bool:
    """True if the token file of ``enclave`` exists and is private; otherwise print what to do (and return False)."""
    try:
        auth.read_token(None, enclave)
        return True
    except auth.TokenError as exc:
        print(f"No usable {enclave} token yet: {exc}\nRun notebook 01 (or `python -m s3m_client --enclave {enclave} token store` in a terminal).")
        return False


def cluster_name() -> str:
    """The cluster name from $STREAM_CLUSTER, or the CLUSTER variable you set at the top of the notebook."""
    name = os.environ.get("STREAM_CLUSTER", "")
    if not name:
        raise SystemExit("Set CLUSTER = 'your-cluster-name' in the first cell of this notebook (the name you gave in notebook 04).")
    return name


def connect(name: str):
    """Connect to your cluster with the credentials file notebook 04 saved. Explains the expired-certificate case."""
    try:
        return conn.connect(api.creds_path(name))
    except FileNotFoundError as exc:
        raise SystemExit(str(exc))
    except Exception as exc:
        msg = f"could not connect: {type(exc).__name__}: {exc}"
        if "expired" in str(exc).lower():
            msg += "\nThe cluster's TLS certificate has expired (known issue). Run the 'certificate' cell in notebook 04, or set REDIS_TLS_IGNORE_EXPIRY=1 before starting Jupyter."
        raise SystemExit(msg)
