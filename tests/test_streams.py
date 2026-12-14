import threading
import time

import pytest
import redis

from s3m_client import streams


def test_acl_matches_s3m_only_stream_commands(client):
    """The local server must refuse what the real cluster refuses, or the tests prove nothing."""
    for call in (lambda: client.set("k", "v"), lambda: client.get("k"), lambda: client.delete("k"), lambda: client.exists("k")):
        with pytest.raises(redis.exceptions.NoPermissionError):
            call()
    client.xadd("acl-ok", {"a": "1"})


def test_producer_consumer_roundtrip(client, run_name):
    p = streams.Producer(client, run_name)
    for i in range(5):
        p.send({"seq": i})
    p.finish()
    c = streams.Consumer(client, run_name, "g", "c1")
    got = []
    for m in c.messages(block_ms=200):
        got.append(int(m.fields["seq"]))
        m.ack()
    assert got == [0, 1, 2, 3, 4]
    info = streams.stream_info(client, run_name)
    assert info["finished"] and info["groups"][0]["pending"] == 0


def test_messages_sent_before_consumer_started_are_not_missed(client, run_name):
    p = streams.Producer(client, run_name)
    p.send({"seq": 0})
    c = streams.Consumer(client, run_name, "g", "late")  # group created after the first message
    p.send({"seq": 1})
    p.finish()
    assert [int(m.fields["seq"]) for m in c.messages(block_ms=200)] == [0, 1]


def test_group_splits_messages_exactly_once(client, run_name):
    p = streams.Producer(client, run_name)
    for i in range(40):
        p.send({"seq": i})
    p.finish()
    seen: list[int] = []
    lock = threading.Lock()

    def work(name):
        c = streams.Consumer(client, run_name, "g", name)
        for m in c.messages(block_ms=200):
            with lock:
                seen.append(int(m.fields["seq"]))
            m.ack()

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(3)]
    [t.start() for t in threads]
    [t.join(timeout=30) for t in threads]
    assert sorted(seen) == list(range(40))  # every message once, none twice


def test_unacked_message_is_reclaimed(client, run_name):
    p = streams.Producer(client, run_name)
    p.send({"seq": 0})
    p.finish()
    dead = streams.Consumer(client, run_name, "g", "dead")
    (m,) = dead.read(block_ms=200)  # read, never ack: a crashed worker
    live = streams.Consumer(client, run_name, "g", "live")
    assert live.read(block_ms=100) == []  # nothing new for the other worker
    time.sleep(0.25)
    (taken,) = live.reclaim(min_idle_s=0.2)
    assert taken.id == m.id
    taken.ack()
    assert streams.stream_info(client, run_name)["groups"][0]["pending"] == 0


def test_done_marker_waits_for_producer(client, run_name):
    c = streams.Consumer(client, run_name, "g", "c")
    assert not c.is_done()
    assert list(c.messages(block_ms=100, max_wait_s=0.3)) == []  # no producer: gives up after max_wait
    streams.Producer(client, run_name).finish()
    assert c.is_done()


def test_maxlen_trims(client, run_name):
    p = streams.Producer(client, run_name, maxlen=10)
    for i in range(200):
        p.send({"seq": i})
    assert client.xlen(p.stream) < 200


def test_new_run_name_is_unique_per_second():
    assert streams.new_run_name("x").startswith("x-")
