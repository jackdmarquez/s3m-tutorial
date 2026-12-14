# Notebooks: a second way to follow the tutorial

The same lessons as the terminal, one step per cell, with the same client (`s3m_client`). Use them instead of the terminal lessons, or next to them: both leave the same files
(`~/.config/olcf/s3m-<enclave>.token`, `valkey-<cluster>.json`), so you can switch at any time.

| Notebook | Terminal lesson | Needs |
|---|---|---|
| [00_start](00_start.ipynb) | prerequisites | nothing |
| [01_tokens](01_tokens.ipynb) | 1 | an S3M token from myOLCF |
| [02_first_job](02_first_job.ipynb) | 2 | Open token, Odo account |
| [03_lux_and_frontier](03_lux_and_frontier.ipynb) | 3 | Moderate token, Moderate account + RSA |
| [04_cluster_and_hello](04_cluster_and_hello.ipynb) | 4, 5 | Open token with `data-streaming` |
| [05_live_data_and_groups](05_live_data_and_groups.ipynb) | 6, 7 | the cluster of 04 (or a local one) |
| [06_job_on_odo](06_job_on_odo.ipynb) | 8 | Odo account, notebooks 01, 02, 04 |
| [07_cleanup](07_cleanup.ipynb) | 9 | whatever you created |

## Run them

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r notebooks/requirements.txt
jupyter lab notebooks/
```

No allocation, no token? Notebook 05 runs against a local Redis that behaves like an S3M cluster (stream commands only):
`scripts/local_redis.sh start`, then `export S3M_CONFIG_DIR=$PWD/.local STREAM_CLUSTER=local` **before** starting Jupyter, and set `CLUSTER = "local"` in the first cell.

## Rules (the same as everywhere in the tutorial)

- **No token in a notebook.** Notebook 01 reads it with a hidden prompt and writes a private file (mode 600); nothing prints it. A test (`tests/test_notebooks.py`) fails if a notebook has outputs or looks like it holds a token.
- **Dry run first.** Every cell that submits a job or creates or deletes something has a switch (`YES`, `CONFIRM`, `DELETE_CLUSTER`) that is `False` until you change it.
- **Only approved features:** jobs in Open and Moderate, streaming in Open only ([SCOPE.md](../SCOPE.md)).
- Commit notebooks **without outputs**: *Kernel → Restart & Clear Outputs*.
