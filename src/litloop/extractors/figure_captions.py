"""Figure and table caption extraction and relevance ranking from PDF page chunks."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

from ..terms.text import STOPWORDS, ascii_dashes, plain
from .pdf_pages import PageChunk, expand_query_terms

# Caption header patterns (anchored to line start after optional indentation).
_EN_FIG_PREFIX = r"(?:Fig(?:ure)?\.?|Scheme|Plate|Chart)"
_EN_TAB_PREFIX = r"(?:Tab(?:le)?\.?)"
_NUM_TOKEN = r"(?:[SA]\s*\d+(?:[.-]\d+)?[a-zA-Z]?|\d+(?:[.-]\d+)?[a-zA-Z]?|[IVX]+)"

_EN_CAPTION_RE = re.compile(
    rf"^\s*(?P<prefix>{_EN_FIG_PREFIX}|{_EN_TAB_PREFIX})\s*(?P<num>{_NUM_TOKEN})"
    r"(?P<delim>\s*[:.\-|：])?(?P<rest>.*)$",
    re.I,
)
_ZH_CAPTION_RE = re.compile(
    r"^\s*(?P<prefix>[附]?[图表])\s*(?P<num>(?:[SA]\s*)?\d+(?:[.-]\d+)?[a-zA-Z]?)"
    r"(?P<delim>\s*[:.\-|：、])?(?P<rest>.*)$"
)

# Inline body reference continuations when no explicit delimiter follows the label.
_EN_INLINE_REST_RE = re.compile(
    r"^\s*(?:[,;)\]]|(?:shows?|illustrates?|presents?|displays?|depicts?|demonstrates?|"
    r"compares?|summarizes?|summarises?|lists?|reports?|reveals?|indicates?|confirms?|"
    r"provides?|gives?|contains?|describes?|plots?|explains?|highlights?|suggests?|"
    r"is|are|was|were|can|may|will|has|have|also|further|clearly|respectively|"
    r"and|or|to|through|thru|above|below)\b)",
    re.I,
)
_ZH_INLINE_REST_RE = re.compile(
    r"^\s*(?:[，,；;）\)]|(?:所示|显示|表明|展示|列出|给出|比较|对比|总结|说明|描绘|"
    r"可见|可知|反映|呈现|中|和|与|及|为|是))"
)

# Lines that terminate multi-line caption continuation.
_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:(?:#{1,6}\s+)|(?:\d+(?:\.\d+)*\.?\s+[A-Z\u4e00-\u9fff])|"
    r"(?:references|bibliography|acknowledg(?:e)?ments?|conclusions?|introduction|"
    r"experimental|methods|results|discussion|参考文献|致谢|结论|引言|实验部分)\s*[:：]?$)",
    re.I,
)
_PAGE_NUMBER_RE = re.compile(r"^\s*(?:-?\s*\d{1,4}\s*-?|page\s+\d+)\s*$", re.I)
_BODY_START_RE = re.compile(
    r"^\s*(?:as\s+shown\s+in|in\s+this\s+(?:study|work|paper)|it\s+can\s+be\s+seen|"
    r"fig(?:ure)?\.?\s*\d+\s+(?:shows?|illustrates?|presents?|compares?)|"
    r"table\s*\d+\s+(?:lists?|summarizes?|presents?|shows?)|"
    r"如[图表]|在本(?:研究|工作|论文)中|由[图表])",
    re.I,
)
_TERMINAL_PUNCT_RE = re.compile(r"[.!?。！？]\s*$")
_MAX_CONT_LINES = 8
_MAX_CAPTION_CHARS = 1200


@dataclass(frozen=True)
class CaptionItem:
    """A figure or table caption extracted from a specific PDF page."""

    kind: str
    label: str
    page: int
    anchor: str
    text: str


def _canonical_label(prefix: str, num: str) -> tuple[str, str]:
    p_raw = prefix.strip()
    p_low = p_raw.lower().rstrip(".")
    n_clean = re.sub(r"\s+", "", ascii_dashes(num).strip())

    if p_low in ("fig", "figure"):
        return "figure", f"Fig. {n_clean}"
    if p_low == "scheme":
        return "figure", f"Scheme {n_clean}"
    if p_low == "plate":
        return "figure", f"Plate {n_clean}"
    if p_low == "chart":
        return "figure", f"Chart {n_clean}"
    if p_low in ("tab", "table"):
        return "table", f"Table {n_clean}"
    if p_raw in ("图", "附图"):
        return "figure", f"{p_raw} {n_clean}"
    if p_raw in ("表", "附表"):
        return "table", f"{p_raw} {n_clean}"
    return "figure", f"{p_raw} {n_clean}"


def _match_caption_header(line: str) -> tuple[str, str, str] | None:
    """Return ``(kind, canonical_label, normalized_line)`` if ``line`` starts a caption."""
    norm_line = ascii_dashes(line).strip()
    if not norm_line:
        return None

    m = _EN_CAPTION_RE.match(norm_line)
    if m:
        prefix = m.group("prefix")
        num = m.group("num")
        delim = (m.group("delim") or "").strip()
        rest = (m.group("rest") or "").strip()

        # Roman numerals (e.g. "Table II.") must be uppercase and require an explicit
        # delimiter or standalone line to avoid matching words like "Figure I showed..." or "Table i.e.".
        if re.fullmatch(r"[ivx]+", num):
            return None
        is_roman = bool(re.fullmatch(r"[IVX]+", num))
        if is_roman and not delim and rest:
            return None

        # Without an explicit delimiter, reject inline narrative sentences like "Fig. 1 shows...".
        if not delim and rest:
            # Handle subfigure inline reference like "Fig. 1(a) shows..."
            rest_check = re.sub(r"^\([a-zA-Z0-9,\-\s]+\)\s*", "", rest)
            if _EN_INLINE_REST_RE.match(rest) or _EN_INLINE_REST_RE.match(rest_check):
                return None
            # Reject if followed immediately by lowercase continuation without a space/delimiter
            if rest[0].islower() and not rest.startswith("("):
                return None

        kind, label = _canonical_label(prefix, num)
        return kind, label, norm_line

    m_zh = _ZH_CAPTION_RE.match(norm_line)
    if m_zh:
        prefix = m_zh.group("prefix")
        num = m_zh.group("num")
        delim = (m_zh.group("delim") or "").strip()
        rest = (m_zh.group("rest") or "").strip()

        if not delim and rest:
            rest_check = re.sub(r"^[（(][a-zA-Z0-9,\-\s]+[）)]\s*", "", rest)
            if _ZH_INLINE_REST_RE.match(rest) or _ZH_INLINE_REST_RE.match(rest_check):
                return None

        kind, label = _canonical_label(prefix, num)
        return kind, label, norm_line

    return None


def _looks_like_table_data_row(line: str) -> bool:
    s = line.strip()
    if "|" in s or "\t" in s:
        return True
    tokens = s.split()
    if len(tokens) >= 3:
        num_tokens = sum(1 for t in tokens if re.search(r"\d", t))
        if num_tokens >= 2 and num_tokens / len(tokens) >= 0.6:
            return True
    return False


def _join_caption_lines(lines: list[str]) -> str:
    if not lines:
        return ""
    out = lines[0].strip()
    for nxt in lines[1:]:
        piece = nxt.strip()
        if not piece:
            continue
        if out.endswith("-") and len(out) >= 2 and out[-2].isalpha() and piece[0].islower():
            out = out[:-1] + piece
        elif re.search(r"[\u4e00-\u9fff]$", out) and re.match(r"^[\u4e00-\u9fff]", piece):
            out = out + piece
        else:
            out = out + " " + piece
    return re.sub(r"\s+", " ", out).strip()


def extract_captions_from_pages(pages: list[PageChunk]) -> list[CaptionItem]:
    """Extract English and Chinese figure/table captions from PDF page chunks."""
    if not pages:
        return []

    items: list[CaptionItem] = []
    for chunk in pages:
        if not chunk or not chunk.text:
            continue
        raw_lines = chunk.text.splitlines()
        n = len(raw_lines)
        i = 0
        while i < n:
            matched = _match_caption_header(raw_lines[i])
            if matched is None:
                i += 1
                continue

            kind, label, first_line = matched
            buf = [first_line]
            i += 1
            cont_count = 0

            while i < n and cont_count < _MAX_CONT_LINES:
                nxt_raw = raw_lines[i]
                nxt = ascii_dashes(nxt_raw).strip()
                if not nxt:
                    break
                if _match_caption_header(nxt) is not None:
                    break
                if _SECTION_HEADING_RE.match(nxt) or _PAGE_NUMBER_RE.match(nxt):
                    break
                if _BODY_START_RE.match(nxt):
                    break

                current_joined = _join_caption_lines(buf)
                if len(current_joined) + len(nxt) + 1 > _MAX_CAPTION_CHARS:
                    break
                if kind == "table" and _TERMINAL_PUNCT_RE.search(current_joined) and _looks_like_table_data_row(nxt):
                    break

                buf.append(nxt)
                cont_count += 1
                i += 1

            full_text = _join_caption_lines(buf)
            anchor = f"[p.{chunk.page} {label}]"
            items.append(
                CaptionItem(
                    kind=kind,
                    label=label,
                    page=chunk.page,
                    anchor=anchor,
                    text=full_text,
                )
            )
    return items


def format_captions_anchored_text(
    captions: list[CaptionItem],
    *,
    max_chars: int = 4000,
) -> str:
    """Format extracted captions with ``[p.N Fig. X]`` / ``[p.N Table Y]`` anchors within a character budget."""
    if not captions:
        return ""
    budget = int(max_chars)
    if budget <= 0:
        return ""

    blocks: list[str] = []
    used = 0
    for item in captions:
        if not item.text:
            continue
        prefix = f"{item.anchor} "
        sep_len = 1 if blocks else 0
        remaining = budget - used - sep_len
        if remaining <= len(prefix):
            break
        body_budget = remaining - len(prefix)
        if len(item.text) <= body_budget:
            body = item.text
        elif body_budget >= 4:
            body = item.text[: body_budget - 2].rstrip() + " …"
        else:
            break
        block = prefix + body
        blocks.append(block)
        used += sep_len + len(block)

    return "\n".join(blocks)


def _query_terms(query: str) -> list[str]:
    q_norm = ascii_dashes(query or "").strip()
    if not q_norm:
        return []
    en_terms = list(
        dict.fromkeys(
            w for w in plain(q_norm).split() if len(w) >= 2 and w not in STOPWORDS
        )
    )
    cjk_runs = re.findall(r"[\u4e00-\u9fff]{2,}", q_norm)
    cjk_terms: list[str] = []
    for run in cjk_runs:
        if run not in cjk_terms:
            cjk_terms.append(run)
        if len(run) > 2:
            for idx in range(len(run) - 1):
                bg = run[idx : idx + 2]
                if bg not in cjk_terms:
                    cjk_terms.append(bg)
    return en_terms + [t for t in cjk_terms if t not in en_terms]


def locate_relevant_captions(
    captions: list[CaptionItem],
    query: str,
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Rank extracted captions most relevant to a query and return anchored hit dicts."""
    if not captions or top_k <= 0:
        return []

    q_clean = ascii_dashes(str(query or "")).strip()
    if not q_clean:
        return [
            {
                "kind": item.kind,
                "label": item.label,
                "page": item.page,
                "anchor": item.anchor,
                "score": 0.0,
                "text": item.text,
            }
            for item in captions[:top_k]
        ]

    terms = _query_terms(q_clean)
    _, expanded_terms = expand_query_terms(q_clean)
    q_low = plain(q_clean).strip()
    q_raw_low = q_clean.lower()

    scored: list[tuple[float, int, CaptionItem]] = []
    for idx, item in enumerate(captions):
        if not item.text:
            continue
        text_plain = plain(item.text)
        text_low = ascii_dashes(item.text).lower()
        label_low = ascii_dashes(item.label).lower()

        score = 0.0
        if label_low and label_low in q_raw_low:
            score += 5.0
        if len(q_low) >= 4 and (q_low in text_plain or q_raw_low in text_low):
            score += 6.0

        for term in terms:
            t_low = term.lower()
            cnt = text_plain.count(t_low) if t_low.isascii() else text_low.count(t_low)
            if cnt > 0:
                weight = 1.0 if (t_low.isascii() or len(term) >= 3) else 0.6
                score += weight + min(2.0, 0.5 * (cnt - 1))

        for term in expanded_terms:
            t_plain = plain(term)
            cnt = text_plain.count(t_plain) if (t_plain and term.isascii()) else text_low.count(term)
            if cnt > 0:
                score += 0.85 + min(1.8, 0.4 * (cnt - 1))

        if score > 0:
            scored.append((score, idx, item))

    scored.sort(key=lambda entry: (-entry[0], entry[2].page, entry[1]))
    return [
        {
            "kind": item.kind,
            "label": item.label,
            "page": item.page,
            "anchor": item.anchor,
            "score": round(sc, 3),
            "text": item.text,
        }
        for sc, _idx, item in scored[:top_k]
    ]
