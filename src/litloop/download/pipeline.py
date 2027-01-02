"""Unified job pipeline: normalize any input into a channel-annotated download queue.

Queue file format (one paper per line, TAB-separated):

    identifier                          # plain DOI / arXiv ID
    identifier<TAB>channel              # with explicit channel hint
    identifier<TAB>channel<TAB>oa_url   # with a known open-access PDF URL

``channel`` is one of ``oa | elsevier | grey | institution | auto``. Lines
starting with ``#`` are comments. Plain DOI lists, doi.org/arXiv URLs, and
CSV / XLSX / TSV tables are all accepted and normalized into the same shape.

The channel is a *prediction* that feeds the lane scheduler (run_lanes):
lanes decide where a paper starts, not where it is allowed to end up —
failures overflow to slower lanes exactly like the racing tiers do.
"""

from __future__ import annotations

import csv
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import logging
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)
from typing import Any

from ..identifiers import normalize_doi, normalize_arxiv_id
from ..identifiers import OLD_ARXIV_RE

CHANNELS = ("oa", "elsevier", "grey", "institution", "auto")

TABLE_SUFFIXES = (".csv", ".xlsx", ".tsv", ".tab")

# DOI prefix -> fast HTTP lane. Extend as new publisher API fast paths land.
CHANNEL_BY_PREFIX = {
    "10.1016": "elsevier",  # Elsevier / ScienceDirect / Cell / Lancet
    "10.3390": "oa",        # MDPI — fully OA; fast lane constructs mdpi-res CDN URLs
    "10.26599": "oa",       # SciOpen (Tsinghua University Press, e.g. J Adv Ceram) — OA, see sciopen_pdf_url
}


def sciopen_pdf_url(doi: str) -> str:
    """SciOpen's own PDF address for a 10.26599 DOI (checked 2026-10-18: 206
    application/pdf). OpenAlex knows it only for some papers; the article page's
    "PDF" button is not a link the browser lanes recognise."""
    d = (doi or "").strip()
    if not d.lower().startswith("10.26599/"):
        return ""
    prefix, suffix = d.split("/", 1)
    return f"https://www.sciopen.com/local/article_pdf/{prefix}/{suffix.upper()}.pdf"

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)", re.I)


@dataclass
class QueueEntry:
    identifier: str = ""
    channel: str = "auto"
    oa_url: str = ""
    title: str = ""
    raw: str = ""
    unresolved: bool = False


def institution_configured(config: dict[str, Any]) -> bool:
    """A school route exists: a login (WebVPN, CARSI, EZProxy) or the campus network."""
    return any(bool(config.get(k)) for k in ("vpnsci_enabled", "carsi_enabled", "ezproxy_enabled", "is_campus_network"))


def predict_channel(identifier: str) -> str:
    """Zero-cost channel prediction from the DOI prefix."""
    m = re.match(r"^(10\.\d{4,9})/", identifier.strip())
    if m:
        return CHANNEL_BY_PREFIX.get(m.group(1).lower(), "auto")
    return "auto"


from ..publishers.supplementary import fetch_supplementary

_PDF_URL_HINT = re.compile(
    r"\.pdf($|[?#])|/pdf(/|\?|$)|article-pdf|/epdf/|/pdfdirect", re.IGNORECASE)
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _looks_like_pdf_url(url: str) -> bool:
    return bool(url) and bool(_PDF_URL_HINT.search(url))


def _fetch_oa_pdf(doi: str, config: dict[str, Any]) -> str:
    """OpenAlex lookup: best OA direct-PDF URL for a DOI ('' when none/error).

    Cached per DOI (including negative results) so repeated batches and the
    retry pass don't re-query. All failures are silent — enrichment is an
    optimization, never a hard dependency.
    """
    try:
        from ..cache import cache_get, cache_set
        cached = cache_get(f"oa:{doi}", config) if config.get("cache_dir") else None
        if cached is not None:
            return str(cached.get("pdf_url") or "")
    except Exception:
        pass

    import requests

    proxy = config.get("network_proxy", "")
    proxies = {"http": proxy, "https": proxy} if proxy else None
    params: dict[str, str] = {"select": "open_access,best_oa_location"}
    if config.get("email"):
        params["mailto"] = str(config["email"])
    if config.get("openalex_api_key"):
        params["api_key"] = str(config["openalex_api_key"])
    pdf = ""
    lookup_ok = False
    try:
        resp = requests.get(
            f"https://api.openalex.org/works/doi:{doi}",
            params=params, timeout=(15, 20), proxies=proxies,
            headers={"User-Agent": _user_agent()},
        )
        if resp.status_code == 200:
            lookup_ok = True
            work = resp.json()
            oa = work.get("open_access") or {}
            loc = work.get("best_oa_location") or {}
            candidate = str(loc.get("pdf_url") or "") or str(oa.get("oa_url") or "")
            if _looks_like_pdf_url(candidate):
                pdf = candidate
        elif resp.status_code == 404:
            lookup_ok = True  # definitive negative (404): cacheable
    except Exception:
        pass

    if not lookup_ok and config.get("email"):
        # OpenAlex failed (timeout / 429 / 5xx) — Unpaywall mirrors the same
        # OA data on a different host; a transient hiccup must not lose the
        # enrichment. Unpaywall requires `email` (not OpenAlex's `mailto`).
        try:
            unpay_params = {"email": str(config["email"])}
            resp2 = requests.get(
                f"https://api.unpaywall.org/v2/{doi}",
                params=unpay_params, timeout=(15, 20), proxies=proxies,
                headers={"User-Agent": _user_agent()},
            )
            if resp2.status_code == 200:
                lookup_ok = True
                loc = resp2.json().get("best_oa_location") or {}
                candidate = str(loc.get("url_for_pdf") or "")
                if _looks_like_pdf_url(candidate):
                    pdf = candidate
            elif resp2.status_code == 404:
                lookup_ok = True
        except Exception:
            pass

    # Cache only completed lookups: a timed-out proxy handshake must not
    # poison the negative cache for cache_ttl_hours.
    if lookup_ok:
        try:
            if config.get("cache_dir"):
                from ..cache import cache_set
                cache_set(f"oa:{doi}", {"pdf_url": pdf}, config)
        except Exception:
            pass
    return pdf


