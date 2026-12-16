# S3M tutorial

Learn **S3M**, OLCF's Secure Scientific Service Mesh: how to get a token, check the status of OLCF systems, **run jobs** on Odo, Frontier and Lux without logging in to submit, and **stream data into a running job**. Hands-on and step by step, for people who have never used it.

**Scope:** only what OLCF has approved for all users. Jobs: Open (Odo) and Moderate (**Lux**, Frontier). **Streaming: Open only**; streaming in Moderate is not approved yet.
 
Details: [SCOPE.md](SCOPE.md).

```
                         S3M                                 streaming (Open only)
 you ── token ──▶  status · jobs (Open + Moderate)       laptop producer ──▶ [ Valkey cluster ] ◀── consumers in a job on Odo
```

## What you will do

| # | Lesson | You end with | Needs | Time |
|---|---|---|---|---|
| 0 | [Rehearse offline](docs/00-prerequisites.md#rehearse-offline-optional) (optional) | Streaming lessons on a local Redis | nothing | 10 min |
| 1 | [Tokens](lessons/01_token/README.md) | A stored, checked S3M token per enclave | project with S3M | 15 min |
| 2 | [Status and your first job](lessons/02_first_job/README.md) | A job run on **Odo** (Open) | Odo account, allocation | 30 min |
| 3 | [Jobs on **Lux** and Frontier](lessons/03_lux_and_frontier/README.md) | A job on Lux (1 and several GPUs) and on Frontier (the queue you choose) | Moderate account + RSA, allocation | 40 min |
| 4 | [Streaming cluster](lessons/04_cluster/README.md) | Your own Valkey cluster (Open) | Open token | 10 min |
| 5 | [Hello, stream](lessons/05_hello/README.md) | A message sent and read with raw commands | cluster | 15 min |
| 6 | [Live data](lessons/06_live/README.md) | A producer and a consumer at the same time | cluster | 20 min |
| 7 | [Consumer groups](lessons/07_groups/README.md) | Workers sharing a stream, a crash, a recovery | cluster | 25 min |
| 8 | [A streaming job on Odo](lessons/08_job_on_odo/README.md) | A consumer in a job, fed live from your laptop | Odo, allocation | 35 min |
| 9 | [Clean up](lessons/09_cleanup/README.md) | Nothing left running | | 5 min |

Lessons 1, 4-7 and 9 need **no allocation and no cluster login**: only a laptop with Python. Lessons 2, 3 and 8 submit jobs and spend allocation.
Take the lessons you have access to: **2 stands alone** (Open), **3 needs a Moderate account**, **4-7 need only an Open token**.

## Start here

```bash
git clone https://github.com/jackdmarquez/s3m-tutorial s3m-tutorial && cd s3m-tutorial
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m s3m_client --version        # prints: s3m_client 1.1.0 (streaming enclave: open)
python -m s3m_client status           # public status of every resource; needs no token
```

Then open [docs/00-prerequisites.md](docs/00-prerequisites.md) and follow lesson 1.

**Prefer notebooks?** Each lesson also exists as a Jupyter notebook: [notebooks/](notebooks/README.md). Use them instead of, or next to, the terminal lessons.

## What is in this repository

```
SCOPE.md                what is approved and in, what is out and why
s3m_client/             the client used by every lesson (documented: docs/client-reference.md)
s3m_mcp/                optional MCP server: the same operations as tools for an AI agent (docs/mcp.md; Claude Code, Antigravity)
  auth.py                 find, read, store, check tokens (one per enclave)
  status.py               public status and downtimes (no token)
  iri.py                  jobs on Open and Moderate systems (IRI API v2)
  api.py                  the streaming management API: clusters (Open only)
  conn.py                 connect to a cluster (TLS, credentials file)
  streams.py              Producer / Consumer built on stream commands only
  cli.py                  python -m s3m_client ...
lessons/                one folder per lesson: README (what and why) + scripts
notebooks/              the same lessons as Jupyter notebooks, a second way to follow the tutorial
  00_start ... 07_cleanup   one per lesson block; tokens are never typed into a cell, and every cell that
                          submits, creates or deletes is a dry run until you flip its switch (YES / CONFIRM)
  nbhelp.py               small helpers they share; README.md says how to run them
docs/                   prerequisites, tokens, concepts, client reference, troubleshooting,
                        instructor guide
slides/                 the presentation (full, 34 slides, and a 1-hour version)
scripts/                prepare_workdir.sh (lessons 2, 3, 8), local_redis.sh (offline), get_wheels.sh (lesson 8)
AGENTS.md, CLAUDE.md     rules and facts for AI coding agents that work in this repository
skills/s3m/SKILL.md     a skill so your own agents can use S3M with this client (copy to ~/.claude/skills/s3m/)
tests/                  automated tests of the client, the MCP server and a check of the notebooks (the client tests need redis-server)
```

## Rules that keep you out of trouble

- **A token is a password.** One per enclave, in `~/.config/olcf/s3m-<enclave>.token`, mode 600. Never in this repository, a chat,
  a notebook or a screenshot. [docs/01-tokens.md](docs/01-tokens.md)
- **Commands that change things or spend allocation are dry runs** until you add `--yes`: submitting or cancelling a job, creating or deleting a cluster.
- **Jobs run as `<project>_auser`**, not as you: their folders need group permissions (`scripts/prepare_workdir.sh`).
- **Streaming: Open only.** No export-controlled, sensitive or personal data anywhere. [SCOPE.md](SCOPE.md#data-rules)
- **Known issue:** the streaming clusters' TLS certificate expired on 2026-10-07. Until it is renewed you set
  `REDIS_TLS_IGNORE_EXPIRY=1`. [docs/04-troubleshooting.md](docs/04-troubleshooting.md#the-tls-certificate-has-expired)

## Giving this tutorial?

Read the [instructor guide](docs/instructor-guide.md) first. The slides are in [slides/](slides/).
