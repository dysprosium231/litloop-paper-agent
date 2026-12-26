"""Offline tests for Round 2 MCP async batch download, result merge, watchdog, auth warning, and compact output."""

from __future__ import annotations

import json
import time

from litloop import config, server, sources
from litloop.download import mcp_batches
from litloop.sources import _batch


def test_async_batch_download_and_status_polling(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        server,
        "load_config",
        lambda: {"output_dir": str(tmp_path / "papers"), "vpnsci_enabled": False},
    )
    monkeypatch.setattr(
        server,
        "_batch_download_impl",
        lambda **kw: json.dumps(
            {
                "batch_id": kw["batch_id"],
                "total": 2,
                "succeeded": 1,
                "failed": 1,
                "results": [
                    {"doi": "10.1000/a", "success": True, "file": "a.pdf", "attempts": [{"src": "oa"}]},
                    {"doi": "10.1000/b", "success": False, "error": "paywall"},
                ],
                "failed_dois": ["10.1000/b"],
            }
        ),
    )

    started = json.loads(
        server.litloop_batch_download(
            identifiers=["10.1000/a", "10.1000/b"],
            batch_id="rt-async-1",
            async_mode=True,
        )
    )
    assert started["async_mode"] is True
    assert started["batch_id"] == "rt-async-1"
    assert started["state"] == "running"

    final = None
    for _ in range(40):
        st = json.loads(server.litloop_batch_status("rt-async-1"))
        if st.get("state") == "done":
            final = st
            break
        time.sleep(0.05)

    assert final is not None
    assert final["succeeded"] == 1
    assert final["failed"] == 1
    assert final["failed_dois"] == ["10.1000/b"]
    assert "attempts" not in final["results"][0]

    listed = json.loads(server.litloop_batch_status(""))
    assert any(b["batch_id"] == "rt-async-1" for b in listed["batches"])


def test_write_download_results_archives_per_batch_and_preserves_success(tmp_path):
    out_dir = tmp_path / "papers"
    _batch._write_download_results(
        [
            {"doi": "10.1000/ok", "success": True, "source": "OA", "file": "ok.pdf"},
            {"doi": "10.1000/miss", "success": False, "error_type": "paywall", "reason": "no sub"},
        ],
        out_dir,
        batch_id="main-42",
    )
    _batch._write_download_results(
        [
            {"doi": "10.1000/ok", "success": False, "error_type": "in_progress", "reason": "busy"},
            {"doi": "10.1000/miss", "success": True, "source": "Browser", "file": "miss.pdf"},
        ],
        out_dir,
        batch_id="retry-2",
    )

    assert (out_dir / "download_results_main-42.json").is_file()
    assert (out_dir / "download_results_retry-2.json").is_file()

    agg = json.loads((out_dir / "download_results.json").read_text(encoding="utf-8"))
    by_doi = {e["doi"]: e for e in agg["entries"]}
    assert agg["total"] == 2
    assert agg["succeeded"] == 2
    assert agg["last_batch_id"] == "retry-2"
    assert by_doi["10.1000/ok"]["success"] is True
    assert by_doi["10.1000/miss"]["success"] is True


def test_in_progress_delegation_and_stale_watchdog_reclaim(tmp_path, monkeypatch):
    doi = "10.1000/stuck"
    monkeypatch.setattr(sources, "load_config", lambda: {"single_download_watchdog_s": 10.0})
    monkeypatch.setattr("litloop.download.doi_check.registered", lambda d: True)
    monkeypatch.setattr(
        sources,
        "_download_impl",
        lambda *a, **kw: {"success": True, "doi": doi, "file": str(tmp_path / "ok.pdf"), "source": "mock"},
    )
    monkeypatch.setattr("litloop.browser.backend.close_browsers_since", lambda *a, **kw: 0)

    # Fresh active slot -> delegated_to_active_task=True
    with sources._INFLIGHT_LOCK:
        sources._attempt.begin(doi, sources._CANCEL_GEN[0])
        sources._INFLIGHT_STARTED[doi] = time.perf_counter()
    try:
        busy = sources.download(doi, output_dir=tmp_path)
        assert busy["success"] is False
        assert busy["error_type"] == "in_progress"
        assert busy["delegated_to_active_task"] is True
        assert "active_elapsed_s" in busy

        # Stale slot beyond watchdog -> automatically reclaimed and succeeds
        with sources._INFLIGHT_LOCK:
            sources._INFLIGHT_STARTED[doi] = time.perf_counter() - 25.0
        reclaimed = sources.download(doi, output_dir=tmp_path)
        assert reclaimed["success"] is True
    finally:
        with sources._INFLIGHT_LOCK:
            sources._attempt.end(doi)
            sources._INFLIGHT_STARTED.pop(doi, None)


