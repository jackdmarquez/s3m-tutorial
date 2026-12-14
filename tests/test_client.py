import os
import stat

import pytest

from s3m_client import api, auth, conn

TOKEN = "eyJhbGciOiJIUzI1NiJ9." + "a" * 60


def test_clean_accepts_all_pasted_shapes():
    for raw in (TOKEN, f"Bearer {TOKEN}", f"Authorization: Bearer {TOKEN}\n", f"  {TOKEN[:20]}\n {TOKEN[20:]} "):
        assert auth.clean(raw) == TOKEN


def test_store_token_is_mode_600_and_keeps_previous(tmp_path):
    f = tmp_path / "cfg" / "t.token"
    auth.store_token(TOKEN, f)
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    auth.store_token(TOKEN + "b", f)
    assert f.with_name("t.token.prev").read_text().strip() == TOKEN
    assert auth.read_token(f) == TOKEN + "b"


def test_read_token_refuses_group_readable(tmp_path):
    f = tmp_path / "t.token"
    f.write_text(TOKEN)
    os.chmod(f, 0o644)
    with pytest.raises(auth.TokenError, match="chmod 600"):
        auth.read_token(f)


def test_store_token_rejects_garbage(tmp_path):
    with pytest.raises(auth.TokenError):
        auth.store_token("short", tmp_path / "t")


def test_missing_token_message_says_how_to_fix(tmp_path):
    with pytest.raises(auth.TokenError, match="token store"):
        auth.read_token(tmp_path / "nope")


def test_redact_hides_every_secret():
    out = api.redact({"url": "rediss://u:secretpw@h:443", "password": "secretpw", "n": [{"token": "x", "ok": 1}]})
    assert "secretpw" not in str(out) and out["n"][0]["ok"] == 1


def test_provision_is_a_dry_run_by_default():
    s = api.StreamingAPI(token=TOKEN)
    r = s.provision("demo")
    assert r["dry_run"] and r["body"]["kind"] == "valkey-general"
    assert s.extend("demo")["dry_run"] and s.delete("demo")["dry_run"]


@pytest.mark.parametrize("bad", ["A", "9abc", "has_underscore", "x" * 30, "../etc"])
def test_cluster_names_are_checked(bad):
    with pytest.raises(ValueError):
        api.check_name(bad)