def _s2_batch_oa_urls(dois: list[str], config: dict[str, Any]) -> dict[str, str]:
    """Semantic Scholar batch OA lookup: up to 500 ids per POST, no email/key.

    Returns {doi: pdf_url}; empty when nothing was found or the endpoint is
    unreachable. All errors are silent — enrichment is an optimization and
    the caller falls back to per-DOI lookups. Field test: 5,645 DOIs in 12
    requests (~3 min) vs 5,645 single-DOI calls.
    """
    import requests as _requests

    proxy = config.get("network_proxy", "")
    proxies = {"http": proxy, "https": proxy} if proxy else None
    url = ("https://api.semanticscholar.org/graph/v1/paper/batch"
           "?fields=isOpenAccess,openAccessPdf")
    out: dict[str, str] = {}
    for i in range(0, len(dois), 500):
        chunk = [d.strip().lower() for d in dois[i:i + 500]]
        for attempt in range(3):
            try:
                resp = _requests.post(
                    url, json={"ids": [f"DOI:{d}" for d in chunk]},
                    timeout=(10, 45), proxies=proxies,
                    headers={"User-Agent": _user_agent()},
                )
                if resp.status_code == 429:  # common; clears in 10-20s
                    time.sleep(min(20, 5 * (attempt + 1)))
                    continue
                if resp.status_code != 200:
                    return out
                data = resp.json()
                if not isinstance(data, list):
                    return out
                for d, item in zip(chunk, data):
                    if not isinstance(item, dict):
                        continue
                    pdf = str(((item.get("openAccessPdf") or {}).get("url")) or "")
                    if item.get("isOpenAccess") and _looks_like_pdf_url(pdf):
                        out[d] = pdf
                break
            except Exception:
                if attempt == 2:
                    return out
                time.sleep(3)
    return out


# MDPI DOI-prefix -> full journal name for mdpi-res.com CDN URLs. Mappings
# verified live (2026-09, HTTP %PDF probe) except where noted; single-letter
# and non-identity prefixes MUST be mapped here or the constructed URL misses.
# engproc (conference proceedings) uses special segment numbering not covered
# by the vol/article formula — those entries fall through to other lanes.
_MDPI_SLUGS = {
    "su": "sustainability", "atmos": "atmosphere", "w": "water", "f": "forests",
    "min": "minerals", "en": "energies", "polym": "polymers",
    "applbiosci": "appliedbiosciences",
    "app": "applsci", "educsci": "education", "tourhosp": "tourismhosp",
    "d": "diversity", "a": "algorithms", "dj": "dentistry",
    # 2026-10-18, HTTP probe: 10.3390/ma17071608 -> materials-17-01608.pdf,
    # 10.3390/nano8110961 -> nanomaterials-08-00961.pdf (the short form 404s).
    "ma": "materials", "nano": "nanomaterials",
    # 2027-01-02, verified from public DOI/CDN records (not live-probed offline):
    # 10.3390/catal13030607 -> catalysts, 10.3390/cryst -> crystals,
    # 10.3390/met -> metals, 10.3390/s -> sensors.
    "catal": "catalysts", "cryst": "crystals", "met": "metals", "s": "sensors",
}


def _mdpi_variants(doi: str) -> list[str]:
    """Constructible mdpi-res.com CDN URLs for an MDPI DOI.

    www.mdpi.com/pdf is bot-walled (Cloudflare TLS fingerprinting) but the
    CDN is open. Filename = {slug}-{vol:02d}-{art:05d}[-v2|-v3|-v4].pdf;
    slug is the FULL journal name (not the DOI prefix), there is no issue
    number, and old journals have 1-digit volumes — try both splits.
    """
    m = re.match(r"^10\.3390/([a-z]+)(\d{6,})$", doi.strip().lower())
    if not m:
        return []
    pref, digits = m.groups()
    slug = _MDPI_SLUGS.get(pref, pref)
    out: list[str] = []
    seen: set[str] = set()
    for vol_take in (2, 1):
        if len(digits) <= vol_take + 2:
            continue
        vol = str(int(digits[:vol_take])).zfill(2)
        art = str(int(digits[vol_take + 2:])).zfill(5)
        base = f"{slug}-{vol}-{art}"
        if base in seen:
            continue
        seen.add(base)
        for suffix in ("", "-v2", "-v3", "-v4"):
            out.append(f"https://mdpi-res.com/d_attachment/{slug}/{base}/"
                       f"article_deploy/{base}{suffix}.pdf")
    return out


def _mdpi_cdn_fetch(doi: str, out: Path,
                    headers: dict[str, str],
                    proxies: dict[str, str] | None) -> Path | None:
    """Try the constructible CDN variants until one returns a real PDF."""
    import time as _time

    for url in _mdpi_variants(doi):
        path = _download_url(url, out, doi, headers, proxies)
        if path:
            return path
        _time.sleep(0.15)  # rapid-fire misses earn a temporary IP block
    return None


def _enrich_oa_urls(entries: list[QueueEntry], config: dict[str, Any]) -> None:
    """Route gold/hybrid OA papers into the fast lane before scheduling.

    The prefix DB only knows Elsevier/MDPI, so plain-DOI batches send every
    other publisher to the grey or institutional lanes — OA journals (NAR,
    PLoS, Nat Commun, …) end up at publisher bot-walls needing manual
    Turnstile clicks. For larger batches one S2 batch request per 500 DOIs
    fills ``oa_url`` first; per-DOI OpenAlex/Unpaywall lookups mop up the
    remainder (and serve small batches). The fast lane's own %PDF/10KB
    validation keeps junk from landing. Failures and the kill switch
    (``lane_oa_enrich: false``) leave entries exactly as they were.
    """
    if not config.get("lane_oa_enrich", True):
        return
    for e in entries:
        if not e.oa_url and sciopen_pdf_url(e.identifier):
            e.oa_url = sciopen_pdf_url(e.identifier)
    targets = [
        e for e in entries
        if e.identifier.lower().startswith("10.")
        and not e.oa_url
        and predict_channel(e.identifier) not in ("elsevier", "institution")
        # MDPI is covered deterministically by the CDN constructor in the
        # fast lane — no enrichment requests spent on it.
        and not e.identifier.lower().startswith("10.3390/")
    ]
    if not targets:
        return

    # Batch sniff first: 1 request per 500 DOIs instead of 1 per DOI.
    s2_min = max(1, int(config.get("lane_s2_batch_min", 10)))
    if len(targets) >= s2_min:
        try:
            batch = _s2_batch_oa_urls([e.identifier for e in targets], config)
        except Exception:
            batch = {}
        for e in targets:
            pdf = batch.get(e.identifier.strip().lower())
            if pdf:
                e.oa_url = pdf
                if e.channel == "auto":
                    e.channel = "oa"
        targets = [e for e in targets if not e.oa_url]

    def lookup(entry: QueueEntry) -> None:
        try:
            pdf = _fetch_oa_pdf(entry.identifier, config)
        except Exception:
            return  # enrichment must never break scheduling
        if pdf:
            entry.oa_url = pdf
            if entry.channel == "auto":
                entry.channel = "oa"

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(lookup, targets))


