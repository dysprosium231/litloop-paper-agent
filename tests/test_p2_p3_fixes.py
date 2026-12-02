"""Regression tests for P2 + P3 improvements (batch local_files, single-pass pending DOIs, DB migration cache, DeepSeek thinking host check, preset pricing)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


def test_download_jobs_start_calls_local_files_once(tmp_path, monkeypatch):
    from litloop import config
    from litloop.desktop import download_jobs

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    calls = 0

    def fake_local_files(dois=None):
        nonlocal calls
        calls += 1
        return {}

    monkeypatch.setattr(download_jobs, "local_files", fake_local_files)
    monkeypatch.setattr(download_jobs, "_run", lambda *a, **kw: None)

    papers = [{"doi": f"10.1234/p{i}", "title": f"Paper {i}"} for i in range(10)]
    job = download_jobs.start(papers, "batch")
    # Wait briefly for daemon stub thread to release _RUN_LOCK if needed
    assert calls == 1, f"expected single batched local_files call, got {calls}"
    assert len(job["items"]) == 10


def test_downloaded_and_queued_dois_single_pass(tmp_path, monkeypatch):
    from litloop import config, store
    from litloop.desktop import download_jobs

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(download_jobs, "local_files", lambda dois=None: {})
    store.write_json(
        download_jobs.job_path("20261201-010101"),
        {
            "job": "20261201-010101",
            "items": [
                {"doi": "10.1/done", "status": "done"},
                {"doi": "10.1/queued", "status": "queued"},
                {"doi": "10.1/failed", "status": "failed"},
            ],
        },
    )
    dl, q = download_jobs.downloaded_and_queued_dois()
    assert "10.1/done" in dl
    assert "10.1/queued" in q
    assert "10.1/failed" not in dl and "10.1/failed" not in q


def test_db_migration_cache_skips_repeat_and_handles_recreate(tmp_path):
    from litloop import db

    db_file = tmp_path / "test.db"
    migrate_calls = 0
    orig = db._run_migrations

    def counting_migrate(conn):
        nonlocal migrate_calls
        migrate_calls += 1
        return orig(conn)

    with patch.object(db, "_run_migrations", side_effect=counting_migrate):
        with db.connect(db_file) as conn:
            conn.execute("SELECT 1")
        with db.connect(db_file) as conn:
            conn.execute("SELECT 1")
        assert migrate_calls == 1

        # Recreate file at a different path / deleted file -> runs migration again
        db_file2 = tmp_path / "test2.db"
        with db.connect(db_file2) as conn:
            conn.execute("SELECT 1")
        assert migrate_calls == 2


def test_deepseek_thinking_only_on_deepseek_host_and_preset_pricing():
    from litloop.agents import client

    msgs = [{"role": "user", "content": "hi"}]
    # Official DeepSeek endpoint -> thinking enabled + reasoning_effort; off -> thinking disabled
    ds_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_base_url": "https://api.deepseek.com/v1",
        "builtin_agent_model": "deepseek-flash",
        "builtin_agent_reasoning_effort": "medium",
    })
    ds_body = client._payload(ds_cfg, msgs, None, 2048, "")
    assert ds_body.get("thinking") == {"type": "enabled"}
    assert ds_body.get("reasoning_effort") == "medium"

    ds_off_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_base_url": "https://api.deepseek.com/v1",
        "builtin_agent_model": "deepseek-flash",
        "builtin_agent_reasoning_effort": "off",
    })
    ds_off_body = client._payload(ds_off_cfg, msgs, None, 2048, "")
    assert ds_off_body.get("thinking") == {"type": "disabled"}

    # Aggregator (SiliconFlow / OpenRouter) hosting DeepSeek -> standard reasoning_effort
    sf_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_base_url": "https://api.siliconflow.cn/v1",
        "builtin_agent_model": "deepseek-ai/DeepSeek-V3",
        "builtin_agent_reasoning_effort": "medium",
    })
    sf_body = client._payload(sf_cfg, msgs, None, 2048, "")
    assert "thinking" not in sf_body
    assert sf_body.get("reasoning_effort") == "medium"

    # Kimi, SiliconFlow, and OpenRouter presets now produce cost estimates
    for model in ("moonshot-v1-32k", "deepseek-ai/DeepSeek-V3", "deepseek/deepseek-chat-v3-0324"):
        est = client.estimate_cost({model: {"input_tokens": 10000, "output_tokens": 2000}})
        assert est["estimated"] is not None
        assert est["cost_text"] is not None


def test_api_open_fast_path_skips_scanning_job_files(tmp_path, monkeypatch):
    from litloop import config
    from litloop.desktop import download_jobs, server

    out_dir = tmp_path / "pdfs"
    out_dir.mkdir()
    pdf_file = out_dir / "sample.pdf"
    pdf_file.write_bytes(b"%PDF-1.4\n")
    (out_dir / ".doi_index.json").write_text(
        json.dumps({"10.1/a": {"file": str(pdf_file)}}), encoding="utf-8"
    )

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "load_config", lambda: {"output_dir": str(out_dir)})
    opened: list[Path] = []
    monkeypatch.setattr(server, "_open_with_system", lambda p: opened.append(p))

    def fail_list_jobs(*args, **kwargs):
        raise AssertionError("fast path should not scan job JSON files")

    monkeypatch.setattr(download_jobs, "list_jobs", fail_list_jobs)

    app = server.create_app("tok")
    tc = TestClient(app, headers={"X-LitLoop-Token": "tok"})
    resp = tc.post("/api/open", json={"path": str(pdf_file)})
    assert resp.status_code == 200
    assert opened == [pdf_file.resolve()]
