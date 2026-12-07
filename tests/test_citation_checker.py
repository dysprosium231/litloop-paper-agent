"""Offline unit tests for src/litloop/citations/checker.py."""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf

from litloop.citations.checker import (
    audit_claim_support,
    check_manuscript,
    parse_manuscript,
    to_json,
    to_markdown,
    verify_reference,
)


def _make_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def test_parse_manuscript_markdown_numeric_ranges_and_author_year() -> None:
    md = (
        "# Introduction\n"
        "SiOC ceramics exhibit strong creep resistance at high temperatures [1-3]. "
        "Earlier work also confirmed oxidation stability (Wang et al., 2022).\n\n"
        "## References\n"
        "[1] Alice Smith. High-temperature creep of SiOC ceramics. 2023. https://doi.org/10.1000/sioc.1\n"
        "[2] Bob Lee (2021). Polymer-derived ceramics review. J. Ceram. 10.1000/pdc.2\n"
        "[3] Carol Chen. \"Thermal conductivity of SiBCN\". 2024. doi:10.1000/sibcn.3\n"
        "- Wang, H. (2022). Oxidation behavior of SiOC. 10.1000/ox.2022\n"
    )
    parsed = parse_manuscript(md)
    assert set(parsed["references"].keys()) == {"1", "2", "3", "Wang2022"}
    assert parsed["references"]["1"]["doi"] == "10.1000/sioc.1"
    assert parsed["references"]["1"]["year"] == 2023
    assert parsed["references"]["3"]["title"] == "Thermal conductivity of SiBCN"

    assert len(parsed["claims"]) == 2
    assert parsed["claims"][0]["ref_keys"] == ["1", "2", "3"]
    assert parsed["claims"][1]["ref_keys"] == ["Wang2022"]


def test_parse_manuscript_latex_and_bibtex() -> None:
    tex = (
        "Polymer-derived ceramics show low shrinkage \\cite{smith2023, lee2021}. "
        "As shown by \\citet[Section 3]{lee2021}, pyrolysis temperature controls porosity."
    )
    bib = (
        "@article{smith2023,\n"
        "  title = {Low-Shrinkage {SiOC} Ceramics},\n"
        "  author = {Alice Smith and John Doe},\n"
        "  year = {2023},\n"
        "  doi = {https://doi.org/10.1000/Smith.2023}\n"
        "}\n"
        "@article{lee2021,\n"
        "  title = {Porosity Evolution During Pyrolysis},\n"
        "  author = {Bob Lee},\n"
        "  year = 2021,\n"
        "  doi = {10.1000/lee.2021}\n"
        "}\n"
    )
    parsed = parse_manuscript(tex, bib_text=bib)
    assert set(parsed["references"].keys()) == {"smith2023", "lee2021"}
    assert parsed["references"]["smith2023"]["doi"] == "10.1000/smith.2023"
    assert parsed["references"]["smith2023"]["title"] == "Low-Shrinkage SiOC Ceramics"
    assert parsed["references"]["smith2023"]["authors"] == ["Alice Smith", "John Doe"]
    assert len(parsed["claims"]) == 2
    assert parsed["claims"][0]["ref_keys"] == ["smith2023", "lee2021"]
    assert parsed["claims"][1]["ref_keys"] == ["lee2021"]


def test_verify_reference_statuses() -> None:
    ref_ok = {
        "key": "1",
        "title": "High-temperature creep of SiOC ceramics",
        "authors": ["Alice Smith"],
        "year": 2023,
        "doi": "10.1000/sioc.1",
    }
    ok_res = verify_reference(
        ref_ok,
        lookup_fn=lambda _r: {
            "title": "High temperature creep of SiOC ceramics",
            "authors": ["A. Smith"],
            "year": 2023,
            "doi": "10.1000/sioc.1",
        },
    )
    assert ok_res["status"] == "verified"
    assert ok_res["discrepancies"] == []

    not_found_res = verify_reference(ref_ok, lookup_fn=lambda _r: None)
    assert not_found_res["status"] == "not_found"

    mismatch_res = verify_reference(
        ref_ok,
        lookup_fn=lambda _r: {
            "title": "Completely Unrelated Quantum Optics Paper",
            "authors": ["Zoe Zhang"],
            "year": 2019,
            "doi": "10.1000/sioc.1",
        },
    )
    assert mismatch_res["status"] == "metadata_mismatch"
    assert len(mismatch_res["discrepancies"]) == 3

    def _boom(_r: dict) -> dict:
        raise RuntimeError("network down")

    err_res = verify_reference(ref_ok, lookup_fn=_boom)
    assert err_res["status"] == "error"
    assert "network down" in (err_res["error"] or "")


