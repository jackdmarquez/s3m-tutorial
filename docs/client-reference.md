# Client reference: `s3m_client`

A small Python package. Every lesson uses it, and you can import it in your own code. Python 3.9+,
dependencies `redis`, `requests`, `certifi`. Run it as `python -m s3m_client`.

**Design rules**

1. **Jobs in Open and Moderate; streaming in Open only.** Streaming commands cannot select Moderate ([SCOPE.md](../SCOPE.md)).
2. **Secrets stay hidden.** Tokens and passwords are never printed; error messages are scrubbed.
3. **Dry run by default** for anything that changes state or spends allocation. Add `--yes`.
4. **Reads retry, changes never do**, so a flaky network cannot create, delete or submit twice.
5. **Stream commands only** (`X*`, `PING`), because that is all an S3M cluster user may run.

## Files and environment

| Name | Meaning | Default |
|---|---|---|
| `~/.config/olcf/s3m-open.token` | your Open token (mode 600) | |
| `~/.config/olcf/s3m-moderate.token` | your Moderate token (mode 600) | |
| `~/.config/olcf/valkey-<cluster>.json` | a cluster's credentials (mode 600) | |
| `S3M_CONFIG_DIR` | folder for both files | `~/.config/olcf` |
| `S3M_TOKEN_FILE` | exact token file (for the enclave in use) | `<config dir>/s3m-<enclave>.token` |
| `REDIS_TLS_IGNORE_EXPIRY=1` | skip only the certificate **expiry date** | unset |
| `STREAM_CLUSTER` | default `--cluster` for the lesson scripts | unset |

The credentials file is the provision answer: JSON with `url` (`rediss://user:password@host:443`),
`username`, `password`.

## Command line

Global options (go **before** the command): `--enclave open|moderate` (default `open`; for `token` and `job`), `--token-file PATH`, `--version`. `--help` on any command.

### `status` (no token)

`status [RESOURCE]` prints every resource's enclave, status and next scheduled downtime (`GET https://s3m.olcf.ornl.gov/olcf/v1alpha/status`).

### `token`

| Command | Does |
|---|---|
| `token store [--from-clipboard]` | Saves a token you copied for `--enclave` (mode 600), clears the clipboard if used, then checks it. Without the flag: hidden prompt |
| `token check` | Asks S3M what the token allows and when it ends; verdict on enclave, job permission (`iri-frontend-<enclave>`) and streaming permission (Open). Exit 0 = usable |

### `cluster`

| Command | Request | Notes |
|---|---|---|
| `cluster backends` | `GET .../list_backends` | Kinds and sizes S3M offers |
| `cluster list` | `GET .../redis/list_clusters` | Your project's clusters |
| `cluster status NAME` | `GET .../redis/cluster/NAME` | Health, resources, time left. Passwords hidden |
| `cluster creds NAME [--force]` | `GET .../redis/cluster/NAME` | Rebuilds `valkey-NAME.json` (mode 600) from the cluster's status. Use it if you lose the file or join an existing cluster of your project |
| `cluster provision NAME [--cpus 1] [--ram 1] [--wait] [--yes]` | `POST .../redis/provision_cluster` | Dry run without `--yes`. Saves `valkey-NAME.json` (mode 600), never overwrites. `--wait` polls until `healthy` |
| `cluster extend NAME [--yes]` | `POST .../redis/extend/NAME` | Restarts the 7-day countdown |
| `cluster delete NAME [--yes]` | `DELETE .../redis/cluster/NAME` | Removes the cluster and all its data. Does not remove your credentials file |
| `cluster tls [--cluster NAME \| --host H]` | TLS handshake only | Reports `ok`, `expired` or `failed`. No login |

Base URL: `https://s3m.olcf.ornl.gov/olcf/open/v1alpha/streaming`; the token goes raw in `Authorization`. `kind` is `valkey-general`.

### `stream` (needs `--cluster NAME` or `--creds FILE`)

