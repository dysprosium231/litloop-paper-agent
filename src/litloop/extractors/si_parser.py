"""Multi-format Supporting Information (SI) parser with coordinate anchors."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Iterable
import xml.etree.ElementTree as ET
import zipfile

from ..identifiers import extract_identifiers
from ..log import get_logger
from ..terms.text import STOPWORDS, ascii_dashes, plain
from .pdf_pages import read_pdf_pages

logger = get_logger()

_SUPPORTED_KINDS: dict[str, str] = {
    ".xlsx": "xlsx",
    ".docx": "docx",
    ".pdf": "pdf",
    ".csv": "csv",
    ".tsv": "csv",
}

_SI_SUBDIRS = ("SI", "si", "supplementary", "supplements", "Supplementary", "Supplements")
_SI_NAME_RE = re.compile(
    r"(?:^|[_\-\s])(?:si|supp(?:lement(?:ary|s)?)?|table[_\-\s]?s\d+|fig(?:ure)?[_\-\s]?s\d+|s\d+)(?:$|[_\-\s.])",
    re.I,
)
_NUM_UNIT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|°C|K|MPa|GPa|W/m|nm|μm|um|mm|cm|mg|g|mL|h|min|s|eV|V|mA|Hz)\b",
    re.I,
)
_DOCX_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
_MAX_SI_MEMBER_BYTES = 20 * 1024 * 1024
_MAX_SI_TOTAL_BYTES = 30 * 1024 * 1024
_MAX_XLSX_ZIP_MEMBER_BYTES = 50 * 1024 * 1024
_MAX_XLSX_ZIP_TOTAL_BYTES = 100 * 1024 * 1024
_ZIP_READ_CHUNK_BYTES = 64 * 1024


class _ZipLimitExceededError(ValueError):
    """Raised when a ZIP-based SI file exceeds safe decompressed byte limits."""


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
        raise _ZipLimitExceededError(
            f"内部成员 {member_name} 解压体积超过安全上限（声明 {info.file_size} 字节，上限 {max(0, limit)} 字节）"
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
                raise _ZipLimitExceededError(
                    f"内部成员 {member_name} 实际解压体积超过安全上限（超过 {max(0, limit)} 字节）"
                )
            chunks.append(buf)
    return b"".join(chunks)


def _verify_zip_archive_budget(
    zf: zipfile.ZipFile,
    *,
    max_member_bytes: int,
    max_total_bytes: int,
) -> None:
    """Verify both declared and streamed decompressed sizes across all ZIP members."""
    declared_total = 0
    members = [info for info in zf.infolist() if not info.is_dir()]
    for info in members:
        if info.file_size > max_member_bytes:
            raise _ZipLimitExceededError(
                f"内部成员 {info.filename} 解压体积超过安全上限（声明 {info.file_size} 字节 > {max_member_bytes} 字节）"
            )
        declared_total += info.file_size
        if declared_total > max_total_bytes:
            raise _ZipLimitExceededError(
                f"归档总解压体积超过安全上限（声明合计 {declared_total} 字节 > {max_total_bytes} 字节）"
            )

    actual_total = 0
    for info in members:
        member_read = 0
        with zf.open(info, "r") as fp:
            while True:
                buf = fp.read(_ZIP_READ_CHUNK_BYTES)
                if not buf:
                    break
                n = len(buf)
                member_read += n
                actual_total += n
                if member_read > max_member_bytes:
                    raise _ZipLimitExceededError(
                        f"内部成员 {info.filename} 实际解压体积超过安全上限（超过 {max_member_bytes} 字节）"
                    )
                if actual_total > max_total_bytes:
                    raise _ZipLimitExceededError(
                        f"归档实际总解压体积超过安全上限（超过 {max_total_bytes} 字节）"
                    )


@dataclass(frozen=True)
class SIChunk:
    """Extracted text segment from a Supporting Information file with coordinate anchor."""

    source_file: str
    kind: str
    anchor: str
    text: str
    char_count: int


def _col_letter(col_idx: int) -> str:
    """Convert 1-based column index to Excel column letter (1 -> A, 27 -> AA)."""
    letters: list[str] = []
    n = max(1, int(col_idx))
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(ord("A") + rem))
    return "".join(reversed(letters))


def _cell_str(val: Any) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", str(val)).strip()


def _parse_xlsx(
    path: Path,
    *,
    max_sheets: int,
    max_rows_per_sheet: int,
) -> tuple[list[SIChunk], str | None]:
    try:
        import openpyxl
    except ImportError as exc:
        return [], f"缺少 openpyxl 依赖，无法解析 Excel：{exc}"

    try:
        with zipfile.ZipFile(str(path), "r") as zf:
            _verify_zip_archive_budget(
                zf,
                max_member_bytes=_MAX_XLSX_ZIP_MEMBER_BYTES,
                max_total_bytes=_MAX_XLSX_ZIP_TOTAL_BYTES,
            )
    except _ZipLimitExceededError as exc:
        logger.debug("read_si_file xlsx zip limit %s: %s", path, exc)
        return [], f"XLSX 文件解压体积超过安全上限：{exc}"
    except zipfile.BadZipFile as exc:
        logger.debug("read_si_file xlsx bad zip %s: %s", path, exc)
        return [], f"XLSX 文件损坏或已加密（BadZipFile）：{exc}"
    except Exception as exc:
        logger.debug("read_si_file xlsx zip precheck failed %s: %s", path, exc)
        return [], f"无法读取 XLSX 文件（{type(exc).__name__}）：{exc}"

    wb = None
    try:
        wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
        chunks: list[SIChunk] = []
        sheet_names = list(wb.sheetnames)[: max(1, int(max_sheets))]
        row_limit = max(1, int(max_rows_per_sheet))

        for sheet_name in sheet_names:
            ws = wb[sheet_name]
            lines: list[str] = []
            first_row: int | None = None
            last_row: int = 0
            max_col: int = 0

            for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if r_idx > row_limit:
                    break
                cells = [_cell_str(c) for c in row]
                while cells and not cells[-1]:
                    cells.pop()
                if not any(cells):
                    continue
                if first_row is None:
                    first_row = r_idx
                last_row = r_idx
                max_col = max(max_col, len(cells))
                lines.append(" | ".join(cells))

            if lines and first_row is not None:
                end_col = _col_letter(max(1, max_col))
                anchor = f"[SI:{path.name}!{sheet_name}!A{first_row}:{end_col}{last_row}]"
                text = "\n".join(lines)
                chunks.append(
                    SIChunk(
                        source_file=path.name,
                        kind="xlsx",
                        anchor=anchor,
                        text=text,
                        char_count=len(text),
                    )
                )
        return chunks, None
    except Exception as exc:
        logger.debug("read_si_file xlsx failed for %s: %s", path, exc)
        return [], f"无法解析 XLSX 文件（{type(exc).__name__}）：{exc}"
    finally:
        if wb is not None:
            try:
                wb.close()
            except Exception as exc:
                logger.debug("failed to close workbook %s: %s", path, exc)


def _xml_text(elem: ET.Element) -> str:
    parts = [t.text for t in elem.findall(".//w:t", _DOCX_NS) if t.text]
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _parse_docx(path: Path) -> tuple[list[SIChunk], str | None]:
    try:
        with zipfile.ZipFile(str(path), "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return [], "无效的 DOCX 文件：缺少 word/document.xml"
            raw_xml = _read_zip_member_limited(
                zf,
                "word/document.xml",
                max_bytes=_MAX_SI_MEMBER_BYTES,
                remaining_total=_MAX_SI_TOTAL_BYTES,
            )
    except _ZipLimitExceededError as exc:
        logger.debug("read_si_file docx zip limit %s: %s", path, exc)
        return [], f"DOCX 文件解压体积超过安全上限：{exc}"
    except zipfile.BadZipFile as exc:
        logger.debug("read_si_file docx bad zip %s: %s", path, exc)
        return [], f"DOCX 文件损坏或已加密（BadZipFile）：{exc}"
    except Exception as exc:
        logger.debug("read_si_file docx open failed %s: %s", path, exc)
        return [], f"无法读取 DOCX 文件（{type(exc).__name__}）：{exc}"

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as exc:
        logger.debug("read_si_file docx xml parse failed %s: %s", path, exc)
        return [], f"DOCX XML 解析失败：{exc}"

    body = root.find("w:body", _DOCX_NS)
    if body is None:
        return [], None

    chunks: list[SIChunk] = []
    paragraphs: list[str] = []
    table_idx = 0
    w_p = f"{{{_DOCX_NS['w']}}}p"
    w_tbl = f"{{{_DOCX_NS['w']}}}tbl"

    for child in list(body):
        if child.tag == w_p:
            txt = _xml_text(child)
            if txt:
                paragraphs.append(txt)
        elif child.tag == w_tbl:
            table_idx += 1
            rows: list[str] = []
            for tr in child.findall("./w:tr", _DOCX_NS):
                cells = [_xml_text(tc) for tc in tr.findall("./w:tc", _DOCX_NS)]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                t_text = "\n".join(rows)
                chunks.append(
                    SIChunk(
                        source_file=path.name,
                        kind="docx",
                        anchor=f"[SI:{path.name}!Table {table_idx}]",
                        text=t_text,
                        char_count=len(t_text),
                    )
                )

    if paragraphs:
        p_text = "\n".join(paragraphs)
        chunks.insert(
            0,
            SIChunk(
                source_file=path.name,
                kind="docx",
                anchor=f"[SI:{path.name}!Paragraphs]",
                text=p_text,
                char_count=len(p_text),
            ),
        )
    return chunks, None


def _parse_pdf(path: Path, *, max_pages: int | None) -> tuple[list[SIChunk], str | None]:
    res = read_pdf_pages(path, max_pages=max_pages)
    if res.get("error"):
        return [], str(res["error"])
    chunks: list[SIChunk] = []
    for page_chunk in res.get("pages") or []:
        if not page_chunk.text:
            continue
        chunks.append(
            SIChunk(
                source_file=path.name,
                kind="pdf",
                anchor=f"[SI:{path.name} p.{page_chunk.page}]",
                text=page_chunk.text,
                char_count=page_chunk.char_count,
            )
        )
    return chunks, None


def _parse_csv(path: Path, *, max_rows_per_sheet: int) -> tuple[list[SIChunk], str | None]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        try:
            raw_text = path.read_text(encoding="latin-1")
        except Exception as exc:
            logger.debug("read_si_file csv decode failed %s: %s", path, exc)
            return [], f"无法读取文本表格（{type(exc).__name__}）：{exc}"
    except Exception as exc:
        logger.debug("read_si_file csv open failed %s: %s", path, exc)
        return [], f"无法读取文本表格（{type(exc).__name__}）：{exc}"

    try:
        reader = csv.reader(raw_text.splitlines(), delimiter=delimiter)
        row_limit = max(1, int(max_rows_per_sheet))
        lines: list[str] = []
        first_row: int | None = None
        last_row = 0
        for r_idx, row in enumerate(reader, start=1):
            if r_idx > row_limit:
                break
            cells = [_cell_str(c) for c in row]
            if not any(cells):
                continue
            if first_row is None:
                first_row = r_idx
            last_row = r_idx
            lines.append(" | ".join(cells))
        if not lines or first_row is None:
            return [], None
        text = "\n".join(lines)
        chunk = SIChunk(
            source_file=path.name,
            kind="csv",
            anchor=f"[SI:{path.name}!Rows {first_row}-{last_row}]",
            text=text,
            char_count=len(text),
        )
        return [chunk], None
    except Exception as exc:
        logger.debug("read_si_file csv parse failed %s: %s", path, exc)
        return [], f"CSV/TSV 解析失败（{type(exc).__name__}）：{exc}"


def read_si_file(
    path: str | Path,
    *,
    max_sheets: int = 12,
    max_rows_per_sheet: int = 200,
    max_pages: int | None = None,
) -> dict[str, Any]:
    """Read a single SI file into coordinate-anchored ``SIChunk`` objects."""
    p = Path(path)
    ext = p.suffix.lower()
    kind = _SUPPORTED_KINDS.get(ext, "")

    if not p.is_file():
        return {"chunks": [], "file": str(p), "kind": kind, "error": f"SI 文件不存在：{p}"}
    if not kind:
        return {"chunks": [], "file": str(p), "kind": "", "error": f"不支持的 SI 文件格式：{ext or '(无扩展名)'}"}

    if kind == "xlsx":
        chunks, err = _parse_xlsx(p, max_sheets=max_sheets, max_rows_per_sheet=max_rows_per_sheet)
    elif kind == "docx":
        chunks, err = _parse_docx(p)
    elif kind == "pdf":
        chunks, err = _parse_pdf(p, max_pages=max_pages)
    else:
        chunks, err = _parse_csv(p, max_rows_per_sheet=max_rows_per_sheet)

    return {"chunks": chunks, "file": str(p), "kind": kind, "error": err}


def read_si_files(paths: Iterable[str | Path], **kw: Any) -> dict[str, Any]:
    """Read multiple SI files with per-file error isolation."""
    all_chunks: list[SIChunk] = []
    errors: list[dict[str, str]] = []
    for item in paths:
        res = read_si_file(item, **kw)
        if res.get("error"):
            errors.append({"file": str(item), "error": str(res["error"])})
        else:
            all_chunks.extend(res.get("chunks") or [])
    return {"chunks": all_chunks, "errors": errors}


def format_si_anchored_text(chunks: list[SIChunk], *, max_chars: int = 12000) -> str:
    """Format SI chunks with coordinate anchors within a character budget."""
    budget = max(200, int(max_chars or 12000))
    blocks: list[str] = []
    used = 0
    for chunk in chunks:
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


def locate_si_evidence(
    chunks: list[SIChunk],
    query: str,
    *,
    top_k: int = 5,
    snippet_chars: int = 240,
) -> list[dict[str, Any]]:
    """Rank SI chunks most relevant to a query using ``litloop.terms.text`` rules."""
    if not chunks or top_k <= 0:
        return []
    q_clean = str(query or "").strip()
    if not q_clean:
        non_empty = [c for c in chunks if c.text][:top_k]
        return [
            {
                "source_file": c.source_file,
                "kind": c.kind,
                "anchor": c.anchor,
                "score": 0.0,
                "snippet": _best_snippet(c.text, [], width=snippet_chars),
                "text": c.text,
            }
            for c in non_empty
        ]

    en_terms = list(dict.fromkeys(w for w in plain(q_clean).split() if len(w) >= 2 and w not in STOPWORDS))
    cjk_terms = list(dict.fromkeys(re.findall(r"[\u4e00-\u9fff]{2,}", q_clean)))
    terms = en_terms + [t for t in cjk_terms if t not in en_terms]
    q_low = q_clean.lower()

    scored: list[tuple[float, int, SIChunk]] = []
    for idx, chunk in enumerate(chunks):
        if not chunk.text:
            continue
        low = chunk.text.lower()
        norm_low = plain(chunk.text)
        score = 0.0
        if len(q_low) >= 4 and (q_low in low or plain(q_clean) in norm_low):
            score += 6.0
        matched_terms = 0
        for term in terms:
            t_low = term.lower()
            cnt = max(low.count(t_low), norm_low.count(t_low))
            if cnt > 0:
                matched_terms += 1
                score += 1.0 + min(3.0, 0.5 * (cnt - 1))
        if matched_terms > 0 and _NUM_UNIT_RE.search(chunk.text):
            score += 0.25
        if score > 0:
            scored.append((score, idx, chunk))

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        {
            "source_file": c.source_file,
            "kind": c.kind,
            "anchor": c.anchor,
            "score": round(sc, 3),
            "snippet": _best_snippet(c.text, terms or [q_low], width=snippet_chars),
            "text": c.text,
        }
        for sc, _, c in scored[:top_k]
    ]


def _doi_tokens(stem: str) -> set[str]:
    """Extract normalized DOI fragments from a filename stem (handles ``_``-encoded DOIs)."""
    normalized = ascii_dashes(stem).replace("_", "/")
    dois, _ = extract_identifiers(normalized)
    tokens: set[str] = set()
    for d in dois:
        tokens.add(d)
        if "/" in d:
            prefix, suffix = d.split("/", 1)
            first_seg = suffix.split("/", 1)[0]
            if len(first_seg) >= 5:
                tokens.add(f"{prefix}/{first_seg}")
                tokens.add(first_seg)
            if len(suffix) >= 5:
                tokens.add(suffix)
    return tokens


def discover_si_files(pdf_path: str | Path) -> list[Path]:
    """Discover SI files associated with a main paper PDF in the same folder or SI subdirs."""
    main_path = Path(pdf_path)
    parent = main_path.parent
    if not parent.is_dir():
        return []

    try:
        main_resolved = main_path.resolve()
    except OSError:
        main_resolved = main_path

    main_stem = main_path.stem
    main_stem_low = main_stem.lower()
    lead_prefix = main_stem_low.split("_", 1)[0] if "_" in main_stem_low else main_stem_low
    main_dois = _doi_tokens(main_stem)

    scan_dirs: list[tuple[Path, bool]] = [(parent, False)]
    seen_dirs: set[Path] = {parent.resolve()}
    for sub_name in _SI_SUBDIRS:
        sub = parent / sub_name
        if sub.is_dir():
            sub_res = sub.resolve()
            if sub_res not in seen_dirs:
                seen_dirs.add(sub_res)
                scan_dirs.append((sub, True))

    found: list[Path] = []
    seen_files: set[Path] = set()

    for directory, is_si_subdir in scan_dirs:
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name.lower())
        except OSError as exc:
            logger.debug("discover_si_files cannot list %s: %s", directory, exc)
            continue

        for cand in entries:
            if not cand.is_file():
                continue
            if cand.suffix.lower() not in _SUPPORTED_KINDS:
                continue
            try:
                cand_res = cand.resolve()
            except OSError:
                cand_res = cand
            if cand_res == main_resolved or cand_res in seen_files:
                continue

            cand_stem_low = cand.stem.lower()
            stem_match = (
                cand_stem_low.startswith(main_stem_low + "_")
                or cand_stem_low.startswith(main_stem_low + "-")
                or cand_stem_low.startswith(main_stem_low + " ")
                or (is_si_subdir and cand_stem_low == main_stem_low)
            )
            lead_match = (
                len(lead_prefix) >= 4
                and (
                    cand_stem_low.startswith(lead_prefix + "_")
                    or cand_stem_low.startswith(lead_prefix + "-")
                    or cand_stem_low.startswith(lead_prefix + " ")
                )
                and bool(_SI_NAME_RE.search(cand.name))
            )
            doi_match = bool(main_dois and (main_dois & _doi_tokens(cand.stem)))
            subdir_si_match = is_si_subdir and bool(_SI_NAME_RE.search(cand.name))

            if stem_match or lead_match or doi_match or subdir_si_match:
                seen_files.add(cand_res)
                found.append(cand)

    return found
