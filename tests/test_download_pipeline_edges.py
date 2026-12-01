"""Edge-case regression tests for download pipeline, external sources, preprint priority, and arXiv alignment."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from unittest.mock import Mock, patch

import requests


def test_download_url_cleans_part_file_on_stream_error(tmp_path, monkeypatch):
    from litloop.download import pipeline

    class _BrokenResp:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def iter_content(self, chunk_size=8192):
            yield b"%PDF-1.7\n" + b"x" * 12000
            raise requests.ConnectionError("mid-stream drop")

    class _FakeSession:
        trust_env = False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, *a, **kw):
            return _BrokenResp()

    monkeypatch.setattr(requests, "Session", _FakeSession)
    out = pipeline._download_url("https://example.org/p.pdf", tmp_path, "10.1234/broken", {}, None)
    assert out is None
    assert list(tmp_path.glob("*.pdf")) == []
    assert list(tmp_path.glob("*.part")) == []


def test_run_scihub_then_single_cancel_does_not_enqueue_round2(tmp_path, monkeypatch):
    from litloop import sources
    from litloop.download import pipeline
    from litloop.download import progress as progress_mod

    monkeypatch.setattr(pipeline, "_enrich_oa_urls", lambda entries, cfg: None)
    monkeypatch.setattr(progress_mod, "start_task", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "set_output_dir", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "update", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "item_stage", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "item_result", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "advance", lambda *a, **kw: None)
    monkeypatch.setattr(progress_mod, "finish", lambda *a, **kw: None)
    monkeypatch.setattr("litloop.sources.scihub.too_new", lambda doi, cfg: False)
    monkeypatch.setattr("litloop.sources.scihub_speed.measure", lambda cfg: None)

    round2_calls: list[str] = []

    def fake_download(ident, out_dir, _batch=True, **kw):
        if kw.get("strategy") == "scihub_only":
            # User cancels during Sci-Hub round
            sources.cancel_downloads()
            return {"success": False, "doi": ident, "error": "cancelled by user", "error_type": "cancelled"}
        round2_calls.append(ident)
        return {"success": False, "doi": ident, "error": "should not reach round 2"}

    monkeypatch.setattr(sources, "download", fake_download)
    entries = [pipeline.QueueEntry(identifier="10.1000/a"), pipeline.QueueEntry(identifier="10.1000/b")]
    rows = pipeline.run_scihub_then_single(
        entries, tmp_path, config={"scihub_enabled": True, "download_strategy": "fastest"}, rounds="all"
    )
    assert round2_calls == [], "cancelled Sci-Hub items must not be queued into Round 2"
    assert len(rows) == 2
    assert all(r.get("error_type") == "cancelled" for r in rows)


def test_transient_retry_aborts_sleep_on_cancel(tmp_path, monkeypatch):
    from litloop import sources
    from litloop.download import pipeline

    results = [{"doi": "10.1000/t", "success": False, "error": "timeout"}]
    entries = [pipeline.QueueEntry(identifier="10.1000/t")]

    def trigger_cancel():
        time.sleep(0.15)
        sources.cancel_downloads()

    t0 = time.monotonic()
    th = threading.Thread(target=trigger_cancel, daemon=True)
    th.start()
    pipeline._transient_retry(results, entries, tmp_path, {"fast_retry": True, "fast_retry_wait_sec": 30})
    elapsed = time.monotonic() - t0
    th.join(timeout=1.0)
    assert elapsed < 3.0, f"expected cancel-aware sleep to exit quickly, took {elapsed:.2f}s"


def test_arxiv_id_and_doi_alignment():
    from litloop.desktop import download_jobs
    from litloop.identifiers import normalize_arxiv_id

    assert normalize_arxiv_id("arXiv:2401.12345v2") == "2401.12345"
    assert normalize_arxiv_id("https://arxiv.org/abs/2401.12345") == "2401.12345"
    keys_bare = download_jobs.same_paper("2401.12345")
    keys_doi = download_jobs.same_paper("10.48550/arXiv.2401.12345")
    assert keys_bare == keys_doi
    assert "2401.12345" in keys_doi
    assert "10.48550/arxiv.2401.12345" in keys_bare


def test_preprint_held_while_formal_version_wins(tmp_path, monkeypatch):
    from litloop import sources

    from litloop.download import pdf as pdf_mod
    monkeypatch.setattr(pdf_mod, "is_suspicious_pdf", lambda *a, **kw: False)
    monkeypatch.setattr(pdf_mod, "paper_check", lambda *a, **kw: "ok")
    monkeypatch.setattr(pdf_mod, "preprint_mark", lambda *a, **kw: "")
    def fake_preprint_lane(doi, out_path, cfg):
        out_path.write_bytes(b"%PDF-1.4\n" + b"0" * 15000)
        return {"success": True, "doi": doi, "file": str(out_path), "source": "OpenAlexOA", "preprint": True}

    def fake_formal_lane(doi, out_path, cfg):
        time.sleep(0.12)
        out_path.write_bytes(b"%PDF-1.4\n" + b"1" * 15000)
        return {"success": True, "doi": doi, "file": str(out_path), "source": "Publisher", "preprint": False}

    failures: list = []
    res = sources._run_tiers_parallel(
        [([(fake_preprint_lane, "OpenAlexOA"), (fake_formal_lane, "Publisher")], "T1", 5)],
        "10.1038/s41598-024-67653-y",
        tmp_path,
        tmp_path / "final.pdf",
        {"race_mode": "full", "verify_pdf_doi": False},
        False,
        5,
        failures=failures,
    )
    assert res is not None and res.get("success") is True
    assert res.get("source") == "Publisher"
    assert not res.get("preprint")


def test_springer_oa_only_does_not_cache_transient_429_or_503(monkeypatch):
    from litloop.sources import springer_tdm

    key = "transient-test-key"
    springer_tdm._OA_ONLY_KEYS.pop(key, None)
    statuses = [429, 200]

    class _FakeSess:
        def get(self, *a, **kw):
            return Mock(status_code=statuses.pop(0), text="")

        def close(self):
            pass

    monkeypatch.setattr(springer_tdm, "_session", lambda cfg: _FakeSess())
    assert springer_tdm._is_oa_only_key(key, {}) is False
    assert key not in springer_tdm._OA_ONLY_KEYS, "429 must not be cached"
    assert springer_tdm._is_oa_only_key(key, {}) is True
    assert springer_tdm._OA_ONLY_KEYS.get(key) is True
    springer_tdm._OA_ONLY_KEYS.pop(key, None)


def test_openalex_oa_passes_api_key_and_encoded_mailto(tmp_path, monkeypatch):
    from litloop.sources import openalex

    seen_urls: list[str] = []

    def fake_fetch_json(url, cfg, **kw):
        seen_urls.append(url)
        return None

    monkeypatch.setattr(openalex, "fetch_json", fake_fetch_json)
    openalex.try_openalex_oa(
        "10.1000/abc",
        tmp_path / "a.pdf",
        {"email": "a+b@example.edu", "openalex_api_key": "oa-secret-1"},
    )
    assert len(seen_urls) == 1
    assert "api_key=oa-secret-1" in seen_urls[0]
    assert "mailto=a%2Bb%40example.edu" in seen_urls[0]


def test_semantic_scholar_fails_fast_on_403_and_honors_retry_after(monkeypatch):
    from litloop.sources import semantic_scholar as s2

    sleeps: list[float] = []
    monkeypatch.setattr(s2.time, "sleep", lambda sec: sleeps.append(sec))

    calls = 0

    def fake_get_403(*a, **kw):
        nonlocal calls
        calls += 1
        return Mock(status_code=403, headers={})

    monkeypatch.setattr(s2.requests, "get", fake_get_403)
    assert s2._s2_request("https://api.semanticscholar.org/graph/v1/paper/search", {}) is None
    assert calls == 1 and sleeps == [], "403 must fail fast without retrying"

    calls = 0
    replies = [Mock(status_code=429, headers={"Retry-After": "3"}), Mock(status_code=200, headers={}, json=lambda: {"data": []})]

    def fake_get_429(*a, **kw):
        nonlocal calls
        calls += 1
        return replies.pop(0)

    monkeypatch.setattr(s2.requests, "get", fake_get_429)
    res = s2._s2_request("https://api.semanticscholar.org/graph/v1/paper/search", {})
    assert res == {"data": []}
    assert calls == 2 and sleeps == [3.0]


def test_openaire_makes_single_xml_request_when_empty(tmp_path, monkeypatch):
    from litloop.sources import openaire

    xml_calls = 0

    class _FakeSess:
        trust_env = False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kw):
            nonlocal xml_calls
            xml_calls += 1
            return Mock(status_code=200, text="<response/>")

    monkeypatch.setattr(requests, "Session", _FakeSess)
    monkeypatch.setattr(openaire, "fetch_json", lambda *a, **kw: None)
    assert openaire.try_openaire("10.1000/none", tmp_path / "x.pdf", {}) is None
    assert xml_calls == 1, "OpenAIRE must not fire the same XML request twice"


def test_abstracts_scopus_stops_on_401_and_encodes_doi(monkeypatch):
    from litloop.search import abstracts

    seen_urls: list[str] = []

    class _FakeSess:
        def get(self, url, **kw):
            seen_urls.append(url)
            return Mock(status_code=401, headers={})

        def close(self):
            pass

    monkeypatch.setattr(abstracts, "_session", lambda: _FakeSess())
    scopus = abstracts._Scopus("bad-key")
    assert scopus.get("10.1016/j.foo#1?x", 5.0) is None
    assert scopus.exhausted is True
    assert "%23" in seen_urls[0] and "%3F" in seen_urls[0]
    # Second call must not hit network
    assert scopus.get("10.1016/j.bar", 5.0) is None
    assert len(seen_urls) == 1
