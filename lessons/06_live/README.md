# Lesson 6 · Live data: a producer and a consumer

**You end with:** a producer sending readings while a consumer processes them, and the consumer stopping by itself. **Time:** 20 min.

**Why:** this is the pattern of the whole service: data is processed *while it is made*.

Two terminals (A: producer, B: consumer), each with the three `export`/`source` lines from lesson 5.

## Steps

1. **Producer** (A). It pretends to be an instrument: one reading per second.
   ```bash
   python lessons/06_live/producer.py --count 30 --interval 1
   ```
   First line: `run name: live-you-20261210-101500     <- use it in consumer.py`. Copy that name.
2. **Consumer** (B), within a few seconds:
   ```bash
   python lessons/06_live/consumer.py --run live-you-20261210-101500
   ```
   For each reading it prints the value, a running mean and the **delay** (seconds from sent to processed).
3. When the producer ends, it writes the done marker and **the consumer stops by itself**. Read the final line (`processed 30 messages, mean ...`).
4. Look at the stream's bookkeeping:
   ```bash
   python -m s3m_client stream info --cluster $STREAM_CLUSTER live-you-20261210-101500
   ```
   `finished: true`, group `live` with `pending: 0` (everything was acknowledged) and `lag: 0`.

## What to notice in the code

- [producer.py](producer.py): `Producer.send()` for each reading, `finish()` at the end.
- [consumer.py](consumer.py): `Consumer.messages()` loops until the producer has finished; `msg.ack()` comes **after** the work.
- The consumer works the same if you start it **before**, **during** or **after** the producer: the group begins at the start of the stream.

## Try it

- Start the consumer *after* the producer has finished. Still gets all 30. Use a **new** run name first (the group `live` remembers what it read).
- Start the consumer, then the producer. The delay stays around the network latency (tens of ms to a second).
- Replace the "work" line in `consumer.py` with something of your own (a threshold alert, a running maximum).
- Press Ctrl-C in the producer halfway. The consumer does **not** stop: no done marker was written. It ends after `--max-wait` seconds of silence (default 300). This is why `finish()` matters.

## Check yourself

- Why does the consumer acknowledge after the work and not before?
- How does the consumer know the producer is finished?
- Why does every run need a new name?

→ Next: [Lesson 7 · Consumer groups](../07_groups/README.md)
