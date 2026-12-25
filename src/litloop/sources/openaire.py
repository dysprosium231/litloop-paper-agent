"""OpenAIRE aggregator source: green OA / repository copies via api.openaire.eu.

OpenAIRE aggregates repository copies (green OA, institutional repositories,
EU-funded deposits) that Unpaywall's index sometimes misses — its webresource
URLs are nested at varying depths, so extraction walks the payload generically.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from pathlib import Path

from ..log import get_logger
from ..network import fetch_json, polite_delay, proxy_dict, select_proxy_for_url
from ..download.pdf import download_pdf

logger = get_logger()

_WEBRESOURCE_RE = re.compile(r"<webresource>\s*<url>([^<]+)</url>", re.I)
_PROBE_TIMEOUT_CAP = 5.0


def _probe_timeout(config: dict[str, Any] | None) -> float:
    """Tight metadata probe timeout (<= 5s) so slow OA aggregators never stall a paper."""
    cfg = config or {}
    raw = cfg.get("oa_probe_timeout", cfg.get("read_timeout", _PROBE_TIMEOUT_CAP))
    try:
        val = float(raw) if raw is not None else _PROBE_TIMEOUT_CAP
    except (TypeError, ValueError):
        val = _PROBE_TIMEOUT_CAP
    if val <= 0:
        val = _PROBE_TIMEOUT_CAP
    return min(_PROBE_TIMEOUT_CAP, val)


def extract_openaire_fulltext_urls(payload: Any) -> list[str]:
    """Recursively collect fulltext URLs from an OpenAIRE payload, PDF-ish first."""
    urls: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("url", "fulltext") and isinstance(value, str) and value.startswith("http"):
                    urls.append(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    seen: set[str] = set()
    ordered: list[str] = []
    for u in sorted(urls, key=lambda u: 0 if ".pdf" in u.lower() else 1):
        if u not in seen:
            seen.add(u)
            ordered.append(u)
    return ordered


def _extract_from_xml(xml: str) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    from html import unescape

    for u in _WEBRESOURCE_RE.findall(xml):
        u = unescape(u).strip()
        if u.startswith("http") and u not in seen:
            seen.add(u)
            ordered.append(u)
    return ordered


def try_openaire(doi: str, output_path: Path, config: dict[str, Any]) -> dict[str, Any] | None:
    """Race source: download an OA copy listed by the OpenAIRE aggregator."""
    # XML is the proven shape: webresource URLs nest under results. The
    # format=json variant does not expose url keys in a walkable way.
    candidates: list[str] = []
    probe_t = _probe_timeout(config)
    xml_url = f"https://api.openaire.eu/search/publications?doi={quote(doi, safe='')}"
    try:
        import requests

        from ..network import USER_AGENT

        with requests.Session() as sess:
            sess.trust_env = False
            r = sess.get(
                xml_url,
                headers={"User-Agent": USER_AGENT},
                proxies=proxy_dict(select_proxy_for_url(xml_url, config or {})),
                timeout=probe_t,
            )
            if r.status_code == 200:
                candidates = _extract_from_xml(r.text)
    except Exception as exc:
        logger.debug("OpenAIRE XML lookup failed for %s: %s", doi, exc)

    if not candidates:
        # Fallback: the format=json response (structure varies) — walk it.
        cfg = config or {}
        probe_cfg = {
            **cfg,
            "connect_timeout": min(int(cfg.get("connect_timeout", 3) or 3), 3),
            "read_timeout": max(1, int(probe_t)),
        }
        payload = fetch_json(
            f"{xml_url}&format=json",
            probe_cfg,
        )
        if payload:
            candidates = extract_openaire_fulltext_urls(payload)

    for url in candidates[:5]:
        polite_delay(config)
        # require_pdf_like_url=False: OpenAIRE repository URLs often have no
        # file extension (PLOS file?id=...); the %PDF check inside
        # download_pdf is the real validation.
        result = download_pdf(url, output_path, config, "OpenAIRE", require_pdf_like_url=False)
        if result:
            result["doi"] = doi
            result["identifier"] = doi
            return result
    return None
