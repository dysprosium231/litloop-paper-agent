"""Tests for lightweight offline post-download PDF verification and pipeline hooks."""

from __future__ import annotations

import builtins
import os
from pathlib import Path

import pymupdf
import pytest

from litloop.download import pipeline
from litloop.download.verify import verify_pdf


def _make_pdf(
    path: Path,
    pages_text: list[str],
    *,
    pad_bytes: int = 0,
) -> Path:
    """Create a synthetic PDF using PyMuPDF."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    if pad_bytes and len(doc.tobytes()) < pad_bytes:
        blob = os.urandom(pad_bytes)
        xref = doc.get_new_xref()
        doc.update_object(xref, f"<< /Type /EmbeddedFile /Length {len(blob)} >>")
        doc.update_stream(xref, blob, compress=False)
    path.write_bytes(doc.tobytes())
    return path


def test_verify_pdf_valid_matching_title(tmp_path: Path):
    title = "Polymer-Derived Silicon Carbide Ceramics for High-Temperature Sensors"
    pdf = _make_pdf(
        tmp_path / "good.pdf",
        [
            f"{title}\nAbstract: We investigate polymer derived silicon carbide ceramics for high temperature sensors.",
            "Section 2. Experimental methods and thermal stability measurements.",
        ],
        pad_bytes=2000,
    )
    res = verify_pdf(pdf, title=title)
    assert res["verified"] is True
    assert res["warning"] == ""
    assert res["page_count"] == 2
    assert res["title_overlap"] is not None and res["title_overlap"] >= 0.8
    assert res["retracted_signal"] is False
    assert res["reason"] == "ok"


def test_verify_pdf_title_mismatch_flags_warning(tmp_path: Path):
    pdf = _make_pdf(
        tmp_path / "wrong.pdf",
        [
            "Quantum Entanglement in Superconducting Circuits\nAbstract: Decoherence measurements in qubits.",
            "Section 2. Cryogenic setup and microwave resonator design.",
        ],
        pad_bytes=2000,
    )
    res = verify_pdf(
        pdf,
        title="Polymer-Derived Silicon Carbide Ceramics for High-Temperature Sensors",
    )
    assert res["verified"] is False
    assert res["retracted_signal"] is False
    assert res["page_count"] == 2
    assert res["title_overlap"] is not None and res["title_overlap"] < 0.5
    assert res["reason"] == "title_mismatch"
    assert "title overlap" in res["warning"].lower()
    assert pdf.is_file()  # non-destructive


@pytest.mark.parametrize(
    "watermark",
    [
        "RETRACTED",
        "WITHDRAWN",
        "Retraction Notice: This article has been removed.",
        "ARTICLE RETRACTED\nSee editorial statement.",
    ],
)
def test_verify_pdf_detects_retraction_watermarks(tmp_path: Path, watermark: str):
    title = "Catalytic Reduction of Carbon Dioxide Over Copper Catalysts"
    pdf = _make_pdf(
        tmp_path / "retracted.pdf",
        [
            f"{watermark}\n{title}\nAbstract: Experimental results.",
            "Section 2. Characterization details.",
        ],
        pad_bytes=2000,
    )
    res = verify_pdf(pdf, title=title)
    assert res["verified"] is False
    assert res["retracted_signal"] is True
    assert res["reason"] == "retracted"
    assert "retraction" in res["warning"].lower() or "withdrawal" in res["warning"].lower()


def test_verify_pdf_ignores_lowercase_withdrawn_in_prose(tmp_path: Path):
    title = "Catalytic Reduction of Carbon Dioxide Over Copper Catalysts"
    pdf = _make_pdf(
        tmp_path / "prose.pdf",
        [
            f"{title}\nSamples were withdrawn after 10 min and the probe was retracted slowly.",
            "Section 2. Gas chromatography analysis.",
        ],
        pad_bytes=2000,
    )
    res = verify_pdf(pdf, title=title)
    assert res["retracted_signal"] is False
    assert res["verified"] is True
    assert res["reason"] == "ok"


def test_verify_pdf_fake_empty_missing_and_corrupt(tmp_path: Path):
    # Missing file
    r_missing = verify_pdf(tmp_path / "missing.pdf", title="Any Title")
    assert r_missing["verified"] is False
    assert r_missing["reason"] == "missing_file"
    assert r_missing["page_count"] is None

    # Empty file
    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    r_empty = verify_pdf(empty, title="Any Title")
    assert r_empty["verified"] is False
    assert r_empty["reason"] == "empty_file"

    # Non-PDF disguised with .pdf suffix
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"<html><body>403 Forbidden</body></html>" * 100)
    r_fake = verify_pdf(fake, title="Any Title")
    assert r_fake["verified"] is False
    assert r_fake["reason"] == "not_pdf"

    # Corrupt PDF with valid header
    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"%PDF-1.7\n" + b"\xff" * 2048 + b"\n%%EOF\n")
    r_corrupt = verify_pdf(corrupt, title="Any Title")
    assert r_corrupt["verified"] is False
    assert r_corrupt["reason"] == "unreadable_pdf"


def test_verify_pdf_single_page_cover_and_empty_title(tmp_path: Path):
    cover = _make_pdf(
        tmp_path / "cover.pdf",
        ["Cover Page\nPreview only — subscribe for full text."],
        pad_bytes=2000,
    )
    r_cover = verify_pdf(cover, title="")
    assert r_cover["verified"] is False
    assert r_cover["page_count"] == 1
    assert r_cover["title_overlap"] is None
    assert r_cover["reason"] == "small_or_cover"

    valid = _make_pdf(
        tmp_path / "no_title.pdf",
        ["Page one content for a legitimate paper.", "Page two content continues here."],
        pad_bytes=2000,
    )
    r_skip = verify_pdf(valid, title="   ")
    assert r_skip["verified"] is True
    assert r_skip["title_overlap"] is None
    assert r_skip["warning"] == ""
    assert r_skip["reason"] == "ok"


def test_verify_pdf_graceful_fallback_without_pymupdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pdf = _make_pdf(
        tmp_path / "fallback.pdf",
        ["First page text.", "Second page text."],
        pad_bytes=2000,
    )
    orig_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name in ("pymupdf", "fitz"):
            raise ImportError(f"blocked {name}")
        return orig_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    res = verify_pdf(pdf, title="Any Paper Title")
    assert res["verified"] is True
    assert res["page_count"] == 2
    assert res["title_overlap"] is None
    assert res["retracted_signal"] is False
    assert res["reason"] == "ok"


def test_pipeline_fast_lane_verifies_non_destructively(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from litloop import sources

    out_dir = tmp_path / "out"
    cache_dir = tmp_path / "cache"
    out_dir.mkdir()
    cache_dir.mkdir()
    cfg = {
        "output_dir": str(out_dir),
        "cache_dir": str(cache_dir),
        "download_strategy": "fastest",
    }

    good_doi = "10.1000/good-paper"
    wrong_doi = "10.1000/wrong-paper"
    good_title = "Silicon Nitride Ceramics for Gas Turbine Applications"
    wrong_title = "Electrochemical Hydrogen Evolution on Nickel Alloys"

    def fake_download_url(url, out, ident, headers, proxies):
        p = out / pipeline._safe_name(ident)
        if ident == good_doi:
            return _make_pdf(
                p,
                [f"{good_title}\nAbstract: Thermal shock resistance.", "Section 2. Microstructure."],
                pad_bytes=12000,
            )
        return _make_pdf(
            p,
            ["Unrelated Medieval History Manuscript\nAbstract: Trade routes.", "Chapter 2. Archives."],
            pad_bytes=12000,
        )

    monkeypatch.setattr(pipeline, "_download_url", fake_download_url)
    monkeypatch.setattr(sources, "_auto_rename", lambda *a, **kw: None)

    entries = [
        pipeline.QueueEntry(identifier=good_doi, oa_url="https://example.org/good.pdf", title=good_title),
        pipeline.QueueEntry(identifier=wrong_doi, oa_url="https://example.org/wrong.pdf", title=wrong_title),
    ]
    rows = pipeline._run_fast_lane(entries, out_dir, cfg, workers=2, progress=None)
    by_doi = {r["doi"]: r for r in rows}

    assert by_doi[good_doi]["success"] is True
    assert by_doi[good_doi]["pdf_verified"] is True
    assert by_doi[good_doi]["pdf_verify_warning"] == ""
    assert Path(by_doi[good_doi]["file"]).is_file()

    # Wrong paper MUST remain on disk and stay success=True (non-destructive warning only).
    assert by_doi[wrong_doi]["success"] is True
    assert by_doi[wrong_doi]["pdf_verified"] is False
    assert "title overlap" in by_doi[wrong_doi]["pdf_verify_warning"].lower()
    assert Path(by_doi[wrong_doi]["file"]).is_file()


def test_mdpi_slugs_include_verified_prefixes():
    catal_urls = pipeline._mdpi_variants("10.3390/catal13030607")
    assert any("catalysts-13-00607.pdf" in u for u in catal_urls)
    assert any("materials-17-01608.pdf" in u for u in pipeline._mdpi_variants("10.3390/ma17071608"))
    assert any("nanomaterials-08-00961.pdf" in u for u in pipeline._mdpi_variants("10.3390/nano8110961"))
    assert any("crystals-16-00689.pdf" in u for u in pipeline._mdpi_variants("10.3390/cryst16110689"))
    assert any("metals-12-00100.pdf" in u for u in pipeline._mdpi_variants("10.3390/met12010100"))
    assert any("sensors-24-00123.pdf" in u for u in pipeline._mdpi_variants("10.3390/s24010123"))
