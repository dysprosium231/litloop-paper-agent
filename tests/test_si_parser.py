"""Offline unit tests for src/litloop/extractors/si_parser.py."""

from __future__ import annotations

from pathlib import Path
import zipfile

import openpyxl
import pymupdf

from litloop.extractors.si_parser import (
    SIChunk,
    discover_si_files,
    format_si_anchored_text,
    locate_si_evidence,
    read_si_file,
    read_si_files,
)


def _make_xlsx(path: Path) -> Path:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Sheet1"
    ws1.append(["Sample", "Flexural Strength (MPa)", "Porosity (%)"])
    ws1.append(["SiOC-1", 320, 4.2])
    ws1.append(["SiOC-2", 485, 1.8])

    ws2 = wb.create_sheet("Thermal")
    ws2.append(["Sample", "Conductivity (W/m·K)"])
    ws2.append(["SiOC-2", 3.6])
    wb.save(str(path))
    wb.close()
    return path


def _make_docx(path: Path) -> Path:
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        "<w:p><w:r><w:t>Supporting Note S1: Pyrolysis was conducted at 1400 °C in argon.</w:t></w:r></w:p>"
        "<w:tbl>"
        "<w:tr><w:tc><w:p><w:r><w:t>Specimen</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>Density (g/cm3)</w:t></w:r></w:p></w:tc></w:tr>"
        "<w:tr><w:tc><w:p><w:r><w:t>SiBCN-1400</w:t></w:r></w:p></w:tc>"
        "<w:tc><w:p><w:r><w:t>2.35</w:t></w:r></w:p></w:tc></w:tr>"
        "</w:tbl>"
        "</w:body></w:document>"
    )
    with zipfile.ZipFile(str(path), "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
    return path


def _make_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def test_read_si_xlsx_multi_sheet_anchors(tmp_path: Path) -> None:
    xlsx = _make_xlsx(tmp_path / "Table_S1.xlsx")
    res = read_si_file(xlsx)
    assert res["error"] is None
    assert res["kind"] == "xlsx"
    chunks = res["chunks"]
    assert len(chunks) == 2
    assert chunks[0].anchor == "[SI:Table_S1.xlsx!Sheet1!A1:C3]"
    assert "485" in chunks[0].text
    assert chunks[1].anchor == "[SI:Table_S1.xlsx!Thermal!A1:B2]"
    assert "3.6" in chunks[1].text

    limited = read_si_file(xlsx, max_sheets=1, max_rows_per_sheet=2)
    assert len(limited["chunks"]) == 1
    assert limited["chunks"][0].anchor == "[SI:Table_S1.xlsx!Sheet1!A1:C2]"


def test_read_si_docx_paragraphs_and_table(tmp_path: Path) -> None:
    docx = _make_docx(tmp_path / "SI.docx")
    res = read_si_file(docx)
    assert res["error"] is None
    assert res["kind"] == "docx"
    anchors = [c.anchor for c in res["chunks"]]
    assert "[SI:SI.docx!Paragraphs]" in anchors
    assert "[SI:SI.docx!Table 1]" in anchors
    assert any("1400" in c.text for c in res["chunks"])
    assert any("SiBCN-1400" in c.text for c in res["chunks"])


def test_read_si_pdf_and_csv_tsv(tmp_path: Path) -> None:
    pdf = _make_pdf(
        tmp_path / "SI.pdf",
        ["Supplementary Figure S1: XRD pattern at 1200 C.", "Supplementary Table S2: Fracture toughness 6.2 MPa."],
    )
    res_pdf = read_si_file(pdf)
    assert res_pdf["error"] is None
    assert res_pdf["kind"] == "pdf"
    assert [c.anchor for c in res_pdf["chunks"]] == ["[SI:SI.pdf p.1]", "[SI:SI.pdf p.2]"]

    res_pdf_1 = read_si_file(pdf, max_pages=1)
    assert len(res_pdf_1["chunks"]) == 1

    csv_file = tmp_path / "data.csv"
    csv_file.write_text("id,modulus_gpa\nA1,210\nA2,245\n", encoding="utf-8", newline="\n")
    res_csv = read_si_file(csv_file)
    assert res_csv["error"] is None
    assert res_csv["kind"] == "csv"
    assert res_csv["chunks"][0].anchor == "[SI:data.csv!Rows 1-3]"
    assert "245" in res_csv["chunks"][0].text

    tsv_file = tmp_path / "metrics.tsv"
    tsv_file.write_text("id\tefficiency\nB1\t23.4%\n", encoding="utf-8", newline="\n")
    res_tsv = read_si_file(tsv_file)
    assert res_tsv["error"] is None
    assert res_tsv["kind"] == "csv"
    assert res_tsv["chunks"][0].anchor == "[SI:metrics.tsv!Rows 1-2]"
    assert "23.4%" in res_tsv["chunks"][0].text


def test_read_si_errors_and_batch_isolation(tmp_path: Path) -> None:
    missing = read_si_file(tmp_path / "missing.xlsx")
    assert missing["chunks"] == []
    assert missing["error"]

    unsupported = tmp_path / "raw.bin"
    unsupported.write_bytes(b"\x00\x01\x02")
    res_unsup = read_si_file(unsupported)
    assert res_unsup["error"]

    corrupt_docx = tmp_path / "broken.docx"
    corrupt_docx.write_bytes(b"not-a-zip-archive")
    res_docx = read_si_file(corrupt_docx)
    assert res_docx["error"]

    corrupt_xlsx = tmp_path / "broken.xlsx"
    corrupt_xlsx.write_bytes(b"corrupt-xlsx")
    res_xlsx = read_si_file(corrupt_xlsx)
    assert res_xlsx["error"]

    good_csv = tmp_path / "good.csv"
    good_csv.write_text("k,v\nx,42\n", encoding="utf-8", newline="\n")

    batch = read_si_files([good_csv, corrupt_docx, tmp_path / "missing.pdf"])
    assert len(batch["chunks"]) == 1
    assert len(batch["errors"]) == 2


def test_format_budget_and_locate_si_evidence() -> None:
    c1 = SIChunk("Table_S1.xlsx", "xlsx", "[SI:Table_S1.xlsx!Sheet1!A1:C3]", "Sample SiOC-2 flexural strength 485 MPa", 39)
    c2 = SIChunk("SI.docx", "docx", "[SI:SI.docx!Paragraphs]", "Background notes about sample naming conventions. " * 20, 1000)
    c3 = SIChunk("SI.pdf", "pdf", "[SI:SI.pdf p.2]", "Fracture toughness reached 6.2 MPa m1/2 after annealing.", 56)

    formatted = format_si_anchored_text([c1, c2, c3], max_chars=260)
    assert "[SI:Table_S1.xlsx!Sheet1!A1:C3]" in formatted
    assert len(formatted) <= 270

    hits = locate_si_evidence([c1, c2, c3], "flexural strength MPa", top_k=2)
    assert len(hits) >= 1
    assert hits[0]["anchor"] == "[SI:Table_S1.xlsx!Sheet1!A1:C3]"
    assert hits[0]["score"] > 0
    assert "485" in hits[0]["snippet"]


def test_discover_si_files(tmp_path: Path) -> None:
    main_pdf = _make_pdf(tmp_path / "Smith2024_ceramic_10.1000_xyz999.pdf", ["Main manuscript"])
    other_pdf = _make_pdf(tmp_path / "Jones2022_other.pdf", ["Unrelated paper"])
    si_same_dir_1 = _make_pdf(tmp_path / "Smith2024_si.pdf", ["SI text"])
    si_same_dir_2 = _make_xlsx(tmp_path / "Smith2024_Table_S1.xlsx")
    si_doi_match = tmp_path / "10.1000_xyz999_data.csv"
    si_doi_match.write_text("a,b\n1,2\n", encoding="utf-8", newline="\n")

    si_dir = tmp_path / "SI"
    si_dir.mkdir()
    si_sub = si_dir / "Table_S2.csv"
    si_sub.write_text("c,d\n3,4\n", encoding="utf-8", newline="\n")

    discovered = discover_si_files(main_pdf)
    names = {p.name for p in discovered}

    assert main_pdf.name not in names
    assert other_pdf.name not in names
    assert si_same_dir_1.name in names
    assert si_same_dir_2.name in names
    assert si_doi_match.name in names
    assert si_sub.name in names
