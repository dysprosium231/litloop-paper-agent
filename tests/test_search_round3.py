"""Offline tests for Round 5 search improvements:
- scansci-find availability TTL + file-signature cache
- quick._collect_one fallback error propagation
- deep._topic_search / _exact_terms / _exact_candidates slash-compound protection
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from litloop.search import deep, quick, scansci_find


def test_find_cli_available_caches_by_signature_and_ttl(tmp_path: Path, monkeypatch):
    scansci_find.reset_cli_available_cache()
    exe = tmp_path / "scansci-find.exe"
    exe.write_bytes(b"v1")

    calls = 0
    now = [100.0]

    def fake_run(cmd, **kwargs):
        nonlocal calls
        calls += 1
        return SimpleNamespace(returncode=0, stdout="catalog: openalex crossref")

    monkeypatch.setattr(scansci_find, "_which_cli", lambda: str(exe))
    monkeypatch.setattr(scansci_find.subprocess, "run", fake_run)
    monkeypatch.setattr(scansci_find.time, "monotonic", lambda: now[0])

    try:
        assert scansci_find.find_cli_available() is True
        assert scansci_find.find_cli_available() is True
        assert calls == 1

        # Executable size/mtime changes -> cache invalidates immediately.
        exe.write_bytes(b"v2-longer-binary")
        assert scansci_find.find_cli_available() is True
        assert calls == 2

        # TTL expires -> re-probes once.
        now[0] += scansci_find._CLI_AVAIL_TTL + 1.0
        assert scansci_find.find_cli_available() is True
        assert calls == 3

        # Explicit reset -> re-probes immediately.
        scansci_find.reset_cli_available_cache()
        assert scansci_find.find_cli_available() is True
        assert calls == 4
    finally:
        scansci_find.reset_cli_available_cache()


def test_find_cli_available_does_not_cache_missing_cli(tmp_path: Path, monkeypatch):
    scansci_find.reset_cli_available_cache()
    exe = tmp_path / "scansci-find.exe"
    exe.write_bytes(b"ok")
    present = [False]

    monkeypatch.setattr(scansci_find, "_which_cli", lambda: str(exe) if present[0] else None)
    monkeypatch.setattr(
        scansci_find.subprocess,
        "run",
        lambda cmd, **kw: SimpleNamespace(returncode=0, stdout="catalog"),
    )

    try:
        assert scansci_find.find_cli_available() is False
        present[0] = True
        assert scansci_find.find_cli_available() is True
    finally:
        scansci_find.reset_cli_available_cache()


def test_collect_one_preserves_errors_when_discovery_fallback_runs(monkeypatch):
    monkeypatch.setattr(scansci_find, "find_cli_available", lambda: True)

    def boom(*args, **kwargs):
        raise RuntimeError("discovery crashed")

    monkeypatch.setattr(scansci_find, "search", boom)

    def fake_search_papers(query, *, limit=10, year_from=None, year_to=None, sort=None, errors=None, **kw):
        assert errors is not None
        errors.append("OpenAlex 429: Rate limit exceeded")
        return []

    monkeypatch.setattr(quick, "search_papers", fake_search_papers)
    errors: list[str] = []
    out = quick._collect_one("ceramic aerogel", 10, None, None, None, errors=errors)
    assert out == []
    assert errors == ["OpenAlex 429: Rate limit exceeded"]


def test_deep_topic_search_protects_slash_compounds():
    assert deep._topic_search("SiC/Al composite") == '"SiC/Al" composite'
    assert deep._topic_search("SiC/Al|SiCp/Al infiltration") == '("SiC/Al" OR "SiCp/Al") AND infiltration'
    assert deep._topic_search("ceramic aerogel") == "ceramic aerogel"


def test_deep_exact_terms_and_candidates_protect_slash_compounds(monkeypatch):
    terms = deep._exact_terms(["SiC/Al pressureless infiltration composite"], ["SiC/Al"])
    assert any("sic/al" in t for t in terms)

    captured_filters: list[str] = []

    def fake_pages(flt: str, max_records: int, *, split_over: bool = True) -> list[dict[str, Any]]:
        captured_filters.append(flt)
        return []

    monkeypatch.setattr(deep, "_pages", fake_pages)
    deep._exact_candidates(["sic/al pressureless infiltration"], 2020, 2025)
    assert len(captured_filters) == 1
    assert 'title_and_abstract.search:"sic/al" pressureless infiltration' in captured_filters[0]
    assert "from_publication_date:2020-01-01" in captured_filters[0]
    assert "to_publication_date:2025-12-31" in captured_filters[0]
