# Lesson 2 · Status and your first job (Odo, Open enclave)

**You end with:** a job that ran on Odo because you asked S3M, with its output read back. **Time:** 30 min.
**Needs:** lesson 1 (Open token); an Odo account and an allocation in your project. No Odo access? Do steps 1-3 and 5 (dry run), then read on.

**Why:** S3M lets a program (your script, a workflow, an agent) submit and follow jobs with just a token and HTTPS, no ssh session to submit.
This lesson is the whole loop once, on the simplest system.

## Part A: look before you submit (no allocation spent)

1. **Is the system up?** The public status needs no token:
   ```bash
   python -m s3m_client status
   ```
   ```
   odo        open      OPERATIONAL  no downtime scheduled
   ```
   Check `downtime scheduled` before you plan a session.
2. **Who does S3M think you are?**
   ```bash
   python -m s3m_client job whoami
   python -m s3m_client job resources
   ```
   `whoami` shows `abc123_auser`: **jobs do not run as you but as this shared account of your project.** That one fact explains most
   surprises (step 4).
3. **Your recent jobs** (empty at first): `python -m s3m_client job jobs --resource odo`

## Part B: submit a job

4. **Prepare a folder the job can use.** The job runs as `<project>_auser`, so every folder down to your work folder needs group
   permissions. Your instructor gives the project id and paths; this asks for your Odo password once:
   ```bash
   export ODO_LOGIN=<your user>@login1.odo.olcf.ornl.gov
   export ODO_SHARED_ROOT=/gpfs/wolf2/olcf/<project>/proj-shared
   export WORKDIR=$ODO_SHARED_ROOT/<your user>/s3m-tutorial
   export PROJECT=<project>
   scripts/prepare_workdir.sh $ODO_LOGIN $ODO_SHARED_ROOT $WORKDIR
   ```
5. **Dry run.** Nothing is sent; it prints the request:
   ```bash
   python lessons/02_first_job/submit_hello.py --project $PROJECT --workdir $WORKDIR
   ```
   Read the **JobSpec**: `executable` and `arguments` (what runs), `directory` and `stdout_path` (where; `%j` becomes the job id),
   `resources.node_count`, and `attributes`: `queue_name` (`batch`), `account` (your project), `duration` (seconds).
6. **Submit for real** and follow it. Odo hands out a whole node, so this spends one node for about a minute:
   ```bash
   python lessons/02_first_job/submit_hello.py --project $PROJECT --workdir $WORKDIR --yes --wait
   ```
   States go `queued` → `active` → `completed`. Waiting in `queued` is normal.
7. **Read the output on Odo** (there is no file API; the files are on the cluster):
   ```bash
   ssh $ODO_LOGIN "cat $WORKDIR/out.<jobid> $WORKDIR/err.<jobid>"
   ```
   Expected (values vary):
   ```
   hello from S3M
   odo03
   user=abc123_auser
   uid=... gid=... groups=...
   SLURM_JOB_ID=45241
   HOME=[]
   done
   ```
   `user=<project>_auser` and an empty `HOME` are normal: put caches and temporary files in your work folder or `/tmp`.

## Part C: follow and cancel

8. ```bash
   python -m s3m_client job jobs --resource odo
   python -m s3m_client job status <jobid>
   ```
   `status` still finds a finished job. `slurm_state` is Slurm's own word (`COMPLETED`, `TIMEOUT`, ...). The API's `state` merges some of them:
   a job killed by the walltime shows as `failed` with exit code 0, so trust `slurm_state` there.
9. **Cancel.** Submit again with `--yes` (no `--wait`), then cancel it right away. Dry run first:
   ```bash
   python -m s3m_client job cancel <jobid>
   python -m s3m_client job cancel <jobid> --yes
   ```

## Things to know

- **Odo runs at most 4 jobs of a project at once.** The next ones wait in `queued`; the API does not say why.
- **Jobs and files belong to the project group.** If the output files do not appear, the job could not write to the folder: run `prepare_workdir.sh` again.
- Submitting and cancelling never retry by themselves, so a flaky network cannot submit twice.
- Your own scripts can use this loop: `from s3m_client import iri` ([client reference](../../docs/client-reference.md#iri)).

## Check yourself

- Which account does the job run as, and why does that matter for permissions?
- What does `--yes` change? What does the dry run show you?
- How do you find a job that already finished?

→ Next: [Lesson 3 · Jobs on Lux and Frontier](../03_lux_and_frontier/README.md) (Moderate account needed), or skip to [Lesson 4 · Streaming cluster](../04_cluster/README.md).
