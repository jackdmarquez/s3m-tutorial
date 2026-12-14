"""Tokens: where they live, how they are read, how they are stored, how they are checked.

An S3M token is a long string you create by hand in the myOLCF web portal (docs/01-tokens.md). It is
shown once and expires after the lifetime you picked. This module never prints a token and never
sends it anywhere except to the S3M host (see api.py).

Where the tokens are stored: ~/.config/olcf/s3m-open.token  and  ~/.config/olcf/s3m-moderate.token   (mode 600)
Different place?             export S3M_TOKEN_FILE=/path/to/file     (or --token-file on the CLI; applies to the enclave in use)
An Open token does not work in Moderate and vice versa: one token per enclave.
Different config folder?     export S3M_CONFIG_DIR=/path/to/dir      (token and cluster credentials)
"""

from __future__ import annotations

import getpass
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from . import ENCLAVE, ENCLAVES


class TokenError(Exception):
    """Something is wrong with the token file. The message says how to fix it."""


def config_dir() -> Path:
    return Path(os.environ.get("S3M_CONFIG_DIR") or Path.home() / ".config" / "olcf")


def token_path(override: str | os.PathLike | None = None, enclave: str = ENCLAVE) -> Path:
    """Token file: --token-file, else $S3M_TOKEN_FILE, else <config dir>/s3m-<enclave>.token."""
    if enclave not in ENCLAVES:
        raise TokenError(f"enclave must be one of {ENCLAVES}")
    if override:
        return Path(override).expanduser()
    if os.environ.get("S3M_TOKEN_FILE"):
        return Path(os.environ["S3M_TOKEN_FILE"]).expanduser()
    return config_dir() / f"s3m-{enclave}.token"


def clean(raw: str) -> str:
    """Reduce what you pasted to the bare token.

    Accepts the bare token, ``Bearer <token>`` and ``Authorization: Bearer <token>``; removes all
    whitespace (a token copied from a web page often carries a newline or spaces).
    """
    text = raw.strip()
    text = re.sub(r"^(authorization\s*:\s*)?(bearer\s+)?", "", text, flags=re.I)
    return re.sub(r"\s+", "", text)


def read_token(path: str | os.PathLike | None = None, enclave: str = ENCLAVE) -> str:
    """Return the token from its file, or raise TokenError with the fix.

    Refuses a file that group or others can read: a token is a password. Fix with ``chmod 600 FILE``.
    """
    p = token_path(path, enclave)
    if not p.exists():
        raise TokenError(
            f"no token file at {p}.\n"
            f"  Create a token in myOLCF and store it:  python -m s3m_client --enclave {enclave} token store\n"
            "  (step by step: docs/01-tokens.md)"
        )
    mode = stat.S_IMODE(p.stat().st_mode)
    if mode & 0o077:
        raise TokenError(f"{p} is mode {mode:o}; others can read it. Run:  chmod 600 {p}")
    token = clean(p.read_text())
    if not token:
        raise TokenError(f"{p} is empty. Store the token again:  python -m s3m_client token store")
    return token


def store_token(raw: str, path: str | os.PathLike | None = None, enclave: str = ENCLAVE) -> Path:
    """Write the token to its file with mode 600. The previous file, if any, becomes ``<file>.prev``."""
    token = clean(raw)
    if len(token) < 20:
        raise TokenError("that does not look like a token (too short). Copy the whole token from myOLCF.")
    p = token_path(path, enclave)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p.parent, 0o700)
    except PermissionError:  # a folder we do not own; the file mode below is what matters
        pass
    if p.exists():
        shutil.move(p, p.with_name(p.name + ".prev"))
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # created 600: never readable by others, even briefly
    with os.fdopen(fd, "w") as f:
        f.write(token + "\n")
    return p


def read_clipboard() -> str:
    """Text from the clipboard (macOS pbpaste, Linux wl-paste or xclip). Empty if none is available."""
    for cmd in (["pbpaste"], ["wl-paste", "--no-newline"], ["xclip", "-selection", "clipboard", "-o"]):
        if shutil.which(cmd[0]):
            return subprocess.run(cmd, capture_output=True, text=True).stdout
    return ""


def clear_clipboard() -> None:
    """Empty the clipboard after a token was copied from it (best effort)."""
    for cmd in (["pbcopy"], ["wl-copy", "--clear"], ["xclip", "-selection", "clipboard", "-i"]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, input="", text=True)
            return


def prompt_token() -> str:
    """Ask for the token with a hidden prompt (nothing is shown while you paste)."""
    if not sys.stdin.isatty():
        raise TokenError("no terminal to ask on. Pipe the token in only from a file you trust, or use --from-clipboard.")
    return getpass.getpass("Paste the token (it will not show) and press Enter: ")