| Command | Does |
|---|---|
| `stream ping` | Connect, log in, PING; times the first (with TLS and login) and a second PING |
| `stream send RUN k=v ...` | Adds one message to `RUN:data` (adds `t_sent` and `source`) |
| `stream tail RUN [-f] [--from-start] [--count N]` | Prints the last N messages; `-f` keeps following |
| `stream info RUN` | Length, finished?, and per group: pending, lag, consumers and how long each has been idle |

### `job` (IRI API v2; `--enclave open|moderate`, `--resource`)

Resources: Open `odo` (default), `defiant`, `wombat`, `quokka`; Moderate `frontier`, `lux`. Base URLs
`https://amsc-open.s3m.olcf.ornl.gov/api/v2` and `https://amsc-moderate.s3m.olcf.ornl.gov/api/v2`; header `Authorization: Bearer <token of that enclave>`.

| Command | Request | Does |
|---|---|---|
| `job whoami` | `GET /account/whoami` | Your account (`<project>_auser`) and enclave |
| `job resources` | `GET /status/resources` | Status of this enclave's resources |
| `job queues [--resource R]` | (local table) | The queues you can ask for: Frontier `batch`, `extended`, `debug`, `develop`; Lux and Odo `batch`. Frontier's QOS goes in `custom_attributes` |
| `job jobs [--limit N]` | `POST /compute/status/<resource>` | Your recent jobs that Slurm still holds |
| `job status JOB_ID` | `GET /compute/status/<resource>/<id>?historical=true` | One job; finished jobs still resolve |
| `job submit SPEC.json [--yes] [--wait] [--poll S]` | `POST /compute/job/<resource>` | Dry run without `--yes`. Spends allocation |
| `job cancel JOB_ID [--yes]` | `DELETE /compute/cancel/<resource>/<id>` | Dry run without `--yes` |

The lesson scripts `lessons/02_first_job/submit_hello.py` (`--queue`, `--gpus`) and `lessons/08_job_on_odo/submit_job.py` build the JobSpec for you.
`--queue` is **required on Frontier** (four queues with different limits) and rejected where it does not exist (`lux` has only `batch`).

## Python API

```python
from s3m_client import api, auth, conn, iri, status, streams
```

### `auth`

| | |
|---|---|
| `token_path(override=None) -> Path` | Where the token file is |
| `read_token(path=None) -> str` | The token; raises `TokenError` (with the fix) if missing, empty or readable by others |
| `store_token(raw, path=None) -> Path` | Cleans and stores a token (mode 600; keeps `.prev`) |
| `clean(raw) -> str` | Removes `Bearer`, `Authorization:` and whitespace |
| `config_dir() -> Path` | The config folder |

### `api.StreamingAPI(token=None, *, token_file=None, timeout=30)`

| Method | |
|---|---|
| `whoami()` | Token introspection |
| `backends()`, `list_clusters()`, `cluster(name)` | Reads (retried) |
| `wait_healthy(name, timeout=300, poll=5)` | Blocks until `healthStatus == "healthy"` |
| `provision(name, *, cpus=1, ram_gbs=1, confirm=False)` | Dry run unless `confirm=True` |
| `extend(name, *, confirm=False)`, `delete(name, *, confirm=False)` | Same |

Module functions: `creds_path(name)`, `save_credentials(name, answer, overwrite=False)` (accepts the provision answer or the status answer), `normalize_credentials(answer)`, `redact(obj)`,
`check_name(name)`. Errors: `APIError` (`.status`, `.body`, `.url`; the message has a hint for 401/403).

```python
s = api.StreamingAPI()
resp = s.provision("demo-ab", confirm=True)        # {"url": ..., "username": ..., "password": ...}
api.save_credentials("demo-ab", resp)              # mode 600
s.wait_healthy("demo-ab")
```

### `conn`

| | |
|---|---|
| `connect(creds, *, timeout=30, check=True) -> redis.Redis` | `creds` is a file path or a dict with `url`. Pings unless `check=False` |
| `load_credentials(path) -> dict` | |
| `describe(url) -> "host:port"` | Safe to print |
| `tls_check(host, port=443) -> (state, detail)` | `ok`, `expired` or `failed` |
| `tls_options(url) -> dict` | The kwargs given to redis-py (certifi CA bundle; expiry skip if `REDIS_TLS_IGNORE_EXPIRY=1`) |

