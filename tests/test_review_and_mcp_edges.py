"""Edge-case regression tests for systematic review (blind review / Cohen kappa / arbitration), scorer error propagation, and MCP bounds."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest


def test_blind_review_and_compare_reviewers_edge_cases(tmp_path, monkeypatch):
    from litloop import config, db
    from litloop.search import screening

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    saved = screening.save(
        "SiC ceramic review",
        [
            {"doi": "10.1/p1", "title": "Paper 1", "relevance": "高", "reason": "match"},
            {"doi": "10.1/p2", "title": "Paper 2", "relevance": "中", "reason": "partial"},
            {"doi": "10.1/p3", "title": "Paper 3", "relevance": "低", "reason": "weak"},
        ],
        criteria=["SiC only"],
    )
    sid = saved["session"]

    # 1. Blind review strips reviewer 1 ratings and decisions
    packet = screening.export_blind_review(sid)
    assert len(packet["items"]) == 3
    for row in packet["items"]:
        assert row["decision"] is None
        assert "relevance" not in row
        assert "user_relevance" not in row

    # 2. Zero compared items -> kappa=None, label=样本不足
    cmp0 = screening.compare_reviewers(sid, [{"doi": "10.1/p1", "decision": "selected"}])
    assert cmp0["compared"] == 0
    assert cmp0["kappa"] is None
    assert cmp0["agreement_rate"] is None
    assert cmp0["kappa_label"] == "样本不足"

    # 3. All-include (pe == 1.0, po == 1.0) -> kappa == 1.0
    db.batch_update_items(sid, [
        {"doi": "10.1/p1", "decision": "selected"},
        {"doi": "10.1/p2", "decision": "selected"},
    ])
    cmp_all = screening.compare_reviewers(sid, [
        {"doi": "10.1/p1", "decision": "纳入"},
        {"doi": "10.1/p2", "decision": True},
    ])
    assert cmp_all["compared"] == 2
    assert cmp_all["kappa"] == 1.0
    assert cmp_all["agreement_rate"] == 1.0
    assert cmp_all["disagreements"] == []

    # 4. Mixed disagreement + unmatched r2 + arbitration resolution
    db.batch_update_items(sid, [{"doi": "10.1/p3", "decision": "rejected", "reject_reason": "out of scope"}])
    cmp_mix = screening.compare_reviewers(sid, [
        {"doi": "10.1/p1", "decision": "include"},
        {"doi": "10.1/p2", "decision": "排除", "reject_reason": "wrong material"},
        {"doi": "10.1/p3", "decision": False},
        {"doi": "10.1/unknown", "decision": "selected"},
    ])
    assert cmp_mix["compared"] == 3
    assert cmp_mix["both_include"] == 1
    assert cmp_mix["both_exclude"] == 1
    assert cmp_mix["r1_only"] == 1
    assert cmp_mix["unmatched_r2"] == 1
    assert len(cmp_mix["disagreements"]) == 1
    assert cmp_mix["disagreements"][0]["doi"] == "10.1/p2"

    # Arbitrate p2 -> rejected resolves disagreement
    db.batch_update_items(sid, [{"doi": "10.1/p2", "decision": "rejected", "reject_reason": "arbitrated"}])
    cmp_after = screening.compare_reviewers(sid, [
        {"doi": "10.1/p1", "decision": "selected"},
        {"doi": "10.1/p2", "decision": "rejected"},
        {"doi": "10.1/p3", "decision": "rejected"},
    ])
    assert cmp_after["disagreements"] == []
    assert cmp_after["kappa"] == 1.0


def test_scorer_fatal_error_propagates_to_runner_and_watches(tmp_path, monkeypatch):
    from litloop import config
    from litloop.agents import runner, scorer
    from litloop.search import quick, screening, watches

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    cfg = {
        "builtin_agent_provider": "openai",
        "builtin_agent_model": "gpt-4.1",
        "builtin_agent_api_key": "sk-bad",
    }

    # Force scorer to fail fatally with HTTP 401
    monkeypatch.setattr(scorer, "chat", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("HTTP 401: Invalid API key")))

    # 1. runner.run_builtin_search (quick mode) surfaces fatal error as RuntimeError
    monkeypatch.setattr(
        quick,
        "search_papers_v2",
        lambda *a, **kw: [{"doi": "10.1/a", "title": "SiC Paper", "year": 2025, "abstract": "SiC ceramic"}],
    )
    with pytest.raises(RuntimeError, match="401"):
        runner.run_builtin_search(
            {
                "question": "SiC ceramics",
                "mode": "quick",
                "planned_queries": ["SiC ceramic"],
                "limit": 5,
            },
            config=cfg,
        )

    # 2. watches.merge_into_session does not crash on fatal scorer error and falls back cleanly with error note
    saved = screening.save(
        "SiC ceramics",
        [{"doi": "10.1/old", "title": "Old Paper", "relevance": "高", "reason": "ok"}],
    )
    sid = saved["session"]
    w = watches.add(sid, "SiC ceramic")
    monkeypatch.setattr(config, "load_config", lambda: dict(cfg))

    merged = watches.merge_into_session(
        w["id"],
        [{"doi": "10.1/new1", "title": "New SiC Paper", "year": 2026, "abstract": "new study"}],
        score=True,
    )
    assert merged["added"] == 1
    assert merged["scored"] is False
    assert "401" in merged.get("note", "")


def test_mcp_tool_docstrings_within_200_chars_and_param_validation(monkeypatch):
    from litloop import server

    # 1. All MCP tool docstrings <= 200 chars (raw & cleaned)
    src = Path("src/litloop/server.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    tool_count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            is_tool = any(
                (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "tool")
                or (isinstance(d, ast.Attribute) and d.attr == "tool")
                for d in node.decorator_list
            )
            if is_tool:
                tool_count += 1
                raw_doc = ast.get_docstring(node, clean=False) or ""
                assert len(raw_doc) <= 200, f"{node.name} docstring exceeds 200 chars ({len(raw_doc)})"
    assert tool_count == 21

    # 2. litloop_search parameter bounds
    r_year = json.loads(server.litloop_search("sic", year_from=2025, year_to=2020))
    assert "error" in r_year and "year_from" in r_year["error"]

    r_cas = json.loads(server.litloop_search("sic", max_cas_zone=5))
    assert "error" in r_cas and "max_cas_zone" in r_cas["error"]

    r_jcr = json.loads(server.litloop_search("sic", max_jcr_quartile=0))
    assert "error" in r_jcr and "max_jcr_quartile" in r_jcr["error"]

    captured_limit: list[int] = []
    monkeypatch.setattr(server, "search_papers", lambda *a, **kw: (captured_limit.append(kw["limit"]) or []))
    server.litloop_search("sic", limit=-5)
    assert captured_limit == [1]

    # 3. litloop_deep_search parameter bounds & unknown action
    r_ds_year = json.loads(server.litloop_deep_search(action="start", question="q", year_from=2026, year_to=2021))
    assert "error" in r_ds_year and "year_from" in r_ds_year["error"]

    r_ds_act = json.loads(server.litloop_deep_search(action="bogus"))
    assert "error" in r_ds_act and "unknown action" in r_ds_act["error"]

    # 4. litloop_screening missing session & unknown action
    r_sc = json.loads(server.litloop_screening(action="decide"))
    assert "error" in r_sc and "session" in r_sc["error"]
    r_sc2 = json.loads(server.litloop_screening(action="unknown"))
    assert "error" in r_sc2 and "unknown action" in r_sc2["error"]