def extract_identifier(text: str) -> str | None:
    """Extract a DOI or arXiv ID from a raw string, URL, or citation fragment."""
    raw = text.strip().rstrip(".,;)")
    if not raw:
        return None
    arxiv = normalize_arxiv_id(raw)
    if arxiv and ("arxiv" in raw.lower()
                  or re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", raw)
                  or OLD_ARXIV_RE.match(raw)):
        # 旧式 arXiv（quant-ph/9901001）裸写时原文不含 "arxiv"，
        # 需要显式匹配旧式模式，否则会被当成无法识别的行。
        return arxiv
    doi_m = DOI_RE.search(raw)
    if doi_m:
        doi = _clean_doi(doi_m.group(1))
        if doi:
            return doi
    return None


def _clean_doi(doi: str) -> str | None:
    doi = normalize_doi(doi)
    doi = doi.rstrip(".,;:)")
    # Trailing author glue, e.g. "10.1002/ird.2673Hamed" -> "10.1002/ird.2673"
    doi = re.sub(r"[A-Z][a-z\u00C0-\u024F]{1,}$", "", doi)
    return doi if re.match(r"^10\.\d{4,9}/\S", doi) else None


def parse_queue(text: str) -> list[QueueEntry]:
    """Parse queue/DOI-list text into entries; unresolvable lines are kept."""
    entries: list[QueueEntry] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("\t")]
        ident = extract_identifier(parts[0])
        if not ident:
            entries.append(QueueEntry(raw=line, unresolved=True))
            continue
        channel = parts[1].lower() if len(parts) > 1 and parts[1].lower() in CHANNELS else predict_channel(ident)
        oa_url = parts[2] if len(parts) > 2 and parts[2].lower().startswith("http") else ""
        entries.append(QueueEntry(identifier=ident, channel=channel, oa_url=oa_url, raw=line))
    return entries


