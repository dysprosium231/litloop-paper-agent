"""Two-layer manuscript Citation Checker: bibliographic verification & claim-support auditing."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import re
from typing import Any, Callable
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

import requests

from ..agents import client as agent_client
from ..extractors.pdf_pages import format_anchored_text, locate_relevant_pages, read_pdf_pages
from ..identifiers import canonical_doi, extract_identifiers
from ..log import get_logger
from ..network import user_agent
from ..terms.text import STOPWORDS, ascii_dashes, plain, title_key
from .bib_import import parse_bib_text

logger = get_logger()

_REF_HEADING_RE = re.compile(
    r"(?im)^(?:#{1,6}\s*)?(?:references|bibliography|参考文献)\s*[:：]?\s*$"
)
_NUM_REF_LINE_RE = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)[.)])\s+(.+)$")
_LATEX_CITE_RE = re.compile(r"\\cite(?:p|t|alp|alt|author|year)?\*?(?:\[[^\]]*\])*\{([^}]+)\}")
_NUM_CITE_RE = re.compile(r"(?<!\!)\[(\d+(?:\s*(?:[-,])\s*\d+)*)\](?!\()")
_AUTHOR_YEAR_CITE_RE = re.compile(
    r"\(([A-Z][A-Za-z'`]+(?:\s+(?:et\s+al\.?|&|and)\s*[A-Z]?[A-Za-z'`]*)*,\s*(?:19|20)\d{2}[a-z]?"
    r"(?:;\s*[A-Z][A-Za-z'`]+(?:\s+(?:et\s+al\.?|&|and)\s*[A-Z]?[A-Za-z'`]*)*,\s*(?:19|20)\d{2}[a-z]?)*)\)"
)
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)
_VALID_VERDICTS = frozenset({"supported", "partial", "unsupported"})
_DOCX_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
_W_NS = f"{{{_DOCX_NS['w']}}}"
_MAX_DOCX_MEMBER_BYTES = 20 * 1024 * 1024
_MAX_DOCX_TOTAL_BYTES = 30 * 1024 * 1024
_ZIP_READ_CHUNK_BYTES = 64 * 1024

_AUDIT_SYSTEM_PROMPT = (
    "You are a strict academic citation auditor. "
    "Given a manuscript claim sentence and verbatim evidence from the cited paper, "
    "judge whether the cited evidence logically supports the claim. "
    "Never invent facts or quotes. Respond ONLY with a valid JSON object: "
    '{"verdict": "supported"|"partial"|"unsupported", '
    '"quote": "exact verbatim substring copied from the evidence text", '
    '"coord": "[p.N] or source anchor from evidence", '
    '"reason": "one concise sentence explaining the judgment"}.'
)


def _strip_braces(text: str) -> str:
    return re.sub(r"[{}]", "", str(text or "")).strip()


def _parse_int_year(value: Any) -> int | None:
    if value is None:
        return None
    m = _YEAR_RE.search(str(value))
    return int(m.group(1)) if m else None


def _extract_surname(author: str) -> str:
    s = _strip_braces(author).strip()
    if not s:
        return ""
    if "," in s:
        return s.split(",", 1)[0].strip()
    parts = [p for p in s.split() if p.strip(".")]
    return parts[-1].strip(".,;") if parts else ""


def _parse_authors_field(raw_authors: str) -> list[str]:
    if not raw_authors:
        return []
    cleaned = _strip_braces(raw_authors)
    if " and " in cleaned.lower():
        parts = re.split(r"\s+and\s+", cleaned, flags=re.I)
        return [p.strip(" ,.;") for p in parts if p.strip(" ,.;")]
    if ";" in cleaned:
        return [p.strip(" ,.;") for p in cleaned.split(";") if p.strip(" ,.;")]
    return [cleaned.strip(" ,.;")] if cleaned.strip(" ,.;") else []


def _parse_single_ref_text(key: str, raw: str) -> dict[str, Any]:
    raw_clean = ascii_dashes(raw).strip()
    dois, _ = extract_identifiers(raw_clean)
    doi = dois[0] if dois else ""
    year = _parse_int_year(raw_clean)

    # Extract quoted title first if present, else segment around year.
    title = ""
    authors: list[str] = []
    q_match = re.search(r"[\"“]([^\"”]{8,})[\"”]", raw_clean)
    if q_match:
        title = q_match.group(1).strip(" .")
        prefix = raw_clean[: q_match.start()].strip(" .,;()")
        if prefix:
            authors = _parse_authors_field(re.sub(r"\(?(?:19|20)\d{2}\)?\.?$", "", prefix).strip(" .,"))
    else:
        y_match = re.search(r"\(?\b((?:19|20)\d{2})\b\)?[.,:]?\s*", raw_clean)
        if y_match:
            before = raw_clean[: y_match.start()].strip(" .,;")
            after = raw_clean[y_match.end() :].strip(" .,;")
            if before:
                authors = _parse_authors_field(before)
            # Remove trailing DOI/URL from title candidate
            after_no_doi = re.sub(r"(?:https?://\S+|doi:\s*\S+|10\.\d{4,9}/\S+)", "", after, flags=re.I).strip(" .;,")
            segs = [s.strip() for s in re.split(r"\.\s+", after_no_doi) if s.strip()]
            if segs:
                title = segs[0].strip(" .")
            elif before:
                # Format like "Author. Title. Journal (2023)."
                b_segs = [s.strip() for s in re.split(r"\.\s+", before) if s.strip()]
                if len(b_segs) >= 2:
                    authors = _parse_authors_field(b_segs[0])
                    title = b_segs[1].strip(" .")
        else:
            no_doi = re.sub(r"(?:https?://\S+|doi:\s*\S+|10\.\d{4,9}/\S+)", "", raw_clean, flags=re.I).strip(" .;,")
            segs = [s.strip() for s in re.split(r"\.\s+", no_doi) if s.strip()]
            if len(segs) >= 2:
                authors = _parse_authors_field(segs[0])
                title = segs[1].strip(" .")
            elif segs:
                title = segs[0].strip(" .")

    return {
        "key": str(key),
        "raw": raw.strip(),
        "title": title,
        "authors": authors,
        "year": year,
        "doi": doi,
    }


def _parse_references_section(ref_section: str) -> dict[str, dict[str, Any]]:
    refs: dict[str, dict[str, Any]] = {}
    lines = [ln.rstrip() for ln in ref_section.splitlines()]
    current_key: str | None = None
    current_buf: list[str] = []

    def flush() -> None:
        nonlocal current_key, current_buf
        if current_key is not None and current_buf:
            raw = " ".join(x.strip() for x in current_buf if x.strip())
            refs[current_key] = _parse_single_ref_text(current_key, raw)
        current_key = None
        current_buf = []

    unnumbered_idx = 0
    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            flush()
            continue
        m_num = _NUM_REF_LINE_RE.match(stripped)
        if m_num:
            flush()
            current_key = m_num.group(1) or m_num.group(2)
            current_buf = [m_num.group(3)]
            continue
        if stripped.startswith(("- ", "* ")):
            flush()
            body = stripped[2:].strip()
            parsed = _parse_single_ref_text("", body)
            surname = _extract_surname(parsed["authors"][0]) if parsed["authors"] else ""
            if surname and parsed["year"]:
                key = f"{surname}{parsed['year']}"
            else:
                unnumbered_idx += 1
                key = f"ref_{unnumbered_idx}"
            parsed["key"] = key
            refs[key] = parsed
            continue
        if current_key is not None:
            current_buf.append(stripped)
        else:
            parsed = _parse_single_ref_text("", stripped)
            surname = _extract_surname(parsed["authors"][0]) if parsed["authors"] else ""
            if surname and parsed["year"]:
                key = f"{surname}{parsed['year']}"
            else:
                unnumbered_idx += 1
                key = f"ref_{unnumbered_idx}"
            parsed["key"] = key
            refs[key] = parsed
    flush()
    return refs


def _expand_numeric_group(group: str) -> list[str]:
    keys: list[str] = []
    for part in group.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            try:
                start, end = int(bounds[0].strip()), int(bounds[1].strip())
                if 0 < start <= end and (end - start) <= 50:
                    keys.extend(str(n) for n in range(start, end + 1))
                    continue
            except ValueError:
                logger.debug("invalid numeric citation range: %s", part)
        keys.append(part)
    return keys


def _split_sentences(body: str) -> list[str]:
    cleaned = re.sub(r"\n{2,}", "\n", body or "").strip()
    if not cleaned:
        return []
    sentences: list[str] = []
    for para in cleaned.splitlines():
        p = para.strip()
        if not p or p.startswith("#"):
            continue
        parts = re.split(r"(?<=[.!?。！？])\s+", p)
        for seg in parts:
            s = seg.strip()
            if s:
                sentences.append(s)
    return sentences


def _extract_sentence_ref_keys(sentence: str, known_refs: dict[str, dict[str, Any]]) -> list[str]:
    norm_s = ascii_dashes(sentence)
    keys: list[str] = []

    def add(k: str) -> None:
        if k and k not in keys:
            keys.append(k)

    # 1. LaTeX \cite{k1, k2}
    for m in _LATEX_CITE_RE.finditer(norm_s):
        for k in m.group(1).split(","):
            add(k.strip())

    # 2. Numeric citations [1], [1, 3], [1-3]
    for m in _NUM_CITE_RE.finditer(norm_s):
        for k in _expand_numeric_group(m.group(1)):
            add(k)

    # 3. Author-year citations (Smith et al., 2023)
    author_year_lookup: dict[tuple[str, int], str] = {}
    for rkey, rmeta in known_refs.items():
        y = rmeta.get("year")
        auths = rmeta.get("authors") or []
        if y and auths:
            sn = _extract_surname(auths[0]).lower()
            if sn:
                author_year_lookup[(sn, int(y))] = rkey

    for m in _AUTHOR_YEAR_CITE_RE.finditer(norm_s):
        for item in m.group(1).split(";"):
            item = item.strip()
            y = _parse_int_year(item)
            first_word = re.match(r"([A-Z][A-Za-z'`]+)", item)
            if y and first_word:
                sn = first_word.group(1)
                matched_key = author_year_lookup.get((sn.lower(), y)) or f"{sn}{y}"
                add(matched_key)

    return keys


def parse_manuscript(text: str, *, bib_text: str | None = None) -> dict[str, Any]:
    """Parse Markdown/plain-text or LaTeX manuscript into claims and references."""
    references: dict[str, dict[str, Any]] = {}

    if bib_text:
        for entry in parse_bib_text(bib_text, require_doi=False):
            key = str(entry.get("cite_key") or "").strip()
            if not key:
                continue
            references[key] = {
                "key": key,
                "raw": f"@{entry.get('type', 'article')}{{{key}}}",
                "title": _strip_braces(entry.get("title", "")),
                "authors": _parse_authors_field(entry.get("author", "")),
                "year": _parse_int_year(entry.get("year")),
                "doi": canonical_doi(entry.get("doi")),
            }

    body = str(text or "")
    ref_match = _REF_HEADING_RE.search(body)
    if ref_match:
        ref_section = body[ref_match.end() :]
        body = body[: ref_match.start()]
        for k, meta in _parse_references_section(ref_section).items():
            references.setdefault(k, meta)

    claims: list[dict[str, Any]] = []
    for sentence in _split_sentences(body):
        ref_keys = _extract_sentence_ref_keys(sentence, references)
        if ref_keys:
            claims.append(
                {
                    "id": f"C{len(claims) + 1}",
                    "sentence": sentence,
                    "ref_keys": ref_keys,
                }
            )

    return {"claims": claims, "references": references}


def _parse_crossref_item(item: dict[str, Any]) -> dict[str, Any]:
    titles = item.get("title") or []
    title = titles[0] if isinstance(titles, list) and titles else str(titles or "")
    authors: list[str] = []
    for a in item.get("author") or []:
        family = str(a.get("family") or "").strip()
        given = str(a.get("given") or "").strip()
        if family:
            authors.append(f"{given} {family}".strip() if given else family)
    year: int | None = None
    for date_field in ("published-print", "published-online", "issued", "created"):
        parts = (item.get(date_field) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            year = int(parts[0][0])
            break
    return {
        "title": title.strip(),
        "authors": authors,
        "year": year,
        "doi": canonical_doi(item.get("DOI")),
        "source": "crossref",
    }


def _parse_openalex_item(item: dict[str, Any]) -> dict[str, Any]:
    authors = [
        str((au.get("author") or {}).get("display_name") or "").strip()
        for au in (item.get("authorships") or [])
        if (au.get("author") or {}).get("display_name")
    ]
    return {
        "title": str(item.get("display_name") or item.get("title") or "").strip(),
        "authors": authors,
        "year": _parse_int_year(item.get("publication_year")),
        "doi": canonical_doi(item.get("doi")),
        "source": "openalex",
    }


def _default_lookup_reference(ref: dict[str, Any], *, timeout: float = 10.0) -> dict[str, Any] | None:
    headers = {"User-Agent": user_agent()}
    doi = canonical_doi(ref.get("doi"))
    title = str(ref.get("title") or "").strip()

    if doi:
        cr_url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
        try:
            resp = requests.get(cr_url, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                msg = (resp.json() or {}).get("message")
                if isinstance(msg, dict):
                    return _parse_crossref_item(msg)
        except Exception as exc:
            logger.debug("Crossref DOI lookup failed for %s: %s", doi, exc)

        oa_url = f"https://api.openalex.org/works/https://doi.org/{urllib.parse.quote(doi, safe='')}"
        try:
            resp = requests.get(oa_url, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict) and data.get("id"):
                    return _parse_openalex_item(data)
        except Exception as exc:
            logger.debug("OpenAlex DOI lookup failed for %s: %s", doi, exc)
        return None

    if not title:
        return None

    try:
        resp = requests.get(
            "https://api.crossref.org/works",
            params={"query.title": title, "rows": 3},
            headers=headers,
            timeout=timeout,
        )
        if resp.status_code == 200:
            items = ((resp.json() or {}).get("message") or {}).get("items") or []
            if items:
                return _parse_crossref_item(items[0])
    except Exception as exc:
        logger.debug("Crossref title lookup failed for %s: %s", title[:60], exc)

    try:
        resp = requests.get(
            "https://api.openalex.org/works",
            params={"search": title, "per-page": 3},
            headers=headers,
            timeout=timeout,
        )
        if resp.status_code == 200:
            results = (resp.json() or {}).get("results") or []
            if results:
                return _parse_openalex_item(results[0])
    except Exception as exc:
        logger.debug("OpenAlex title lookup failed for %s: %s", title[:60], exc)

    return None


def _titles_match(ref_title: str, matched_title: str) -> bool:
    tk1 = title_key(ref_title)
    tk2 = title_key(matched_title)
    if not tk1 or not tk2:
        return True
    if tk1 == tk2 or tk1 in tk2 or tk2 in tk1:
        return True
    w1 = {w for w in plain(ref_title).split() if len(w) >= 2 and w not in STOPWORDS}
    w2 = {w for w in plain(matched_title).split() if len(w) >= 2 and w not in STOPWORDS}
    if not w1 or not w2:
        return False
    overlap = len(w1 & w2) / min(len(w1), len(w2))
    return overlap >= 0.6


def verify_reference(
    ref: dict[str, Any],
    *,
    lookup_fn: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Layer 1 audit: verify whether a reference exists and its metadata matches."""
    key = str(ref.get("key") or "")
    try:
        matched = (
            lookup_fn(ref)
            if lookup_fn is not None
            else _default_lookup_reference(ref, timeout=timeout)
        )
    except Exception as exc:
        logger.debug("verify_reference failed for %s: %s", key, exc)
        return {
            "key": key,
            "status": "error",
            "matched": None,
            "discrepancies": [],
            "error": f"{type(exc).__name__}: {exc}",
        }

    if not matched:
        return {
            "key": key,
            "status": "not_found",
            "matched": None,
            "discrepancies": [],
            "error": None,
        }

    discrepancies: list[str] = []

    ref_doi = canonical_doi(ref.get("doi"))
    matched_doi = canonical_doi(matched.get("doi"))
    if ref_doi and matched_doi and ref_doi != matched_doi:
        discrepancies.append(f"DOI 不匹配：手稿 {ref_doi} vs 检索 {matched_doi}")

    ref_title = str(ref.get("title") or "").strip()
    matched_title = str(matched.get("title") or "").strip()
    if ref_title and matched_title and not _titles_match(ref_title, matched_title):
        discrepancies.append(f"标题不匹配：手稿「{ref_title}」vs 检索「{matched_title}」")

    ref_year = _parse_int_year(ref.get("year"))
    matched_year = _parse_int_year(matched.get("year"))
    if ref_year is not None and matched_year is not None and ref_year != matched_year:
        discrepancies.append(f"年份不匹配：手稿 {ref_year} vs 检索 {matched_year}")

    ref_authors = ref.get("authors") or []
    matched_authors = matched.get("authors") or []
    if ref_authors and matched_authors:
        sn1 = plain(_extract_surname(str(ref_authors[0]))).strip()
        sn2 = plain(_extract_surname(str(matched_authors[0]))).strip()
        if sn1 and sn2 and sn1 != sn2 and sn1 not in sn2 and sn2 not in sn1:
            discrepancies.append(f"第一作者不匹配：手稿 {ref_authors[0]} vs 检索 {matched_authors[0]}")

    status = "metadata_mismatch" if discrepancies else "verified"
    return {
        "key": key,
        "status": status,
        "matched": matched,
        "discrepancies": discrepancies,
        "error": None,
    }


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", ascii_dashes(text or "")).strip().lower()


