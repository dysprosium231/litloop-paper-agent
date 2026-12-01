"""Structured 6-column literature synthesis protocol, validation, batch runner, and Markdown/CSV export."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import io
import json
import re
import threading
from typing import Any, Callable

from ..log import get_logger
from .pdf_pages import format_anchored_text, read_pdf_pages

logger = get_logger()

SYNTHESIS_COLUMNS: tuple[str, ...] = (
    "文献（作者年份）",
    "材料体系",
    "制备或表征方法",
    "关键性能数字（带单位）",
    "出处（页码或章节）",
    "备注",
)

CORE_DATA_COLUMNS: tuple[str, ...] = (
    "材料体系",
    "制备或表征方法",
    "关键性能数字（带单位）",
    "出处（页码或章节）",
)

MISSING_VALUE = "文中未见"
IRRELEVANT_MARK = "与本课题无关"

_THINK_CLOSED_RE = re.compile(r"<think\b[^>]*>.*?</think>", re.IGNORECASE | re.DOTALL)
_THINK_UNCLOSED_RE = re.compile(r"<think\b[^>]*>.*\Z", re.IGNORECASE | re.DOTALL)
_JSON_OBJ_RE = re.compile(r"\{.*\}", re.DOTALL)
_PAGE_REF_RE = re.compile(r"(?:\[p\.\s*|\bp\.\s*)(\d{1,4})\s*\]?|第\s*(\d{1,4})\s*页", re.IGNORECASE)
_EMPTY_MARKERS = frozenset({"", "none", "null", "n/a", "na", "-", "—", "无", "未知", "未提及", "not mentioned", "unknown"})

_SYSTEM_PROMPT = (
    "你是严谨的科研文献信息抽取助手。只根据给定的带页码锚点 [p.N] 的论文全文抽取结构化对比表行，严禁猜测或编造任何数值、材料或结论。\n"
    "规则：\n"
    "1. 任何字段在文中找不到明确依据时，必须原样填写「文中未见」，不要推算或补充背景知识。\n"
    "2. 关键性能数字必须保留原文单位，并在「出处（页码或章节）」中标明对应的 [p.N] 页码或章节。\n"
    "3. 若该论文与研究课题明显无关，将 relevant 设为 false，并在「备注」开头写明「与本课题无关」。\n"
    "4. 只输出一个合法 JSON 对象，不要输出额外解释或 markdown 代码块，键名固定为：\n"
    '{"relevant": true, "材料体系": "...", "制备或表征方法": "...", "关键性能数字（带单位）": "...", "出处（页码或章节）": "...", "备注": "..."}'
)


def _strip_thinking_and_fence(text: str) -> str:
    s = str(text or "")
    s = _THINK_CLOSED_RE.sub("", s)
    s = _THINK_UNCLOSED_RE.sub("", s).strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            return "\n".join(lines[1:-1]).strip()
    return s


def _norm_cell(value: Any, *, default: str = MISSING_VALUE) -> str:
    if value is None:
        return default
    if isinstance(value, list):
        parts = [str(x).strip() for x in value if str(x).strip()]
        text = "；".join(parts)
    else:
        text = str(value).strip()
    text = re.sub(r"\s+", " ", text).strip()
    if text.lower() in _EMPTY_MARKERS:
        return default
    return text


def extract_page_numbers(text: str) -> list[int]:
    """Extract sorted unique 1-indexed page numbers referenced via ``[p.N]``, ``p.N`` or ``第N页``."""
    found: set[int] = set()
    for m in _PAGE_REF_RE.finditer(str(text or "")):
        raw_n = m.group(1) or m.group(2)
        if not raw_n:
            continue
        try:
            n = int(raw_n)
        except ValueError:
            continue
        if n > 0:
            found.add(n)
    return sorted(found)


def format_paper_label(paper: dict[str, Any]) -> str:
    """Format ``Author YYYY`` label from paper metadata."""
    explicit = str(paper.get("label") or "").strip()
    if explicit:
        return explicit
    authors = paper.get("authors") or []
    first_author = ""
    if isinstance(authors, list) and authors:
        raw_first = authors[0]
        if isinstance(raw_first, dict):
            first_author = str(raw_first.get("family") or raw_first.get("name") or "").strip()
        else:
            first_author = str(raw_first or "").strip()
        if " " in first_author and "," not in first_author:
            first_author = first_author.split()[-1]
        elif "," in first_author:
            first_author = first_author.split(",", 1)[0].strip()
    elif isinstance(authors, str) and authors.strip():
        first_author = authors.strip().split(",")[0].split()[-1]
    year = str(paper.get("year") or "").strip()
    if first_author and year:
        return f"{first_author} {year}"
    if first_author:
        return first_author
    title = str(paper.get("title") or "").strip()
    if title:
        return title[:40] + ("…" if len(title) > 40 else "")
    return str(paper.get("doi") or "未知文献").strip()


def build_extraction_prompt(
    question: str,
    paper_label: str,
    anchored_text: str,
    *,
    criteria: list[str] | None = None,
) -> tuple[str, str]:
    """Build ``(system_prompt, user_prompt)`` for single-paper 6-column extraction."""
    parts = [f"研究课题：{question}"]
    if criteria:
        clean_c = [str(c).strip() for c in criteria if str(c).strip()]
        if clean_c:
            parts.append("课题标准：\n" + "\n".join(f"- {c}" for c in clean_c))
    parts.append(f"待抽取文献：{paper_label}")
    parts.append(f"全文内容（含 [p.N] 页码锚点）：\n\n{anchored_text}")
    return _SYSTEM_PROMPT, "\n\n".join(parts)


def parse_extraction_row(
    raw_text: str,
    *,
    paper_label: str,
    doi: str = "",
    pdf_path: str = "",
) -> dict[str, Any]:
    """Parse and validate model JSON output into a strict 6-column synthesis row."""
    cleaned = _strip_thinking_and_fence(raw_text)
    parsed: Any = None
    try:
        parsed = json.loads(cleaned)
    except ValueError:
        m = _JSON_OBJ_RE.search(cleaned)
        if m:
            try:
                parsed = json.loads(m.group(0))
            except ValueError:
                parsed = None
    if not isinstance(parsed, dict):
        raise ValueError("模型输出不是合法的 JSON 对象")

    relevant_raw = parsed.get("relevant", True)
    if isinstance(relevant_raw, bool):
        relevant = relevant_raw
    elif isinstance(relevant_raw, str):
        relevant = relevant_raw.strip().lower() not in ("false", "0", "no", "否", "不相关", IRRELEVANT_MARK)
    else:
        relevant = bool(relevant_raw)

    cells: dict[str, str] = {
        "文献（作者年份）": paper_label.strip() or MISSING_VALUE,
        "材料体系": _norm_cell(parsed.get("材料体系") or parsed.get("material_system")),
        "制备或表征方法": _norm_cell(parsed.get("制备或表征方法") or parsed.get("method")),
        "关键性能数字（带单位）": _norm_cell(parsed.get("关键性能数字（带单位）") or parsed.get("metrics")),
        "出处（页码或章节）": _norm_cell(parsed.get("出处（页码或章节）") or parsed.get("source_location")),
        "备注": _norm_cell(parsed.get("备注") or parsed.get("notes"), default=""),
    }

    if IRRELEVANT_MARK in cells["备注"]:
        relevant = False
    if not relevant:
        if not cells["备注"]:
            cells["备注"] = IRRELEVANT_MARK
        elif IRRELEVANT_MARK not in cells["备注"]:
            cells["备注"] = f"{IRRELEVANT_MARK}；{cells['备注']}"
    elif not cells["备注"]:
        cells["备注"] = MISSING_VALUE

    cited_pages = extract_page_numbers(
        cells["出处（页码或章节）"] + " " + cells["关键性能数字（带单位）"] + " " + cells["备注"]
    )
    filled_count = sum(1 for col in CORE_DATA_COLUMNS if cells[col] != MISSING_VALUE)
    return {
        "doi": str(doi or "").strip(),
        "pdf_path": str(pdf_path or "").strip(),
        "relevant": relevant,
        "cited_pages": cited_pages,
        "filled_count": filled_count,
        "cells": cells,
    }


def synthesize_papers(
    question: str,
    papers: list[dict[str, Any]],
    *,
    extractor_fn: Callable[[str, str], str],
    criteria: list[str] | None = None,
    max_workers: int = 3,
    max_chars_per_paper: int = 24000,
    max_pages_per_paper: int | None = None,
    stop_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Run batch PDF extraction with per-paper failure isolation; never aborts the whole batch."""
    total = len(papers)
    rows_by_idx: dict[int, dict[str, Any]] = {}
    failures_by_idx: dict[int, dict[str, Any]] = {}
    cancelled = bool(stop_event and stop_event.is_set())

    def _one(idx: int, paper: dict[str, Any]) -> tuple[int, dict[str, Any] | None, dict[str, Any] | None]:
        label = format_paper_label(paper)
        doi = str(paper.get("doi") or "").strip()
        pdf_path = str(paper.get("pdf_path") or paper.get("file") or "").strip()
        if stop_event and stop_event.is_set():
            return idx, None, {"label": label, "doi": doi, "pdf_path": pdf_path, "error": "已取消"}

        anchored_text = str(paper.get("anchored_text") or "").strip()
        if not anchored_text:
            if not pdf_path:
                return idx, None, {"label": label, "doi": doi, "pdf_path": "", "error": "缺少 PDF 文件路径"}
            read_res = read_pdf_pages(pdf_path, max_pages=max_pages_per_paper)
            if read_res["error"]:
                return idx, None, {"label": label, "doi": doi, "pdf_path": pdf_path, "error": read_res["error"]}
            anchored_text = format_anchored_text(read_res["pages"], max_chars=max_chars_per_paper)
            if not anchored_text:
                return idx, None, {"label": label, "doi": doi, "pdf_path": pdf_path, "error": "PDF 无可提取文本（可能为纯扫描件）"}

        system_prompt, user_prompt = build_extraction_prompt(
            question, label, anchored_text, criteria=criteria
        )
        try:
            raw = extractor_fn(system_prompt, user_prompt)
            row = parse_extraction_row(raw, paper_label=label, doi=doi, pdf_path=pdf_path)
            return idx, row, None
        except Exception as exc:
            logger.debug("synthesis extraction failed for %s: %s", label, exc)
            return idx, None, {"label": label, "doi": doi, "pdf_path": pdf_path, "error": str(exc)}

    if papers and not cancelled:
        workers = max(1, min(int(max_workers or 1), len(papers)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_one, idx, paper) for idx, paper in enumerate(papers)]
            for fut in as_completed(futs):
                idx, row, err = fut.result()
                if row is not None:
                    rows_by_idx[idx] = row
                elif err is not None:
                    failures_by_idx[idx] = err

    if stop_event and stop_event.is_set():
        cancelled = True

    rows = [rows_by_idx[i] for i in sorted(rows_by_idx)]
    failures = [failures_by_idx[i] for i in sorted(failures_by_idx)]
    irrelevant_count = sum(1 for r in rows if not r.get("relevant", True))
    return {
        "question": question,
        "columns": list(SYNTHESIS_COLUMNS),
        "rows": rows,
        "failures": failures,
        "cancelled": cancelled,
        "stats": {
            "total": total,
            "succeeded": len(rows),
            "failed": len(failures),
            "irrelevant": irrelevant_count,
        },
    }


