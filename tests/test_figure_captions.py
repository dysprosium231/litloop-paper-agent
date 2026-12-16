"""Offline unit tests for src/litloop/extractors/figure_captions.py."""

from __future__ import annotations

from litloop.extractors.figure_captions import (
    CaptionItem,
    extract_captions_from_pages,
    format_captions_anchored_text,
    locate_relevant_captions,
)
from litloop.extractors.pdf_pages import PageChunk


def _page(page: int, text: str) -> PageChunk:
    return PageChunk(page=page, text=text, char_count=len(text))


def test_extract_english_and_chinese_captions_and_multiline_merge() -> None:
    pages = [
        _page(
            1,
            (
                "1. Introduction\n"
                "As shown in Fig. 1, the ceramic composite exhibits high density.\n"
                "Fig. 1. SEM micrographs of SiOC ceramics showing dense micro-\n"
                "structure after annealing at 1400 °C for 2 h.\n"
                "(a) As-pyrolyzed; (b) annealed specimen.\n\n"
                "Figure 2: XRD patterns of SiBCN powders.\n"
                "Scheme 1. Synthesis route of polymer-derived ceramics.\n"
                "Fig. S1. TGA curves in argon atmosphere.\n"
            ),
        ),
        _page(
            2,
            (
                "Table 1\n"
                "Mechanical properties of SiOC-2 composites at room temperature.\n"
                "Sample | Strength (MPa) | Density (g/cm3)\n"
                "SiOC-2 | 485 | 2.35\n\n"
                "Table S1: Elemental composition measured by EDS.\n"
                "图 1：不同退火温度下 SiOC 陶瓷的\n"
                "弯曲强度与孔隙率变化曲线。\n\n"
                "表 2. 不同铝浸渗压力下复合材料的致密度与导热系数。\n"
            ),
        ),
    ]

    captions = extract_captions_from_pages(pages)
    assert [(c.kind, c.label, c.page, c.anchor) for c in captions] == [
        ("figure", "Fig. 1", 1, "[p.1 Fig. 1]"),
        ("figure", "Fig. 2", 1, "[p.1 Fig. 2]"),
        ("figure", "Scheme 1", 1, "[p.1 Scheme 1]"),
        ("figure", "Fig. S1", 1, "[p.1 Fig. S1]"),
        ("table", "Table 1", 2, "[p.2 Table 1]"),
        ("table", "Table S1", 2, "[p.2 Table S1]"),
        ("figure", "图 1", 2, "[p.2 图 1]"),
        ("table", "表 2", 2, "[p.2 表 2]"),
    ]

    # Verify hyphenated English line wrap and multi-sentence continuation merged cleanly.
    assert "dense microstructure after annealing" in captions[0].text
    assert "(a) As-pyrolyzed; (b) annealed specimen." in captions[0].text

    # Verify standalone Table 1 header merged with title and stopped before data row.
    assert "Mechanical properties of SiOC-2 composites" in captions[4].text
    assert "485" not in captions[4].text

    # Verify Chinese multiline caption joined without inserting extra spaces between CJK chars.
    assert "陶瓷的弯曲强度" in captions[6].text


def test_filter_inline_body_references() -> None:
    pages = [
        _page(
            3,
            (
                "As shown in Fig. 1, the flexural strength increased significantly.\n"
                "Fig. 1 shows the stress-strain curve of annealed SiOC-2.\n"
                "Figure 2(a) compares the creep rates at 1300 C and 1400 C.\n"
                "Table 1 lists the mechanical properties of all samples.\n"
                "Fig. 3 and Fig. 4 confirm the amorphous phase stability.\n"
                "如图 1 所示，复合材料界面结合紧密。\n"
                "图 1 显示了样品的微观形貌。\n"
                "表 2 列出了各组分的力学性能。\n\n"
                "Fig. 5. Real caption of fracture surface morphology.\n"
            ),
        )
    ]

    captions = extract_captions_from_pages(pages)
    assert len(captions) == 1
    assert captions[0].label == "Fig. 5"
    assert captions[0].anchor == "[p.3 Fig. 5]"
    assert "fracture surface morphology" in captions[0].text


def test_format_captions_anchored_text_and_budget() -> None:
    items = [
        CaptionItem(
            kind="figure",
            label="Fig. 1",
            page=1,
            anchor="[p.1 Fig. 1]",
            text="Fig. 1. SEM micrograph of SiOC ceramic.",
        ),
        CaptionItem(
            kind="table",
            label="Table 2",
            page=4,
            anchor="[p.4 Table 2]",
            text="Table 2. Flexural strength and thermal conductivity of all tested composites.",
        ),
    ]

    full = format_captions_anchored_text(items, max_chars=4000)
    assert "[p.1 Fig. 1] Fig. 1. SEM micrograph of SiOC ceramic." in full
    assert "[p.4 Table 2] Table 2. Flexural strength" in full

    truncated = format_captions_anchored_text(items, max_chars=70)
    assert len(truncated) <= 70
    assert truncated.startswith("[p.1 Fig. 1]")

    assert format_captions_anchored_text([]) == ""
    assert format_captions_anchored_text(items, max_chars=0) == ""


def test_locate_relevant_captions_ranking_and_boundaries() -> None:
    items = [
        CaptionItem(
            kind="figure",
            label="Fig. 1",
            page=1,
            anchor="[p.1 Fig. 1]",
            text="Fig. 1. XRD diffraction patterns of amorphous SiBCN powder.",
        ),
        CaptionItem(
            kind="table",
            label="Table 2",
            page=3,
            anchor="[p.3 Table 2]",
            text="Table 2. Flexural strength and fracture toughness of annealed SiOC-2.",
        ),
        CaptionItem(
            kind="figure",
            label="图 3",
            page=5,
            anchor="[p.5 图 3]",
            text="图 3：不同压力下铝浸渗 SiC 复合材料的弯曲强度与界面微结构。",
        ),
    ]

    en_hits = locate_relevant_captions(items, "flexural strength SiOC", top_k=2)
    assert len(en_hits) == 1
    assert en_hits[0]["anchor"] == "[p.3 Table 2]"
    assert en_hits[0]["kind"] == "table"
    assert en_hits[0]["score"] > 0

    zh_hits = locate_relevant_captions(items, "铝浸渗 弯曲强度", top_k=2)
    assert len(zh_hits) == 1
    assert zh_hits[0]["anchor"] == "[p.5 图 3]"

    label_hits = locate_relevant_captions(items, "Fig. 1", top_k=2)
    assert label_hits[0]["anchor"] == "[p.1 Fig. 1]"

    # Empty query falls back to first top_k captions with score 0.0
    fallback = locate_relevant_captions(items, "   ", top_k=2)
    assert len(fallback) == 2
    assert [h["anchor"] for h in fallback] == ["[p.1 Fig. 1]", "[p.3 Table 2]"]
    assert all(h["score"] == 0.0 for h in fallback)

    # Empty / boundary inputs
    assert extract_captions_from_pages([]) == []
    assert locate_relevant_captions([], "strength") == []
    assert locate_relevant_captions(items, "strength", top_k=0) == []
    assert locate_relevant_captions(items, "quantum entanglement superconducting") == []
