"""Producer and Consumer helpers that use ONLY stream commands (XADD, XREADGROUP, XACK, ...).

Why only stream commands?  The user S3M gives you on a cluster may run just the ``X*`` commands (and
PING). ``SET``, ``GET``, ``DEL``, ``EXISTS`` and ``TYPE`` answer ``NoPermissionError`` (observed on
a real cluster, 2026-12-02). So:

  * the "producer is finished" flag is a second stream (``<name>:done``) that gets one message;
  * a stream cannot be deleted, only trimmed: use a fresh run name each time (``new_run_name``).

Keys:  ``<name>:data``  the messages        ``<name>:done``  one message when the producer is finished

The pattern in one picture::

    Producer --XADD--> [ <name>:data ] --XREADGROUP (group)--> Consumer A   each message goes
                                     \\--XREADGROUP (group)--> Consumer B   to ONE consumer of the group
                                      (every message stays "pending" until its consumer XACKs it)
"""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from typing import Iterator

import redis


def new_run_name(prefix: str = "tut") -> str:
    """A name nobody has used: ``<prefix>-YYYYmmdd-HHMMSS``. Streams cannot be deleted, so every run needs its own."""
    return f"{prefix}-{time.strftime('%Y%m%d-%H%M%S')}"


def keys(name: str) -> tuple[str, str]:
    return f"{name}:data", f"{name}:done"


def _text(v) -> str:
    return v.decode() if isinstance(v, bytes) else str(v)


@dataclass
class Message:
    """One message read by a Consumer. ``fields`` are strings. Call ``ack()`` AFTER the work is done."""

    id: str
    fields: dict[str, str]
    _consumer: "Consumer"

    def ack(self) -> None:
        self._consumer.client.xack(self._consumer.stream, self._consumer.group, self.id)

    @property
    def age_s(self) -> float | None:
        """Seconds since the producer sent it (needs the ``t_sent`` field; clocks of both machines must agree)."""
        t = self.fields.get("t_sent")
        return time.time() - float(t) if t else None


class Producer:
    """Sends messages to ``<name>:data`` and, at the end, marks the run as finished."""

    def __init__(self, client: redis.Redis, name: str, *, maxlen: int = 100_000):
        self.client, self.name, self.maxlen = client, name, maxlen
        self.stream, self.done = keys(name)

    def send(self, fields: dict) -> str:
        """XADD one message. ``fields`` is a flat dict of str/int/float (a stream message is a field->value map).

        ``t_sent`` (seconds since the epoch) is added so consumers can measure delay. ``maxlen`` keeps the
        stream from growing forever: the oldest messages are dropped (approximately) beyond it.
        """
        body = {k: str(v) for k, v in fields.items()}
        body.setdefault("t_sent", f"{time.time():.3f}")
        body.setdefault("source", socket.gethostname())
        return _text(self.client.xadd(self.stream, body, maxlen=self.maxlen, approximate=True))

    def finish(self) -> str:
        """Tell the consumers nothing else is coming. Call once, after the last ``send``."""
        return _text(self.client.xadd(self.done, {"finished": "1", "t": f"{time.time():.3f}"}))


class Consumer:
    """Reads ``<name>:data`` as a member of a consumer group.

    * Every message goes to exactly one member of the group.
    * The group is created at the START of the stream (``0``), so messages sent before you
      started are processed too.
    * ``ack()`` only after the work is done. If you die first, the message stays pending and
      ``reclaim()`` (in another run) gives it to someone else.
    """

    def __init__(self, client: redis.Redis, name: str, group: str, consumer: str | None = None):
        self.client, self.name, self.group = client, name, group
        self.consumer = consumer or f"{socket.gethostname()}-{int(time.time())}"
        self.stream, self.done = keys(name)
        try:
            client.xgroup_create(self.stream, group, id="0", mkstream=True)
        except redis.ResponseError as exc:
            if "BUSYGROUP" not in str(exc):  # the group already exists: another consumer made it
                raise

    def is_done(self) -> bool:
        """Has the producer called ``finish()``? (XLEN of the done stream.)"""
        return self.client.xlen(self.done) > 0

    def _wrap(self, entries) -> list[Message]:
        out = []
        for mid, fields in entries:
            if not fields:  # trimmed away while pending: nothing to process, just clear it
                self.client.xack(self.stream, self.group, mid)
                continue
            out.append(Message(_text(mid), {_text(k): _text(v) for k, v in fields.items()}, self))
        return out

    def read(self, count: int = 10, block_ms: int = 5000) -> list[Message]:
        """Up to ``count`` new messages for this consumer; waits up to ``block_ms`` for the first one."""
        batch = self.client.xreadgroup(self.group, self.consumer, {self.stream: ">"}, count=count, block=block_ms)
        return self._wrap(batch[0][1]) if batch else []

    def reclaim(self, min_idle_s: float = 60, count: int = 100) -> list[Message]:
        """Take over messages another consumer read more than ``min_idle_s`` ago and never acknowledged."""
        _, entries, _ = self.client.xautoclaim(
            self.stream, self.group, self.consumer, min_idle_time=int(min_idle_s * 1000), start_id="0-0", count=count
        )
        return self._wrap(entries)

    def messages(self, *, count: int = 10, block_ms: int = 5000, max_wait_s: float = 3600) -> Iterator[Message]:
        """Yield messages until the producer has finished and nothing is left (or ``max_wait_s`` of silence).

        ``count`` is how many messages one read may take. A worker that takes 10 at a time and works on them
        one by one keeps 9 away from its neighbours: use ``count=1`` when each message is slow to process.

        Reads the done marker BEFORE reading messages, so a message sent just before ``finish()`` can't be missed.
        """
        last_activity = time.time()
        while True:
            finished = self.is_done()
            got = self.read(count=count, block_ms=block_ms)
            for m in got:
                last_activity = time.time()
                yield m
            if got:
                continue
            if finished:
                return
            if time.time() - last_activity > max_wait_s:
                return


def stream_info(client: redis.Redis, name: str) -> dict:
    """A summary for humans: length, groups, consumers and pending messages."""
    stream, done = keys(name)
    info: dict = {"stream": stream, "length": client.xlen(stream), "finished": client.xlen(done) > 0, "groups": []}
    for g in client.xinfo_groups(stream):
        gname = _text(g["name"])
        consumers = [
            {"name": _text(c["name"]), "pending": c["pending"], "idle_s": round(c["idle"] / 1000, 1)}
            for c in client.xinfo_consumers(stream, gname)
        ]
        info["groups"].append({"name": gname, "pending": g["pending"], "lag": g.get("lag"), "consumers": consumers})
    return info
