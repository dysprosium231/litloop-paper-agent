"""Offline security boundary tests for DOCX / XLSX Zip Bomb and decompressed-size guards."""

from __future__ import annotations

import io
from pathlib import Path
import zipfile

import openpyxl
import pytest

from litloop.citations import checker
from litloop.extractors import si_parser

_W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _build_docx_zip(
    doc_text: str,
    *,
    footnote_text: str | None = None,
    extra_media_bytes: bytes | None = None,
) -> bytes:
    buf = io.BytesIO()
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f"<w:document {_W_NS}><w:body><w:p><w:r><w:t>{doc_text}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
        if footnote_text is not None:
            fn_xml = (
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<w:footnotes {_W_NS}><w:footnote w:id="1"><w:p><w:r><w:t>{footnote_text}</w:t></w:r></w:p></w:footnote></w:footnotes>'
            )
            zf.writestr("word/footnotes.xml", fn_xml.encode("utf-8"))
        if extra_media_bytes is not None:
            zf.writestr("word/media/image1.bin", extra_media_bytes)
    return buf.getvalue()


def test_checker_rejects_oversized_docx_member(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checker, "_MAX_DOCX_MEMBER_BYTES", 512)
    monkeypatch.setattr(checker, "_MAX_DOCX_TOTAL_BYTES", 4096)

    oversized = _build_docx_zip("A" * 2000)
    with pytest.raises(ValueError, match="安全上限"):
        checker.extract_docx_manuscript(oversized)


def test_checker_rejects_docx_total_budget_across_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checker, "_MAX_DOCX_MEMBER_BYTES", 1200)
    monkeypatch.setattr(checker, "_MAX_DOCX_TOTAL_BYTES", 1500)

    # Both XML members fit under 1200 bytes individually, but combined exceed 1500 bytes.
    combined = _build_docx_zip("B" * 800, footnote_text="C" * 800)
    with pytest.raises(ValueError, match="安全上限"):
        checker.extract_docx_manuscript(combined)


def test_checker_read_zip_member_limited_blocks_spoofed_header(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checker, "_ZIP_READ_CHUNK_BYTES", 128)
    raw = _build_docx_zip("D" * 2048)

    # 1) Real ZipFile with mutated central-directory file_size -> rejected by BadZipFile/ValueError
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        zf.getinfo("word/document.xml").file_size = 16
        with pytest.raises((ValueError, zipfile.BadZipFile)):
            checker._read_zip_member_limited(
                zf,
                "word/document.xml",
                max_bytes=512,
                remaining_total=1024,
            )

    # 2) Streaming data-descriptor spoof where zf.open yields more bytes than declared file_size
    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        zf.getinfo("word/document.xml").file_size = 16
        monkeypatch.setattr(zf, "open", lambda *_a, **_kw: io.BytesIO(b"D" * 4096))
        with pytest.raises(ValueError, match="实际解压体积超过安全上限"):
            checker._read_zip_member_limited(
                zf,
                "word/document.xml",
                max_bytes=512,
                remaining_total=1024,
            )


def test_si_parser_rejects_oversized_docx_and_xlsx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Oversized DOCX XML member
    monkeypatch.setattr(si_parser, "_MAX_SI_MEMBER_BYTES", 512)
    monkeypatch.setattr(si_parser, "_MAX_SI_TOTAL_BYTES", 2048)

    docx_path = tmp_path / "Table_S1.docx"
    docx_path.write_bytes(_build_docx_zip("X" * 2000))
    res_docx = si_parser.read_si_file(docx_path)
    assert res_docx["chunks"] == []
    assert res_docx["error"] is not None
    assert "安全上限" in res_docx["error"]

    # 2. Oversized XLSX single member & total archive budget
    xlsx_path = tmp_path / "Data_S1.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "S1"
    for r in range(1, 60):
        ws.append([f"Sample-{r}", "SiOC-" * 30, r * 10])
    wb.save(str(xlsx_path))
    wb.close()

    monkeypatch.setattr(si_parser, "_MAX_XLSX_ZIP_MEMBER_BYTES", 400)
    res_xlsx_member = si_parser.read_si_file(xlsx_path)
    assert res_xlsx_member["chunks"] == []
    assert res_xlsx_member["error"] is not None
    assert "安全上限" in res_xlsx_member["error"]

    monkeypatch.setattr(si_parser, "_MAX_XLSX_ZIP_MEMBER_BYTES", 10 * 1024 * 1024)
    monkeypatch.setattr(si_parser, "_MAX_XLSX_ZIP_TOTAL_BYTES", 800)
    res_xlsx_total = si_parser.read_si_file(xlsx_path)
    assert res_xlsx_total["chunks"] == []
    assert res_xlsx_total["error"] is not None
    assert "安全上限" in res_xlsx_total["error"]

    # 3. Spoofed ZipInfo.file_size with unbounded stream still caught by streaming budget check
    with zipfile.ZipFile(str(xlsx_path), "r") as zf:
        for info in zf.infolist():
            info.file_size = 1
        monkeypatch.setattr(zf, "open", lambda *_a, **_kw: io.BytesIO(b"S" * 1024))
        with pytest.raises(si_parser._ZipLimitExceededError, match="实际"):
            si_parser._verify_zip_archive_budget(
                zf,
                max_member_bytes=10 * 1024 * 1024,
                max_total_bytes=500,
            )


def test_normal_docx_and_xlsx_still_parse_within_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Even if a DOCX has large untouched media in word/media/, small word/document.xml still succeeds
    monkeypatch.setattr(si_parser, "_MAX_SI_MEMBER_BYTES", 4096)
    monkeypatch.setattr(si_parser, "_MAX_SI_TOTAL_BYTES", 4096)

    docx_path = tmp_path / "Normal_SI.docx"
    docx_path.write_bytes(
        _build_docx_zip(
            "Thermal conductivity reached 0.029 W/mK [1].",
            extra_media_bytes=b"\x89PNG" * 4000,
        )
    )

    extracted = checker.extract_docx_manuscript(docx_path)
    assert "0.029 W/mK [1]" in extracted

    si_docx = si_parser.read_si_file(docx_path)
    assert si_docx["error"] is None
    assert len(si_docx["chunks"]) == 1
    assert "0.029 W/mK" in si_docx["chunks"][0].text

    xlsx_path = tmp_path / "Normal_SI.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Metrics"
    ws.append(["Material", "Strength (MPa)"])
    ws.append(["SiOC-2", "485"])
    wb.save(str(xlsx_path))
    wb.close()

    si_xlsx = si_parser.read_si_file(xlsx_path)
    assert si_xlsx["error"] is None
    assert len(si_xlsx["chunks"]) == 1
    assert "485" in si_xlsx["chunks"][0].text