def read_table(path: str | Path) -> list[dict[str, str]]:
    """Read a csv / tsv / xlsx table into rows of string dicts."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".csv", ".tsv", ".tab"):
        delim = "\t" if suffix in (".tsv", ".tab") else ","
        with open(p, newline="", encoding="utf-8-sig") as f:
            first = f.readline()
            rest = f.read()
        first_cells = [c.strip() for c in first.rstrip("\r\n").split(delim)]
        # 表头嗅探：首行首列能解析出 DOI/arXiv = 无表头队列契约（首行是数据行）
        headerless = bool(first_cells) and extract_identifier(first_cells[0]) is not None
        if headerless:
            names = ["identifier", "channel", "oa_url"] + [
                f"col{i}" for i in range(len(first_cells) - 3)]
            out = []
            for line in (first + rest).splitlines():
                if not line.strip():
                    continue
                cells = [c.strip() for c in line.rstrip("\r\n").split(delim)]
                out.append({name: (cells[i] if i < len(cells) else "")
                            for i, name in enumerate(names)})
            return out
        import io as _io
        return [dict(r) for r in csv.DictReader(_io.StringIO(first + rest), delimiter=delim)]
    if suffix == ".xlsx":
        try:
            import openpyxl
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("xlsx 支持需要 openpyxl：pip install openpyxl") from exc
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        ws = wb.active
        rows = ws.iter_rows(values_only=True)
        try:
            header = [str(c or "").strip() for c in next(rows)]
        except StopIteration:
            return []
        out = []
        for r in rows:
            if all(c is None for c in r):
                continue
            out.append({h: ("" if c is None else str(c)) for h, c in zip(header, r)})
        return out
    raise ValueError(f"Unsupported table format: {suffix}")


def entries_from_table(rows: list[dict[str, str]]) -> list[QueueEntry]:
    """Map table rows to queue entries; the DOI column is sniffed if needed.

    队列契约列同样尊重：channel（∈ oa/elsevier/grey/institution/auto）与
    oa_url——无表头三列队列（identifier/channel/oa_url）由此生效。
    """
    if not rows:
        return []
    cols = list(rows[0].keys())
    doi_col = next((c for c in cols if re.search(r"\bdoi\b", c, re.I)), None)
    if doi_col is None:
        for c in cols:
            if any(DOI_RE.search(str(v)) for v in (r.get(c, "") for r in rows[:20])):
                doi_col = c
                break
    title_col = next((c for c in cols if "title" in c.lower() or "标题" in c or "题名" in c), "")
    channel_col = next((c for c in cols if re.search(r"\bchannel\b", c, re.I)), None)
    oa_url_col = next((c for c in cols if re.search(r"oa.?url", c, re.I)), None)
    entries: list[QueueEntry] = []
    for r in rows:
        raw_val = str(r.get(doi_col, "")).strip() if doi_col else ""
        ident = extract_identifier(raw_val) if raw_val else None
        if not ident:
            entries.append(QueueEntry(raw=str(r)[:200], unresolved=True))
            continue
        channel = (str(r.get(channel_col, "") or "").strip()
                   if channel_col else "") or predict_channel(ident)
        oa_url = (str(r.get(oa_url_col, "") or "").strip()
                  if oa_url_col else "")
        entries.append(QueueEntry(
            identifier=ident,
            channel=channel,
            oa_url=oa_url,
            title=(str(r.get(title_col, "") or "") if title_col else ""),
        ))
    return entries


def load_job(path: str | Path) -> list[QueueEntry]:
    """Load any supported input file into queue entries.

    Accepts queue TSV, plain DOI lists, doi.org/arXiv URLs, APA lists,
    BibTeX, and csv / xlsx / tsv tables.
    """
    p = Path(path)
    if p.suffix.lower() in TABLE_SUFFIXES:
        return entries_from_table(read_table(p))

    text = _read_text(p)
    apa_like = bool(re.search(r"[A-Z][a-z\u00C0-\u024F]+,\s+[A-Z]\.", text)) and "doi.org" in text.lower()
    if p.suffix.lower() == ".bib" or apa_like:
        from ..citations.paper_list import parse_paper_list
        return _from_paper_entries(parse_paper_list(p))
    return parse_queue(text)


def _from_paper_entries(paper_entries) -> list[QueueEntry]:
    out: list[QueueEntry] = []
    for e in paper_entries:
        if e.doi:
            out.append(QueueEntry(identifier=e.doi, channel=predict_channel(e.doi), title=e.title, raw=e.raw))
        else:
            out.append(QueueEntry(raw=e.title or e.raw[:200], unresolved=True))
    return out


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return p.read_text(encoding="latin-1")


def write_queue(entries: list[QueueEntry], path: str | Path) -> Path:
    """Persist entries as a queue file; unresolved lines are kept as comments."""
    lines = ["# identifier\tchannel\toa_url"]
    for e in entries:
        if e.unresolved or not e.identifier:
            lines.append(f"# unresolved: {e.raw[:160]}")
            continue
        row = [e.identifier, e.channel or predict_channel(e.identifier)]
        if e.oa_url:
            row.append(e.oa_url)
        lines.append("\t".join(row))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# Lane scheduler
# ---------------------------------------------------------------------------

def grey_allowed(config: dict[str, Any] | None) -> bool:
    """Whether grey-source (Sci-Hub/LibGen/SciBban) authorization survives lane
    scheduling. A user-explicit restriction is a veto: ``scihub_enabled=false``
    or ``download_strategy=legal_only`` can never be widened by ``--lanes`` or
    any other scheduling mode. Grey sources are off unless the user turned
    ``scihub_enabled`` on.
    """
    cfg = config or {}
    if not cfg.get("scihub_enabled", False):
        return False
    return cfg.get("download_strategy", "fastest") != "legal_only"


def run_scihub_then_single(
    entries: list[QueueEntry],
    output_dir: str | Path,
    config: dict[str, Any] | None = None,
    allow_grey: bool = True,
    workers: int = 1,
    rounds: str = "all",
) -> list[dict[str, Any]]:
    """A short list (up to batch_small_max papers): open-access links, then
    Sci-Hub for every paper at once, then a full single download for each miss.

    Round 0 is the lanes' HTTP fast lane for papers with a known open-access
    PDF (or an open-access publisher, or the Elsevier API): seconds, no browser.
    Round 1 asks Sci-Hub only (no browser: its ALTCHA gate is solved over
    HTTP) for all papers in parallel; when the user turned gray sources off
    there is no round 1. Round 2 runs each remaining paper exactly as a single
    download does - every source racing, then the school's routes, WebVPN when
    it is switched on - one paper at a time by default (workers): these papers
    need the browser, there is one, and a paper queuing for it would run out
    its race clock while it waits. (The lanes in run_lanes
    serialize stage by stage, which costs minutes on a dozen papers.)

    rounds: "all"; "free" stops after round 1 (the app's long lists: what is
    left waits in per-publisher queues the user starts, each paper of it then
    a ``{"queued": True}`` row); "single" is round 2 alone (such a queue).
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    from . import progress as _progress
    from .. import sources as _sources
    from ..sources import download

    config = config or {}
    gen0 = _sources._CANCEL_GEN[0]  # cancel_downloads() bumps it: papers not yet started stop too
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ids = [e.identifier for e in entries if e.identifier and not e.unresolved]
    _progress.start_task("文献下载", total=len(ids))
    _progress.set_output_dir(str(out))
    results: dict[str, dict[str, Any]] = {}
    t_all = t = time.time()

    def _lap(what: str) -> None:
        nonlocal t
        logger.info(f"[timing] {what}: {time.time() - t:.1f}s (total {time.time() - t_all:.0f}s)")
        t = time.time()

    if rounds == "single":
        entries = []  # rounds 0 and 1 were run for these papers: straight to round 2
    _enrich_oa_urls(entries, config)
    _lap("open-access links looked up")
    springer_key = str(config.get("springer_api_key", "") or "")
    from ..sources.elsevier_api import fulltext_enabled
    fast_channels = ("oa", "elsevier") if fulltext_enabled(config) else ("oa",)
    fast = [e for e in entries if e.identifier in ids and (
        e.oa_url or (e.channel if e.channel not in ("", "auto") else predict_channel(e.identifier)) in fast_channels
        or (springer_key and e.identifier.lower().startswith("10.1007/")))]
    fast_titles = {e.identifier: e.title for e in fast if e.identifier and e.title}
    if fast:
        _progress.update(phase="开放获取")
        for e in fast:
            _progress.item_stage(e.identifier, "正在下载开放获取全文")
        for r in _run_fast_lane(fast, out, config, workers=min(8, len(fast)), progress=None):
            if r.get("success"):
                title_hint = fast_titles.get(str(r.get("doi") or ""), "")
                # Safety net when _run_fast_lane is replaced or returns an unindexed hit.
                _persist_fast_lane_result(r, out, config, skip_if_indexed=True, title=title_hint)
                _attach_pdf_verification(r, title=title_hint)
                results[r["doi"]] = r
                _progress.advance(True, current=r["doi"])
                _progress.item_result(r["doi"], r)
        _lap(f"open-access round, {len(results)}/{len(fast)} papers")

    entry_titles = {e.identifier: e.title for e in entries if e.identifier and e.title}

    def _one(ident: str, **kw: Any) -> dict[str, Any]:
        if _sources._CANCEL_GEN[0] != gen0:
            return {"success": False, "doi": ident, "identifier": ident, "error": "cancelled by user",
                    "error_type": "cancelled"}
        try:
            r = download(ident, str(out), _batch=True, **kw) or {}
        except Exception as exc:
            r = {"success": False, "error": str(exc)}
        r.setdefault("doi", ident)
        r.setdefault("identifier", ident)
        if r.get("success"):
            _attach_pdf_verification(r, title=entry_titles.get(ident, ""))
        return r

    from ..sources.scihub import too_new
    grey_ids = [] if rounds == "single" else [i for i in ids if i not in results and not too_new(i, config)]
    do_grey = bool(grey_ids and allow_grey and grey_allowed(config))

    if rounds == "free":
        if do_grey:
            _progress.update(phase="Sci-Hub 测速")
            for i in grey_ids:
                _progress.item_stage(i, "正在测试 Sci-Hub 镜像速度")
            try:
                from ..sources.scihub_speed import measure
                measure(config)
            except Exception as exc:
                logger.info(f"Sci-Hub speed test skipped: {exc}")
            _lap("Sci-Hub speed test")
            _progress.update(phase="Sci-Hub")
            with ThreadPoolExecutor(max_workers=min(int(config.get("scihub_round_workers", 10) or 10), len(grey_ids))) as ex:
                for i in grey_ids:
                    _progress.item_stage(i, "正在查找 Sci-Hub")
                futs = {ex.submit(_one, i, strategy="scihub_only", _institutional=False, _scihub_http_only=True): i
                        for i in grey_ids}
                for f in as_completed(futs):
                    i, r = futs[f], f.result()
                    if r.get("success"):
                        results[i] = r
                        _progress.item_result(i, r)
                    _progress.advance(bool(r.get("success")), current=i)
            _lap(f"Sci-Hub round, {sum(1 for i in grey_ids if i in results)}/{len(grey_ids)} papers")
        for i in [x for x in ids if x not in results]:
            results[i] = {"success": False, "doi": i, "identifier": i, "queued": True, "error_type": "queued"}
    else:
        import queue
        import threading

        single_q: queue.Queue[str | None] = queue.Queue()
        results_lock = threading.Lock()
        round2_ids: list[str] = []
        use_vpnsci = bool(config.get("vpnsci_enabled") or config.get("ezproxy_enabled"))
        n_workers = max(1, min(workers, len(ids))) if ids else 1

        def _staged(i: str) -> dict[str, Any]:
            _progress.update(current=i)
            _progress.item_stage(i, "正在查找开放获取版本和出版商官网")
            t_one = time.time()
            r = _one(i, _institutional=True, use_vpnsci=use_vpnsci)
            logger.info(f"[timing] {i}: {time.time() - t_one:.1f}s, "
                        f"{r.get('source') if r.get('success') else 'failed'}")
            return r

        def _single_worker() -> None:
            while True:
                ident = single_q.get()
                if ident is None:
                    single_q.task_done()
                    break
                try:
                    if _sources._CANCEL_GEN[0] != gen0:
                        r = {"success": False, "doi": ident, "identifier": ident,
                             "error": "cancelled by user", "error_type": "cancelled"}
                    else:
                        r = _staged(ident)
                    with results_lock:
                        results[ident] = r
                        round2_ids.append(ident)
                    _progress.advance(bool(r.get("success")), current=ident)
                    _progress.item_result(ident, r)
                finally:
                    single_q.task_done()

        single_threads = [
            threading.Thread(target=_single_worker, name=f"single-pipe-{idx}", daemon=True)
            for idx in range(n_workers)
        ]
        for th in single_threads:
            th.start()

        # Papers skipping Sci-Hub (e.g. too_new or grey off) start Round 2 immediately
        # without waiting for the Sci-Hub round to finish.
        immediate_left = [i for i in ids if i not in results and (not do_grey or i not in grey_ids)]
        if immediate_left:
            if not do_grey:
                _progress.update(phase="逐篇下载")
            for i in immediate_left:
                why = ("发表较新，不查 Sci-Hub"
                       if allow_grey and grey_allowed(config) and too_new(i, config)
                       else "")
                _progress.item_stage(i, f"等待中：{why}，接下来逐篇查找" if why else "等待中，接下来逐篇查找")
                single_q.put(i)

        if do_grey:
            _progress.update(phase="Sci-Hub 测速")
            for i in grey_ids:
                _progress.item_stage(i, "正在测试 Sci-Hub 镜像速度")
            try:
                from ..sources.scihub_speed import measure
                measure(config)
            except Exception as exc:
                logger.info(f"Sci-Hub speed test skipped: {exc}")
            _lap("Sci-Hub speed test")
            _progress.update(phase="Sci-Hub")
            with ThreadPoolExecutor(max_workers=min(int(config.get("scihub_round_workers", 10) or 10), len(grey_ids))) as ex:
                for i in grey_ids:
                    _progress.item_stage(i, "正在查找 Sci-Hub")
                futs = {ex.submit(_one, i, strategy="scihub_only", _institutional=False, _scihub_http_only=True): i
                        for i in grey_ids}
                for f in as_completed(futs):
                    i, r = futs[f], f.result()
                    if r.get("success"):
                        with results_lock:
                            results[i] = r
                        _progress.item_result(i, r)
                        _progress.advance(True, current=i)
                    elif _sources._CANCEL_GEN[0] != gen0 or r.get("error_type") == "cancelled":
                        cancelled_row = {
                            "success": False,
                            "doi": i,
                            "identifier": i,
                            "error": "cancelled by user",
                            "error_type": "cancelled",
                        }
                        with results_lock:
                            results[i] = cancelled_row
                        _progress.item_result(i, cancelled_row)
                        _progress.advance(False, current=i)
                    else:
                        # Hand misses to Round 2 immediately per paper instead of waiting for all of Sci-Hub.
                        _progress.item_stage(i, "等待中：Sci-Hub 上没有，接下来逐篇查找")
                        single_q.put(i)
            _lap(f"Sci-Hub round, {sum(1 for i in grey_ids if results.get(i, {}).get('source') == 'Sci-Hub')}/{len(grey_ids)} papers")

        for _ in single_threads:
            single_q.put(None)
        for th in single_threads:
            th.join()

        if round2_ids:
            _lap(f"one-by-one round, {sum(1 for i in round2_ids if results.get(i, {}).get('success'))}/{len(round2_ids)} papers")

    logger.info(f"[timing] whole list: {time.time() - t_all:.0f}s, "
                f"{sum(1 for r in results.values() if r.get('success'))}/{len(ids)} papers")
    _progress.finish()
    return [results[i] for i in ids if i in results]