def _extract_json_obj(raw: str) -> dict[str, Any] | None:
    cleaned = _THINK_RE.sub("", str(raw or "")).strip()
    cleaned = _FENCE_RE.sub("", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            logger.debug("audit_claim_support JSON parse failed: %s", exc)
    return None


def audit_claim_support(
    claim_sentence: str,
    ref_meta: dict[str, Any],
    evidence_text: str,
    *,
    judge_fn: Callable[[str, str], str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Layer 2 audit: judge whether evidence from the cited paper supports a manuscript claim."""
    ev_clean = str(evidence_text or "").strip()
    if not ev_clean:
        return {
            "verdict": "insufficient_evidence",
            "quote": "",
            "coord": "",
            "quote_verified": False,
            "reason": "缺少被引文献正文或摘要证据",
        }

    ref_label = str(ref_meta.get("title") or ref_meta.get("raw") or ref_meta.get("key") or "")
    user_prompt = (
        f"Manuscript claim:\n{claim_sentence}\n\n"
        f"Cited reference:\n{ref_label}\n\n"
        f"Evidence from cited paper:\n{ev_clean}\n"
    )

    try:
        if judge_fn is not None:
            raw_reply = judge_fn(_AUDIT_SYSTEM_PROMPT, user_prompt)
        else:
            resp = agent_client.chat(
                [{"role": "user", "content": user_prompt}],
                config=config,
                system=_AUDIT_SYSTEM_PROMPT,
                max_tokens=768,
                task="default",
            )
            raw_reply = str(resp.get("text") or "")
    except Exception as exc:
        logger.debug("audit_claim_support model call failed: %s", exc)
        return {
            "verdict": "insufficient_evidence",
            "quote": "",
            "coord": "",
            "quote_verified": False,
            "reason": f"模型核查调用失败（{type(exc).__name__}）：{exc}",
        }

    parsed = _extract_json_obj(raw_reply)
    if not parsed:
        return {
            "verdict": "insufficient_evidence",
            "quote": "",
            "coord": "",
            "quote_verified": False,
            "reason": "模型返回内容无法解析为合法 JSON",
        }

    verdict = str(parsed.get("verdict") or "").strip().lower()
    if verdict not in _VALID_VERDICTS:
        verdict = "insufficient_evidence"
    quote = str(parsed.get("quote") or "").strip()
    coord = str(parsed.get("coord") or "").strip()
    reason = str(parsed.get("reason") or "").strip()

    norm_quote = _normalize_ws(quote)
    norm_ev = _normalize_ws(ev_clean)
    quote_verified = bool(norm_quote) and (norm_quote in norm_ev)

    return {
        "verdict": verdict,
        "quote": quote,
        "coord": coord,
        "quote_verified": quote_verified,
        "reason": reason,
    }


def check_manuscript(
    text: str,
    *,
    bib_text: str | None = None,
    evidence_map: dict[str, str] | None = None,
    pdf_map: dict[str, str | Path] | None = None,
    lookup_fn: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None,
    judge_fn: Callable[[str, str], str] | None = None,
    config: dict[str, Any] | None = None,
    max_workers: int = 3,
) -> dict[str, Any]:
    """Run full two-layer citation check on a manuscript."""
    parsed = parse_manuscript(text, bib_text=bib_text)
    refs_dict: dict[str, dict[str, Any]] = parsed["references"]
    claims_list: list[dict[str, Any]] = parsed["claims"]
    workers = max(1, int(max_workers or 1))

    # Layer 1: verify references
    ref_keys = list(refs_dict.keys())
    ref_results: list[dict[str, Any]] = []
    if ref_keys:
        if workers == 1 or len(ref_keys) == 1:
            ref_results = [verify_reference(refs_dict[k], lookup_fn=lookup_fn) for k in ref_keys]
        else:
            with ThreadPoolExecutor(max_workers=min(workers, len(ref_keys))) as pool:
                ref_results = list(pool.map(lambda k: verify_reference(refs_dict[k], lookup_fn=lookup_fn), ref_keys))

    # Pre-cache PDF pages for pdf_map entries referenced by claims
    ev_map = evidence_map or {}
    p_map = pdf_map or {}
    pdf_pages_cache: dict[str, list[Any]] = {}

    def _resolve_evidence(ref_key: str, claim_sentence: str) -> str:
        ref_meta = refs_dict.get(ref_key) or {}
        doi = canonical_doi(ref_meta.get("doi"))
        direct = ev_map.get(ref_key) or (ev_map.get(doi) if doi else "")
        if direct and str(direct).strip():
            return str(direct)

        pdf_src = p_map.get(ref_key) or (p_map.get(doi) if doi else None)
        if pdf_src is None:
            return ""
        cache_key = str(pdf_src)
        if cache_key not in pdf_pages_cache:
            res = read_pdf_pages(pdf_src)
            pdf_pages_cache[cache_key] = list(res.get("pages") or [])
        pages = pdf_pages_cache[cache_key]
        if not pages:
            return ""
        hits = locate_relevant_pages(pages, claim_sentence, top_k=3)
        if hits:
            return "\n\n".join(f"{h['anchor']}\n{h['text']}" for h in hits)
        return format_anchored_text(pages[:3], max_chars=8000)

    # Layer 2: audit each (claim, ref_key) pair
    audit_jobs: list[tuple[dict[str, Any], str, dict[str, Any], str]] = []
    for claim in claims_list:
        for rkey in claim["ref_keys"]:
            rmeta = refs_dict.get(rkey) or {"key": rkey, "raw": "", "title": "", "authors": [], "year": None, "doi": ""}
            ev = _resolve_evidence(rkey, claim["sentence"])
            audit_jobs.append((claim, rkey, rmeta, ev))

    def _run_job(job: tuple[dict[str, Any], str, dict[str, Any], str]) -> dict[str, Any]:
        claim, rkey, rmeta, ev = job
        audit = audit_claim_support(
            claim["sentence"],
            rmeta,
            ev,
            judge_fn=judge_fn,
            config=config,
        )
        return {
            "id": claim["id"],
            "sentence": claim["sentence"],
            "ref_key": rkey,
            **audit,
        }

    claim_results: list[dict[str, Any]] = []
    if audit_jobs:
        if workers == 1 or len(audit_jobs) == 1:
            claim_results = [_run_job(j) for j in audit_jobs]
        else:
            with ThreadPoolExecutor(max_workers=min(workers, len(audit_jobs))) as pool:
                claim_results = list(pool.map(_run_job, audit_jobs))

    stats = {
        "total_refs": len(ref_results),
        "verified": sum(1 for r in ref_results if r["status"] == "verified"),
        "mismatch": sum(1 for r in ref_results if r["status"] == "metadata_mismatch"),
        "not_found": sum(1 for r in ref_results if r["status"] == "not_found"),
        "total_claims": len(claim_results),
        "supported": sum(1 for c in claim_results if c["verdict"] == "supported"),
        "partial": sum(1 for c in claim_results if c["verdict"] == "partial"),
        "unsupported": sum(1 for c in claim_results if c["verdict"] == "unsupported"),
        "insufficient_evidence": sum(1 for c in claim_results if c["verdict"] == "insufficient_evidence"),
    }

    return {
        "stats": stats,
        "references": ref_results,
        "claims": claim_results,
    }


def _extract_docx_paragraph_text(elem: ET.Element) -> str:
    """Extract readable text from a Word <w:p> element, skipping deleted revisions."""
    parts: list[str] = []
    w_del = f"{_W_NS}del"
    w_t = f"{_W_NS}t"
    w_tab = f"{_W_NS}tab"
    w_br = f"{_W_NS}br"
    w_cr = f"{_W_NS}cr"
    w_nbh = f"{_W_NS}noBreakHyphen"

    def _walk(node: ET.Element) -> None:
        if node.tag == w_del:
            return
        if node.tag == w_t:
            if node.text:
                parts.append(node.text)
            return
        if node.tag == w_tab:
            parts.append(" ")
            return
        if node.tag in (w_br, w_cr):
            parts.append("\n")
            return
        if node.tag == w_nbh:
            parts.append("-")
            return
        for child in node:
            _walk(child)

    _walk(elem)
    raw = "".join(parts)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _extract_docx_block_lines(container: ET.Element) -> list[str]:
    """Extract paragraph and table text in document order from a Word XML container."""
    lines: list[str] = []
    w_p = f"{_W_NS}p"
    w_tbl = f"{_W_NS}tbl"
    w_sdt = f"{_W_NS}sdt"

    for child in list(container):
        if child.tag == w_p:
            txt = _extract_docx_paragraph_text(child)
            if txt:
                lines.extend(txt.splitlines())
        elif child.tag == w_tbl:
            for tr in child.findall("./w:tr", _DOCX_NS):
                cells: list[str] = []
                for tc in tr.findall("./w:tc", _DOCX_NS):
                    cell_lines = _extract_docx_block_lines(tc)
                    if cell_lines:
                        cells.append(" ".join(cell_lines))
                if cells:
                    lines.append(" | ".join(cells))
        elif child.tag == w_sdt:
            sdt_content = child.find("w:sdtContent", _DOCX_NS)
            if sdt_content is not None:
                lines.extend(_extract_docx_block_lines(sdt_content))
    return lines


def _read_zip_member_limited(
    zf: zipfile.ZipFile,
    member_name: str,
    *,
    max_bytes: int,
    remaining_total: int,
) -> bytes:
    """Read a ZIP member with declared-size precheck and streaming byte budget enforcement."""
    info = zf.getinfo(member_name)
    limit = min(max_bytes, remaining_total)
    if limit < 0 or info.file_size > max_bytes or info.file_size > remaining_total:
        raise ValueError(
            f"DOCX 内部文件 {member_name} 解压体积超过安全上限（声明 {info.file_size} 字节，上限 {max(0, limit)} 字节）"
        )
    chunks: list[bytes] = []
    total_read = 0
    with zf.open(info, "r") as fp:
        while True:
            buf = fp.read(_ZIP_READ_CHUNK_BYTES)
            if not buf:
                break
            total_read += len(buf)
            if total_read > limit:
                raise ValueError(
                    f"DOCX 内部文件 {member_name} 实际解压体积超过安全上限（超过 {max(0, limit)} 字节）"
                )
            chunks.append(buf)
    return b"".join(chunks)


def _extract_docx_notes(
    zf: zipfile.ZipFile,
    member_name: str,
    note_tag: str,
    *,
    max_bytes: int | None = None,
    remaining_total: int | None = None,
) -> tuple[list[str], int]:
    """Extract footnote or endnote text from word/footnotes.xml or word/endnotes.xml."""
    if member_name not in zf.namelist():
        return [], 0
    m_cap = _MAX_DOCX_MEMBER_BYTES if max_bytes is None else max_bytes
    t_cap = _MAX_DOCX_TOTAL_BYTES if remaining_total is None else remaining_total
    raw_xml = _read_zip_member_limited(
        zf,
        member_name,
        max_bytes=m_cap,
        remaining_total=t_cap,
    )
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as exc:
        logger.debug("docx optional part %s parse failed: %s", member_name, exc)
        return [], len(raw_xml)

    type_attr = f"{_W_NS}type"
    skip_types = {"separator", "continuationSeparator", "continuationNotice"}
    lines: list[str] = []
    for note in root.findall(f"w:{note_tag}", _DOCX_NS):
        if note.attrib.get(type_attr) in skip_types:
            continue
        note_lines = _extract_docx_block_lines(note)
        if note_lines:
            lines.append(" ".join(note_lines))
    return lines, len(raw_xml)


def extract_docx_manuscript(path_or_bytes: str | Path | bytes) -> str:
    """Extract manuscript text (paragraphs, tables, footnotes/endnotes, references) from a .docx file or bytes."""
    zip_source: str | io.BytesIO
    if isinstance(path_or_bytes, (bytes, bytearray)):
        raw_bytes = bytes(path_or_bytes)
        if not raw_bytes:
            raise ValueError("DOCX 字节流为空")
        zip_source = io.BytesIO(raw_bytes)
    elif isinstance(path_or_bytes, (str, Path)):
        if isinstance(path_or_bytes, str) and not path_or_bytes.strip():
            raise ValueError("DOCX 文件路径为空")
        path = Path(path_or_bytes)
        if not path.is_file():
            raise FileNotFoundError(f"DOCX 文件不存在：{path}")
        zip_source = str(path)
    else:
        raise TypeError(f"不支持的 DOCX 输入类型：{type(path_or_bytes).__name__}")

    try:
        with zipfile.ZipFile(zip_source, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError("无效的 DOCX 文件：缺少 word/document.xml")
            remaining = _MAX_DOCX_TOTAL_BYTES
            doc_raw = _read_zip_member_limited(
                zf,
                "word/document.xml",
                max_bytes=_MAX_DOCX_MEMBER_BYTES,
                remaining_total=remaining,
            )
            remaining -= len(doc_raw)
            try:
                doc_root = ET.fromstring(doc_raw)
            except ET.ParseError as exc:
                raise ValueError(f"DOCX XML 解析失败：{exc}") from exc

            body = doc_root.find("w:body", _DOCX_NS)
            body_lines = _extract_docx_block_lines(body) if body is not None else []
            footnote_lines, fn_bytes = _extract_docx_notes(
                zf,
                "word/footnotes.xml",
                "footnote",
                max_bytes=_MAX_DOCX_MEMBER_BYTES,
                remaining_total=remaining,
            )
            remaining -= fn_bytes
            endnote_lines, _ = _extract_docx_notes(
                zf,
                "word/endnotes.xml",
                "endnote",
                max_bytes=_MAX_DOCX_MEMBER_BYTES,
                remaining_total=remaining,
            )
    except zipfile.BadZipFile as exc:
        raise ValueError(f"无效或损坏的 DOCX 文件：{exc}") from exc

    notes = footnote_lines + endnote_lines
    if notes:
        # Insert footnotes/endnotes before the References heading when present so
        # claims inside notes are audited while the References section stays intact.
        ref_idx = next((i for i, ln in enumerate(body_lines) if _REF_HEADING_RE.match(ln.strip())), None)
        if ref_idx is not None:
            combined = body_lines[:ref_idx] + notes + body_lines[ref_idx:]
        else:
            combined = body_lines + notes
    else:
        combined = body_lines

    return "\n".join(combined)


def check_docx_manuscript(path_or_bytes: str | Path | bytes, **kw: Any) -> dict[str, Any]:
    """Extract text from a .docx manuscript and run full two-layer citation checking."""
    text = extract_docx_manuscript(path_or_bytes)
    return check_manuscript(text, **kw)


def to_markdown(report: dict[str, Any]) -> str:
    """Render citation check report as human-readable Markdown highlighting risks."""
    stats = report.get("stats") or {}
    refs = report.get("references") or []
    claims = report.get("claims") or []

    lines = [
        "# Citation Check Report",
        "",
        "## Summary",
        (
            f"- **References**: {stats.get('total_refs', 0)} total · "
            f"{stats.get('verified', 0)} verified · "
            f"{stats.get('mismatch', 0)} metadata mismatch · "
            f"{stats.get('not_found', 0)} not found"
        ),
        (
            f"- **Claims**: {stats.get('total_claims', 0)} total · "
            f"{stats.get('supported', 0)} supported · "
            f"{stats.get('partial', 0)} partial · "
            f"{stats.get('unsupported', 0)} unsupported · "
            f"{stats.get('insufficient_evidence', 0)} insufficient evidence"
        ),
        "",
    ]

    flagged_refs = [r for r in refs if r.get("status") in ("not_found", "metadata_mismatch")]
    if flagged_refs:
        lines.append("## Flagged References")
        for r in flagged_refs:
            tag = "[SUSPECTED HALLUCINATION / NOT FOUND]" if r["status"] == "not_found" else "[METADATA MISMATCH]"
            detail = "；".join(r.get("discrepancies") or []) or "未在 Crossref / OpenAlex 检索到匹配文献"
            lines.append(f"- **{r.get('key')}** {tag}: {detail}")
        lines.append("")

    if refs:
        lines.extend(
            [
                "## Reference Verification (Layer 1)",
                "| Key | Status | Discrepancies |",
                "| --- | --- | --- |",
            ]
        )
        for r in refs:
            disc = "; ".join(r.get("discrepancies") or []) or (r.get("error") or "-")
            lines.append(f"| {r.get('key', '')} | {r.get('status', '')} | {disc.replace('|', '/')} |")
        lines.append("")

    if claims:
        lines.append("## Claim Support Audit (Layer 2)")
        for c in claims:
            verdict = c.get("verdict", "")
            prefix = "[UNSUPPORTED] " if verdict == "unsupported" else ""
            q_flag = "verified" if c.get("quote_verified") else "unverified"
            lines.append(f"- **{c.get('id')} [{c.get('ref_key')}]** {prefix}`{verdict}` — {c.get('sentence', '')}")
            if c.get("reason"):
                lines.append(f"  - Reason: {c['reason']}")
            if c.get("quote"):
                coord = f" ({c['coord']})" if c.get("coord") else ""
                lines.append(f"  - Quote{coord} [{q_flag}]: \"{c['quote']}\"")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def to_json(report: dict[str, Any]) -> str:
    """Serialize citation check report as formatted UTF-8 JSON."""
    return json.dumps(report, ensure_ascii=False, indent=2) + "\n"
