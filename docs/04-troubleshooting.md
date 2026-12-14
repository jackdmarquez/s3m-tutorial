# Troubleshooting

Find your message in the first column.

## Token and API (both enclaves)

| You see | Cause | Fix |
|---|---|---|
| `HTTP 401 ... token expired, wrong enclave, or missing the permission` | Token expired, made for the other enclave, or without the permission | `python -m s3m_client [--enclave moderate] token check`; create a new token ([01-tokens](01-tokens.md)) |
| `HTTP 403` | The token lacks the permission for this call | New token with the streaming (`data-streaming`) or job (`iri-frontend-<enclave>`) permission |
| `no token file at ...` | Token not stored | `python -m s3m_client token store --from-clipboard` |
| `... is mode 644; others can read it` | File permissions too open | `chmod 600 <the file>` |
| `HTTP 4xx ... name` on provision | Cluster name rejected | 2-21 characters, lowercase letters, digits, dashes; start with a letter |
| `HTTP 409` or "already exists" on provision | The name is taken in your project | Choose another name (add your initials) |
| `... already exists; move it away first` | You already have a credentials file for that name | Keep it, or `cluster creds NAME --force` to rebuild it from the cluster, or use another name |
| You lost the credentials file | | `python -m s3m_client cluster creds NAME` rebuilds it from the cluster's status (needs your token) |
| Network error / timeout | Offline, VPN, or a firewall | Open `https://s3m.olcf.ornl.gov/olcf/v1alpha/status` in a browser; if it loads, retry |

## Connecting to the cluster

### The TLS certificate has expired

```
ssl.SSLCertVerificationError: ... certificate has expired
```

**Known issue.** The certificate of `*.streamio.s3m.olcf.ornl.gov` ran out on **2026-10-07** and had not been
renewed when this tutorial was written (2026-12-10). Check the current state:

```bash
python -m s3m_client cluster tls --cluster mycluster
```

While it says `expired`, set this in every terminal that connects:

```bash
export REDIS_TLS_IGNORE_EXPIRY=1
```

This skips **only the expiry date**. The certificate chain and the host name are still verified, so you
are still sure you talk to the right server; verification is never turned off. Only the exact value `1` counts.
When `cluster tls` says `ok`, remove the variable. (Instructors: ask OLCF to renew the certificate before the
event; see the [instructor guide](instructor-guide.md).)

### Other connection problems

| You see | Cause | Fix |
|---|---|---|
| `NoPermissionError: ... no permissions to run the 'set' command` (or `get`, `del`, `exists`, `type`) | S3M's cluster user may run **only stream commands** | Use `XADD`/`XREAD...` only; use the client's helpers. Never delete a stream: use a new run name |
| `ConnectionError ... Name or service not known` right after provisioning | The cluster is not ready yet | Wait a minute; `cluster status NAME` until `healthStatus` is `healthy` |
| `AuthenticationError` | Wrong or old credentials file | Provision again (new name) or get the right file from your instructor |
| `ConnectionError: Error 61 / timed out` | Network blocks port 443 to `*.streamio.s3m.olcf.ornl.gov` | Try another network; from a corporate network ask IT |
| `ResponseError: BUSYGROUP` | You created a group that exists | Harmless; the helpers ignore it |
| `ResponseError: no such key` on `stream info` | The run name has no data yet or is mistyped | Check the name the producer printed |
| `CERTIFICATE_VERIFY_FAILED` in other tools on macOS | python.org Python has no CA bundle | `export SSL_CERT_FILE=$(python -m certifi)` |
| The consumer prints nothing | No producer yet, a different `--run`, or the group already read everything | Same `--run` as the producer; `stream info --cluster NAME RUN` shows `lag` and `pending` |
| Consumer never stops | The producer never called `finish()` (it crashed or you pressed Ctrl-C) | `python -m s3m_client stream send --cluster NAME RUN x=1` does not finish it; start the consumer with `--max-wait 30`, or run the producer again with a **new** run name |

## Jobs (lessons 2, 3, 8)

