"""Offline CLI tests for `litloop synthesize`."""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pymupdf
from typer.testing import CliRunner

from litloop import config
from litloop.cli import main as cli_main
from litloop.search import screening

runner = CliRunner()


def _make_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for txt in pages:
        page = doc.new_page()
        page.insert_text((50, 72), txt)
    doc.save(str(path))
    doc.close()
    return path


def test_cli_synthesize_dir_discovers_si_excludes_companion_si_pdf_and_exports(
    tmp_path: Path, monkeypatch
) -> None:
    papers_dir = tmp_path / "papers"
    papers_dir.mkdir()

    main_pdf = _make_pdf(
        papers_dir / "Lin2025.pdf",
        [
            "Polymer-derived SiOC ceramic aerogel fabricated by freeze drying.",
            "See Supplementary Information for mechanical test values.",
        ],
    )
    # Companion SI PDF in same folder must be treated as SI of Lin2025, not as a 2nd paper row.
    _make_pdf(papers_dir / "Lin2025_SI.pdf", ["Supplementary experimental setup details."])

    # Companion SI Excel in same folder with exact metric
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TableS1"
    ws.append(["Sample", "Strength"])
    ws.append(["SiOC-2", "Compressive strength 14.2 MPa"])
    wb.save(str(papers_dir / "Lin2025_Table_S1.xlsx"))
    wb.close()

    (papers_dir / ".doi_index.json").write_text(
        json.dumps({"10.1000/lin2025": {"file": str(main_pdf), "source": "oa_url"}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        config,
        "load_config",
        lambda: {"builtin_agent_model": "deepseek-flash", "builtin_agent_api_key": "sk-test"},
    )
    monkeypatch.setattr(
        "litloop.agents.client.chat",
        lambda msgs, **kw: {
            "text": json.dumps(
                {
                    "relevant": True,
                    "材料体系": "SiOC 陶瓷气凝胶",
                    "制备或表征方法": "冷冻干燥",
                    "关键性能数字（带单位）": "14.2 MPa",
                    "出处（页码或章节）": "[SI:Lin2025_Table_S1.xlsx!TableS1!A1:B2]",
                    "备注": "室温压缩",
                    "provenance": {
                        "关键性能数字（带单位）": {
                            "quote": "SiOC-2 | Compressive strength 14.2 MPa",
                            "coord": "[SI:Lin2025_Table_S1.xlsx!TableS1!A1:B2]",
                        }
                    },
                },
                ensure_ascii=False,
            )
        },
    )

    out_json = tmp_path / "out" / "table.json"
    res = runner.invoke(
        cli_main.app,
        [
            "synthesize",
            "--dir",
            str(papers_dir),
            "-q",
            "SiOC aerogel strength",
            "--format",
            "json",
            "--out",
            str(out_json),
        ],
    )
    assert res.exit_code == 0, res.output
    assert out_json.is_file()
    raw_bytes = out_json.read_bytes()
    assert b"\r\n" not in raw_bytes
    payload = json.loads(raw_bytes.decode("utf-8"))
    assert payload["stats"]["total"] == 1
    assert payload["stats"]["succeeded"] == 1
    row = payload["rows"][0]
    assert row["doi"] == "10.1000/lin2025"
    assert "Lin2025_Table_S1.xlsx" in row["si_files"]
    assert row["provenance"]["关键性能数字（带单位）"]["verified"] is True

    out_csv = tmp_path / "out" / "table.csv"
    res_csv = runner.invoke(
        cli_main.app,
        ["synthesize", "--dir", str(papers_dir), "-q", "SiOC aerogel", "--format", "csv", "--out", str(out_csv)],
    )
    assert res_csv.exit_code == 0, res_csv.output
    assert b"\r\n" not in out_csv.read_bytes()
    assert "14.2 MPa" in out_csv.read_text(encoding="utf-8")


def test_cli_synthesize_session_inherits_question_and_custom_schema(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    papers_dir = tmp_path / "papers"
    papers_dir.mkdir()
    pdf = _make_pdf(papers_dir / "Zhang2025.pdf", ["SiC/Al thermal expansion measured as 7.1 ppm/K."])
    (papers_dir / ".doi_index.json").write_text(
        json.dumps({"10.1000/zhang2025": {"file": str(pdf), "source": "oa_url"}}),
        encoding="utf-8",
    )

    cfg = {
        "output_dir": str(papers_dir),
        "builtin_agent_model": "deepseek-flash",
        "builtin_agent_api_key": "sk-test",
    }
    monkeypatch.setattr(config, "load_config", lambda: cfg)

    sid = screening.save(
        "SiC/Al CTE",
        [
            {
                "doi": "10.1000/zhang2025",
                "title": "Low CTE SiC/Al",
                "authors": ["Chen Zhang"],
                "year": 2025,
                "relevance": "高",
                "reason": "直接测量热膨胀系数",
                "decision": "selected",
            }
        ],
        criteria=["must report CTE"],
        mode="quick",
    )["session"]

    schema_file = tmp_path / "schema.json"
    schema_file.write_text(
        json.dumps([{"key": "热膨胀系数", "unit": "ppm/K", "description": "室温至 100 °C CTE"}], ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "litloop.agents.client.chat",
        lambda msgs, **kw: {
            "text": json.dumps(
                {
                    "relevant": True,
                    "热膨胀系数": "7.1 ppm/K",
                    "备注": "正常",
                    "provenance": {
                        "热膨胀系数": {
                            "quote": "SiC/Al thermal expansion measured as 7.1 ppm/K.",
                            "coord": "[p.1]",
                        }
                    },
                },
                ensure_ascii=False,
            )
        },
    )

    res = runner.invoke(
        cli_main.app,
        ["synthesize", "--session", sid, "--schema", str(schema_file), "--format", "json"],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["question"] == "SiC/Al CTE"
    assert "热膨胀系数" in data["columns"]
    assert data["rows"][0]["cells"]["热膨胀系数"] == "7.1 ppm/K"
    assert data["rows"][0]["provenance"]["热膨胀系数"]["verified"] is True


def test_cli_synthesize_validation_errors(tmp_path: Path, monkeypatch) -> None:
    pdf = _make_pdf(tmp_path / "one.pdf", ["Hello world"])

    # Missing question
    r_no_q = runner.invoke(cli_main.app, ["synthesize", str(pdf)])
    assert r_no_q.exit_code == 1

    # Invalid format
    r_bad_fmt = runner.invoke(cli_main.app, ["synthesize", str(pdf), "-q", "topic", "--format", "xlsx"])
    assert r_bad_fmt.exit_code == 1

    # Model unconfigured
    monkeypatch.setattr(config, "load_config", lambda: {"builtin_agent_model": ""})
    r_no_model = runner.invoke(cli_main.app, ["synthesize", str(pdf), "-q", "topic"])
    assert r_no_model.exit_code == 1
