# Lesson 8 · A consumer inside a job on Odo

**You end with:** a Slurm job on Odo whose consumers process data that your laptop is producing *while the job runs*. **Time:** 35 min.
**Needs:** lessons 1, 2 and 4-7; an Odo account; a project with an allocation; an Open token with `iri-frontend-open`.
**Open enclave only:** this is streaming, so it runs on Odo; never on Frontier or Lux ([SCOPE.md](../../SCOPE.md)).

**Why:** this is the point of the service. The job starts, connects *out* to the cluster, and processes data the moment it appears.
Nothing is copied to the cluster beforehand.

```
 laptop: producer.py ──XADD──▶ [ cluster: <run>:data ] ◀──XREADGROUP── Odo job: 4 consumer processes
                                                                          └─ results-<jobid>/*.jsonl
```

> **Cost and limits.** Odo gives whole nodes, so this uses one node for as long as the job runs (a few minutes) from your project's allocation.
> **Odo runs at most 4 jobs of a project at the same time**, so in a class, do this lesson in **teams**, not one job per person
> ([instructor guide](../../docs/instructor-guide.md#lesson-8-with-many-people)).
> Nothing here submits a job until you add `--yes`.

## Why this lesson looks different

You cannot run a command on a compute node from your laptop. So you (1) copy a few files to Odo, (2) ask S3M to start a job that runs
them, (3) start the producer. Four things to understand first:

| Thing | Why |
|---|---|
| The job runs as **`<project>_auser`**, not as you | The files must be reachable through your **project group**: `stage.sh` sets `g+rwx` on every folder down to the workdir |
| The cluster password goes in a **file** (`.valkey-creds.json`, mode 640), not in the job's environment | Job environments are stored in the job record, visible to others; a file readable only by the project group is better. Delete it afterwards |
| The `redis` package goes with the job as **wheels** | Compute nodes may not have it and may not reach `pip` |
| The consumers are **plain background processes**, not `srun -n4` | A job from the S3M API may have one task; `srun -n4` is refused |

## Steps

1. **Wheels** (once, on your laptop): the Python `redis` package as files to ship with the job.
   ```bash
   scripts/get_wheels.sh
   ```
2. **Tell the scripts where Odo is.** Replace the placeholders (your instructor gives the project id and paths):
   ```bash
   export ODO_LOGIN=<your user>@login1.odo.olcf.ornl.gov
   export ODO_SHARED_ROOT=/gpfs/wolf2/olcf/<project>/proj-shared
   export ODO_WORKDIR=$ODO_SHARED_ROOT/<your user>/s3m-tutorial
   export PROJECT=<project>
   ```
3. **Stage the files** (one ssh connection: it asks for your Odo password once). Read [stage.sh](stage.sh) first; it is commented.
   ```bash
   lessons/08_job_on_odo/stage.sh $STREAM_CLUSTER
   ```
   It lists the workdir at the end: you should see `job_consumer.py`, `run_job.sh`, `s3m_client/`, `wheels/` and `.valkey-creds.json` (mode `-rw-r-----`).
4. **Choose a run name** that the job and the producer will share (a new one, since streams cannot be deleted):
   ```bash
   export RUN=odo-$USER-$(date +%Y%m%d-%H%M%S)
   ```
5. **Dry run the submit.** It only prints the request:
   ```bash
   python lessons/08_job_on_odo/submit_job.py --project $PROJECT --workdir $ODO_WORKDIR --run $RUN
   ```
   Read it: `executable` and `arguments` (what runs), `account` (your project), `queue_name` (`batch`), `duration` (600 seconds), `stdout_path` / `stderr_path`, and `environment` (if `REDIS_TLS_IGNORE_EXPIRY=1` is set in your terminal, `submit_job.py` forwards it to the job automatically).
6. **Start the producer first**, 2 minutes of data (60 readings, 2 s apart). The job can start before or after; the group reads from the start of the stream:
   ```bash
   python lessons/06_live/producer.py --run $RUN --count 60 --interval 2
   ```
7. **Submit for real** (second terminal) and follow it:
   ```bash
   python lessons/08_job_on_odo/submit_job.py --project $PROJECT --workdir $ODO_WORKDIR --run $RUN --yes --wait
   ```
   States go `queued` → `active` → `completed`. Waiting in `queued` is normal.
8. **Read the results** on Odo (the job's output files are not reachable through the API):
   ```bash
   ssh $ODO_LOGIN "cat $ODO_WORKDIR/out.<jobid>; wc -l $ODO_WORKDIR/results-<jobid>/*.jsonl; head -3 $ODO_WORKDIR/results-<jobid>/*.jsonl"
   ```

## Expected output

`out.<jobid>` shows the host, `redis-py 7.0.1`, four `connected to ...` lines and, at the end, per worker
`processed N messages in S s, mean M`, with N adding up to 60. Each line of `results-<jobid>/*.jsonl` has the message id, `seq`, `value` and
`delay_s` (sent on your laptop → processed on Odo). Expect about a second or less; it includes the clock difference between the two machines.

## Reading the result

- **60 results in total**, no duplicates in `seq`: the group divided the work.
- Four files, one per worker. The split is uneven; that is normal.
- The job ended by itself when the producer's done marker arrived.

## If it fails

See [docs/04-troubleshooting.md](../../docs/04-troubleshooting.md#jobs-lessons-2-3-8). Most common: wrong permissions on the workdir
(re-run `stage.sh`), expired token, job waiting behind the project's limit of 4.

## Do not

- Do not use `--yes` on `submit_job.py` until the dry run looks right.
- Do not leave the job waiting for a producer you forgot to start: it has a time limit and `--max-wait`, but it uses a node meanwhile.
- Do not copy the credentials file anywhere else.

→ Next: [Lesson 9 · Clean up](../09_cleanup/README.md)
