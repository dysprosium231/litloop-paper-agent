"""Offline unit tests for Round 2 search quality improvements (quick.py & deep.py)."""

from __future__ import annotations

from typing import Any

import pytest

from litloop.search import deep, quick


def test_protect_slash_compounds_preserves_urls_dois_and_quoted_text() -> None:
    assert quick.protect_slash_compounds("SiC/Al composites") == '"SiC/Al" composites'
    assert quick.protect_slash_compounds("SiCp/Al and Ti/Al interface") == '"SiCp/Al" and "Ti/Al" interface'
    assert quick.protect_slash_compounds('"SiC/Al" composites') == '"SiC/Al" composites'
    assert quick.protect_slash_compounds("https://example.org/a/b SiC/Al") == 'https://example.org/a/b "SiC/Al"'
    assert quick.protect_slash_compounds("10.1038/s41467-025-58240-4") == "10.1038/s41467-025-58240-4"
    assert quick.protect_slash_compounds("2024/05 thermal conductivity") == "2024/05 thermal conductivity"
    assert quick.protect_slash_compounds("(Al2O3/SiC) ceramic") == '("Al2O3/SiC") ceramic'


def test_search_openalex_applies_slash_compound_protection(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    class _FakeResp:
        status_code = 200

        def json(self) -> dict[str, Any]:
            return {"results": []}

    class _FakeSession:
        def get(self, url: str, params: dict[str, Any] | None = None, timeout: int = 30):
            captured["params"] = dict(params or {})
            return _FakeResp()

    monkeypatch.setattr(quick, "_plain_session", lambda: _FakeSession())
    monkeypatch.setattr(quick, "load_config", lambda: {"openalex_api_key": ""})

    quick._search_openalex("SiC/Al pressure infiltration", limit=5)
    assert 'title_and_abstract.search:"SiC/Al" pressure infiltration' in captured["params"]["filter"]


def test_deep_rate_accepts_english_aliases_and_reports_supported_values(monkeypatch) -> None:
    saved_items: list[dict[str, Any]] = []
    fake_state = {
        "session": "sess_alias",
        "last_batch": [
            {"doi": "10.1000/a", "title": "Paper A", "year": 2024},
            {"doi": "10.1000/b", "title": "Paper B", "year": 2024},
            {"doi": "10.1000/c", "title": "Paper C", "year": 2024},
            {"doi": "10.1000/d", "title": "Paper D", "year": 2024},
            {"doi": "10.1000/e", "title": "Paper E", "year": 2024},
        ],
    }

    def fake_save(_q, items, *, session, mode):
        saved_items.extend(items)
        return {"total": len(items), "by_relevance": {}}

    monkeypatch.setattr(deep, "_load", lambda s: fake_state)
    monkeypatch.setattr(deep.screening, "save", fake_save)
    monkeypatch.setattr(deep.screening, "untranslated", lambda s: [])

    out = deep.rate(
        "sess_alias",
        [
            {"n": 1, "relevance": "HIGH", "reason": "direct hit"},
            {"n": 2, "relevance": "med", "reason": "partial"},
            {"n": 3, "relevance": "Low", "reason": "weak"},
            {"n": 4, "relevance": "irrelevant", "reason": "off topic"},
            {"n": 5, "relevance": "not_relevant", "reason": "off topic"},
        ],
    )
    assert out["saved"] == 5
    assert [it["relevance"] for it in saved_items] == ["高", "中", "低", "不相关", "不相关"]

    with pytest.raises(ValueError) as exc_info:
        deep.rate("sess_alias", [{"n": 1, "relevance": "maybe"}])
    msg = str(exc_info.value)
    assert "高" in msg and "不相关" in msg
    assert "high" in msg and "not_relevant" in msg


def test_deep_dedupe_pool_prefers_published_over_preprints() -> None:
    pool: dict[str, dict[str, Any]] = {
        "10.2139/ssrn.4567890": {
            "doi": "10.2139/ssrn.4567890",
            "title": "Pressure Infiltration of SiC/Al Composites at Elevated Temperature",
            "year": 2024,
            "journal": "SSRN Electronic Journal",
            "authors": ["Wei Zhang", "Li Chen"],
            "cited_by_count": 2,
            "abstract": "Preprint abstract with full experimental details.",
            "via": ["query: sic/al"],
        },
        "10.1016/j.jmrt.2025.01.001": {
            "doi": "10.1016/j.jmrt.2025.01.001",
            "title": "Pressure infiltration of SiC/Al composites at elevated temperature",
            "year": 2025,
            "journal": "Journal of Materials Research and Technology",
            "authors": ["W. Zhang", "L. Chen"],
            "cited_by_count": 15,
            "abstract": "",
            "via": ["cites_seed"],
        },
        "10.21203/rs.3.rs-999999/v1": {
            "doi": "10.21203/rs.3.rs-999999/v1",
            "title": "Pressure Infiltration of SiC/Al Composites at Elevated Temperature",
            "year": 2024,
            "journal": "Research Square",
            "authors": ["Wei Zhang"],
            "cited_by_count": 0,
            "abstract": "",
            "via": ["query: rs"],
        },
        "10.1016/j.jmrt.2020.01.001": {
            "doi": "10.1016/j.jmrt.2020.01.001",
            "title": "Pressure Infiltration of SiC/Al Composites at Elevated Temperature",
            "year": 2020,
            "journal": "Different Older Paper",
            "authors": ["Wei Zhang"],
            "cited_by_count": 50,
            "abstract": "Older unrelated work.",
            "via": ["query: old"],
        },
    }

    removed = deep._dedupe_pool(pool)
    assert removed == 2
    assert "10.1016/j.jmrt.2025.01.001" in pool
    assert "10.2139/ssrn.4567890" not in pool
    assert "10.21203/rs.3.rs-999999/v1" not in pool
    # Year difference > 1 is NOT merged.
    assert "10.1016/j.jmrt.2020.01.001" in pool

    winner = pool["10.1016/j.jmrt.2025.01.001"]
    assert winner["abstract"] == "Preprint abstract with full experimental details."
    assert winner["preprint_doi"] in ("10.2139/ssrn.4567890", "10.21203/rs.3.rs-999999/v1")
    assert set(winner["via"]) == {"cites_seed", "query: sic/al", "query: rs"}


def test_deep_start_soft_time_budget_trims_and_returns_first_batch(monkeypatch) -> None:
    expand_called = False

    def fake_save_screening(question, items, **kw):
        return {"session": "sess_budget"}

    def fake_by_filter(field, values, extra=None):
        if values == ["10.1000/seed1"]:
            return [{
                "openalex": "W1",
                "doi": "10.1000/seed1",
                "title": "Seed Paper on SiC/Al",
                "year": 2023,
                "journal": "Acta Materialia",
                "issn": [],
                "authors": ["Alice Smith"],
                "cited_by_count": 20,
                "abstract": "Seed abstract.",
                "refs": ["W10", "W11"],
                "type": "article",
            }]
        return []

    def fake_keyword_candidates(queries, y1, y2):
        return {
            queries[0]: [{
                "doi": "10.1000/cand1",
                "title": "Candidate Paper on SiC/Al Infiltration",
                "year": 2024,
                "journal": "Materials & Design",
                "issn": [],
                "authors": ["Bob Lee"],
                "cited_by_count": 10,
                "abstract": "Candidate abstract about SiC/Al infiltration.",
            }]
        }

    def fake_expand(state, seed_keys, *, deadline=None):
        nonlocal expand_called
        expand_called = True
        return 0

    class _DummyProgress:
        def __init__(self, *args, **kwargs):
            pass

        def phase(self, *args, **kwargs):
            pass

        def step(self, *args, **kwargs):
            pass

        def finish(self, *args, **kwargs):
            pass

    monkeypatch.setattr(deep.screening, "save", fake_save_screening)
    monkeypatch.setattr(deep.store, "Progress", _DummyProgress)
    monkeypatch.setattr(deep, "_glossary_expansions", lambda q, c: ({}, {}, []))
    monkeypatch.setattr(deep, "_by_filter", fake_by_filter)
    monkeypatch.setattr(deep, "_keyword_candidates", fake_keyword_candidates)
    monkeypatch.setattr(deep, "_expand", fake_expand)
    monkeypatch.setattr(deep, "_save", lambda st: None)
    monkeypatch.setattr(deep, "_ratings", lambda st: {})
    monkeypatch.setattr(deep, "_score", lambda st: None)
    monkeypatch.setattr(deep, "_next_batch", lambda st, deadline=None: {"session": st["session"], "batch": [{"n": 1}]})

    # Tiny positive budget (1.0s < 8.0s reserve) forces immediate soft trim before expansion.
    out = deep.start(
        "SiC/Al infiltration",
        ["SiC/Al infiltration"],
        ["10.1000/seed1"],
        ["SiC", "aluminum"],
        time_budget_s=1.0,
    )
    assert out.get("budget_trimmed") is True
    assert expand_called is False
    assert out["batch"] == [{"n": 1}]

    # time_budget_s <= 0 disables soft budget guard and allows _expand to run.
    expand_called = False
    out_off = deep.start(
        "SiC/Al infiltration",
        ["SiC/Al infiltration"],
        ["10.1000/seed1"],
        ["SiC", "aluminum"],
        time_budget_s=0,
    )
    assert "budget_trimmed" not in out_off
    assert expand_called is True
