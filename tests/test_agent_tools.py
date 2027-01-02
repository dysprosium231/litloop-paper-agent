"""The built-in agent's tools: thin wrappers with schemas the model can read."""

from __future__ import annotations

import pytest

from litloop.agents import tools


def test_search_trims_the_result_and_reports_filters(monkeypatch):
    calls = {}

    def fake(query, **kwargs):
        calls.update(query=query, **kwargs)
        kwargs["stats"].update({"retracted": 2})
        kwargs["expansions"].append({"term": "SEM", "ok": True})
        return [{"doi": "10.1/a", "title": "A", "year": 2020, "journal": "J", "journal_rank": "CAS 1区",
                 "cited_by_count": 5, "abstract": "A" * 1000, "abstract_missing": False,
                 "authors": ["X"], "is_oa": True}]

    monkeypatch.setattr(tools, "search_papers_v2", fake)
    out = tools.search("SiC", limit=99)
    assert calls["limit"] == 50  # capped, whatever the model asked for
    assert out["count"] == 1 and out["papers"] == [
        {"doi": "10.1/a", "title": "A", "year": 2020, "journal": "J", "journal_rank": "CAS 1区",
         "cited_by_count": 5, "abstract": "A" * 800, "abstract_missing": False, "is_oa": True}]
    assert out["filtered"] == {"retracted": 2} and out["glossary"][0]["term"] == "SEM"


def test_no_filters_means_no_empty_noise(monkeypatch):
    monkeypatch.setattr(tools, "search_papers_v2", lambda q, **k: [])
    out = tools.search("x")
    assert out == {"query": "x", "count": 0, "papers": [], "filtered": None, "glossary": None}


def test_screening_save_checks_relevance_words(monkeypatch):
    saved = {}

    def fake_save(question, items, **kwargs):
        saved.update(question=question, items=items, **kwargs)
        return {"session": "s1", "added": 1, "total": 1, "by_relevance": {"高": 1}}

    monkeypatch.setattr(tools.screening, "save", fake_save)
    monkeypatch.setattr(tools.screening, "load", lambda session: {"question": "SiC/Al"})
    out = tools.screening_save("s1", [{"doi": "10.1/a", "relevance": "高", "reason": "对"},
                                     {"doi": "10.1/b", "relevance": "低", "title": "B", "year": 2020}])
    assert out == {"session": "s1", "added": 1, "total": 1, "by_relevance": {"高": 1}}
    assert saved["question"] == "SiC/Al" and saved["session"] == "s1"
    assert saved["items"][0] == {"doi": "10.1/a", "relevance": "高", "reason": "对"}
    assert saved["items"][1]["title"] == "B" and saved["items"][1]["year"] == 2020
    with pytest.raises(ValueError, match="评分不对"):
        tools.screening_save("s1", [{"doi": "10.1/a", "relevance": "interesting"}])


def test_a_quick_save_needs_a_question_but_can_create_the_session(monkeypatch):
    saved = {}

    def fake_save(question, items, **kwargs):
        saved.update(question=question, **kwargs)
        return {"session": "20261106-1-x", "added": 2, "total": 2, "by_relevance": {"高": 1, "低": 1}}

    monkeypatch.setattr(tools.screening, "save", fake_save)
    rows = [{"doi": "10.1/a", "relevance": "高", "title": "A"},
            {"doi": "10.1/b", "relevance": "低", "title": "B"}]
    with pytest.raises(ValueError, match="question"):
        tools.screening_save("", rows)
    out = tools.screening_save("", rows, question="SiC/Al 无压浸渗")
    assert out["session"] == "20261106-1-x"
    assert saved["question"] == "SiC/Al 无压浸渗" and saved["session"] is None  # a new session
    with pytest.raises(ValueError, match="没有评分"):
        tools.screening_save("s1", [], question="x")


def test_deep_search_tools_go_to_the_engine(monkeypatch):
    seen = {}
    monkeypatch.setattr(tools.deep, "start", lambda q, w, s, c, **k: seen.setdefault("start", (q, w, s, c, k)) or {})
    monkeypatch.setattr(tools.deep, "rate", lambda s, r: seen.__setitem__("rate", (s, r)) or {"saved": len(r)})
    monkeypatch.setattr(tools.deep, "next_batch", lambda s, force=False: seen.setdefault("next", (s, force)) or {})
    monkeypatch.setattr(tools.deep, "status", lambda s: seen.setdefault("status", s) or {})
    tools.deep_search_start("Q", ["a"], ["10.1/s"], None, batch_size=15)
    rated = tools.deep_search_rate("s1", [{"n": 1, "relevance": "高", "reason": "符合"}])
    tools.deep_search_next("s1", force=True)
    tools.deep_search_status("s1")
    assert seen["start"] == ("Q", ["a"], ["10.1/s"], [], {"criteria": None, "must_find": None, "batch_size": 15})
    assert rated == {"saved": 1} and seen["rate"] == ("s1", [{"n": 1, "relevance": "高", "reason": "符合"}])
    assert seen["next"] == ("s1", True) and seen["status"] == "s1"


def test_every_schema_names_a_function_and_stays_short():
    names = [tool["name"] for tool in tools.TOOLS]
    assert set(names) == set(tools.FUNCTIONS)
    for tool in tools.TOOLS:
        assert len(tool["description"]) <= 200, tool["name"]
        assert tool["parameters"]["type"] == "object"


def test_lookup_glossary_filters_and_caps_at_30(monkeypatch):
    entries = [
        {"id": "u1", "terms": ["PDC", "polymer-derived ceramic"], "source": "user", "note": "陶瓷前驱体"},
        *[
            {"id": f"element:E{i}", "terms": [f"E{i}", f"elem{i}"], "source": "builtin"}
            for i in range(40)
        ],
    ]
    monkeypatch.setattr(tools.glossary, "in_use", lambda: entries)

    all_out = tools.lookup_glossary("")
    assert all_out["total_in_use"] == 41
    assert all_out["count"] == 30
    assert all_out["entries"][0]["id"] == "u1"

    filtered = tools.lookup_glossary("polymer derived")
    assert filtered["count"] == 1
    assert filtered["entries"][0]["terms"] == ["PDC", "polymer-derived ceramic"]
    assert filtered["entries"][0]["note"] == "陶瓷前驱体"


def test_search_forwards_journal_filters_only_when_non_default(monkeypatch):
    seen_calls: list[dict] = []

    def fake(query, **kwargs):
        seen_calls.append({"query": query, "kwargs": kwargs})
        return []

    monkeypatch.setattr(tools, "search_papers_v2", fake)
    tools.search("SiC")
    assert "max_cas_zone" not in seen_calls[0]["kwargs"]
    assert "max_jcr_quartile" not in seen_calls[0]["kwargs"]
    assert "exclude_warning" not in seen_calls[0]["kwargs"]

    tools.search("SiC", max_cas_zone=2, max_jcr_quartile=1, exclude_warning=True)
    assert seen_calls[1]["kwargs"]["max_cas_zone"] == 2
    assert seen_calls[1]["kwargs"]["max_jcr_quartile"] == 1
    assert seen_calls[1]["kwargs"]["exclude_warning"] is True
