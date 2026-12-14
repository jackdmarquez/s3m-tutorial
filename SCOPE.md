# Scope: what this tutorial covers, and why

This tutorial teaches **S3M** (OLCF's Secure Scientific Service Mesh): tokens, resource status, running jobs, and streaming.
Not every part of S3M has the same approval, so the rule is written down here and built into the client.

## The rule

> Only features that OLCF has officially approved **for all users** go in this tutorial.
> Features **not yet approved for all users** stay out, even when they work.

## The map

| Area | Open enclave (Odo, Defiant, Wombat, Quokka) | Moderate enclave (Lux, Frontier) |
|---|---|---|
| Tokens, public status | **In** | **In** |
| **Jobs** (submit, follow, cancel) | **In** | **In** |
| **Streaming** (S3M streaming clusters, producers, consumers) | **In** | **OUT: not approved yet; OLCF is working on that approval** |

"Streaming in Moderate" means everything that uses an S3M streaming cluster from the Moderate side: the Moderate streaming API, a
Slurm job on Frontier or Lux that reads or writes a stream, Kubernetes pods on Lux that do, and any bridge between the two
enclaves through a stream.

## What is in

| Feature | Lesson |
|---|---|
| S3M tokens, one per enclave: create in myOLCF, store, check | 1 |
| Public status and downtimes of every resource (no token) | 2 |
| Jobs on **Open** systems (Odo): JobSpec, submit, follow, read output, cancel | 2 |
| Jobs on **Moderate** systems: **Lux** first (GPU slices, GPU request, several GPUs) and **Frontier** (you choose the queue: batch, extended, debug, develop). Same API, jobs only | 3 |
| Streaming API in **Open**: create, inspect, extend, delete a Valkey cluster | 4 |
| Producers, consumers, consumer groups, acknowledgements and recovery, from a laptop | 5-7 |
| A consumer in a job on **Odo (Open)**, fed live from your laptop | 8 |

## What is out (and stays out)

| Feature | Why |
|---|---|
| Any use of S3M streaming in the **Moderate** enclave (see above) | Not approved yet; OLCF is working on that approval |
| Moderate jobs that talk to a stream, K8s ⇄ Slurm bridges | Same |
| The native Slurm API of Moderate (`internal.s3m.olcf.ornl.gov`) | Not approved for production traffic; Moderate jobs go through the IRI API |
| Agents, MCP servers and GPU-sharing pools built on streams | Built on Moderate streaming or still in development; not part of the approved service yet |
| Globus transfers for big data | A different service; mentioned only as a pointer |
| Kubernetes on Lux | Not part of the approved offering yet, so not covered |

## How the client enforces it

- Streaming commands (`cluster ...`, `stream ...`) have **no way to select Moderate**: their URLs are the Open ones, and
  `--enclave moderate` with them is refused (`python -m s3m_client --enclave moderate cluster list` → "streaming is Open-enclave only").
- `job`, `token` and the job scripts accept `--enclave open|moderate`, and nothing else. A resource must belong to its enclave
  (`frontier` in Open is an error).
- The lessons that use a stream from a job (lesson 8) are fixed to Odo.

## Adding content later

1. Get **written** confirmation from OLCF that the feature is approved for all users.
2. Say in this file what was confirmed, by whom and when.
3. Only then add the lesson. A feature that works is not the same as a feature that is approved.

## Data rules

**Open:** data that may be public. **Moderate:** follow the Moderate rules of your project. In both: no export-controlled, sensitive or
personal data in job names, file names, environment variables, cluster names or messages. A stream lives in a server's memory and can be read by
anyone with the cluster's password.

*Status as of 2026-12-10, from the project team's information. Re-check with OLCF before every delivery.*
