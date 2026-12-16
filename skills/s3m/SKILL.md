---
name: s3m
description: Use OLCF's Secure Scientific Service Mesh (S3M) from code with the s3m-tutorial client: check system status, check tokens, submit and follow jobs on Odo, Lux and Frontier through the IRI API v2, and (Open enclave only) provision a Valkey streaming cluster and move data with streams. Use when the user mentions S3M, OLCF jobs via API, IRI, Odo/Lux/Frontier submission, or S3M streaming.
---

# S3M

Drive OLCF's S3M with the client from the **s3m-tutorial** repository (`python -m s3m_client ...`). Run commands from the root of that repository
(ask the user where it is cloned if you do not know). Read its `AGENTS.md` and `SCOPE.md` once; they are short.

## Rules (always)

- **Never read, print or ask for a token.** The user stores it (`python -m s3m_client --enclave <open|moderate> token store`). You may run `token check`.
- **Dry run first.** `job submit`, `job cancel`, `cluster provision|extend|delete` do nothing without `--yes`. Show the dry run, name what it will spend or change
  (allocation, a cluster, a running job), and add `--yes` only after the user clearly approves **that** action.
- **Frontier: state the queue** (`batch`, `extended`, `debug`, `develop`) before submitting; the client has no default. `develop` for tests, `batch` for real runs.
- **Streaming is Open enclave only** (Odo and the streaming service). Streaming in Moderate (Lux, Frontier) is not approved yet; do not attempt it or work around the client's refusal.
- Placeholders in anything you write down: `abc123`, `<you>`. No tokens, credential files or project data in commits.

## If the `s3m-tutorial` MCP server is connected

Prefer its tools (`get_status`, `job_*`, `cluster_*`, `stream_*`) to the shell commands below; the rules above apply unchanged. Every change is a preview until `confirm=True`.

## Workflow: run a job

1. `python -m s3m_client status`: is the system up? (public)
2. `python -m s3m_client --enclave <open|moderate> token check`: right enclave, permission `iri-frontend-<enclave>`, not expired, not one-time.
3. Choose the resource and queue: `python -m s3m_client --enclave moderate job queues --resource frontier`. Odo is Open; Lux and Frontier are Moderate.
4. Prepare the work folder (jobs run as `<project>_auser`, so the project group needs access): `scripts/prepare_workdir.sh <login> <shared_root> <workdir>`. The user types the ssh password or RSA passcode.
5. Build and **dry-run** the job: `python lessons/02_first_job/submit_hello.py --enclave <e> --resource <r> [--queue Q] [--gpus N] --project <abc123> --workdir <abs path>`.
   For your own command use `iri.build_jobspec(...)` (see `docs/client-reference.md`); no single quotes in the command.
6. After the user approves: the same command with `--yes --wait`. Then `job status <id>` and read the output over ssh (`out.<jobid>` in the workdir; there is no file API).
7. Cancel only on request: `job cancel <id>` (dry run), then `--yes`.

System notes: **Lux** needs a GPU request (the client adds one; `--gpus N` for several, one task each). **Odo** allows 4 running jobs per project. **Frontier develop** allows 1 running job per user.

## Workflow: stream data (Open only)

1. `cluster list`, then `cluster provision NAME` (dry run) and, after approval, `--yes --wait`. Credentials are saved to `~/.config/olcf/valkey-NAME.json` (mode 600); never print them. Rebuild them with `cluster creds NAME`.
2. `cluster tls --cluster NAME`. If the certificate is expired (a known issue), tell the user, then `export REDIS_TLS_IGNORE_EXPIRY=1` (skips only the expiry date).
3. `stream ping --cluster NAME`, then use `s3m_client.streams` (`Producer`, `Consumer`): a cluster user may run **only stream commands** (`X*`) and `PING`; streams cannot be deleted, so use a new run name per run; delivery is at least once, so acknowledge after the work.
4. Clean up when done: `cluster delete NAME` (dry run, then `--yes` with approval; it cannot be undone) and delete the credentials file.

## When something fails

Read `docs/04-troubleshooting.md` first. Common: `401`/`403` = token expired, wrong enclave or missing permission; Lux bare `502` = no GPU request; job queued = a project limit, not an error;
`certificate has expired` = the known TLS issue; `NoPermissionError` = a non-stream command.

Report what you actually ran and what came back.

## Install this skill

Copy this folder to `~/.claude/skills/s3m/` (Claude Code), or point your agent at this file. It needs the s3m-tutorial repository for the client.
