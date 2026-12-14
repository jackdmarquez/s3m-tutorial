# Lesson 7 · Consumer groups: sharing work, surviving a crash

**You end with:** three workers dividing a stream, one of them dying mid-message, and another recovering what it dropped. **Time:** 25 min.

**Why:** real analysis is slower than the data arrives. A group lets you add workers; acknowledgements make a dead worker's message recoverable.

Four terminals (A: producer, B/C/D: workers). Same `export` lines as before.

## Part 1: two workers share the work

1. **Producer** (A), slowly, 40 messages. Note the run name it prints:
   ```bash
   python lessons/06_live/producer.py --count 40 --interval 0.5
   ```
2. **Worker w1** (B) and **w2** (C), right away. Each message takes 1 s of "work", so one worker alone is slower than the producer:
   ```bash
   python lessons/07_groups/worker.py --run RUN --name w1 --work 1.0
   python lessons/07_groups/worker.py --run RUN --name w2 --work 1.0
   ```
   They alternate: every message goes to **one** worker; no message is processed twice. Together they keep up.

## Part 2: a worker dies

3. A new run: start a producer again (A) and note its run name, `RUN2`. Then start `w1` normally and `w2` with a planned crash:
   ```bash
   python lessons/06_live/producer.py --count 20 --interval 0.5     # in terminal A
   python lessons/07_groups/worker.py --run RUN2 --name w1 --work 1.0
   python lessons/07_groups/worker.py --run RUN2 --name w2 --work 1.0 --crash-after 3
   ```
   `w2` prints `CRASH: dying with <id> read but not acknowledged` and exits **without cleanup**: what a failed node does.
4. Look at the damage:
   ```bash
   python -m s3m_client stream info --cluster $STREAM_CLUSTER RUN2
   ```
   Under the group, `w2` has `pending: 1`: the message it was given and never finished. `w1` carried on and the producer's done marker is set,
   but **one message was never processed**.
5. Recover it with a third worker:
   ```bash
   python lessons/07_groups/worker.py --run RUN2 --name w3 --work 1.0 --reclaim --reclaim-idle 10
   ```
   After 10 s it prints `reclaimed 1 pending message(s) from dead workers` and processes it. Run `stream info` again: `pending: 0` everywhere.
   Every message was processed.

## What to notice in the code

- [worker.py](worker.py): `--batch 1` makes each `read` take one message. With the default of 10, the first worker to ask grabs ten
  and the others starve: try `--batch 10` and watch one worker take almost everything.
- `consumer.reclaim(min_idle_s=10)` only takes messages that have been **idle** for 10 s, so it cannot steal a message another worker is still on.
- **At-least-once:** if the "dead" worker had actually only been slow, the message would be processed twice. Make the work safe to repeat.

## Check yourself

- What is a "pending" message, and who owns it?
- Why does `reclaim` wait for a minimum idle time?
- What happens to a message if you acknowledge it *before* doing the work and then crash?

→ Next: [Lesson 8 · A job on Odo](../08_job_on_odo/README.md)
