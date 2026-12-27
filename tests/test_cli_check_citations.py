"""Offline CLI tests for `litloop check-citations`."""

from __future__ import annotations

import io
import json
from pathlib import Path
import zipfile

import pymupdf
from typer.testing import CliRunner

from litloop import config
from litloop.citations import checker
from litloop.cli import main as cli_main

runner = CliRunner()


def _make_pdf(path: Path, text: str) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 72), text)
    doc.save(str(path))
    doc.close()
    return path


def _make_docx(path: Path, paragraphs: list[str]) -> Path:
    body = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", xml.encode("utf-8"))
    path.write_bytes(buf.getvalue())
    return path


def _mock_lookup(ref: dict, **_kw):
    if "10.1000/ok" in str(ref.get("doi") or ""):
        return {
            "key": ref["key"],
            "status": "verified",
            "discrepancies": [],
            "matched": {"doi": ref.get("doi"), "title": ref.get("title"), "year": ref.get("year")},
            "source": "crossref",
            "error": None,
        }
    return {
        "key": ref["key"],
        "status": "not_found",
        "discrepancies": [],
        "matched": None,
        "source": None,
        "error": None,
    }


def test_cli_check_citations_markdown_json_and_strict(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(checker, "verify_reference", _mock_lookup)
    monkeypatch.setattr(config, "load_config", lambda: {"builtin_agent_model": ""})

    md = tmp_path / "draft.md"
    md.write_text(
        "SiOC aerogels reached 0.029 W/mK [1] and superconductors appeared [2].\n\n"
        "References\n"
        "[1] Wei Lin. SiOC Aerogel Study. 2025. doi:10.1000/ok\n"
        "[2] Ghost Author. Fake Paper. 2025. doi:10.1000/missing\n",
        encoding="utf-8",
    )

    res = runner.invoke(cli_main.app, ["check-citations", str(md), "--format", "json", "--no-claims"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["stats"]["verified"] == 1
    assert data["stats"]["not_found"] == 1

    res_strict = runner.invoke(cli_main.app, ["check-citations", str(md), "--no-claims", "--strict"])
    assert res_strict.exit_code == 2


def test_cli_check_citations_docx_out_and_strict_pass(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(checker, "verify_reference", _mock_lookup)
    monkeypatch.setattr(config, "load_config", lambda: {"builtin_agent_model": ""})

    docx = _make_docx(
        tmp_path / "paper.docx",
        [
            "SiOC aerogels reached 0.029 W/mK [1].",
            "References",
            "[1] Wei Lin. SiOC Aerogel Study. 2025. doi:10.1000/ok",
        ],
    )
    out_file = tmp_path / "reports" / "cite.md"
    res = runner.invoke(
        cli_main.app,
        ["check-citations", str(docx), "--out", str(out_file), "--strict"],
    )
    assert res.exit_code == 0, res.output
    assert out_file.is_file()
    raw = out_file.read_bytes()
    assert b"\r\n" not in raw
    assert b"1 verified" in raw


def test_cli_check_citations_pdf_dir_binds_local_pdfs(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(checker, "verify_reference", _mock_lookup)
    monkeypatch.setattr(config, "load_config", lambda: {"builtin_agent_model": "deepseek-flash", "builtin_agent_api_key": "sk-test"})

    pdf_dir = tmp_path / "papers"
    pdf_dir.mkdir()
    pdf_file = _make_pdf(pdf_dir / "lin2025.pdf", "Thermal conductivity measured as 0.029 W/mK.")
    (pdf_dir / ".doi_index.json").write_text(
        json.dumps({"10.1000/ok": {"file": str(pdf_file), "source": "oa_url"}}),
        encoding="utf-8",
    )

    captured_pdf_maps: list[dict] = []
    orig_check = checker.check_manuscript

    def _spy(text, **kw):
        captured_pdf_maps.append(dict(kw.get("pdf_map") or {}))
        kw["judge_fn"] = lambda _s, _u: json.dumps(
            {
                "verdict": "supported",
                "quote": "Thermal conductivity measured as 0.029 W/mK.",
                "coord": "[p.1]",
                "reason": "Direct match.",
            }
        )
        return orig_check(text, **kw)

    monkeypatch.setattr(checker, "check_manuscript", _spy)

    md = tmp_path / "draft.md"
    md.write_text(
        "SiOC aerogels reached 0.029 W/mK [1].\n\n"
        "References\n"
        "[1] Wei Lin. SiOC Aerogel Study. 2025. doi:10.1000/ok\n",
        encoding="utf-8",
    )
    res = runner.invoke(cli_main.app, ["check-citations", str(md), "--pdf-dir", str(pdf_dir), "--format", "json"])
    assert res.exit_code == 0, res.output
    assert captured_pdf_maps and "10.1000/ok" in captured_pdf_maps[0]
    data = json.loads(res.output)
    assert data["stats"]["supported"] == 1


def test_cli_check_citations_invalid_args(tmp_path: Path) -> None:
    missing = runner.invoke(cli_main.app, ["check-citations", str(tmp_path / "nope.md")])
    assert missing.exit_code == 1

    md = tmp_path / "draft.md"
    md.write_text("hello", encoding="utf-8")
    bad_fmt = runner.invoke(cli_main.app, ["check-citations", str(md), "--format", "xml"])
    assert bad_fmt.exit_code == 1
