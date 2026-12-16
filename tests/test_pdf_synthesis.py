"""Offline unit tests for Stage 3 PDF page extraction, anchor retrieval, and 6-column synthesis."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import threading

import pymupdf
import pytest

from litloop.extractors import pdf_pages, synthesis


def _make_pdf(path: Path, page_texts: list[str]) -> Path:
    doc = pymupdf.open()
    for txt in page_texts:
        page = doc.new_page()
        page.insert_text((50, 72), txt)
    doc.save(str(path))
    doc.close()
    return path


def test_pdf_pages_extract_anchor_and_locate(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "sample.pdf",
        [
            "Introduction to polymer-derived SiOC ceramic aerogels for thermal insulation.",
            "Experimental section: pyrolysis at 1100 C under argon atmosphere using sol-gel method.",
            "Results: thermal conductivity reached 0.028 W/mK and compressive strength was 1.8 MPa.",
        ],
    )
    pages = pdf_pages.extract_pages(pdf_path)
    assert len(pages) == 3
    assert pages[0].anchor == "[p.1]"
    assert pages[2].anchor == "[p.3]"

    anchored = pdf_pages.format_anchored_text(pages, max_chars=2000)
    assert "[p.1]" in anchored and "[p.2]" in anchored and "[p.3]" in anchored

    hits = pdf_pages.locate_relevant_pages(pages, "thermal conductivity compressive strength", top_k=2)
    assert len(hits) >= 1
    assert hits[0]["page"] == 3
    assert hits[0]["anchor"] == "[p.3]"
    assert "0.028" in hits[0]["snippet"] or "conductivity" in hits[0]["snippet"].lower()

    # Budget truncation keeps earlier pages intact without crashing
    short = pdf_pages.format_anchored_text(pages, max_chars=220)
    assert short.startswith("[p.1]")
    assert len(short) <= 230

    # Missing file returns structured error
    missing = pdf_pages.read_pdf_pages(tmp_path / "nope.pdf")
    assert missing["pages"] == [] and missing["error"]


def test_parse_extraction_row_strict_missing_and_irrelevant():
    raw_with_think = (
        "<think>checking page 3 metrics</think>\n"
        "```json\n"
        + json.dumps(
            {
                "relevant": True,
                "材料体系": "SiOC 气凝胶",
                "制备或表征方法": "溶胶-凝胶 + 1100°C 裂解",
                "关键性能数字（带单位）": "热导率 0.028 W/(m·K)，抗压强度 1.8 MPa",
                "出处（页码或章节）": "[p.2], [p.3] Section 3.1",
                "备注": "",
            },
            ensure_ascii=False,
        )
        + "\n```"
    )
    row = synthesis.parse_extraction_row(raw_with_think, paper_label="Lin 2024", doi="10.1/a")
    assert row["relevant"] is True
    assert row["cited_pages"] == [2, 3]
    assert row["filled_count"] == 4
    assert row["cells"]["文献（作者年份）"] == "Lin 2024"
    assert row["cells"]["备注"] == synthesis.MISSING_VALUE

    # Missing fields forced to 文中未见; irrelevant paper forced to carry 与本课题无关
    raw_irrel = json.dumps(
        {
            "relevant": False,
            "材料体系": "",
            "制备或表征方法": "N/A",
            "关键性能数字（带单位）": None,
            "出处（页码或章节）": "p.1",
            "备注": "研究对象为生物蛋白",
        },
        ensure_ascii=False,
    )
    row2 = synthesis.parse_extraction_row(raw_irrel, paper_label="Wang 2025", doi="10.1/b")
    assert row2["relevant"] is False
    assert row2["cells"]["材料体系"] == synthesis.MISSING_VALUE
    assert row2["cells"]["制备或表征方法"] == synthesis.MISSING_VALUE
    assert row2["cells"]["关键性能数字（带单位）"] == synthesis.MISSING_VALUE
    assert synthesis.IRRELEVANT_MARK in row2["cells"]["备注"]
    assert row2["cited_pages"] == [1]

    with pytest.raises(ValueError):
        synthesis.parse_extraction_row("not json at all", paper_label="Bad 2024")


def test_synthesize_papers_failure_isolation_and_exports(tmp_path):
    pdf_ok = _make_pdf(
        tmp_path / "ok.pdf",
        ["SiBCN ceramic aerogel prepared via freeze-drying.", "Thermal conductivity 0.031 W/mK at 25 C."],
    )
    pdf_irrel = _make_pdf(
        tmp_path / "irrel.pdf",
        ["Protein folding dynamics in aqueous solution."],
    )
    pdf_err = _make_pdf(
        tmp_path / "err.pdf",
        ["AlSiC composite infiltration study."],
    )

    def fake_extractor(system_prompt: str, user_prompt: str) -> str:
        if "Smith 2024" in user_prompt:
            return json.dumps(
                {
                    "relevant": True,
                    "材料体系": "SiBCN 气凝胶",
                    "制备或表征方法": "冷冻干燥",
                    "关键性能数字（带单位）": "0.031 W/mK | 25°C",
                    "出处（页码或章节）": "[p.2]",
                    "备注": "性能优异",
                },
                ensure_ascii=False,
            )
        if "Lee 2023" in user_prompt:
            return json.dumps(
                {
                    "relevant": False,
                    "材料体系": "文中未见",
                    "制备或表征方法": "文中未见",
                    "关键性能数字（带单位）": "文中未见",
                    "出处（页码或章节）": "[p.1]",
                    "备注": "蛋白折叠",
                },
                ensure_ascii=False,
            )
        raise RuntimeError("simulated model timeout")

    papers = [
        {"authors": ["John Smith"], "year": 2024, "doi": "10.1/ok", "pdf_path": str(pdf_ok)},
        {"authors": ["Amy Lee"], "year": 2023, "doi": "10.1/irrel", "pdf_path": str(pdf_irrel)},
        {"authors": ["Bo Chen"], "year": 2025, "doi": "10.1/err", "pdf_path": str(pdf_err)},
        {"authors": ["Missing File"], "year": 2022, "doi": "10.1/miss", "pdf_path": str(tmp_path / "missing.pdf")},
    ]
    res = synthesis.synthesize_papers(
        "PDC 陶瓷气凝胶隔热性能",
        papers,
        extractor_fn=fake_extractor,
        criteria=["陶瓷气凝胶"],
        max_workers=2,
    )
    assert res["stats"] == {"total": 4, "succeeded": 2, "failed": 2, "irrelevant": 1}
    assert len(res["rows"]) == 2
    assert len(res["failures"]) == 2
    assert res["rows"][0]["cells"]["文献（作者年份）"] == "Smith 2024"
    assert synthesis.IRRELEVANT_MARK in res["rows"][1]["cells"]["备注"]

    # Markdown export escapes pipe chars and lists failures
    md = synthesis.to_markdown(res)
    assert "| 文献（作者年份） | 材料体系 |" in md
    assert "0.031 W/mK \\| 25°C" in md
    assert "### 未能抽取的文献" in md
    assert "Chen 2025" in md

    # CSV export parses back cleanly with exact 6 columns + optional meta
    csv_text = synthesis.to_csv(res, include_meta=True)
    parsed_rows = list(csv.reader(io.StringIO(csv_text)))
    assert parsed_rows[0] == list(synthesis.SYNTHESIS_COLUMNS) + ["DOI", "PDF"]
    assert len(parsed_rows) == 3
    assert parsed_rows[1][0] == "Smith 2024"
    assert parsed_rows[1][6] == "10.1/ok"

    # Cancellation stops before extracting
    ev = threading.Event()
    ev.set()
    res_cancel = synthesis.synthesize_papers("q", papers[:1], extractor_fn=fake_extractor, stop_event=ev)
    assert res_cancel["cancelled"] is True
    assert res_cancel["rows"] == []


def test_custom_schema_provenance_verification_and_json_export(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "catalyst.pdf",
        [
            "PtNi alloy nanoparticles were synthesized via solvothermal reduction at 180 C.",
            "The half-wave potential reached 0.92 V vs. RHE in 0.1 M HClO4.",
        ],
    )
    custom_schema = [
        {"key": "催化剂体系", "label": "催化剂体系", "unit": "", "description": "催化材料"},
        {"key": "半波电位", "label": "半波电位", "unit": "V vs. RHE", "description": "ORR 活性"},
    ]
    progress_events = []

    def fake_extractor(system_prompt: str, user_prompt: str) -> str:
        assert "半波电位" in system_prompt
        return json.dumps(
            {
                "relevant": True,
                "cells": {
                    "催化剂体系": "PtNi 纳米颗粒",
                    "半波电位": "0.92 V vs. RHE",
                    "备注": "酸性介质 ORR",
                },
                "provenance": {
                    "催化剂体系": {"quote": "PtNi alloy nanoparticles were synthesized", "coord": "[p.1]"},
                    "半波电位": {"quote": "half-wave potential reached 0.92 V vs. RHE", "coord": "[p.2]"},
                },
            },
            ensure_ascii=False,
        )

    res = synthesis.synthesize_papers(
        "ORR catalyst",
        [{"authors": ["Li"], "year": 2025, "doi": "10.1/ptni", "pdf_path": str(pdf_path)}],
        extractor_fn=fake_extractor,
        schema=custom_schema,
        on_progress=progress_events.append,
    )
    assert res["columns"] == ["文献（作者年份）", "催化剂体系", "半波电位", "备注"]
    assert len(progress_events) == 1 and progress_events[0]["done"] == 1
    row = res["rows"][0]
    assert row["provenance"]["半波电位"]["verified"] is True
    assert row["provenance"]["半波电位"]["pages"] == [2]
    assert row["provenance"]["催化剂体系"]["verified"] is True

    exported = json.loads(synthesis.to_json(res))
    assert exported["rows"][0]["cells"]["半波电位"] == "0.92 V vs. RHE"


def test_synthesize_papers_discovers_and_verifies_si_xlsx(tmp_path):
    import openpyxl

    pdf_path = _make_pdf(
        tmp_path / "Lin2025.pdf",
        ["Main manuscript summarizes SiOC aerogel synthesis; see Supporting Information for density table."],
    )
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Table_S1"
    ws.append(["Sample", "Thermal Conductivity (W/mK)"])
    ws.append(["SiOC-800", "0.029"])
    si_path = tmp_path / "Lin2025_SI.xlsx"
    wb.save(si_path)
    wb.close()

    seen_prompts: list[str] = []

    def fake_extractor(system_prompt: str, user_prompt: str) -> str:
        seen_prompts.append(user_prompt)
        return json.dumps(
            {
                "relevant": True,
                "cells": {
                    "材料体系": "SiOC-800 气凝胶",
                    "关键性能数字（带单位）": "0.029 W/mK",
                },
                "provenance": {
                    "关键性能数字（带单位）": {"quote": "SiOC-800 | 0.029", "coord": ""},
                },
            },
            ensure_ascii=False,
        )

    res = synthesis.synthesize_papers(
        "SiOC thermal conductivity",
        [{"authors": ["Lin"], "year": 2025, "doi": "10.1/lin2025", "pdf_path": str(pdf_path)}],
        extractor_fn=fake_extractor,
    )
    assert seen_prompts and "[SI:Lin2025_SI.xlsx!Table_S1!A1:B2]" in seen_prompts[0]
    row = res["rows"][0]
    assert row["si_files"] == ["Lin2025_SI.xlsx"]
    prov = row["provenance"]["关键性能数字（带单位）"]
    assert prov["verified"] is True
    assert prov.get("si_source") == "Lin2025_SI.xlsx"
    assert "[SI:Lin2025_SI.xlsx!Table_S1!A1:B2]" in prov["coord"]


def test_synthesize_papers_injects_figure_captions(tmp_path):
    pdf_path = _make_pdf(
        tmp_path / "Cap2025.pdf",
        [
            "Polymer-derived SiOC ceramic aerogel overview.\n"
            "Fig. 1 SEM image of porous SiOC-800 monolith with 0.029 W/mK thermal conductivity.",
        ],
    )
    seen_prompts: list[str] = []

    def fake_extractor(system_prompt: str, user_prompt: str) -> str:
        seen_prompts.append(user_prompt)
        return json.dumps(
            {
                "relevant": True,
                "cells": {
                    "材料体系": "SiOC-800",
                    "关键性能数字（带单位）": "0.029 W/mK",
                },
                "provenance": {
                    "关键性能数字（带单位）": {
                        "quote": "Fig. 1 SEM image of porous SiOC-800 monolith with 0.029 W/mK",
                        "coord": "[p.1]",
                    },
                },
            },
            ensure_ascii=False,
        )

    res = synthesis.synthesize_papers(
        "SiOC thermal conductivity",
        [{"authors": ["Lin"], "year": 2025, "doi": "10.1000/cap2025", "pdf_path": str(pdf_path)}],
        extractor_fn=fake_extractor,
    )
    assert seen_prompts and "[p.1 Fig. 1]" in seen_prompts[0]
    row = res["rows"][0]
    assert row.get("captions_count") == 1
    assert row["provenance"]["关键性能数字（带单位）"]["verified"] is True
