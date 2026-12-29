"""Offline tests for PDF page LRU caching and cross-spelling / glossary retrieval."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from litloop.extractors import figure_captions, pdf_pages
from litloop.extractors.figure_captions import CaptionItem
from litloop.extractors.pdf_pages import PageChunk
from litloop.terms import glossary


def _make_pdf(path: Path, page_texts: list[str]) -> Path:
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def test_read_pdf_pages_caches_and_slices_max_pages(tmp_path: Path, monkeypatch):
    pdf_pages.clear_pdf_pages_cache()
    pdf = _make_pdf(tmp_path / "sample.pdf", ["Page one intro", "Page two results", "Page three conclusion"])

    real_open = pymupdf.open
    open_calls = 0

    def counting_open(*args, **kwargs):
        nonlocal open_calls
        if args:
            open_calls += 1
        return real_open(*args, **kwargs)

    monkeypatch.setattr(pdf_pages.pymupdf, "open", counting_open)
    try:
        # First partial read caches 1 page.
        r1 = pdf_pages.read_pdf_pages(pdf, max_pages=1)
        assert r1["error"] is None
        assert r1["total_pages"] == 3
        assert len(r1["pages"]) == 1
        assert open_calls == 1

        # Same or smaller partial read hits cache.
        r2 = pdf_pages.read_pdf_pages(pdf, max_pages=1)
        assert len(r2["pages"]) == 1
        assert open_calls == 1

        # Full read upgrades cache and opens PDF once more.
        r3 = pdf_pages.read_pdf_pages(pdf)
        assert len(r3["pages"]) == 3
        assert open_calls == 2

        # Subsequent full or sliced reads hit cache without reopening.
        r4 = pdf_pages.read_pdf_pages(pdf)
        r5 = pdf_pages.read_pdf_pages(pdf, max_pages=2)
        assert len(r4["pages"]) == 3
        assert [p.page for p in r5["pages"]] == [1, 2]
        assert open_calls == 2

        # Returned list is a copy; mutating it does not corrupt cache.
        r4["pages"].clear()
        r6 = pdf_pages.read_pdf_pages(pdf)
        assert len(r6["pages"]) == 3
        assert open_calls == 2
    finally:
        pdf_pages.clear_pdf_pages_cache()


def test_read_pdf_pages_invalidates_on_file_change_and_lru_eviction(tmp_path: Path, monkeypatch):
    pdf_pages.clear_pdf_pages_cache()
    p1 = _make_pdf(tmp_path / "a.pdf", ["Alpha v1"])
    p2 = _make_pdf(tmp_path / "b.pdf", ["Beta v1"])
    p3 = _make_pdf(tmp_path / "c.pdf", ["Gamma v1"])

    real_open = pymupdf.open
    open_calls = 0

    def counting_open(*args, **kwargs):
        nonlocal open_calls
        if args:
            open_calls += 1
        return real_open(*args, **kwargs)

    monkeypatch.setattr(pdf_pages.pymupdf, "open", counting_open)
    monkeypatch.setattr(pdf_pages, "_PDF_PAGES_CACHE_MAX", 2)
    try:
        assert "Alpha v1" in pdf_pages.read_pdf_pages(p1)["pages"][0].text
        assert open_calls == 1

        # Modifying p1 invalidates cache even before eviction.
        _make_pdf(p1, ["Alpha v2 with longer updated text"])
        assert "Alpha v2" in pdf_pages.read_pdf_pages(p1)["pages"][0].text
        assert open_calls == 2

        # Touch p2, then p1 (so p2 is LRU), then p3 -> evicts p2.
        pdf_pages.read_pdf_pages(p2)
        assert open_calls == 3
        pdf_pages.read_pdf_pages(p1)
        assert open_calls == 3
        pdf_pages.read_pdf_pages(p3)
        assert open_calls == 4

        # p1 still cached, p2 was evicted and must reopen.
        pdf_pages.read_pdf_pages(p1)
        assert open_calls == 4
        pdf_pages.read_pdf_pages(p2)
        assert open_calls == 5

        # Explicit clear forces reload.
        pdf_pages.clear_pdf_pages_cache()
        pdf_pages.read_pdf_pages(p1)
        assert open_calls == 6
    finally:
        pdf_pages.clear_pdf_pages_cache()


def test_read_pdf_pages_does_not_cache_missing_or_corrupt_files(tmp_path: Path):
    pdf_pages.clear_pdf_pages_cache()
    try:
        missing = tmp_path / "missing.pdf"
        res_missing = pdf_pages.read_pdf_pages(missing)
        assert res_missing["error"]

        corrupt = tmp_path / "corrupt.pdf"
        corrupt.write_bytes(b"not a valid pdf")
        res_corrupt = pdf_pages.read_pdf_pages(corrupt)
        assert res_corrupt["error"]
        assert len(pdf_pages._PDF_PAGES_CACHE) == 0

        # Replacing corrupt file with a valid PDF succeeds cleanly.
        _make_pdf(corrupt, ["Recovered content"])
        res_ok = pdf_pages.read_pdf_pages(corrupt)
        assert res_ok["error"] is None
        assert "Recovered content" in res_ok["pages"][0].text
    finally:
        pdf_pages.clear_pdf_pages_cache()


def test_locate_relevant_pages_and_captions_match_spelling_and_glossary(monkeypatch):
    fake_entries = [
        {"id": "u1", "terms": ["PDC", "polymer-derived ceramic"], "status": "active", "source": "user"},
    ]
    monkeypatch.setattr(glossary, "in_use", lambda: fake_entries)

    pages = [
        PageChunk(page=1, text="Introduction to general materials.", char_count=34),
        PageChunk(page=2, text="Aluminum matrix reinforced with silicon carbide fibers reached 420 MPa.", char_count=70),
        PageChunk(page=3, text="Polymer-derived ceramic aerogels exhibited low thermal conductivity of 0.03 W/m K.", char_count=82),
    ]

    # British spelling query finds American spelling page.
    hits_sp = pdf_pages.locate_relevant_pages(pages, "aluminium fibre strength")
    assert hits_sp and hits_sp[0]["page"] == 2

    # Abbreviation query finds full-form glossary page.
    hits_gl = pdf_pages.locate_relevant_pages(pages, "PDC thermal conductivity")
    assert hits_gl and hits_gl[0]["page"] == 3

    captions = [
        CaptionItem(kind="figure", label="Fig. 1", page=2, anchor="[p.2 Fig. 1]", text="SEM of aluminum fiber composite."),
        CaptionItem(kind="table", label="Table 1", page=3, anchor="[p.3 Table 1]", text="Properties of polymer-derived ceramic foams."),
    ]
    cap_sp = figure_captions.locate_relevant_captions(captions, "aluminium fibre")
    assert cap_sp and cap_sp[0]["label"] == "Fig. 1"

    cap_gl = figure_captions.locate_relevant_captions(captions, "PDC foams")
    assert cap_gl and cap_gl[0]["label"] == "Table 1"


def test_locate_relevant_degrades_when_glossary_raises(monkeypatch):
    def broken():
        raise RuntimeError("glossary unavailable")

    monkeypatch.setattr(glossary, "in_use", broken)
    pages = [PageChunk(page=1, text="Thermal conductivity of SiOC aerogel is 0.025 W/m K.", char_count=52)]
    hits = pdf_pages.locate_relevant_pages(pages, "SiOC aerogel")
    assert hits and hits[0]["page"] == 1
