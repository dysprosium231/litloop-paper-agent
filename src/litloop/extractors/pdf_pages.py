"""Page-indexed PDF text extraction and page-anchor retrieval for Stage 3 full-text Q&A."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import os
from pathlib import Path
import re
import threading
from typing import Any

import pymupdf

from ..log import get_logger
from ..terms.text import STOPWORDS, ascii_dashes, plain
from .pdf_extractor import _clean_text

logger = get_logger()

_NUM_UNIT_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|°C|K|MPa|GPa|W/m|nm|μm|um|mm|cm|mg|g|mL|h|min|s|eV|V|mA|Hz)\b", re.I)
_PDF_PAGES_CACHE_MAX = 32
_PDF_PAGES_CACHE_LOCK = threading.Lock()
# key: (resolved_path, mtime_ns, size) -> (total_pages, is_complete, pages_tuple)
_PDF_PAGES_CACHE: OrderedDict[tuple[str, int, int], tuple[int, bool, tuple["PageChunk", ...]]] = OrderedDict()


def clear_pdf_pages_cache() -> None:
    """Clear the in-memory PDF page cache (for tests or freeing memory)."""
    with _PDF_PAGES_CACHE_LOCK:
        _PDF_PAGES_CACHE.clear()


def _pdf_cache_key(path: Path) -> tuple[str, int, int] | None:
    try:
        resolved = str(path.resolve())
        st = os.stat(resolved)
        return (resolved, int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return None


@dataclass(frozen=True)
class PageChunk:
    """Cleaned text of a single 1-indexed PDF page."""

    page: int
    text: str
    char_count: int

    @property
    def anchor(self) -> str:
        return f"[p.{self.page}]"


def read_pdf_pages(
    pdf_path: str | Path,
    *,
    max_pages: int | None = None,
) -> dict[str, Any]:
    """Read a PDF page by page, returning ``{pages, total_pages, error}``."""
    path = Path(pdf_path)
    if not path.is_file():
        return {"pages": [], "total_pages": 0, "error": f"PDF 文件不存在：{path}"}

    cache_key = _pdf_cache_key(path)
    if cache_key is not None:
        with _PDF_PAGES_CACHE_LOCK:
            cached = _PDF_PAGES_CACHE.get(cache_key)
            if cached is not None:
                total_pages, is_complete, pages_tuple = cached
                if max_pages is None:
                    if is_complete:
                        _PDF_PAGES_CACHE.move_to_end(cache_key)
                        return {"pages": list(pages_tuple), "total_pages": total_pages, "error": None}
                else:
                    need = max(0, min(total_pages, int(max_pages)))
                    if is_complete or len(pages_tuple) >= need:
                        _PDF_PAGES_CACHE.move_to_end(cache_key)
                        return {"pages": list(pages_tuple[:need]), "total_pages": total_pages, "error": None}

    doc = None
    try:
        doc = pymupdf.open(str(path))
        total_pages = len(doc)
        limit = total_pages if max_pages is None else max(0, min(total_pages, int(max_pages)))
        pages: list[PageChunk] = []
        for idx in range(limit):
            raw = doc[idx].get_text("text") or ""
            cleaned = _clean_text(raw).strip()
            pages.append(PageChunk(page=idx + 1, text=cleaned, char_count=len(cleaned)))
        if cache_key is not None:
            is_complete = max_pages is None or limit >= total_pages
            pages_tuple = tuple(pages)
            with _PDF_PAGES_CACHE_LOCK:
                existing = _PDF_PAGES_CACHE.get(cache_key)
                if (
                    existing is None
                    or (is_complete and not existing[1])
                    or len(pages_tuple) > len(existing[2])
                ):
                    _PDF_PAGES_CACHE[cache_key] = (total_pages, is_complete, pages_tuple)
                _PDF_PAGES_CACHE.move_to_end(cache_key)
                while len(_PDF_PAGES_CACHE) > _PDF_PAGES_CACHE_MAX:
                    _PDF_PAGES_CACHE.popitem(last=False)
        return {"pages": pages, "total_pages": total_pages, "error": None}
    except Exception as exc:
        logger.debug("read_pdf_pages failed for %s: %s", path, exc)
        return {"pages": [], "total_pages": 0, "error": f"无法读取 PDF（{type(exc).__name__}）：{exc}"}
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception as exc:
                logger.debug("failed to close PDF %s: %s", path, exc)


def extract_pages(
    pdf_path: str | Path,
    *,
    max_pages: int | None = None,
) -> list[PageChunk]:
    """Extract cleaned page chunks from a PDF file; returns empty list on error."""
    return list(read_pdf_pages(pdf_path, max_pages=max_pages)["pages"])


def format_anchored_text(
    pages: list[PageChunk],
    *,
    max_chars: int = 24000,
) -> str:
    """Format page chunks with ``[p.N]`` anchors within a character budget."""
    budget = max(200, int(max_chars or 24000))
    blocks: list[str] = []
    used = 0
    for chunk in pages:
        if not chunk.text:
            continue
        header = f"{chunk.anchor}\n"
        sep_len = 2 if blocks else 0
        remaining = budget - used - sep_len
        if remaining <= len(header) + 20:
            break
        body_budget = remaining - len(header)
        body = chunk.text if len(chunk.text) <= body_budget else chunk.text[:body_budget].rstrip() + " …"
        block = header + body
        blocks.append(block)
        used += sep_len + len(block)
    return "\n\n".join(blocks)


def _best_snippet(text: str, terms: list[str], *, width: int = 240) -> str:
    if not text:
        return ""
    low = text.lower()
    hit_pos = -1
    for t in terms:
        pos = low.find(t)
        if pos >= 0 and (hit_pos < 0 or pos < hit_pos):
            hit_pos = pos
    if hit_pos < 0:
        return text[:width].strip() + ("…" if len(text) > width else "")
    start = max(0, hit_pos - width // 3)
    end = min(len(text), start + width)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return prefix + text[start:end].strip() + suffix


def expand_query_terms(query: str) -> tuple[list[str], list[str]]:
    """Return ``(base_terms, expanded_terms)`` using ``terms.spelling`` and ``terms.glossary``.

    Silently degrades to base terms if reading glossary fails.
    """
    q_norm = ascii_dashes(str(query or "")).strip()
    if not q_norm:
        return [], []

    en_terms = list(dict.fromkeys(w for w in plain(q_norm).split() if len(w) >= 2 and w not in STOPWORDS))
    cjk_terms = list(dict.fromkeys(re.findall(r"[\u4e00-\u9fff]{2,}", q_norm)))
    base = en_terms + [t for t in cjk_terms if t not in en_terms]
    base_set = {t.lower() for t in base}
    expanded: list[str] = []

    def _add_expanded(candidate: str) -> None:
        c = ascii_dashes(str(candidate or "")).strip().lower()
        if len(c) < 2 or c in STOPWORDS or c in base_set or c in expanded:
            return
        expanded.append(c)

    try:
        from ..terms.spelling import variants

        for w in en_terms:
            for v in variants(w):
                _add_expanded(v)
    except Exception:  # noqa: BLE001
        pass

    try:
        from ..terms import glossary

        use = glossary.in_use()
        for w in en_terms:
            alts, _ = glossary.alternatives(w, use)
            for alt in alts:
                _add_expanded(alt)
        # Also match multi-word glossary phrases or case-sensitive abbreviations in the raw query.
        for entry in use:
            match_terms = entry.get("match", entry.get("terms") or [])
            add_terms = entry.get("add", entry.get("terms") or [])
            if any(glossary._pattern(t).search(q_norm) for t in match_terms):
                for other in add_terms:
                    if not glossary._pattern(other).search(q_norm):
                        _add_expanded(other)
    except Exception:  # noqa: BLE001
        pass

    return base, expanded


def locate_relevant_pages(
    pages: list[PageChunk],
    query: str,
    *,
    top_k: int = 5,
    snippet_chars: int = 240,
) -> list[dict[str, Any]]:
    """Rank PDF pages most relevant to a question/keyword query and return anchored hits."""
    if not pages or top_k <= 0:
        return []
    q_clean = ascii_dashes(str(query or "")).strip()
    if not q_clean:
        non_empty = [p for p in pages if p.text][:top_k]
        return [
            {
                "page": p.page,
                "anchor": p.anchor,
                "score": 0.0,
                "snippet": _best_snippet(p.text, [], width=snippet_chars),
                "text": p.text,
            }
            for p in non_empty
        ]

    base_terms, expanded_terms = expand_query_terms(q_clean)
    all_terms = base_terms + expanded_terms
    q_low = q_clean.lower()

    scored: list[tuple[float, PageChunk]] = []
    for p in pages:
        if not p.text:
            continue
        low = ascii_dashes(p.text).lower()
        score = 0.0
        if len(q_low) >= 4 and q_low in low:
            score += 6.0
        matched_terms = 0
        for term in base_terms:
            cnt = low.count(term.lower())
            if cnt > 0:
                matched_terms += 1
                score += 1.0 + min(3.0, 0.5 * (cnt - 1))
        for term in expanded_terms:
            cnt = low.count(term)
            if cnt > 0:
                matched_terms += 1
                score += 0.85 + min(2.5, 0.4 * (cnt - 1))
        if matched_terms > 0 and _NUM_UNIT_RE.search(p.text):
            score += 0.25
        if score > 0:
            scored.append((score, p))

    scored.sort(key=lambda item: (-item[0], item[1].page))
    return [
        {
            "page": p.page,
            "anchor": p.anchor,
            "score": round(sc, 3),
            "snippet": _best_snippet(p.text, all_terms or [q_low], width=snippet_chars),
            "text": p.text,
        }
        for sc, p in scored[:top_k]
    ]