### `streams`

```python
r = conn.connect("~/.config/olcf/valkey-demo-ab.json")
run = streams.new_run_name("exp")                   # "exp-20261210-101500"

p = streams.Producer(r, run, maxlen=100_000)
p.send({"seq": 1, "value": 3.14})                   # XADD <run>:data; adds t_sent, source
p.finish()                                          # XADD <run>:done

c = streams.Consumer(r, run, group="workers", consumer="w1")
for msg in c.messages(count=1, max_wait_s=300):     # stops when finished and drained
    print(msg.id, msg.fields, msg.age_s)
    msg.ack()                                       # after the work
```

| | |
|---|---|
| `Producer(client, name, maxlen=100000)` | `.send(fields) -> id`, `.finish() -> id` |
| `Consumer(client, name, group, consumer=None)` | Creates the group at the start of the stream if needed |
| `.read(count=10, block_ms=5000) -> [Message]` | Entries nobody in the group has been given |
| `.messages(count=10, block_ms=5000, max_wait_s=3600)` | Generator; ends when the producer finished and nothing is left, or after `max_wait_s` of silence |
| `.reclaim(min_idle_s=60, count=100) -> [Message]` | Entries given to others and idle at least that long |
| `.is_done() -> bool` | Has the producer called `finish()`? |
| `Message` | `.id`, `.fields` (strings), `.ack()`, `.age_s` (needs the two clocks to agree) |
| `stream_info(client, name) -> dict` | What `stream info` prints |
| `new_run_name(prefix="tut")`, `keys(name)` | |

### `status`

`status.resources() -> list[dict]` (name, securityEnclave, status, upcomingDowntimes; no token), `status.summary_lines(items, only=None)`.

### `iri`

```python
from s3m_client import iri
c = iri.IRIClient("moderate", "lux")                        # token from ~/.config/olcf/s3m-moderate.token
spec = iri.build_jobspec("echo hi; sleep 20", name="demo", account="abc123", workdir="/lustre/orion/abc123/proj-shared/me/t",
                         gpus_per_process=1)                # Lux needs a GPU request
c.submit(spec)                                              # dry run: returns the request, sends nothing
job = c.submit(spec, confirm=True)                          # really submits (spends allocation)
final = c.wait(job["id"], poll=15)                          # {"state": "completed", "exit_code": 0, ...}
```

| | |
|---|---|
| `IRIClient(enclave="open", resource=None, *, token=None, token_file=None, timeout=30)` | Raises `ValueError` if the resource does not belong to the enclave |
| `.whoami()`, `.resources()`, `.jobs(limit=20, offset=0)`, `.status(job_id, historical=True)` | Reads (retried) |
| `.submit(spec, confirm=False)`, `.cancel(job_id, confirm=False)` | Dry run unless `confirm=True`; never retried |
| `.wait(job_id, timeout=1800, poll=15, on_state=None)` | Polls to completed/failed/canceled; `{"state": "completed?"}` if the job vanished (check the output files) |
| `iri.QUEUES`, `iri.resolve_queue(resource, queue=None)` | The queue table and its lookup: `resolve_queue("frontier", "develop")` → `("develop", "service", {"qos": "develop"})`. Raises `ValueError` listing the valid names; Frontier has no default |
| `iri.build_jobspec(command, *, name, account, workdir, queue="batch", resource=None, minutes=10, nodes=1, gpus_per_process=None, process_count=None, custom_attributes=None, environment=None)` | A JobSpec that runs `command` in `workdir`; with `resource="frontier", queue="develop"` it fills in `queue_name` and the QOS; output to `out.%j`, `err.%j`. `custom_attributes` values are strings (`{"qos": "develop"}`) |
| `iri.summarize(answer) -> dict` | id, state, slurm_state, exit_code, name, nodes, elapsed_s |

Notes: `exit_code` is 0 for a job killed by its walltime and for a cancel; use `slurm_state` (`TIMEOUT`, `CANCELLED`) to tell. Jobs run as `<project>_auser`.

## Exit codes

`0` success · `1` an error (message printed) · `2` bad usage, or `cluster tls` found a problem · `130` Ctrl-C.
