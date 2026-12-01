"""Regression tests for P0 + P1 fixes (Unpaywall params, SSE cancel/persist, action locks, scorer fast-fail, log redaction)."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from unittest.mock import Mock, patch

import pytest


def test_unpaywall_fallback_uses_email_param_and_does_not_cache_422(tmp_path):
    import requests
    from litloop.download import pipeline

    cfg = {
        "cache_dir": str(tmp_path / "cache"),
        "cache_ttl_hours": 168,
        "lane_oa_enrich": True,
        "email": "user@example.edu",
        "network_proxy": "",
    }
    calls: list[tuple[str, dict]] = []

    def fake_get(url, params=None, **kwargs):
        calls.append((url, dict(params or {})))
        if "openalex.org" in url:
            raise requests.exceptions.Timeout("openalex timeout")
        resp = Mock(status_code=422)
        resp.json.return_value = {}
        return resp

    with patch.object(requests, "get", side_effect=fake_get):
        pdf = pipeline._fetch_oa_pdf("10.1093/nar/gkac1052", cfg)

    assert pdf == ""
    assert len(calls) == 2
    unpay_url, unpay_params = calls[1]
    assert "api.unpaywall.org/v2/" in unpay_url
    assert unpay_params == {"email": "user@example.edu"}
    assert "mailto" not in unpay_params
    assert "select" not in unpay_params
    # 422 must not poison the negative cache
    assert list((tmp_path / "cache").glob("*.json")) == []


def test_stream_chat_turn_persists_partial_and_cancels_worker(tmp_path, monkeypatch):
    from litloop import config, db
    from litloop.agents import chat_agent

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    cancel_seen = threading.Event()
    started = threading.Event()

    def fake_chat_stream(messages, tools, *, on_delta=None, cancel_event=None, **kwargs):
        started.set()
        if on_delta:
            on_delta("第一段回答")
        # Wait until cancelled by GeneratorExit
        for _ in range(50):
            if cancel_event is not None and cancel_event.is_set():
                cancel_seen.set()
                raise RuntimeError("cancelled")
            time.sleep(0.02)
        return {"text": "第一段回答完整", "tool_calls": [], "stop": "stop", "usage": {}}

    monkeypatch.setattr(chat_agent, "chat_stream", fake_chat_stream)
    cfg = {"builtin_agent_provider": "openai", "builtin_agent_model": "gpt-4.1", "builtin_agent_api_key": "sk-test"}

    gen = chat_agent.stream_chat_turn("__draft__", "帮我总结", config=cfg)
    ev1 = next(gen)
    assert ev1["type"] == "user_message"
    ev2 = next(gen)
    assert ev2 == {"type": "delta", "text": "第一段回答"}
    gen.close()

    assert cancel_seen.wait(timeout=1.5), "cancel_event should be set on generator close"
    msgs = db.list_agent_messages("__draft__")
    assert len(msgs) == 2
    assert msgs[1]["role"] == "assistant"
    assert "第一段回答" in msgs[1]["content"]
    assert "已停止生成" in msgs[1]["content"]


def test_action_card_atomic_claim_and_session_ownership(tmp_path, monkeypatch):
    from litloop import config, db
    from litloop.agents import chat_agent

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    action = {
        "id": "act123456789",
        "kind": "add_glossary",
        "title": "添加术语同义词",
        "summary": "A / B",
        "params": {"terms": ["SiOC", "silicon oxycarbide"]},
        "status": "pending",
        "result": None,
    }
    msg = db.add_agent_message("__draft__", "assistant", "提议添加术语", actions=[action])

    # Wrong session_id cannot cancel or update the action
    assert db.update_agent_action(msg["id"], action["id"], "cancelled", session_id="other_session", expected_status="pending") is None

    # Execute once -> confirmed
    res = chat_agent.execute_action("__draft__", msg["id"], action["id"])
    assert res["ok"] is True
    assert res["action"]["status"] == "confirmed"

    # Confirmed action cannot be cancelled back to cancelled
    assert db.update_agent_action(msg["id"], action["id"], "cancelled", session_id="__draft__", expected_status="pending") is None

    # Second execution attempt is rejected
    with pytest.raises(ValueError):
        chat_agent.execute_action("__draft__", msg["id"], action["id"])


def test_scorer_fast_fails_on_fatal_auth_error(monkeypatch):
    from litloop.agents import scorer

    call_count = 0

    def fake_chat(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise RuntimeError("HTTP 401: Invalid API key")

    monkeypatch.setattr(scorer, "chat", fake_chat)
    papers = [{"n": i, "title": f"Paper {i}", "abstract": "abs"} for i in range(1, 16)]
    cfg = {"builtin_agent_provider": "openai", "builtin_agent_model": "gpt-4.1", "builtin_agent_api_key": "sk-bad"}
    res = scorer.score_papers("q", [], papers, config=cfg, chunk_size=5, max_workers=1)

    assert call_count == 1, "fatal 401 should stop immediately without retrying or running remaining chunks"
    assert res["ratings"] == []
    assert res["error"] and "401" in res["error"]


def test_log_redacts_exception_tracebacks_and_x_api_key(tmp_path):
    from litloop import log as litlog

    litlog.disable_file_logging()
    log_path = litlog.enable_file_logging(tmp_path)
    assert log_path is not None
    logger = litlog.get_logger()
    try:
        try:
            raise RuntimeError("Auth failed with x-api-key: secret-key-9999 and Bearer tok_abcdefgh1234")
        except RuntimeError:
            logger.exception("request failed")
        tail = litlog.tail_file(50, path=log_path)
        joined = "\n".join(tail)
        assert "secret-key-9999" not in joined
        assert "tok_abcdefgh1234" not in joined
        assert "x-api-key: ***" in joined
        assert "Bearer ***" in joined
    finally:
        litlog.disable_file_logging()
