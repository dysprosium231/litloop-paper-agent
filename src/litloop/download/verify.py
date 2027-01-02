"""Lightweight offline post-download PDF verification.

Checks a downloaded file without touching the network:
  1. File exists, is non-empty, and starts with the 5-byte ``%PDF-`` header.
  2. Parseable page count (via PyMuPDF / ``fitz``, falling back to a regex
     count when neither is installed).
  3. Optional title-token overlap on the first 1-2 pages using
     ``litloop.terms.text`` helpers to spot wrong papers or cover/TOC pages.
  4. Obvious retraction / withdrawal watermarks (``RETRACTED``, ``WITHDRAWN``,
     ``RETRACTION NOTICE``, ``ARTICLE RETRACTED``, etc.).

This module is strictly non-destructive: it only inspects and reports a
structured dict and never deletes or modifies the target PDF.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..terms.text import STOPWORDS, plain, title_key

_PDF_MAGIC = b"%PDF-"
_MIN_PDF_BYTES = 1024
_MIN_TEXT_FOR_TITLE_CHECK = 20
_MIN_TITLE_KEY_LEN = 12
_DEFAULT_MIN_TITLE_OVERLAP = 0.5
_MAX_SCAN_BYTES = 512_000

# Phrase-level retraction/withdrawal markers matched case-insensitively.
_RETRACTED_PHRASE_RE = re.compile(
    r"\b("
    r"retraction\s+notice"
    r"|notice\s+of\s+retraction"
    r"|retracted\s+article"
    r"|article\s+retracted"
    r"|retracted\s+publication"
    r"|this\s+article\s+has\s+been\s+retracted"
    r"|article\s+withdrawn"
    r"|withdrawn\s+article"
    r"|this\s+article\s+has\s+been\s+withdrawn"
    r"|withdrawn\s+in\s+press"
    r")\b",
    re.IGNORECASE,
)

# Standalone ALL-CAPS watermark tokens (case-sensitive to avoid matching prose
# such as "the sample was withdrawn after 10 min").
_RETRACTED_CAPS_RE = re.compile(r"(?<![A-Za-z])(?:RETRACTED|WITHDRAWN)(?![A-Za-z])")

_COVER_OR_TOC_RE = re.compile(
    r"\b(?:table\s+of\s+contents|cover\s+page|cover\s+sheet|article\s+preview|preview\s+only)\b",
    re.IGNORECASE,
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_PAGE_OBJ_RE = re.compile(rb"/Type\s*/Page\b")


def _title_tokens(title: str) -> set[str]:
    """Extract normalized content tokens from a title via ``litloop.terms.text``."""
    raw = _TOKEN_RE.findall(plain(title))
    tokens = {w for w in raw if len(w) >= 3 and w not in STOPWORDS}
    if not tokens:
        tokens = {w for w in raw if len(w) >= 2 and w not in STOPWORDS}
    return tokens


def _has_retraction_signal(text: str) -> bool:
    """Return True when the extracted text carries a clear retraction watermark."""
    if not text:
        return False
    return bool(_RETRACTED_PHRASE_RE.search(text) or _RETRACTED_CAPS_RE.search(text))


def _compute_title_overlap(title: str, text: str) -> float | None:
    """Return token overlap in [0.0, 1.0], or None when comparison is skipped."""
    if not title or not title.strip():
        return None
    if not text or len(text.strip()) < _MIN_TEXT_FOR_TITLE_CHECK:
        return None

    t_key = title_key(title)
    if len(t_key) >= _MIN_TITLE_KEY_LEN and t_key in title_key(text):
        return 1.0

    tokens = _title_tokens(title)
    if not tokens:
        return None

    page_plain = plain(text)
    page_tokens = set(_TOKEN_RE.findall(page_plain))
    matched = sum(
        1 for tok in tokens
        if tok in page_tokens or (len(tok) >= 5 and tok in page_plain)
    )
    return round(matched / len(tokens), 3)


def _import_pymupdf() -> Any | None:
    """Import PyMuPDF if available (preferring ``pymupdf`` over deprecated ``fitz``)."""
    try:
        import pymupdf  # type: ignore[import-not-found]
        return pymupdf
    except Exception:
        try:
            import fitz  # type: ignore[import-not-found]
            return fitz
        except Exception:
            return None


def _inspect_pdf_content(path: Path, max_pages: int) -> tuple[int | None, str, bool]:
    """Return ``(page_count, first_pages_text, readable)`` without raising."""
    mod = _import_pymupdf()
    if mod is None:
        # Optional library missing: fall back to a rough PDF object count.
        try:
            with path.open("rb") as fh:
                raw = fh.read(_MAX_SCAN_BYTES)
            pages = len(_PAGE_OBJ_RE.findall(raw))
            return (pages if pages > 0 else None), "", True
        except OSError:
            return None, "", False

    try:
        with mod.open(path) as doc:
            page_count = int(doc.page_count)
            if page_count <= 0:
                return 0, "", False
            take = max(1, min(max_pages, page_count))
            parts: list[str] = []
            for idx in range(take):
                try:
                    parts.append(str(doc[idx].get_text() or ""))
                except Exception:
                    continue
            return page_count, "\n".join(parts), True
    except Exception:
        return None, "", False


def _result(
    *,
    verified: bool,
    warning: str = "",
    page_count: int | None = None,
    title_overlap: float | None = None,
    retracted_signal: bool = False,
    reason: str = "ok",
) -> dict[str, Any]:
    return {
        "verified": verified,
        "warning": warning,
        "page_count": page_count,
        "title_overlap": title_overlap,
        "retracted_signal": retracted_signal,
        "reason": reason,
    }


def verify_pdf(
    path: str | Path,
    title: str = "",
    *,
    max_pages: int = 2,
    min_title_overlap: float = _DEFAULT_MIN_TITLE_OVERLAP,
    min_size_bytes: int = _MIN_PDF_BYTES,
) -> dict[str, Any]:
    """Run lightweight offline verification on a downloaded PDF file.

    Returns a dict with keys:
      - ``verified`` (bool): True when no error or warning signal is found.
      - ``warning`` (str): Human-readable warning summary (empty when clean).
      - ``page_count`` (int | None): Parsed page count when available.
      - ``title_overlap`` (float | None): Token overlap against ``title`` (0..1),
        or None when ``title`` is empty or no extractable text is available.
      - ``retracted_signal`` (bool): True when retraction/withdrawal markers appear.
      - ``reason`` (str): Short status code (``ok``, ``missing_file``,
        ``empty_file``, ``not_pdf``, ``unreadable_pdf``, ``retracted``,
        ``title_mismatch``, or ``small_or_cover``).
    """
    try:
        p = Path(path)
        if not p.exists() or not p.is_file():
            return _result(
                verified=False,
                warning="PDF file not found",
                reason="missing_file",
            )

        size = p.stat().st_size
        if size == 0:
            return _result(
                verified=False,
                warning="PDF file is empty",
                reason="empty_file",
            )

        with p.open("rb") as fh:
            header = fh.read(5)
        if not header.startswith(_PDF_MAGIC):
            return _result(
                verified=False,
                warning="File is not a valid PDF (missing %PDF- header)",
                reason="not_pdf",
            )

        page_count, text, readable = _inspect_pdf_content(p, max_pages=max_pages)
        if not readable:
            return _result(
                verified=False,
                warning="PDF could not be parsed (corrupt, encrypted, or 0 pages)",
                page_count=page_count,
                reason="unreadable_pdf",
            )

        retracted = _has_retraction_signal(text)
        overlap = _compute_title_overlap(title, text)

        warnings: list[str] = []
        reason = "ok"

        if retracted:
            warnings.append("PDF contains a retraction or withdrawal notice")
            reason = "retracted"

        if overlap is not None and overlap < min_title_overlap:
            warnings.append(
                f"Low title overlap ({overlap:.0%}) on first pages — possible wrong paper"
            )
            if reason == "ok":
                reason = "title_mismatch"

        is_small = size < min_size_bytes
        is_single_page = page_count is not None and page_count <= 1
        looks_cover_or_toc = bool(
            text and _COVER_OR_TOC_RE.search(text)
            and (overlap is None or overlap < min_title_overlap)
        )
        if is_small:
            warnings.append(f"PDF file is unexpectedly small ({size} bytes)")
            if reason == "ok":
                reason = "small_or_cover"
        if is_single_page:
            warnings.append("PDF has only 1 page (possible cover or preview page)")
            if reason == "ok":
                reason = "small_or_cover"
        elif looks_cover_or_toc:
            warnings.append("First pages resemble a cover or table-of-contents page")
            if reason == "ok":
                reason = "small_or_cover"

        return _result(
            verified=(reason == "ok"),
            warning="; ".join(warnings),
            page_count=page_count,
            title_overlap=overlap,
            retracted_signal=retracted,
            reason=reason,
        )
    except Exception as exc:
        return _result(
            verified=False,
            warning=f"PDF verification skipped due to unexpected error: {exc}",
            reason="unreadable_pdf",
        )


__all__ = ["verify_pdf"]
