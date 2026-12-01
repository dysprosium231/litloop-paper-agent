"""Regression tests for Task 1: publishers/access, elsevier_check, _elsevier_api, scihub, and sources/publishers."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import Mock

import requests


def test_access_classify_429_and_closes_owned_session(monkeypatch):
    from litloop.publishers import access

    closed = {"session": 0, "resp": 0}

    class _FakeResp:
        def __init__(self, status_code: int, url: str = "https://example.org/p.pdf", content_type: str = "text/html", text: str = ""):
            self.status_code = status_code
            self.url = url
            self.headers = {"content-type": content_type}
            self.history = []
            self.text = text

        def iter_content(self, chunk_size=4096):
            yield self.text.encode("utf-8")

        def close(self):
            closed["resp"] += 1

    class _FakeSess:
        def get(self, url, **kw):
            if "doi.org" in url:
                return _FakeResp(200, url="https://pubs.acs.org/doi/10.1021/test", text="<html></html>")
            return _FakeResp(429, url=url, text="Too Many Requests")

        def close(self):
            closed["session"] += 1

    monkeypatch.setattr(access.requests, "Session", _FakeSess)
    res = access.verify_publisher_access("acs", probe_pdf=True, max_candidates=1)
    assert closed["session"] == 1
    assert closed["resp"] >= 1
    assert res["candidate_probes"][0]["classification"] == "rate_limited"


def test_elsevier_check_url_encodes_special_doi(monkeypatch):
    from litloop.sources import elsevier_check

    seen_urls: list[str] = []

    def fake_head(url, **kw):
        seen_urls.append(url)
        return Mock(status_code=200)

    monkeypatch.setattr(elsevier_check.requests, "head", fake_head)
    code, verdict = elsevier_check._head_probe("10.1016/S0140-6736(20)30183-5#foo?bar", "k", None)
    assert code == 200 and verdict == elsevier_check.ENTITLED
    assert "%23" in seen_urls[0] and "%3F" in seen_urls[0]


def test_elsevier_api_closes_session_and_encodes_doi(tmp_path, monkeypatch):
    from litloop.publishers.strategies import _elsevier_api

    closed = {"n": 0}
    seen_urls: list[str] = []

    class _FakeSess:
        trust_env = False
        proxies = {}

        def get(self, url, **kw):
            seen_urls.append(url)
            return Mock(status_code=403, headers={}, content=b"", text="")

        def close(self):
            closed["n"] += 1

    monkeypatch.setattr(requests, "Session", _FakeSess)
    res = _elsevier_api.try_elsevier_api("10.1016/j.test#1", tmp_path / "a.pdf", {"elsevier_api_key": "k"})
    assert res is None
    assert closed["n"] >= 1
    assert all("%23" in u for u in seen_urls)


def test_scihub_http_altcha_closes_session_on_error(tmp_path, monkeypatch):
    from litloop.sources import scihub

    closed = {"n": 0}

    class _FakeSess:
        trust_env = False
        headers = {}
        proxies = {}
        cookies = {}

        def get(self, url, **kw):
            raise requests.ConnectionError("boom")

        def close(self):
            closed["n"] += 1

    monkeypatch.setattr(scihub.requests, "Session", _FakeSess)
    res = scihub._http_altcha_download("https://sci-hub.example/10.1/a", "https://sci-hub.example", "10.1/a", tmp_path / "a.pdf", {})
    assert res is None
    assert closed["n"] == 1


def test_sources_publishers_resolve_doi_closes_session_and_encodes_doi(monkeypatch):
    from litloop.sources import publishers

    closed = {"n": 0}
    seen_urls: list[str] = []

    class _FakeSess:
        trust_env = False

        def head(self, url, **kw):
            seen_urls.append(url)
            return Mock(is_redirect=True, headers={"location": "https://nature.com/article/10.1007/x"}, url=url)

        def close(self):
            closed["n"] += 1

    monkeypatch.setattr(publishers.requests, "Session", _FakeSess)
    monkeypatch.setattr("litloop.network.apply_host_proxy", lambda s, c: None)
    url = publishers.resolve_doi("10.1007/x#1?a=b", {})
    assert url == "https://nature.com/article/10.1007/x"
    assert closed["n"] == 1
    assert "%23" in seen_urls[0] and "%3F" in seen_urls[0]
