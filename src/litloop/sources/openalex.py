"""OpenAlex OA direct link source + Content API."""

from __future__ import annotations

import re
import urllib.parse
from pathlib import Path
from typing import Any

import requests

from ..log import get_logger
from ..network import fetch_json, polite_delay, USER_AGENT, request_timeout, proxy_dict, select_proxy_for_url
from ..download.pdf import dedupe, download_pdf, is_plausible_pdf_url, is_pdf_file, success, _response_looks_pdf

logger = get_logger()

_SD_PII_RE = re.compile(
    r"https?://(?:www\.)?sciencedirect\.com/science/article/(?:abs/)?pii/([A-Za-z0-9]+)",
    re.I,
)


def _sciencedirect_pdfft(url: str) -> str | None:
    """Derive ScienceDirect /pdfft direct PDF link from an OA article PII URL."""
    m = _SD_PII_RE.search(url or "")
    if not m:
        return None
    return f"https://www.sciencedirect.com/science/article/pii/{m.group(1)}/pdfft"


def extract_openalex_oa_candidates(payload: dict[str, Any]) -> list[str]:
    """Collect plausible PDF URLs from an OpenAlex OA work, including all locations and Elsevier /pdfft."""
    oa = payload.get("open_access") or {}
    if not oa.get("is_oa"):
        return []

    pdf_urls: list[str] = []
    sd_urls: list[str] = []

    def _consider(url: Any, *, allow_direct: bool = True) -> None:
        if not isinstance(url, str) or not url.strip():
            return
        u = url.strip()
        if allow_direct and is_plausible_pdf_url(u):
            pdf_urls.append(u)
        pdfft = _sciencedirect_pdfft(u)
        if pdfft:
            sd_urls.append(pdfft)

    best = payload.get("best_oa_location")
    if isinstance(best, dict):
        _consider(best.get("pdf_url"))
        _consider(best.get("landing_page_url"), allow_direct=False)

    _consider(oa.get("oa_url"))

    primary = payload.get("primary_location")
    if isinstance(primary, dict):
        _consider(primary.get("pdf_url"))
        _consider(primary.get("landing_page_url"), allow_direct=False)

    locations = payload.get("locations")
    if isinstance(locations, list):
        for loc in locations:
            if not isinstance(loc, dict):
                continue
            _consider(loc.get("pdf_url"))
            _consider(loc.get("landing_page_url"), allow_direct=False)

    return dedupe(pdf_urls + sd_urls)


def try_openalex_oa(doi: str, output_path: Path, config: dict[str, Any]) -> dict[str, Any] | None:
    """Try OpenAlex best_oa_location for OA PDF link."""
    q = urllib.parse.quote(doi, safe="")
    params: dict[str, str] = {}
    email = str(config.get("email") or "").strip()
    if email:
        params["mailto"] = email
    api_key = str(config.get("openalex_api_key") or "").strip()
    if api_key:
        params["api_key"] = api_key
    qs = f"?{urllib.parse.urlencode(params)}" if params else ""
    url = f"https://api.openalex.org/works/doi:{q}{qs}"
    try:
        payload = fetch_json(url, config)
        if not payload:
            return None
        candidates = extract_openalex_oa_candidates(payload)
        max_candidates = int(config.get("max_openalex_oa_candidates", 5))
        for pdf_url in candidates[:max_candidates]:
            polite_delay(config)
            result = download_pdf(pdf_url, output_path, config, "OpenAlexOA")
            if result:
                result["doi"] = doi
                result["identifier"] = doi
                return result
    except Exception as exc:
        logger.debug("OpenAlex OA lookup failed for %s: %s", doi, exc)
    return None


def try_openalex_content_api(doi: str, output_path: Path, config: dict[str, Any]) -> dict[str, Any] | None:
    """Try OpenAlex Content API for direct PDF download.

    Uses content.openalex.org which returns a 302 redirect to a signed
    Cloudflare R2 URL containing the actual PDF.
    Requires a free API key from https://openalex.org/users (set openalex_api_key in config).
    """
    api_key = str(config.get("openalex_api_key") or "").strip()
    if not api_key:
        return None

    q = urllib.parse.quote(doi, safe="")
    qs = urllib.parse.urlencode({"api_key": api_key})
    meta_url = f"https://api.openalex.org/works/doi:{q}?{qs}"  # was sent as mailto
    try:
        payload = fetch_json(meta_url, config)
        if not payload:
            return None

        work_id = payload.get("id", "")
        if not work_id:
            return None
        if "/" in work_id:
            work_id = work_id.rsplit("/", 1)[-1]

        oa = payload.get("open_access", {})
        if not oa.get("is_oa"):
            return None

        content_url = f"https://content.openalex.org/works/{urllib.parse.quote(work_id, safe='')}.pdf?{qs}"
        polite_delay(config)

        with requests.Session() as s:
            s.trust_env = False
            s.headers.update({"User-Agent": USER_AGENT})
            with s.get(content_url, timeout=request_timeout(config),
                       proxies=proxy_dict(select_proxy_for_url(content_url, config)),
                       allow_redirects=True, stream=True) as resp:
                if resp.status_code >= 400:
                    return None
                iterator = resp.iter_content(chunk_size=8192)
                first = next(iterator, b"")
                if not _response_looks_pdf(resp, first):
                    return None
                from .publishers import _write_pdf_atomic
                if not _write_pdf_atomic(output_path, first, iterator):
                    return None

        if is_pdf_file(output_path):
            return success(doi, output_path, "OpenAlexContent")
    except Exception as exc:
        logger.debug("OpenAlex Content API failed for %s: %s", doi, exc)
    return None
