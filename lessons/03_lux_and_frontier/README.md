# Lesson 3 · Jobs on Lux and Frontier (Moderate enclave)

**You end with:** a job on **Lux** (one GPU, then several) and on **Frontier** (in the queue you choose). **Time:** 40 min (Lux 25, Frontier 15).
**Needs:** lesson 2; a **Moderate** account with an **RSA SecurID** token (ssh to the login node); a **Moderate** S3M token; an allocation.

**Jobs only.** Streaming in Moderate (a job on Lux or Frontier reading or writing an S3M stream) is **not approved for the general public**
and is not part of this tutorial ([SCOPE.md](../../SCOPE.md)). Everything below is about submitting and following jobs.

## What is the same, what differs

| | Odo (Open) | **Lux** (Moderate) | Frontier (Moderate) |
|---|---|---|---|
| Token | Open | **Moderate**, `iri-frontend-moderate` | same Moderate token |
| Client | `job ...` | `--enclave moderate job ... --resource lux` | `--enclave moderate job ... --resource frontier` |
| ssh to prepare the folder | password | **RSA passcode** (once per code) | RSA passcode |
| Work folder | `/gpfs/wolf2/...` | `/lustre/orion/<project>/proj-shared/...` (Orion) | same Orion folder |
| Queues | `batch` | `batch` (the only one) | `batch`, `extended`, `debug`, `develop`: **you must choose** |
| GPU request | no | **required** | needed for GPU tasks |
| What you get | whole node | **a GPU slice** of a shared node | whole node |

Lux mounts Orion, the same filesystem as Frontier, so **one folder serves both** and you prepare it through a Frontier login node.

## Part A: Lux

### What Lux is

Lux is a GPU system: **AMD MI355X, 8 GPUs per node**, 128 CPU cores in 8 NUMA domains (16 cores each, one GPU per domain), about 3 TB of memory per node, no
hyperthreads. It has **one partition, `batch`** (up to 24 hours). Nodes are **shared in GPU slices**: ask for 1 GPU and you get its 16 cores and a share of the memory,
and other people's jobs run on the other GPUs of the same node. Ask for 8 and you have the node.

*(This is the layout as of late 2026; it may change. `python -m s3m_client status` tells you whether Lux is up.)*

| Facts worth knowing | |
|---|---|
| **A job with no GPU request is refused** | S3M answers a generic `502 ... Batch job submission failed`, with no reason. The script always asks for GPUs |
| 1 GPU = **16 CPUs**; 2 GPUs = 32 CPUs, and so on | |
| `exclusive` has no effect | A 1-GPU job gets a slice even though S3M sends `exclusive: true` |
| A plain `srun` already binds each task to one GPU and its local cores | No `--threads-per-core` workaround is needed (that is Frontier and Odo) |
| Each task sees `ROCR_VISIBLE_DEVICES=0` | Renumbering inside the task: each task still has a **different** physical GPU |
| Short jobs start fast | Backfill: a few minutes of wait is typical, but there is no promise |
| Software: `module load rocm` | Check `module avail rocm` for the versions |

### Steps

1. **Token** and status:
   ```bash
   python -m s3m_client --enclave moderate token check
   python -m s3m_client status                                  # lux and frontier
   python -m s3m_client --enclave moderate job whoami
   python -m s3m_client --enclave moderate job queues --resource lux
   ```
2. **Prepare the folder**, once, through Frontier (RSA passcode; one ssh connection):
   ```bash
   export FRONTIER_LOGIN=<your moderate user>@frontier.olcf.ornl.gov
   export SHARED_ROOT=/lustre/orion/<project>/proj-shared
   export WORKDIR=$SHARED_ROOT/<your user>/s3m-tutorial
   export PROJECT=<project>
   scripts/prepare_workdir.sh $FRONTIER_LOGIN $SHARED_ROOT $WORKDIR
   ```
3. **Lux, one GPU: dry run, then submit.** The dry run shows `gpu_cores_per_process: 1`, which is what satisfies Lux:
   ```bash
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --project $PROJECT --workdir $WORKDIR
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --project $PROJECT --workdir $WORKDIR --yes --wait
   ```
4. **Read the output** on Orion (RSA passcode again, or a session you already have):
   ```bash
   ssh $FRONTIER_LOGIN "cat $WORKDIR/out.<jobid>"
   ```
   Expect `user=<project>_auser`, a host like `lux0NN`, an empty `HOME`.
