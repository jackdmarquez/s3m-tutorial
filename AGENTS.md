# AGENTS.md: working in this repository (for AI coding agents)

This repository is the **S3M tutorial**: a documented Python client (`s3m_client`), nine lessons, notebooks, docs and slides for OLCF's Secure Scientific Service Mesh.
If a person asked you to run the tutorial, use the client, or build on it, read this first. The human-facing entry point is [README.md](README.md).

## Hard rules (they protect the person you work for)

1. **Never read, print, log, paste or ask for a token.** Token files live in `~/.config/olcf/s3m-<enclave>.token` (mode 600). Do not `cat` them, do not put one in a command, a file, a notebook or a chat.
   The person stores it themselves: `python -m s3m_client --enclave <open|moderate> token store` (hidden prompt). You may run `token check`: it prints who the token is for, never the token.
2. **Dry run first, and ask before anything that spends or creates.** These calls are dry runs unless `--yes` (CLI) or `confirm=True` (Python): `job submit`, `job cancel`, `cluster provision`,
   `cluster extend`, `cluster delete`. Show the person the dry-run output and wait for a clear yes to *that* action before adding `--yes`. A yes to one submit is not a yes to the next.
   Job submits spend their project's allocation; `cluster delete` cannot be undone.
3. **Say the queue before every Frontier submit.** Frontier has four queues (`batch`, `extended`, `debug`, `develop`) and the client has no default on purpose. Tests of tools and APIs belong in `develop`; real runs in `batch`.
4. **Stay inside the approved scope** ([SCOPE.md](SCOPE.md)): tokens, status and jobs in Open (Odo) and Moderate (Lux, Frontier); **streaming in Open only**. Streaming in Moderate is not approved yet (OLCF is working on it): the client refuses
   `--enclave moderate` for `cluster` and `stream`, and you must not work around that or add Moderate streaming.
5. **No personal or project data in the repository.** Use placeholders (`abc123`, `<you>`). Never commit tokens, `valkey-*.json` credential files, `.local/`, wheels or outputs in notebooks (the tests check some of this).
6. **Do not push, publish, or run `git` history rewrites** unless the person asks. Do not add Co-Authored-By lines unless they ask.

## Where things are

| You need | Look at |
|---|---|
| What is approved and what is not | [SCOPE.md](SCOPE.md) |
| Every client command and Python function | [docs/client-reference.md](docs/client-reference.md) |
| Tokens (how to get, store, check) | [docs/01-tokens.md](docs/01-tokens.md) |
| Errors and fixes | [docs/04-troubleshooting.md](docs/04-troubleshooting.md) |
| The lessons | `lessons/NN_*/README.md` (terminal) and `notebooks/` (Jupyter) |
| The MCP server (optional) | [docs/mcp.md](docs/mcp.md); code in `s3m_mcp/` |

## Commands you will use

```bash
python -m s3m_client status                                   # public, no token
python -m s3m_client --enclave open token check               # who the token is, never the token
python -m s3m_client --enclave moderate job queues --resource frontier   # the queues (no token needed)
python -m s3m_client --enclave open job whoami
python -m s3m_client --enclave open job jobs --resource odo
python -m s3m_client cluster list                             # streaming: Open only
pytest tests                                                  # needs redis-server; the MCP tests need requirements-mcp.txt
```

`--resource` may come before or after `job ...`. The lesson scripts (`lessons/02_first_job/submit_hello.py`, `lessons/08_job_on_odo/submit_job.py`) build the JobSpec and are dry runs without `--yes`.

## Facts that save you time

- **Jobs run as `<project>_auser`**, not as the person. Work folders need group access (`scripts/prepare_workdir.sh`). `HOME` is empty. There is **no file API**: output is read over ssh.
- **Do not put single quotes in a JobSpec command**: S3M wraps the arguments in single quotes when it builds the batch script.
- **Lux refuses a job with no GPU request** (a bare `502`): the client asks for one. Frontier ignores `gpu_cores_per_process`; launch GPU tasks with an explicit `srun`.
- **Limits:** Odo runs at most 4 jobs per project; Frontier `develop` allows 1 running job per user. A rejected or queued submit often just means that.
- **Moderate ssh uses an RSA passcode that works once.** Use one ssh connection for a step; ask the person to type the passcode.
- **An S3M streaming cluster user may run only stream commands (`X*`) and `PING`.** `SET`/`GET` fail with `NoPermissionError`. Streams cannot be deleted: use a new run name for every run (`streams.new_run_name`).
- **The clusters' TLS certificate has expired** (known issue). The workaround `REDIS_TLS_IGNORE_EXPIRY=1` skips only the expiry date. Tell the person before you set it.
- **Delivery is at least once**: write consumers that are safe to repeat; acknowledge after the work.

## Changing the code

- Client in `s3m_client/`; keep it dependency-light (`redis`, `requests`, `certifi`). Add a test in `tests/` for every change (`tests/conftest.py` starts a local Redis that mimics a cluster's stream-only permissions).
- Notebooks ship without outputs and never hold a token; keep every risky cell a dry run until its switch is flipped.
- Run `pytest tests` before saying a change works, and say what you ran.

## If the `s3m-tutorial` MCP server is connected

Use its tools instead of the shell for the same operations (`get_status`, `job_*`, `cluster_*`, `stream_*`). Anything that changes something returns a **preview** until `confirm=True`: show the preview, say what it spends or changes, and confirm only after the user agrees to **that** action. The tools never return a token or a cluster password, and you must not look for them. Do not add tools that go beyond what the lessons teach (see SCOPE.md).