def _escape_md_cell(text: str) -> str:
    return str(text or "").replace("|", "\\|").replace("\r\n", " ").replace("\n", " ").strip()


def to_markdown(result: dict[str, Any]) -> str:
    """Export synthesis result to a Markdown comparison table (with failed PDF list if any)."""
    cols = list(result.get("columns") or SYNTHESIS_COLUMNS)
    lines = [
        "| " + " | ".join(_escape_md_cell(c) for c in cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for row in result.get("rows") or []:
        cells = row.get("cells") or {}
        lines.append("| " + " | ".join(_escape_md_cell(cells.get(c, MISSING_VALUE)) for c in cols) + " |")

    failures = result.get("failures") or []
    if failures:
        lines.append("")
        lines.append("### 未能抽取的文献")
        for f in failures:
            label = f.get("label") or f.get("doi") or "未知文献"
            lines.append(f"- {label}：{f.get('error') or '未知错误'}")
    return "\n".join(lines) + "\n"


def to_csv(result: dict[str, Any], *, include_meta: bool = False) -> str:
    """Export synthesis result to UTF-8 CSV (LF line endings)."""
    cols = list(result.get("columns") or SYNTHESIS_COLUMNS)
    header = cols + (["DOI", "PDF"] if include_meta else [])
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for row in result.get("rows") or []:
        cells = row.get("cells") or {}
        vals = [cells.get(c, MISSING_VALUE) for c in cols]
        if include_meta:
            vals.extend([row.get("doi", ""), row.get("pdf_path", "")])
        writer.writerow(vals)
    return buf.getvalue()