| You see | Cause | Fix |
|---|---|---|
| Submit answers `HTTP 401` | Token expired, wrong enclave, or without `iri-frontend-<enclave>` | New token for that enclave with the job permission |
| `HTTP 502 ... Batch job submission failed` on **Lux** | No GPU request | `submit_hello.py` adds one; in your own JobSpec set `gpu_cores_per_process: 1` |
| `ERROR: Frontier has several queues; choose one with --queue` | The client does not guess a Frontier queue | `--queue batch\|extended\|debug\|develop` (`job queues` lists them with limits) |
| `ERROR: lux has no queue 'extended'` | Lux has only `batch` | Leave `--queue` out |
| Submit on **Frontier develop** or **debug** is rejected | You already have one running (develop: 1 running + 1 eligible; debug: 1 job in any state) | Wait for it, or cancel it |
| A Lux multi-GPU job asks `More processors requested than permitted` | `process_count` smaller than the `srun` tasks | `--gpus N` sets `process_count=N`; keep `srun` tasks at most N |
| `ssh` to Frontier asks again for a passcode | An RSA tokencode works only once | Wait for the next code; use one ssh connection per step |
| `ValueError: in the open enclave the resources are ...` | Resource and `--enclave` disagree | `frontier` and `lux` need `--enclave moderate` |
| `streaming is Open-enclave only` | `--enclave moderate` with `cluster` or `stream` | Streaming in Moderate is not part of this tutorial ([SCOPE.md](../SCOPE.md)) |
| Job stays `queued` | Odo allows **4 running jobs per project** at once; others wait their turn (the API gives no reason) | Wait, or ask who else in the project is running jobs |
| `out.<id>` is not written at all | The job could not write to the workdir (it runs as `<project>_auser`) | Re-run `scripts/prepare_workdir.sh` (or `stage.sh` in lesson 8): it sets `g+rwx` on every folder down to the workdir |
| `Permission denied` on `.valkey-creds.json` | The group cannot read it | `chmod 640` it; the folder chain needs `g+rx`; the workdir's group must be the project's group |
| `no redis module: run scripts/get_wheels.sh` | The node's Python has no `redis` | `scripts/get_wheels.sh`, then `stage.sh` again |
| `More processors requested than permitted` | You used `srun -n` in a one-task job | `run_job.sh` uses plain background processes for this reason |
| `stage.sh`: `chmod: changing permissions of '...': Operation not permitted` | A folder in the chain, often the workdir itself, belongs to someone else (for example it was created by an earlier job, which runs as `<project>_auser`) and you cannot chmod what you do not own | Current `stage.sh` skips folders you do not own and continues if you can still write there. Check with `ssh $ODO_LOGIN "ls -ld $ODO_WORKDIR"`. If you cannot write there, use a new `ODO_WORKDIR` (a folder you create) |
| Lesson 8 job **fails in about 2 s with exit code 127** | `run_job.sh` is not in the job's workdir: `stage.sh` was skipped, or the job's workdir is not the `ODO_WORKDIR` you staged to | Run `stage.sh`; use the same folder for both; read `err.<jobid>` over ssh |
| Lesson 8 job **fails in 1-2 s with no exit code** | The job runs as `<project>_auser` and could not write `out.<jobid>` in the workdir: the folder is not group-writable (an older `stage.sh` left it `drwxr-s---`) | Run the current `stage.sh` again; `ls -ld $ODO_WORKDIR` must show group `rwx` (`drwxrws---` or similar) |
| Lesson 8 job ends with exit code 2 | The `redis` package is missing in the job | `scripts/get_wheels.sh`, then `stage.sh` again |
| A consumer ends with exit code 3 | It waited `--max-wait` seconds and the producer never finished | Check the run name; start the producer; raise `--max-wait` |
| Job ends `completed` but `results-<id>/` is empty | Consumers started after the producer had already finished and another consumer of the same **group** took everything, or wrong run name | Look in all the `*.jsonl` files; use a fresh run name |
| `$HOME` is empty in the job | Normal for `<project>_auser` | `run_job.sh` sets `HOME=/tmp` if empty |

## Still stuck

Collect: the exact command, the full message (secrets are never in it), `python -m s3m_client --version`,
and `python -m s3m_client token check` output. Ask the instructor, or write to help@olcf.ornl.gov.
