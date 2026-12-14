# Lesson 5 · Hello, stream

**You end with:** one message sent and read back with the raw commands. **Time:** 15 min. **Needs:** lesson 4 (or the local Redis).

**Why:** before the helpers, see the three commands everything else is built on: `XADD`, `XRANGE`, `XREAD`.

Each terminal needs: `source venv/bin/activate`, `export STREAM_CLUSTER=<yours>`, and (while the certificate is expired) `export REDIS_TLS_IGNORE_EXPIRY=1`.

## Steps

1. **Send** (terminal A). Read the script first: [send.py](send.py) is 20 lines.
   ```bash
   python lessons/05_hello/send.py
   ```
   ```
   XADD   hello-you:data  ->  new entry 1796927308109-0
   XLEN   hello-you:data  ->  1 entries
   XRANGE (the last 5):
      1796927308109-0 {'text': 'hello from my laptop', 'host': '...', 't_sent': '1796927308.109'}
   ```
   The **ID** `1796927308109-0` is the server's clock in milliseconds, a dash and a sequence number: IDs only grow.
2. **Wait for messages** (terminal B):
   ```bash
   python lessons/05_hello/read.py
   ```
   It prints `waiting for new entries ...` and sits there. `XREAD BLOCK` waits for entries newer than "now" (`$`).
3. **Send again** from terminal A, with your own text. B prints it within a second:
   ```bash
   python lessons/05_hello/send.py --text "my second message"
   ```
4. **Use the CLI as a second pair of eyes** (terminal A). The scripts write to the stream `hello-<your user>:data`, which the CLI
   knows as the *run* `hello-<your user>`:
   ```bash
   python -m s3m_client stream tail --cluster $STREAM_CLUSTER hello-$USER
   python -m s3m_client stream send --cluster $STREAM_CLUSTER hello-$USER a=1 b=two
   ```
5. Stop `read.py` with Ctrl-C.

## Try it

- Send 5 messages quickly. Are the IDs increasing? Are two ever equal in their millisecond part? (Then the sequence number differs.)
- Run `read.py` *after* sending. Does it show the old messages? Why not? (It starts at `$`, "now".) Change `last = "$"` to `"0-0"` and run it again.
- Try to delete the stream: in Python, `r.delete("hello-you:data")`. What do you get? (`NoPermissionError`: only stream commands are allowed. See [concepts](../../docs/02-concepts.md#two-limits-of-the-s3m-cluster-you-must-know).)

## Check yourself

- What does `$` mean in `XREAD`?
- Can you remove a message from the stream? (You can trim, not choose.)

→ Next: [Lesson 6 · Live data](../06_live/README.md)
