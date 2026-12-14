# Instructor guide

For whoever gives the tutorial: first to a small group, later at OLCF or to a larger audience.

## Before you agree to a date

1. **Re-confirm the scope with OLCF** (S3M team). [SCOPE.md](../SCOPE.md) says streaming is approved for the public in **Open** only.
   Confirm that is still true, and whether **jobs through the IRI API in Open and Moderate** (lessons 2-3, 8) and **creating clusters per user** are fine for the audience. Moderate streaming stays out.
2. **The TLS certificate.** `*.streamio.s3m.olcf.ornl.gov` expired on 2026-10-07 and was still expired on 2026-12-10.
   Attendees would have to set `REDIS_TLS_IGNORE_EXPIRY=1`, which teaches a bad habit to a public audience. Ask OLCF for the renewal before a public event
   and check with `python -m s3m_client cluster tls --host <any cluster host>`. If it cannot be renewed in time, keep the workaround and say plainly what it skips.
3. **Every attendee needs a token**, so every attendee needs a project with S3M enabled. For a class on one project, check that the project allows
   enough tokens and, if each person makes a cluster, enough clusters (the limits per project are **not documented**; ask, or test).
4. **Odo** is given through OLCF training events. For lesson 8 each attendee needs an Odo account and the instructor needs an allocation.

## Who needs what

