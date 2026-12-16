"""The MCP server: its scope, its previews, its secrecy, and the stream tools against the local stream-only Redis."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastmcp")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastmcp import Client  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402

from s3m_mcp.server import mcp  # noqa: E402

SECRET = "TOKENSECRETabcdefghijklmnopqrstuvwxyz0123456789"

#: Exactly what the tutorial teaches. Adding a tool means adding it to the lessons and to SCOPE.md first.
EXPECTED = {
    "get_status", "token_check",
    "job_queues", "job_whoami", "job_resources", "job_list", "job_status", "job_submit", "job_cancel",
    "cluster_backends", "cluster_list", "cluster_status", "cluster_tls", "cluster_provision", "cluster_creds", "cluster_extend", "cluster_delete",
    "stream_ping", "stream_info", "stream_tail", "stream_send",
}


@pytest.fixture()
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("S3M_TOKEN_FILE", raising=False)
    for enclave in ("open", "moderate"):
        f = tmp_path / f"s3m-{enclave}.token"
        f.write_text(SECRET)
        f.chmod(0o600)

    def no_network(*a, **k):
        raise AssertionError("a preview must not touch the network")

    monkeypatch.setattr("requests.request", no_network)
    monkeypatch.setattr("requests.get", no_network)
    return tmp_path


def call(tool, /, **args):
    async def go():
        async with Client(mcp) as c:
            r = await c.call_tool(tool, args)
            if r.data is not None:
                return r.data
            sc = r.structured_content
            if sc is None:
                return json.loads(r.content[0].text)
            return sc["result"] if isinstance(sc, dict) and list(sc) == ["result"] else sc
    return asyncio.run(go())


def test_scope_is_exactly_the_tutorial():
    async def names():
        async with Client(mcp) as c:
            return {t.name for t in await c.list_tools()}
    assert asyncio.run(names()) == EXPECTED


def test_tools_are_marked_read_only_or_not():
    async def hints():
        async with Client(mcp) as c:
            return {t.name: getattr(t.annotations, 'read_only_hint', None) if hasattr(t.annotations, 'read_only_hint') else t.annotations.readOnlyHint for t in await c.list_tools()}
    h = asyncio.run(hints())
    for n in ("get_status", "token_check", "job_queues", "job_list", "job_status", "cluster_list", "cluster_status", "stream_tail"):
        assert h[n] is True, n
    for n in ("job_submit", "job_cancel", "cluster_provision", "cluster_extend", "cluster_delete", "stream_send", "cluster_creds"):
        assert h[n] is False, n


def test_job_queues_needs_no_token(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    q = call("job_queues", enclave="moderate", resource="frontier")
    assert set(q["frontier"]) == {"batch", "extended", "debug", "develop"}


def test_submit_is_a_preview_and_hides_the_token(cfg):
    r = call("job_submit", command="hostname", project="abc123", workdir="/gpfs/x/y", minutes=5)
    assert r["dry_run"] is True and r["resource"] == "odo" and r["queue"] == "batch"
    assert r["request"]["job_spec"]["attributes"]["account"] == "abc123"
    assert SECRET not in json.dumps(r)


def test_lux_preview_asks_for_gpus(cfg):
    r = call("job_submit", command="hostname", project="abc123", workdir="/lustre/x", enclave="moderate", resource="lux", gpus=4)
    res = r["request"]["job_spec"]["resources"]
    assert res["gpu_cores_per_process"] == 1 and res["process_count"] == 4 and res["node_count"] == 1


def test_frontier_develop_goes_in_custom_attributes(cfg):
    r = call("job_submit", command="hostname", project="abc123", workdir="/lustre/x", enclave="moderate", resource="frontier", queue="develop")
    assert r["request"]["job_spec"]["attributes"]["custom_attributes"] == {"qos": "develop"}
    assert r["request"]["job_spec"]["attributes"]["queue_name"] == "service"


@pytest.mark.parametrize("args,needle", [
    (dict(command="echo 'hi'", project="abc123", workdir="/x"), "single quotes"),
    (dict(command="hostname", project="abc123", workdir="relative/dir"), "absolute"),
    (dict(command="hostname", project="abc123", workdir="/x", gpus=2), "only for Lux"),
    (dict(command="hostname", project="abc123", workdir="/x", enclave="moderate", resource="frontier"), "choose"),
    (dict(command="hostname", project="abc123", workdir="/x", enclave="moderate", resource="odo"), "resources are"),
    (dict(command="hostname", project="abc 123", workdir="/x"), "project"),
])
def test_submit_refuses_bad_requests(cfg, args, needle):
    with pytest.raises(ToolError, match=needle):
        call("job_submit", **args)


@pytest.mark.parametrize("args", [dict(minutes=121), dict(minutes=0), dict(gpus=9, enclave="moderate", resource="lux")])
def test_submit_limits(cfg, args):
    with pytest.raises(ToolError):
        call("job_submit", command="hostname", project="abc123", workdir="/x", **args)


def test_every_change_previews_first(cfg):
    assert call("job_cancel", job_id="123")["dry_run"] is True
    assert call("cluster_provision", name="tut-ab")["dry_run"] is True
    assert call("cluster_extend", name="tut-ab")["dry_run"] is True
    assert call("cluster_delete", name="tut-ab")["dry_run"] is True
    assert call("cluster_creds", name="tut-ab")["dry_run"] is True
    assert call("stream_send", cluster="tut-ab", run="r1", fields={"a": "1"})["dry_run"] is True


def test_cluster_size_and_name_limits(cfg):
    for bad in (dict(name="Bad_Name"), dict(name="tut-ab", cpus=5), dict(name="tut-ab", ram_gbs=17)):
        with pytest.raises(ToolError):
            call("cluster_provision", **bad)


def test_missing_token_is_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("S3M_TOKEN_FILE", raising=False)
    with pytest.raises(ToolError, match="no token file"):
        call("job_whoami", enclave="open")


def test_readable_token_file_is_refused(cfg):
    (cfg / "s3m-open.token").chmod(0o644)
    with pytest.raises(ToolError, match="others can read"):
        call("cluster_list")


def test_stream_tools_need_a_credentials_file(cfg):
    with pytest.raises(ToolError, match="no credentials file"):
        call("stream_ping", cluster="nothere")


def test_stream_round_trip(cfg, server, run_name):
    (cfg / "valkey-local.json").write_text(json.dumps({"url": server["url"]}))
    (cfg / "valkey-local.json").chmod(0o600)
    assert call("stream_ping", cluster="local")["ok"] is True
    assert call("stream_send", cluster="local", run=run_name, fields={"seq": "1", "value": "20.5"}, confirm=True)["id"]
    call("stream_send", cluster="local", run=run_name, fields={"seq": "2", "value": "21.5"}, confirm=True)
    tail = call("stream_tail", cluster="local", run=run_name, count=5)
    assert [m["fields"]["seq"] for m in tail] == ["1", "2"]
    first = call("stream_tail", cluster="local", run=run_name, count=1, from_start=True)
    assert first[0]["fields"]["value"] == "20.5"
    info = call("stream_info", cluster="local", run=run_name)
    assert info["length"] == 2 and info["finished"] is False


def test_print_config_has_both_clients_and_no_token(cfg):
    out = subprocess.run([sys.executable, "-m", "s3m_mcp", "--print-config"], capture_output=True, text=True,
                         cwd=Path(__file__).resolve().parent.parent, env={**os.environ, "S3M_CONFIG_DIR": str(cfg)}).stdout
    assert "claude mcp add s3m-tutorial" in out and '"mcpServers"' in out and SECRET not in out
    block = out[out.index("{"):out.rindex("}") + 1]
    entry = json.loads(block)["mcpServers"]["s3m-tutorial"]
    assert Path(entry["command"]).is_absolute() and entry["args"] == ["-m", "s3m_mcp"]
    assert Path(entry["env"]["PYTHONPATH"]).is_dir()
