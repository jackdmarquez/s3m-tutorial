# Concepts

Read this once before lesson 5, or when something in a lesson surprises you.

## The problem

A simulation or an instrument makes data **over time**. The program that analyses it is already
running, perhaps on a compute node with an expensive allocation. Copying files and starting the
analysis afterwards wastes the time between "data exists" and "analysis begins". A **stream** lets the
producer push each piece of data as soon as it exists, and lets the analysis pull it as soon as it
can.

## S3M streaming in one paragraph

S3M can create for your project a small **Valkey** server (Valkey is an open-source, Redis-compatible
database). It has a public name, TLS on port 443, and its own username and password. Producers and
consumers connect to it **outbound**, from anywhere that can reach it (your laptop, a job on Odo). You
never open a port on your own machine. S3M manages the server: you ask for it, use it, extend it or delete it.

The server keeps its data **in memory** (a default cluster has 1 CPU and 1 GB). It is for messages
(bytes to megabytes each), not for gigabytes of files. For big data, send *where the file is*, not the
file.

## Streams

A Redis **stream** is a log that only grows. Each entry has an **ID** (`<milliseconds>-<sequence>`,
made by the server, increasing) and **fields** (a small set of name/value pairs).

| Command | Does | In the client |
|---|---|---|
| `XADD key * f v ...` | append an entry; the server picks the ID | `Producer.send()` |
| `XLEN key` | how many entries | |
| `XRANGE key - +` | read entries by ID range | `stream tail` |
| `XREAD BLOCK ms STREAMS key id` | wait for entries newer than `id` | lesson 5 |
| `XGROUP CREATE key group 0` | create a consumer group starting at the beginning | `Consumer(...)` |
| `XREADGROUP GROUP g c STREAMS key >` | give me entries nobody in the group has been given | `Consumer.read()` |
| `XACK key group id` | I finished this entry | `Message.ack()` |
| `XAUTOCLAIM key group c idle 0-0` | take entries someone was given but never acknowledged | `Consumer.reclaim()` |
| `XINFO ...` | groups, consumers, pending counts | `stream info` |
| `XTRIM key MAXLEN n` | drop the oldest entries | `Producer(maxlen=...)` |

### Consumer groups: sharing the work

Without a group, every reader sees every entry. With a **group**, each entry is given to **one**
member. Add members and the work divides; the group remembers where it is, so a member that starts
late still gets what was sent before.

```
 stream:  m1 m2 m3 m4 m5 m6 ...
 group "workers":   w1 ← m1, m4      w2 ← m2, m5      w3 ← m3, m6
```

### Acknowledging and recovering

An entry given to a member is **pending** until the member sends `XACK`. Acknowledge **after** the work is
done. If the member dies first, the entry stays pending; another member can `XAUTOCLAIM` it after it has
been idle long enough. This gives **at-least-once** delivery: an entry is never lost, but after a crash
it may be processed twice. Write your processing so a repeat is harmless (for example, name each
output by the entry's ID, so a second write overwrites the first).

### The "done" marker

Consumers need to know when to stop. The client uses a second stream, `<run>:done`, that receives
**one** entry when the producer calls `finish()`. A consumer reads that marker **before** each read, so an
entry sent just before the marker cannot be missed.

### Run names

A **run** is one experiment: `<run>:data` and `<run>:done`. Use a new run name for every run
(`new_run_name()` makes one from the date and time).

## Two limits of the S3M cluster you must know

1. **You may run only stream commands (`X*`) and `PING`.** `SET`, `GET`, `DEL`, `EXISTS` and `TYPE` are refused with
   `NoPermissionError`. So flags are streams (the done marker), and you cannot "reset" a stream by deleting it.
   (Observed on a real cluster in December 2026. `scripts/local_redis.sh` and the tests reproduce it.)
2. **A stream cannot be deleted**, only trimmed (`XTRIM`) or aged out with `MAXLEN` when sending. Hence one run name per run.
   Deleting the **cluster** removes everything (lesson 9).

## Who can read my stream?

Anyone with the cluster's username and password: the person who provisioned it, everyone who got
the credentials file, and **anyone in your project who can use a token with the streaming permission** (the cluster's status answer contains the
password). Treat the file as a password, and use **Open-enclave data only**.
