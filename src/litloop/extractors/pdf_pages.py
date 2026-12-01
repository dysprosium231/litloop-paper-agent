"""Page-indexed PDF text extraction and page-anchor retrieval for Stage 3 full-text Q&A."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

import pymupdf

from ..log import get_logger
from ..terms.text import STOPWORDS, plain
from .pdf_extractor import _clean_text

logger = get_logger()

_NUM_UNIT_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|°C|K|MPa|GPa|W/m|nm|μm|um|mm|cm|mg|g|mL|h|min|s|eV|V|mA|Hz)\b", re.I)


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
    q_clean = str(query or "").strip()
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

    # Reuse terms.text.content_words plus CJK/alphanumeric tokens for bilingual queries.
    en_terms = list(dict.fromkeys(w for w in plain(q_clean).split() if len(w) >= 2 and w not in STOPWORDS))
    cjk_terms = list(dict.fromkeys(re.findall(r"[\u4e00-\u9fff]{2,}", q_clean)))
    terms = en_terms + [t for t in cjk_terms if t not in en_terms]
    q_low = q_clean.lower()

    scored: list[tuple[float, PageChunk]] = []
    for p in pages:
        if not p.text:
            continue
        low = p.text.lower()
        score = 0.0
        if len(q_low) >= 4 and q_low in low:
            score += 6.0
        matched_terms = 0
        for term in terms:
            cnt = low.count(term.lower())
            if cnt > 0:
                matched_terms += 1
                score += 1.0 + min(3.0, 0.5 * (cnt - 1))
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
            "snippet": _best_snippet(p.text, terms or [q_low], width=snippet_chars),
            "text": p.text,
        }
        for sc, p in scored[:top_k]
    ]