def test_webvpn_auth_warning_on_batch_download(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        server,
        "load_config",
        lambda: {"output_dir": str(tmp_path), "vpnsci_enabled": True},
    )
    monkeypatch.setattr(
        "litloop.sources.vpnsci.vpnsci_cookie_path",
        lambda cfg: tmp_path / "missing_cookies.json",
    )
    monkeypatch.setattr("litloop.sources.vpnsci._validate_session", lambda cfg: False)
    monkeypatch.setattr(
        "litloop.download.pipeline.run_scihub_then_single",
        lambda entries, out_dir, **kw: [{"doi": e.identifier, "success": False, "error": "paywall"} for e in entries],
    )

    out = json.loads(
        server._batch_download_impl(identifiers=["10.1000/a"], use_vpnsci=True, lanes=True)
    )
    assert "auth_warning" in out
    assert "litloop_login" in out["auth_warning"]


def test_search_and_deep_search_compact_and_abstract_chars(monkeypatch):
    long_abs = "A" * 500
    fake_item = {
        "n": 1,
        "doi": "10.1000/x",
        "title": "SiC/Al Review",
        "year": 2025,
        "abstract": long_abs,
        "referenced_works": ["W1", "W2"],
        "concepts": [{"id": "c1"}],
    }
    monkeypatch.setattr(server, "search_papers", lambda *a, **kw: [dict(fake_item)])
    res = json.loads(server.litloop_search(query="SiC/Al", compact=True, abstract_chars=80))
    row = res["results"][0]
    assert "referenced_works" not in row
    assert "concepts" not in row
    assert len(row["abstract"]) == 81 and row["abstract"].endswith("…")

    monkeypatch.setattr(
        "litloop.search.deep.status",
        lambda session: {"session": session, "unrated": [dict(fake_item)]},
    )
    dres = json.loads(server.litloop_deep_search(action="status", session="s1", compact=True, abstract_chars=50))
    drow = dres["unrated"][0]
    assert "referenced_works" not in drow
    assert len(drow["abstract"]) == 51 and drow["abstract"].endswith("…")


def test_async_batch_restart_marks_stale_running_as_interrupted(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(mcp_batches, "_BATCHES", {})

    bdir = mcp_batches.batches_dir()
    for bid in ("stale-run", "stale-list"):
        payload = {
            "schema": 1,
            "batch_id": bid,
            "state": "running",
            "output_dir": str(tmp_path / "papers"),
            "total": 3,
            "done": 1,
            "succeeded": 1,
            "failed": 0,
            "in_progress": ["10.1000/b"],
            "pending": ["10.1000/c"],
            "results": [{"doi": "10.1000/a", "success": True}],
            "failed_dois": [],
            "started_at": "2026-12-26 10:00:00",
            "updated_at": "2026-12-26 10:01:00",
            "finished_at": None,
            "error": None,
        }
        (bdir / f"{bid}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    single = json.loads(server.litloop_batch_status("stale-run"))
    assert single["state"] == "interrupted"
    assert single["in_progress"] == []
    assert single["finished_at"]
    assert "重启" in single["error"] or "中断" in single["error"]

    persisted = json.loads((bdir / "stale-run.json").read_text(encoding="utf-8"))
    assert persisted["state"] == "interrupted"

    listed = json.loads(server.litloop_batch_status(""))
    by_id = {b["batch_id"]: b for b in listed["batches"]}
    assert by_id["stale-run"]["state"] == "interrupted"
    assert by_id["stale-list"]["state"] == "interrupted"