def run_lanes(
    entries: list[QueueEntry],
    output_dir: str | Path,
    config: dict[str, Any] | None = None,
    allow_grey: bool = True,
    allow_institution: bool = True,
    workers_fast: int = 8,
) -> list[dict[str, Any]]:
    """Channel-lane scheduler: fast HTTP first, grey racing and institutional
    cascade as slower lanes. Failures overflow to slower lanes.

    Result dicts reuse the racing shape: {success, doi, file, source, error}.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    config = config or {}

    _enrich_oa_urls(entries, config)

    from . import progress as _progress
    _progress.start_task("文献下载", total=len(entries))
    _progress.set_output_dir(str(out))

    fast: list[QueueEntry] = []
    grey: list[str] = []
    inst: list[str] = []
    springer_key = str(config.get("springer_api_key", "") or "")
    for e in entries:
        if e.unresolved or not e.identifier:
            continue
        ch = e.channel or predict_channel(e.identifier)
        springer_fast = (springer_key
                         and e.identifier.lower().startswith("10.1007/"))
        if ch == "institution":
            inst.append(e.identifier)
        elif ch in ("oa", "elsevier") or e.oa_url or springer_fast:
            fast.append(e)
        else:
            grey.append(e.identifier)

    results: list[dict[str, Any]] = []
    fast_failures: list[str] = []

    if fast:
        lane_results = _run_fast_lane(fast, out, config, workers=workers_fast, progress=_progress)
        results += lane_results
        fast_failures = [r["doi"] for r in lane_results if not r.get("success")]

    grey_ids = grey + fast_failures if allow_grey else list(grey)
    # Lane scheduling must not widen source authorization: if the user has
    # disabled grey sources, overflow simply does not get a grey retry.
    if grey_ids and allow_grey and grey_allowed(config):
        from ..sources import batch_download
        _progress.update(phase="灰色源竞速")
        raw = batch_download(
            grey_ids, str(out), scihub_enabled=True,
            progress_callback=lambda done, total, current, result: (
                _progress.advance(
                    bool(result and result.get("success")),
                    current=str(current),
                )
            ),
        )
        results += _normalize_engine_results(raw)

    # What the faster lanes did not get goes through the school's routes, as in
    # a single download (sources.institutional_download: session refresh, then
    # WebVPN / CARSI / EZProxy), one paper at a time so a login opens once.
    # Without this a batch never reached the school at all.
    if allow_institution:
        from ..sources import institutional_download
        got = {str(r.get("doi") or "").strip().lower() for r in results if r.get("success")}
        left = [e.identifier for e in entries
                if e.identifier and not e.unresolved and e.identifier.lower() not in got
                and e.identifier not in inst and (e.channel or predict_channel(e.identifier)) != "oa"]
        if left:
            _progress.update(phase="学校通道")
        for i, doi in enumerate(left):
            try:
                r = institutional_download(doi, out, heal=(i == 0))
            except Exception as exc:
                r = {"success": False, "doi": doi, "error": f"school route: {exc}"}
            if r is None:
                break  # no school route configured: the rest would get the same answer
            r.setdefault("doi", doi)
            _progress.advance(bool(r.get("success")), current=doi)
            results.append(r)

    if inst and allow_institution:
        from ..institutional.config_adapter import ConfigAdapter
        from .fetcher import PaperFetcher

        _progress.update(phase="机构级联")

        def _inst_fetch_chunk(chunk: list[str]) -> list[dict[str, Any]]:
            from ..browser.backend import shared
            with shared():  # the fetcher's browser serves every paper of the chunk
                return _inst_fetch_chunk_inner(chunk)

        def _inst_fetch_chunk_inner(chunk: list[str]) -> list[dict[str, Any]]:
            cfg = ConfigAdapter.load()
            cfg._config["output_dir"] = str(out)
            fetcher = PaperFetcher(cfg)
            rows: list[dict[str, Any]] = []
            try:
                for doi in chunk:
                    print(f"  [institution] {doi}")
                    try:
                        r = fetcher.fetch_with_result(doi).to_dict()
                        r.setdefault("doi", doi)
                    except Exception as exc:
                        r = {"doi": doi, "success": False, "error": str(exc)}
                    _progress.advance(bool(r.get("success")), current=doi)
                    rows.append(r)
            finally:
                fetcher.close()
            return rows

        workers_inst = max(1, min(int(config.get("institutional_workers", 1) or 1), 2))
        if workers_inst <= 1 or len(inst) < 2:
            results.extend(_inst_fetch_chunk(inst))
        else:
            chunks = [inst[i::workers_inst] for i in range(workers_inst)]
            with ThreadPoolExecutor(max_workers=workers_inst) as ex:
                for rows in ex.map(_inst_fetch_chunk, chunks):
                    results.extend(rows)

    adopted = _adopt_late_files(results, out, config)
    if adopted:
        logger.info(f"  {adopted} 篇的 PDF 在超时之后才落盘，按已有文件算成功")
    _transient_retry(results, entries, out, config)
    _adopt_late_files(results, out, config)  # files that landed while the retry cooled down
    _progress.finish()
    _fetch_si_for_results(results, out, config)

    # Result guarantee: every input entry must produce a row. Entries whose
    # only lane was disabled (grey vetoed by config, institutional off, …)
    # used to vanish silently — the caller saw "0/0 succeeded" with no
    # explanation. Surface exactly WHY each unprocessed entry has no result.
    seen_dois = {str(r.get("doi", "")).strip().lower() for r in results}
    for e in entries:
        if e.unresolved or not e.identifier:
            continue
        if e.identifier.lower() in seen_dois:
            continue
        ch = e.channel or predict_channel(e.identifier)
        went_grey = ch not in ("oa", "elsevier", "institution") and not e.oa_url
        reason = ("grey lane disabled (scihub_enabled=false or config veto)"
                  if went_grey and not allow_grey else
                  "no lane produced a result — check channel routing")
        results.append({"doi": e.identifier, "success": False,
                        "error": reason, "source": "none"})
    return results


def _adopt_late_files(results: list[dict[str, Any]], out: Path,
                      config: dict[str, Any]) -> int:
    """Count PDFs that landed after their paper was already marked failed.

    A browser lane can finish a minute after its paper's race window: the file
    lands under ``"<doi>_<source>.pdf"`` while the result says failure, and the
    cooling retry (or the next run) fetches the same paper again. Adopt the
    file instead — same paper, no second download. Files are named after the
    DOI, but a name is not proof, so the PDF has to pass ``paper_check`` too.
    """
    from ..download.pdf import is_pdf_file, is_suspicious_pdf, paper_check
    from ..identifiers import safe_filename

    adopted = 0
    owned = {str(r.get("file") or "") for r in results if r.get("success")}
    for r in results:
        doi = str(r.get("doi") or "")
        if r.get("success") or not doi:
            continue
        cands = [p for p in out.glob(f"{safe_filename(doi)}*.pdf")
                 if p.is_file() and str(p) not in owned and is_pdf_file(p)
                 and not is_suspicious_pdf(p, doi)]
        if not cands:
            continue
        cand = max(cands, key=lambda p: p.stat().st_mtime)
        if paper_check(cand, doi, config) == "wrong":
            continue
        r.update({"success": True, "identifier": r.get("identifier") or doi,
                  "doi": doi, "file": str(cand), "source": "late_file"})
        for key in ("error", "reason"):
            r.pop(key, None)
        owned.add(str(cand))
        adopted += 1
        try:
            from ..sources import _auto_rename
            _auto_rename(r, r["identifier"], config, target_dir=out)
        except Exception:
            pass  # a nicer name is optional; the file is already the paper
    return adopted


def _transient_retry(results: list[dict[str, Any]], entries: list[QueueEntry],
                     out: Path, config: dict[str, Any]) -> None:
    """瞬时失败冷却重试：限流/超时类失败等 60s 后按原车道重试一次。

    实测（2026-08-31，Elsevier 批量）：64 篇失败中 56 篇为瞬时限流
    （冷却后 HEAD 探测 100% 可得），高速重试仅收回 9 篇——**下载通道也
    需要节流**。本函数在车道全部跑完后执行一次带退避的重试。
    权限类失败（403/NOT_ENTITLED）不重试——那是真实边界。
    """
    if not config.get("fast_retry", True):
        return
    transient_marks = ("fast lane failed", "no PDF found", "timeout", "ERR_",
                       "API miss", "timed out")
    failed = [r for r in results
              if not r.get("success") and r.get("doi")
              and any(m in (str(r.get("error", "")) + str(r.get("reason", "")))
                      for m in transient_marks)]
    if not failed:
        return
    wait_sec = max(15, int(config.get("fast_retry_wait_sec", 60)))
    failed_dois = {r["doi"] for r in failed}
    retry_entries = [e for e in entries if e.identifier in failed_dois]
    if not retry_entries:
        return
    from .. import sources as _sources
    gen0 = _sources._CANCEL_GEN[0]
    logger.info(f"  瞬时失败冷却重试: {len(retry_entries)} 篇，等待 {wait_sec}s 后原车道重试")
    try:
        from . import progress as _progress
        _progress.update(phase="冷却重试")
    except Exception as exc:
        logger.debug("progress update skipped in transient retry: %s", exc)
    deadline_sleep = time.monotonic() + wait_sec
    while time.monotonic() < deadline_sleep:
        if _sources._CANCEL_GEN[0] != gen0:
            logger.info("  冷却重试已被用户取消")
            return
        time.sleep(min(0.5, max(0.0, deadline_sleep - time.monotonic())))
    if _sources._CANCEL_GEN[0] != gen0:
        return
    delay = max(1.0, float(config.get("fast_retry_delay_sec", 15)))
    retry_results = _run_fast_lane(retry_entries, out, config, workers=1, progress=None, delay=delay)
    recovered = 0
    by_doi = {r["doi"]: r for r in retry_results if r.get("doi")}
    for i, r in enumerate(results):
        d = r.get("doi")
        if d in by_doi and by_doi[d].get("success") and not r.get("success"):
            results[i] = by_doi[d]
            recovered += 1
    logger.info(f"  冷却重试收回 {recovered}/{len(retry_entries)} 篇")


def _fetch_si_for_results(results: list[dict[str, Any]], out: Path, config: dict[str, Any]) -> None:
    """抓取成功论文的附件/补充材料（config: download_si，默认关）。

    存到主 PDF 旁边，命名为 {DOI}_SI{n}.{ext}，并写 si_manifest.json 便于核对。
    任何失败只减少附件数量，不影响主结果。
    """
    if not config.get("download_si"):
        return
    ok = [r for r in results if r.get("success") and r.get("doi")]
    if not ok:
        return
    try:
        from . import progress as _progress
        _progress.update(phase="抓取附件")
    except Exception:
        pass
    manifest: dict[str, list[str]] = {}
    manifest_lock = threading.Lock()

    def _si_one(row: dict[str, Any]) -> None:
        from ..browser.backend import shared
        with shared():  # the pool thread's browser serves the next papers too
            _si_one_inner(row)

    def _si_one_inner(row: dict[str, Any]) -> None:
        doi = row["doi"]
        try:
            files = fetch_supplementary(doi, out, config)
        except Exception:
            files = []
        if files:
            with manifest_lock:
                manifest[doi] = files
            print(f"  [SI] {doi}: {len(files)} 个附件")

    workers_si = max(1, min(4, len(ok)))
    if workers_si == 1:
        for r in ok:
            _si_one(r)
    else:
        with ThreadPoolExecutor(max_workers=workers_si) as ex:
            list(ex.map(_si_one, ok))
    if manifest:
        try:
            (out / "si_manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass


_OA_BROWSER_LOCK = threading.Lock()


def _attach_pdf_verification(result: dict[str, Any], *, title: str = "") -> None:
    """Attach non-destructive PDF verification summary fields to a result dict.

    Never deletes downloaded files and never flips ``success`` to False.
    """
    if not result.get("success") or "pdf_verified" in result:
        return
    file_str = str(result.get("file") or "")
    if not file_str:
        return
    try:
        from .verify import verify_pdf

        check = verify_pdf(file_str, title=title)
        verified = bool(check.get("verified"))
        warning = str(check.get("warning") or "")
        result["pdf_verified"] = verified
        result["pdf_verify_warning"] = warning
        if not verified and warning:
            logger.warning(
                "PDF verification warning for %s (%s): %s",
                result.get("doi") or file_str,
                check.get("reason") or "warning",
                warning,
            )
    except Exception as exc:
        logger.debug("PDF verification skipped for %s: %s", result.get("doi") or file_str, exc)


def _persist_fast_lane_result(
    result: dict[str, Any],
    out: Path,
    config: dict[str, Any],
    *,
    skip_if_indexed: bool = False,
    title: str = "",
) -> None:
    """Persist a successful fast-lane download to DOI index(es) and global cache immediately."""
    if not result.get("success") or not result.get("doi"):
        return
    doi = str(result["doi"]).strip()
    result.setdefault("identifier", doi)
    if skip_if_indexed:
        idx_file = out / ".doi_index.json"
        if idx_file.exists():
            try:
                existing = json.loads(idx_file.read_text(encoding="utf-8"))
                if doi in existing:
                    return
            except (OSError, ValueError):
                pass
    try:
        from ..cache import cache_set
        from ..sources import _auto_rename, _same_dir, _update_doi_index

        _auto_rename(result, doi, config, doi=doi, target_dir=out)
        _attach_pdf_verification(result, title=title)
        file_str = str(result.get("file") or "")
        if file_str:
            file_path = Path(file_str)
            strategy = str(config.get("download_strategy", "") or "")
            src = str(result.get("source") or "")
            _update_doi_index(out, doi, file_path, source=src, strategy=strategy, config=config)
            default_out = config.get("output_dir")
            if default_out:
                default_dir = Path(default_out)
                if default_dir.exists() and not _same_dir(out, default_dir):
                    _update_doi_index(default_dir, doi, file_path, source=src, strategy=strategy, config=config)
        cache_set(doi, result, config)
    except Exception as exc:
        logger.debug("fast lane persist skipped for %s: %s", doi, exc)


def _run_fast_lane(
    entries: list[QueueEntry],
    out: Path,
    config: dict[str, Any],
    workers: int = 8,
    progress: Any = None,
    delay: float = 0.0,
) -> list[dict[str, Any]]:
    """HTTP fast lane: known OA URLs and the Elsevier API, in parallel."""
    import requests

    from concurrent.futures import as_completed
    from ..network import configured_proxy
    from ..sources.elsevier_api import fetch_pdf

    api_key = config.get("elsevier_api_key", "")
    inst_token = config.get("elsevier_insttoken", "")
    proxy = configured_proxy(config)
    proxies = {"http": proxy, "https": proxy} if proxy else None
    headers = {"User-Agent": _user_agent()}

    def one(e: QueueEntry) -> dict[str, Any]:
        # MDPI: deterministic CDN URLs first — 94% field hit rate, no bot wall.
        if (config.get("lane_mdpi_cdn", True)
                and e.identifier.lower().startswith("10.3390/")):
            path = _mdpi_cdn_fetch(e.identifier, out, headers, proxies)
            if path:
                return {"success": True, "doi": e.identifier, "file": str(path),
                        "source": "mdpi_cdn"}
        # Springer: entitled full text via the TDM API (JATS XML artifact)
        if (str(config.get("springer_api_key", "") or "")
                and e.identifier.lower().startswith("10.1007/")):
            from ..sources.springer_tdm import try_springer_tdm

            r = try_springer_tdm(e.identifier, out / _safe_name(e.identifier), config)
            if r and r.get("success"):
                return {"success": True, "doi": e.identifier,
                        "file": r["file"], "source": "springer_tdm"}
        if e.oa_url:
            path = _download_url(e.oa_url, out, e.identifier, headers, proxies)
            if not path and config.get("oa_browser_fallback", True):
                # OA 直链被出版商反爬 403（如 Wiley pdfdirect 挡无指纹请求），
                # 内容公开可得——浏览器指纹可过，回退常驻池浏览器捕获。
                try:
                    from ..browser.engine import download_pdf_via_browser

                    bpath = out / _safe_name(e.identifier)
                    # One at a time (each worker thread would start its own visible
                    # Chrome) and short: a miss here is tried again paper by paper.
                    with _OA_BROWSER_LOCK:
                        got = download_pdf_via_browser(
                            e.oa_url, bpath, config,
                            timeout=float(config.get("oa_browser_fallback_timeout", 25)))
                    if got:
                        return {"success": True, "doi": e.identifier,
                                "file": str(bpath), "source": "oa_browser"}
                except Exception:
                    pass
            if path:
                return {"success": True, "doi": e.identifier, "file": str(path), "source": "oa_url"}
        if api_key and (e.channel == "elsevier" or e.identifier.lower().startswith("10.1016/")):
            try:
                pdf = fetch_pdf(e.identifier, api_key, inst_token, config=config)
            except Exception:
                pdf = None
            if pdf and pdf[:4] == b"%PDF":
                path = out / _safe_name(e.identifier)
                path.write_bytes(pdf)
                return {"success": True, "doi": e.identifier, "file": str(path), "source": "elsevier_api"}
        return {"success": False, "doi": e.identifier, "error": "fast lane failed (no OA url / API miss)"}

    from .. import sources as _sources
    gen0 = _sources._CANCEL_GEN[0]
    if progress is not None:
        progress.update(phase="快车道")
    results: list[dict[str, Any]] = []
    import time as _time

    def _one_paced(e: QueueEntry) -> dict[str, Any]:
        if _sources._CANCEL_GEN[0] != gen0:
            return {"success": False, "doi": e.identifier, "error": "cancelled by user", "error_type": "cancelled"}
        if delay > 0:
            _time.sleep(delay)  # 节流：冷却重试期间按间隔逐篇取，绕开限流
            if _sources._CANCEL_GEN[0] != gen0:
                return {"success": False, "doi": e.identifier, "error": "cancelled by user", "error_type": "cancelled"}
        t0 = _time.time()
        r = one(e)
        # per paper: the round waits for its slowest one (2026-10-17: 110 s, cause unlogged)
        logger.info(f"   [timing] fast lane {e.identifier}: {_time.time() - t0:.1f}s, "
                    f"{r.get('source') or 'no PDF'}")
        return r

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = {ex.submit(_one_paced, e): e for e in entries}
        for fut in as_completed(futures):
            entry = futures[fut]
            try:
                r = fut.result()
            except Exception as exc:
                r = {"success": False, "doi": entry.identifier, "identifier": entry.identifier, "error": str(exc)}
            if r.get("success"):
                _persist_fast_lane_result(r, out, config, title=entry.title)
                _attach_pdf_verification(r, title=entry.title)
            else:
                r.setdefault("identifier", entry.identifier)
            if progress is not None:
                progress.advance(bool(r.get("success")), current=entry.identifier)
            results.append(r)
    return results


def _download_url(
    url: str,
    out: Path,
    identifier: str,
    headers: dict[str, str],
    proxies: dict[str, str] | None,
) -> Path | None:
    """Stream a URL to disk atomically, accepting only real PDFs (magic bytes, >=10KB)."""
    import os
    import requests

    path = out / _safe_name(identifier)
    tmp_path = out / f".{_safe_name(identifier)}.{threading.get_ident()}.part"
    try:
        with requests.Session() as s:
            s.trust_env = False
            with s.get(url, headers=headers, proxies=proxies, timeout=30, stream=True, allow_redirects=True) as resp:
                if resp.status_code != 200:
                    return None
                iterator = resp.iter_content(chunk_size=65536)
                first = next(iterator, b"")
                if not first.startswith(b"%PDF"):
                    return None
                with open(tmp_path, "wb") as f:
                    f.write(first)
                    for chunk in iterator:
                        if chunk:
                            f.write(chunk)
        if tmp_path.stat().st_size < 10_000:
            tmp_path.unlink(missing_ok=True)
            return None
        os.replace(tmp_path, path)
        return path
    except Exception as exc:
        logger.debug("fast-lane download failed for %s: %s", identifier, exc)
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError as rm_exc:
            logger.debug("failed to clean temp part %s: %s", tmp_path, rm_exc)
        return None


def _safe_name(identifier: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", identifier.strip()).strip("_")
    return f"{name}.pdf"


def _user_agent() -> str:
    try:
        from ..network import USER_AGENT
        return USER_AGENT
    except Exception:  # pragma: no cover
        return "Mozilla/5.0 (compatible; litloop)"


def _normalize_engine_results(raw: Any) -> list[dict[str, Any]]:
    """Engine outputs come in two shapes: a result list, or a summary dict
    ({"entries"/"results": [...], "total", "succeeded", ...}). Keep dicts only.
    """
    if isinstance(raw, dict):
        for key in ("entries", "results"):
            v = raw.get(key)
            if isinstance(v, list):
                return [r for r in v if isinstance(r, dict)]
        return []
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    return []


def collect_failures(results: Any) -> list[str]:
    """Extract failed identifiers from any results shape (racing summary dict,
    cascade list, or plain entries)."""
    if isinstance(results, dict):
        for key in ("entries", "results"):
            v = results.get(key)
            if isinstance(v, list):
                return collect_failures(v)
        return [f for f in (results.get("failed_dois") or []) if isinstance(f, str)]
    if not isinstance(results, list):
        return []
    failed = []
    for r in results:
        if not isinstance(r, dict) or r.get("success") or r.get("status") == "success":
            continue
        ident = r.get("doi") or r.get("identifier") or ""
        if ident and ident not in failed:
            failed.append(ident)
    return failed
