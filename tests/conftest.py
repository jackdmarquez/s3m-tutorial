"""Test fixtures: a throw-away local Redis whose user can run ONLY stream commands, like an S3M cluster."""

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
import redis

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    if not shutil.which("redis-server"):
        pytest.skip("redis-server not installed")
    d = tmp_path_factory.mktemp("redis")
    (d / "users.acl").write_text(
        "user default off\n"
        "user tutorial on >tutorialpass ~* &* -@all +@stream +ping +auth +hello +client|setinfo +client|setname\n"
    )
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(
        ["redis-server", "--port", str(port), "--bind", "127.0.0.1", "--save", "", "--appendonly", "no",
         "--aclfile", str(d / "users.acl"), "--dir", str(d)],
        stdout=subprocess.DEVNULL,
    )
    url = f"redis://tutorial:tutorialpass@127.0.0.1:{port}"
    for _ in range(50):
        try:
            redis.Redis.from_url(url).ping()
            break
        except redis.RedisError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("local redis did not start")
    yield {"url": url, "port": port}
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture()
def client(server):
    from s3m_client import conn

    return conn.connect({"url": server["url"]})


@pytest.fixture()
def run_name():
    from s3m_client import streams

    return streams.new_run_name("t") + f"-{os.getpid()}-{time.time_ns() % 10**6}"
