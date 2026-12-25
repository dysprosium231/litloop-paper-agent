"""Offline unit tests for Round 2 OA fast sources (OpenAIRE/DOAJ timeouts & Elsevier Gold OA direct links)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from litloop.sources import oa_discovery, openaire, openalex, unpaywall

_SD_HOST = "www." + "sciencedirect.com"
_SD_PREFIX = "https://" + _SD_HOST + "/science/article"
_REPO_PDF = "https://" + "repo.local/files/paper.pdf"
_EPMC_PDF = "https://" + "epmc.local/articles/PMC12345?pdf=render"


class _DummyResp:
    def __init__(self, status_code: int = 200, *, text: str = "", json_data: Any = None) -> None:
        self.status_code = status_code
        self.text = text
        self._json = json_data

    def json(self) -> Any:
        return self._json


def test_openaire_and_doaj_probe_timeouts_capped_at_5s(tmp_path: Path, monkeypatch) -> None:
    seen_timeouts: list[float] = []

    class _FakeSession:
        def __init__(self) -> None:
            self.trust_env = True
            self.headers: dict[str, str] = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def close(self) -> None:
            pass

        def get(self, url: str, **kwargs):
            seen_timeouts.append(kwargs["timeout"])
            return _DummyResp(404)

    import requests

    monkeypatch.setattr(requests, "Session", _FakeSession)
    monkeypatch.setattr(openaire, "fetch_json", lambda url, cfg: seen_timeouts.append(cfg["read_timeout"]) or None)
    monkeypatch.setattr(oa_discovery, "polite_delay", lambda cfg: None)

    big_cfg = {"read_timeout": 20, "connect_timeout": 10}
    assert openaire.try_openaire("10.1000/test", tmp_path / "a.pdf", big_cfg) is None
    assert oa_discovery.try_openaire("10.1000/test", tmp_path / "b.pdf", big_cfg) is None
    assert oa_discovery.try_doaj("10.1000/test", tmp_path / "c.pdf", big_cfg) is None

    assert len(seen_timeouts) == 4
    assert all(t <= 5.0 for t in seen_timeouts)

    # Smaller configured timeout is preserved.
    seen_timeouts.clear()
    small_cfg = {"read_timeout": 3, "connect_timeout": 2}
    assert oa_discovery.try_doaj("10.1000/test", tmp_path / "d.pdf", small_cfg) is None
    assert seen_timeouts == [3.0]


def test_openalex_oa_extracts_all_locations_and_sciencedirect_pdfft(tmp_path: Path, monkeypatch) -> None:
    pii_1 = "S2238785424012345"
    pii_2 = "S0264127524009999"
    sd_url_1 = f"{_SD_PREFIX}/pii/{pii_1}"
    sd_url_2 = f"{_SD_PREFIX}/abs/pii/{pii_2}"
    expected_1 = f"{_SD_PREFIX}/pii/{pii_1}/pdfft"
    expected_2 = f"{_SD_PREFIX}/pii/{pii_2}/pdfft"

    payload = {
        "open_access": {
            "is_oa": True,
            "oa_url": sd_url_1,
        },
        "best_oa_location": {
            "pdf_url": None,
            "landing_page_url": sd_url_1,
        },
        "primary_location": {
            "pdf_url": None,
            "landing_page_url": sd_url_1,
        },
        "locations": [
            {"pdf_url": _REPO_PDF},
            {"landing_page_url": sd_url_2},
        ],
    }

    candidates = openalex.extract_openalex_oa_candidates(payload)
    assert _REPO_PDF in candidates
    assert expected_1 in candidates
    assert expected_2 in candidates

    # Non-OA papers must NOT derive /pdfft links.
    closed_payload = {
        "open_access": {"is_oa": False, "oa_url": None},
        "primary_location": {"landing_page_url": sd_url_1},
    }
    assert openalex.extract_openalex_oa_candidates(closed_payload) == []

    # try_openalex_oa iterates candidates and succeeds on derived /pdfft if earlier URL fails.
    tried: list[str] = []

    def fake_download(url: str, out: Path, cfg: dict[str, Any], source: str):
        tried.append(url)
        if url.endswith("/pdfft"):
            return {"success": True, "file": str(out), "source": source}
        return None

    monkeypatch.setattr(openalex, "fetch_json", lambda url, cfg: payload)
    monkeypatch.setattr(openalex, "polite_delay", lambda cfg: None)
    monkeypatch.setattr(openalex, "download_pdf", fake_download)

    res = openalex.try_openalex_oa("10.1016/j.jmrt.2024.05.001", tmp_path / "jmrt.pdf", {})
    assert res is not None and res["success"] is True
    assert res["doi"] == "10.1016/j.jmrt.2024.05.001"
    assert res["identifier"] == "10.1016/j.jmrt.2024.05.001"
    assert tried[0] == _REPO_PDF
    assert tried[1] == expected_1


def test_unpaywall_extracts_sciencedirect_pdfft_when_is_oa(tmp_path: Path, monkeypatch) -> None:
    pii = "S0264127524001111"
    sd_url = f"{_SD_PREFIX}/pii/{pii}"
    expected_pdfft = f"{_SD_PREFIX}/pii/{pii}/pdfft"

    payload = {
        "is_oa": True,
        "best_oa_location": {
            "host_type": "publisher",
            "url_for_pdf": None,
            "url_for_landing_page": sd_url,
        },
        "oa_locations": [
            {
                "host_type": "repository",
                "url_for_pdf": _EPMC_PDF,
            },
            {
                "host_type": "publisher",
                "url_for_pdf": None,
                "url": sd_url,
            },
        ],
    }

    candidates = unpaywall.extract_unpaywall_pdf_candidates(payload)
    assert candidates[0] == _EPMC_PDF
    assert expected_pdfft in candidates

    # Closed-access Unpaywall payload does not derive /pdfft.
    closed = {
        "is_oa": False,
        "best_oa_location": {
            "host_type": "publisher",
            "url_for_landing_page": sd_url,
        },
        "oa_locations": [],
    }
    assert unpaywall.extract_unpaywall_pdf_candidates(closed) == []

    tried: list[str] = []

    def fake_download(url: str, out: Path, cfg: dict[str, Any], source: str):
        tried.append(url)
        if url.endswith("/pdfft"):
            return {"success": True, "file": str(out), "source": source}
        return None

    monkeypatch.setattr(unpaywall, "fetch", lambda url, cfg, headers=None: _DummyResp(200, json_data=payload))
    monkeypatch.setattr(unpaywall, "polite_delay", lambda cfg: None)
    monkeypatch.setattr(unpaywall, "download_pdf", fake_download)

    res = unpaywall.try_unpaywall(
        "10.1016/j.matdes.2024.111111",
        tmp_path / "matdes.pdf",
        {"email": "researcher@university.edu"},
    )
    assert res is not None and res["success"] is True
    assert res["identifier"] == "10.1016/j.matdes.2024.111111"
    assert tried[-1] == expected_pdfft