| Audience | Lessons | Needs |
|---|---|---|
| Anyone with a laptop | 1, 4-7, 9 | project with S3M, Open token (`data-streaming`) |
| Those with an Odo account | 2, 8 | Odo account, allocation, Open token with `iri-frontend-open` |
| Those with a Moderate account (Lux, Frontier) | 3 | Moderate account + RSA, allocation, Moderate token with `iri-frontend-moderate` |
| Nothing available (no network, no accounts) | 5-7 on the local Redis | `scripts/local_redis.sh` ([prerequisites](00-prerequisites.md#rehearse-offline-optional)) |

Lesson 3 is **jobs only**. If someone asks about streaming from Frontier or Lux: it works, but it is **not approved for the public yet** (OLCF is working on that approval),
so it is not taught ([SCOPE.md](../SCOPE.md)).

## One cluster each, or one for everyone?

| | One cluster per person | One shared cluster |
|---|---|---|
| Setup | each runs lesson 4 | instructor runs it once and hands out the credentials file |
| Isolation | full | none: everyone sees every stream; run names must not collide (prefix with initials) |
| Risk | project cluster limits (unknown) | the password goes to everyone: send the file over a channel you trust, not on a slide |
| Cleanup | each deletes theirs | instructor deletes one |
| Memory | 1 GB each | 1 GB default (use `--ram 4` for a big class) shared by everyone |

Recommended: **one each** for 10 people or fewer, **shared** above that, with `--ram 4` and run names `tut-<initials>-...`.

## Lesson 8 with many people

Odo runs **at most 4 jobs of a project at once** and gives whole nodes. So:

- **Teams of up to 4**, one job per team; or
- the **instructor runs one job** and everybody produces to the same run name from their laptops (the workers' group splits the work); or
- do lesson 8 as a **demo** and let people run it after the class.

Lessons 2 and 3 also submit jobs: Odo allows 4 running jobs per project, **Frontier's develop QOS allows one running job per user**, and **Lux** hands out GPU slices of shared
nodes (cheaper, and many people can run at once), so Lux is the easiest system for a class. Stagger the Odo and Frontier submissions or let pairs share one job's output.

**Emphasis on Lux:** if the audience cares mostly about Lux, do Part A of lesson 3 in full (including `--gpus 4` and the "try it" items) and treat Frontier as a short comparison.

Each job costs one node for a few minutes. Set `--minutes` low (10) and tell people to start their producer *first*.

## Notebooks as a second option

`notebooks/` has one notebook per lesson block (00 to 07, see its README). People who prefer Jupyter can follow those while you teach from the terminal lessons; both leave the same
files, so nobody gets stuck switching. All risky cells (submit, create, delete) are dry runs until the participant flips a switch. Tell the room: **never paste a token into a cell**; notebook 01 uses a hidden prompt.

## One-hour talk

`slides/s3m-tutorial-1h.pptx` (22 slides, minutes in the speaker notes). A talk with short demos, not hands-on. Suggested shape:
S3M, the IRI API and scope (slides 1-8, 16 min) · tokens (6 min) · jobs: JobSpec, a first job on Odo, **Lux** and Frontier queues (20 min) · streaming: architecture,
five commands, groups and crash recovery (13 min) · certificate, data policy, clean-up (6 min) · questions (1-2 min). Demos to have ready: `token check`,
a dry-run JobSpec, one Lux job submitted beforehand, and the crash-and-recover run on the local Redis (`scripts/local_redis.sh`). Pointing people to the
repository so they can run the lessons later is the close.

## Suggested schedule (4 h 15 min with breaks)

| Time | Block | Slides |
|---|---|---|
| 0:00 | What S3M is (intro, architecture, feedback loop); scope; what you will build | 1-10 |
| 0:15 | Lesson 1 (tokens), the whole room at once; walk the room | 11-13 |
| 0:30 | Lesson 2 (status, first job on Odo) | 14-16 |
| 1:00 | Lesson 3: **Lux** (25 min), then Frontier and its queues (15 min), **only for those with Moderate accounts**; the others start lesson 4 | 17-20 |
| 1:40 | Break (10 min) | |
| 1:50 | Lesson 4 (cluster), concepts (streams, only-stream-commands) | 21-24 |
| 2:10 | Lesson 5 (hello) and 6 (live data) | 25-26 |
| 2:45 | Break (10 min) | |
| 2:55 | Lesson 7 (groups, crash, recovery) | 27-28 |
| 3:20 | Lesson 8 (streaming job on Odo), by teams | 29-30 |
| 3:50 | Pitfalls, data policy, clean-up (lesson 9), questions | 31-34 |

Tokens are the slowest part in any room: let people create them **the day before** (24-hour lifetime) and run `token check` at the start.

## Preflight checklist (the day before)

- [ ] OLCF confirmed the scope and the certificate status
- [ ] You ran **every lesson yourself**, against the real service, on a clean machine, the same day
- [ ] Every attendee has: Python 3.9+, the repository cloned, `pip install -r requirements.txt` done, a token and `token check` OK
- [ ] For lesson 8: Odo accounts, project id, `ODO_SHARED_ROOT`, an allocation, teams, `scripts/get_wheels.sh` run once and the wheels shared (or each attendee runs it)
- [ ] `https://s3m.olcf.ornl.gov/olcf/v1alpha/status` shows Odo `OPERATIONAL` and no downtime in the slot
- [ ] Fallback ready: `brew install redis` for everybody, or the instructor's laptop as a Redis server on the room's network
- [ ] Slides open on `slides/s3m-tutorial.pptx` (speaker notes have the timing and the common mistakes)

## Common mistakes to watch for

| In the room | Cause |
|---|---|
| "401" on every call | Token expired, or a token of another enclave |
| Token created with no streaming permission | Skipped the permission checkboxes |
| Pasted the token into chat or on screen | Remind them to rotate it (it is short-lived) |
| "certificate has expired" | Missing `REDIS_TLS_IGNORE_EXPIRY=1` in this terminal |
| Consumer prints nothing | Different `--run`, or a new terminal without `STREAM_CLUSTER` |
| Consumer never stops | The producer was interrupted (no done marker) |
| Job pending | The project's 4-job limit |
| Everyone's job fails the same way | A permissions problem in the shared workdir: fix it once, as the instructor |

## After the event

- [ ] Everyone ran lesson 9; check `python -m s3m_client cluster list` shows no leftover clusters
- [ ] The shared `.valkey-creds.json` files on Odo are removed
- [ ] Update the troubleshooting table with any new messages
