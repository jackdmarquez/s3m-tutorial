# S3M tokens: get, store, check

An S3M token proves to the S3M services that you act for your project. It works like a password:
**anyone who has it can create clusters and submit jobs in your name.**

## 1. Get a token (in the browser)

Tokens can only be created by hand in the myOLCF web portal; there is no API or command for it.

1. Sign in to **myOLCF** (Open enclave login: your XCAMS/UCAMS credentials).
2. Open your **project**, go to **S3M Access**, choose **New Token**.
3. Choose the **enclave** (Open or Moderate: **one token per enclave**) and the **permissions**. For this tutorial:
   - to run **jobs**: the job-API permission of that enclave (`iri-frontend-open` or `iri-frontend-moderate` when you check the token; `compute-<enclave>` is the permission for the native Slurm API, which this tutorial does not use);
   - to use **streaming** (Open only): the **streaming** permission (`data-streaming`).
4. Choose a **short lifetime**. Offered in November 2026: 8 hours, 24 hours or 1 week. For a class
   day, 24 hours. **Do not choose "one-time"**: it stops working after one request.
5. Give it a **description** if the form asks (for example `s3m-tutorial`), so you can tell your tokens apart later.
6. The token is shown **once**. Copy it. Do not close the page until section 2 below is done.

> The portal's wording may change. If a name differs, pick the option about **streaming** (Open) and, for
> jobs, about the **IRI / job API** of the right enclave. If you cannot find "S3M Access", your
> project probably does not have S3M enabled: ask your PI or write to help@olcf.ornl.gov.

## 2. Store it (without it ever showing on screen)

With the token copied:

```bash
python -m s3m_client token store --from-clipboard                       # Open
python -m s3m_client --enclave moderate token store --from-clipboard    # Moderate
```

This reads the clipboard, writes `~/.config/olcf/s3m-open.token` with **mode 600** (only you can read it),
**clears the clipboard**, and checks the token. On a machine without a clipboard tool, or over ssh:

```bash
python -m s3m_client token store
```

It shows a hidden prompt: paste the token and press Enter (nothing appears while you paste; that is normal).

What it does for you:

| Detail | Why |
|---|---|
| Creates `~/.config/olcf/` with mode 700 | nobody else can list it |
| Creates the file with mode 600 *from the start* | no moment when others could read it |
| Accepts `Bearer <token>` or `Authorization: Bearer <token>` and removes spaces and newlines | pasted tokens often carry them |
| Moves an older token to `s3m-open.token.prev` | you can go back if the new one is wrong |

The client **refuses to use** a token file that group or others can read (`chmod 600 FILE` fixes it)
and never prints the token. To keep it somewhere else: `export S3M_TOKEN_FILE=/path/to/file`,
or pass `--token-file` (before the command: `python -m s3m_client --token-file F token check`).

### What not to do

- Do not paste the token in a chat, an email, a notebook, a slide or a screenshot.
- Do not put it in a script, in `git`, or in an environment variable on a shared machine (others can read process environments).
- Do not use `echo TOKEN > file` in the terminal: it stays in your shell history. Use the command above.
- Do not share one token among people. Each person creates their own (a class on one project: everyone has their own).

## 3. Check it

```bash
python -m s3m_client token check
```

It asks S3M what the token allows and prints the answer. A good result looks like this (values are examples):

```
user        abc123_auser
project     abc123
enclave     open
permissions data-streaming, iri-frontend-open
description s3m-tutorial
expires     2026-12-11T13:52:18Z

OK       enclave: open
OK       the token has the streaming permission (data-streaming)
OK       it has iri-frontend-open (needed to run jobs through this client)
```

The `user` is the shared account your jobs run as (`<project>_auser`).

| You see | Meaning | Fix |
|---|---|---|
| `HTTP 401` | Expired, copied incompletely, or a token of another enclave | Create a new token for the enclave you use |
| `NOTE  no 'data-streaming' permission` / `no 'iri-frontend-...'` | Created without that permission | Fine if you do not need it; otherwise create a new token that includes it |
| `PROBLEM  you asked for the open enclave but this token is for 'moderate'` | The token and `--enclave` disagree | Use `--enclave moderate`, or create a token for the other enclave |
| `no token file at ...` | Not stored yet | Step 2 |
| `... is mode 644; others can read it` | Permissions too open | `chmod 600` the file shown |

## 4. Expiry and rotation

The token stops working when its lifetime ends; nothing refreshes it. Run `token check` at the start
of every session. A running job or an open connection to a **cluster does not depend on the token**: the
cluster has its own username and password (lesson 4). The token is only needed to call the S3M APIs
(create or delete a cluster, submit or follow a job).

If you think a token leaked, tell help@olcf.ornl.gov and create a new one; the old one also ends by itself
when its lifetime does, which is why short lifetimes matter.

## Where things are stored

| File | Contains | Mode | Created by |
|---|---|---|---|
| `~/.config/olcf/s3m-open.token` | your Open token | 600 | `token store` |
| `~/.config/olcf/s3m-moderate.token` | your Moderate token (lesson 3) | 600 | `--enclave moderate token store` |
| `~/.config/olcf/valkey-<cluster>.json` | a cluster's address, user **and password** | 600 | `cluster provision` |

`.gitignore` excludes `*.token`, `valkey-*.json` and `.local/`, so `git add .` cannot pick them up.