def test_credentials_file_is_600_and_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    p = api.save_credentials("demo", {"url": "rediss://u:p@h:443", "username": "u", "password": "p"})
    assert stat.S_IMODE(p.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        api.save_credentials("demo", {"url": "x"})


def test_expiry_flag_only_with_exactly_1(monkeypatch):
    monkeypatch.delenv(conn.IGNORE_EXPIRY_ENV, raising=False)
    assert "ssl_include_verify_flags" not in conn.tls_options("rediss://h:443")
    monkeypatch.setenv(conn.IGNORE_EXPIRY_ENV, "1")
    assert "ssl_include_verify_flags" in conn.tls_options("rediss://h:443")
    monkeypatch.setenv(conn.IGNORE_EXPIRY_ENV, "true")
    assert "ssl_include_verify_flags" not in conn.tls_options("rediss://h:443")
    assert conn.tls_options("redis://localhost:1") == {}  # plain local server: nothing to configure


def test_describe_hides_credentials():
    assert conn.describe("rediss://user:pw@host.example:443") == "host.example:443"


def test_iri_jobspec_summary_and_dry_runs():
    from s3m_client import iri

    spec = iri.build_jobspec("echo hi", name="x", account="abc123", workdir="/w", gpus_per_process=1,
                             custom_attributes={"qos": "develop"})
    assert spec["resources"]["gpu_cores_per_process"] == 1 and spec["attributes"]["duration"] == 600
    assert spec["attributes"]["custom_attributes"] == {"qos": "develop"}
    c = iri.IRIClient("moderate", "lux", token=TOKEN)
    assert c.submit(spec)["dry_run"] and c.cancel(5)["dry_run"]
    assert c.base.startswith("https://amsc-moderate.")
    with pytest.raises(ValueError):
        iri.IRIClient("open", "frontier", token=TOKEN)  # frontier is a Moderate system
    s = iri.summarize({"id": "7", "status": {"state": "completed", "exit_code": 0,
                       "meta_data": {"s3m": {"state": {"current": ["COMPLETED"]}, "nodes": "odo01", "time": {"elapsed": 12}}}}})
    assert s["slurm_state"] == "COMPLETED" and s["elapsed_s"] == 12


def test_tokens_are_per_enclave(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("S3M_TOKEN_FILE", raising=False)
    assert auth.token_path(enclave="moderate").name == "s3m-moderate.token"
    assert auth.token_path().name == "s3m-open.token"
    with pytest.raises(auth.TokenError):
        auth.token_path(enclave="nowhere")


def test_streaming_refuses_other_enclaves():
    from s3m_client import cli

    assert cli.main(["--enclave", "moderate", "cluster", "list"]) == 2
    assert cli.main(["--enclave", "moderate", "stream", "ping", "--cluster", "x"]) == 2


def test_token_report():
    from s3m_client.cli import token_report

    good = {"username": "abc123_auser", "project": "abc123", "securityEnclave": "open",
            "permissions": ["iri-frontend-open", "data-streaming"], "plannedExpiration": "2026-12-11T13:52:18Z", "oneTimeToken": False}
    lines, ok = token_report(good)
    assert ok and any("data-streaming" in x and x.startswith("OK") for x in lines)
    assert not token_report({**good, "securityEnclave": "moderate"})[1]  # an Open check on a Moderate token
    assert not token_report({**good, "oneTimeToken": True})[1]
    lines, ok = token_report({**good, "permissions": ["data-streaming"]})
    assert ok and any(x.startswith("NOTE") and "iri-frontend-open" in x for x in lines)
    mod = {**good, "securityEnclave": "moderate", "permissions": ["iri-frontend-moderate"]}
    lines, ok = token_report(mod, "moderate")
    assert ok and any("not part of this tutorial" in x for x in lines)


def test_credentials_rebuilt_from_status_answer(tmp_path, monkeypatch):
    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    status = {"cluster": {"name": "demo", "username": "u", "password": "pw", "redisUrl": "rediss://u:pw@h.example:443", "healthStatus": "healthy"}}
    p = api.save_credentials("demo", status)
    import json

    assert json.loads(p.read_text()) == {"url": "rediss://u:pw@h.example:443", "username": "u", "password": "pw"}
    with pytest.raises(api.APIError):
        api.normalize_credentials({"cluster": {"name": "x"}})


def test_queue_selection():
    from s3m_client import iri

    assert iri.resolve_queue("frontier", "develop") == ("develop", "service", {"qos": "develop"})
    assert iri.resolve_queue("frontier", "extended") == ("extended", "extended", {})
    assert iri.resolve_queue("frontier", "debug") == ("debug", "batch", {"qos": "debug"})
    assert iri.resolve_queue("lux") == ("batch", "batch", {})
    with pytest.raises(ValueError, match="choose one"):
        iri.resolve_queue("frontier")  # Frontier has four queues: no silent default
    with pytest.raises(ValueError, match="valid: batch"):
        iri.resolve_queue("lux", "extended")
    spec = iri.build_jobspec("x", name="n", account="a", workdir="/w", resource="frontier", queue="develop")
    assert spec["attributes"]["queue_name"] == "service" and spec["attributes"]["custom_attributes"] == {"qos": "develop"}
    spec = iri.build_jobspec("x", name="n", account="a", workdir="/w", resource="frontier", queue="extended")
    assert spec["attributes"]["queue_name"] == "extended" and "custom_attributes" not in spec["attributes"]


def test_job_queues_works_without_token_and_resource_in_either_position(tmp_path, monkeypatch, capsys):
    from s3m_client import cli

    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("S3M_TOKEN_FILE", raising=False)
    assert cli.main(["--enclave", "moderate", "job", "queues", "--resource", "frontier"]) == 0
    out1 = capsys.readouterr().out
    assert "develop" in out1 and "frontier:" in out1
    assert cli.main(["--enclave", "moderate", "--resource", "lux", "job", "queues"]) == 0
    out2 = capsys.readouterr().out
    assert "lux:" in out2 and "frontier:" not in out2


def test_cluster_tls_without_args_returns_usage_error(capsys):
    from s3m_client import cli

    assert cli.main(["cluster", "tls"]) == 2
    assert "--host" in capsys.readouterr().out


def test_job_submit_unwraps_dry_run_json(tmp_path, monkeypatch, capsys):
    import json
    from s3m_client import cli, iri

    monkeypatch.setenv("S3M_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("S3M_TOKEN_FILE", raising=False)
    auth.store_token(TOKEN, enclave="moderate")
    wrapped = {
        "dry_run": True,
        "POST": "https://amsc-moderate.s3m.olcf.ornl.gov/api/v2/compute/job/lux",
        "job_spec": iri.build_jobspec("echo hi", name="n", account="a", workdir="/w", resource="lux", gpus_per_process=1),
    }
    f = tmp_path / "spec.json"
    f.write_text(json.dumps(wrapped))
    assert cli.main(["--enclave", "moderate", "job", "submit", str(f), "--resource", "lux"]) == 0
    out = capsys.readouterr().out
    assert '"dry_run": true' in out and '"gpu_cores_per_process": 1' in out
    assert out.count('"job_spec"') == 1  # unwrapped, not double-nested


def test_api_error_hints_are_not_streaming_only():
    e401 = api.APIError(401, "unauthorized", "https://amsc-moderate.s3m.olcf.ornl.gov/api/v2/account/whoami")
    e403 = api.APIError(403, "forbidden", "https://amsc-moderate.s3m.olcf.ornl.gov/api/v2/account/whoami")
    assert "streaming" not in str(e401).lower()
    assert "streaming" not in str(e403).lower()