def test_audit_claim_support_verdicts_and_quote_verification() -> None:
    called = False

    def _never_called(_sys: str, _usr: str) -> str:
        nonlocal called
        called = True
        return "{}"

    empty_res = audit_claim_support("Claim X.", {"key": "1"}, "   ", judge_fn=_never_called)
    assert empty_res["verdict"] == "insufficient_evidence"
    assert empty_res["quote_verified"] is False
    assert called is False

    evidence = "[p.4]\nThe flexural strength of SiOC-2 reached 485 MPa after annealing at 1400 C."

    def _judge_supported(_sys: str, _usr: str) -> str:
        return (
            "<think>checking quote</think>\n"
            "```json\n"
            '{"verdict": "supported", '
            '"quote": "The flexural strength of SiOC-2 reached 485 MPa after annealing at 1400 C.", '
            '"coord": "[p.4]", '
            '"reason": "原文明确给出退火后弯曲强度为 485 MPa。"}\n'
            "```"
        )

    res_sup = audit_claim_support("SiOC-2 achieved 485 MPa flexural strength.", {"key": "1"}, evidence, judge_fn=_judge_supported)
    assert res_sup["verdict"] == "supported"
    assert res_sup["quote_verified"] is True
    assert res_sup["coord"] == "[p.4]"

    def _judge_fake_quote(_sys: str, _usr: str) -> str:
        return json.dumps(
            {
                "verdict": "unsupported",
                "quote": "This sentence does not appear in the evidence at all.",
                "coord": "[p.9]",
                "reason": "原文未提及该数值。",
            }
        )

    res_unsup = audit_claim_support("SiOC-2 achieved 999 MPa.", {"key": "1"}, evidence, judge_fn=_judge_fake_quote)
    assert res_unsup["verdict"] == "unsupported"
    assert res_unsup["quote_verified"] is False

    res_bad_json = audit_claim_support("Claim", {"key": "1"}, evidence, judge_fn=lambda _s, _u: "not json")
    assert res_bad_json["verdict"] == "insufficient_evidence"


def test_check_manuscript_end_to_end_with_pdf_map_and_exports(tmp_path: Path) -> None:
    pdf_ref1 = _make_pdf(
        tmp_path / "ref1.pdf",
        [
            "Introduction to ceramic composites.",
            "Our annealed SiOC-2 specimen reached a flexural strength of 485 MPa.",
        ],
    )

    manuscript = (
        "Annealed SiOC-2 reaches 485 MPa flexural strength [1]. "
        "Another study claimed 900 MPa at room temperature [2]. "
        "A third paper reports zero shrinkage [3].\n\n"
        "## References\n"
        "[1] Alice Smith. Flexural strength of SiOC-2. 2023. 10.1000/ref1\n"
        "[2] Bob Lee. Ceramic toughness study. 2022. 10.1000/ref2\n"
        "[3] Ghost Author. Fabricated zero-shrinkage paper. 2025. 10.1000/fake3\n"
    )

    def _lookup(ref: dict) -> dict | None:
        if ref["key"] == "1":
            return {"title": "Flexural strength of SiOC-2", "authors": ["Alice Smith"], "year": 2023, "doi": "10.1000/ref1"}
        if ref["key"] == "2":
            return {"title": "Ceramic toughness study", "authors": ["Bob Lee"], "year": 2020, "doi": "10.1000/ref2"}
        return None

    def _judge(_sys: str, user_prompt: str) -> str:
        if "485 MPa" in user_prompt:
            return json.dumps(
                {
                    "verdict": "supported",
                    "quote": "Our annealed SiOC-2 specimen reached a flexural strength of 485 MPa.",
                    "coord": "[p.2]",
                    "reason": "第2页原文直接支持 485 MPa 论断。",
                }
            )
        return json.dumps(
            {
                "verdict": "partial",
                "quote": "Toughness was measured at 6.1 MPa m1/2.",
                "coord": "[abstract]",
                "reason": "仅提及韧性，未提及 900 MPa。",
            }
        )

    report = check_manuscript(
        manuscript,
        evidence_map={"2": "Toughness was measured at 6.1 MPa m1/2."},
        pdf_map={"1": pdf_ref1},
        lookup_fn=_lookup,
        judge_fn=_judge,
        max_workers=2,
    )

    stats = report["stats"]
    assert stats["total_refs"] == 3
    assert stats["verified"] == 1
    assert stats["mismatch"] == 1
    assert stats["not_found"] == 1
    assert stats["total_claims"] == 3
    assert stats["supported"] == 1
    assert stats["partial"] == 1
    assert stats["insufficient_evidence"] == 1
    assert stats["unsupported"] == 0

    c1 = next(c for c in report["claims"] if c["ref_key"] == "1")
    assert c1["quote_verified"] is True
    assert c1["coord"] == "[p.2]"

    md_out = to_markdown(report)
    assert "SUSPECTED HALLUCINATION / NOT FOUND" in md_out
    assert "METADATA MISMATCH" in md_out
    assert "[p.2]" in md_out

    json_out = to_json(report)
    reloaded = json.loads(json_out)
    assert reloaded["stats"] == stats