5. **Lux, several GPUs, one task per GPU.** Four GPUs means four tasks, each on a different GPU with its own cores:
   ```bash
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --gpus 4 --project $PROJECT --workdir $WORKDIR
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource lux --gpus 4 --project $PROJECT --workdir $WORKDIR --yes --wait
   ```
   The output has four `task N cpus ... ROCR_VISIBLE_DEVICES=0` lines. Every task shows `0` because the numbering restarts inside each task, but the
   **CPU lists differ**: 16 cores each, in different NUMA domains. That is how you see that each task has its own GPU.
6. **Follow and cancel**, as in lesson 2, with the Lux options:
   ```bash
   python -m s3m_client --enclave moderate job jobs --resource lux
   python -m s3m_client --enclave moderate job status <jobid> --resource lux
   python -m s3m_client --enclave moderate job cancel <jobid> --resource lux        # dry run; add --yes
   ```

### Try it on Lux

- Ask for `--gpus 8`: the whole node. Does it wait longer than 1 GPU? (More GPUs does not make a job start sooner.)
- Change the walltime with `--minutes`. What happens to a job that exceeds it? (`slurm_state` shows `TIMEOUT`; the API's `state` says `failed` with exit code 0.)
- Remove the GPU request: copy the dry-run JSON (or its `job_spec` object) to `spec.json`, delete `gpu_cores_per_process`, and run `python -m s3m_client --enclave moderate job submit spec.json --resource lux --yes`. You get the refusal described above.

## Part B: Frontier

Frontier is production, with **four queues that have different rules**. The client makes you pick one: there is no silent default, so you always know where the job goes.

```bash
python -m s3m_client --enclave moderate job queues --resource frontier
```

| `--queue` | What it is | Limits (OLCF policy) |
|---|---|---|
| `batch` | normal production queue | size bins (up to 91 nodes: 2 h); 4 eligible jobs per user |
| `extended` | long, small jobs | up to 24 h, up to 64 nodes; 1 running + 1 eligible job per user |
| `debug` | quick debugging, QOS `debug` | up to 2 h; **one job per user in any state**; no production work |
| `develop` | tests of tools and APIs, QOS `develop` | up to 2 h, 4 nodes; 1 running + 1 eligible per user; separate node pool |

Behind the names: `develop` is partition `service` + QOS `develop`; `debug` is partition `batch` + QOS `debug`; the QOS goes in `custom_attributes`. The script prints which one it
chose before it asks for anything. **Say which queue you use before every Frontier submit**: tutorial-sized tests belong in `develop`, real runs in `batch`.

1. **Dry run in `develop`, then submit** (the same folder works):
   ```bash
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource frontier --queue develop --project $PROJECT --workdir $WORKDIR
   python lessons/02_first_job/submit_hello.py --enclave moderate --resource frontier --queue develop --project $PROJECT --workdir $WORKDIR --yes --wait
   ```
   First line printed: `... queue=develop (queue_name=service, QOS develop) ...`.
2. **Compare the queues without submitting:** run the dry run with `--queue batch`, `extended` and `debug` and look at `queue_name` and `custom_attributes`.
3. In a class, **one develop job per user** is the limit: a rejected submission usually means you already have one.

### Beyond hello (when you write your own Frontier job)

- Frontier has 8 GCDs per node. Through S3M, `gpu_cores_per_process` does **not** reach Slurm on Frontier (seen on `develop`), so launch GPU tasks with an explicit
  `srun -n8 -c7 --threads-per-core=1 --gpus-per-task=1 --gpu-bind=closest` in your script. Lux does not need that.
- A plain `srun -c7` on Frontier and Odo binds badly because of hyperthreads; `--threads-per-core=1` fixes it.
- Always give `srun` an explicit `-n` inside a batch script.
- Load modules in the job with `bash -l` (the lesson scripts already do).

## Check yourself

- Why does Lux refuse a job with no GPU request, and how does the script satisfy it?
- What does a "GPU slice" mean for other users of the same node?
- Four tasks on four GPUs all print `ROCR_VISIBLE_DEVICES=0`. Why are they not all on the same GPU?
- Why does the client refuse to guess a Frontier queue?

→ Next: [Lesson 4 · Streaming cluster](../04_cluster/README.md) (Open token only).
