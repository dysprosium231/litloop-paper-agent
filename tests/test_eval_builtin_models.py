"""Offline tests for scripts/eval_builtin_models.py."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "eval_builtin_models.py"
_SPEC = importlib.util.spec_from_file_location("eval_builtin_models", SCRIPT_PATH)
assert _SPEC and _SPEC.loader
eval_mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(eval_mod)


def test_load_acceptance_sample_deterministic_and_stratified():
    s1 = eval_mod.load_acceptance_sample("sic_al_infiltration", limit=20, seed=42)
    s2 = eval_mod.load_acceptance_sample("sic_al_infiltration", limit=20, seed=42)
    assert len(s1["items"]) == 20
    assert [x["doi"] for x in s1["items"]] == [x["doi"] for x in s2["items"]]
    classes = {x["truth"] for x in s1["items"]}
    assert "高" in classes and "低" in classes


def test_compute_metrics_perfect_partial_and_empty_high():
    truth = {1: "高", 2: "中", 3: "低", 4: "不相关"}
    perfect = eval_mod.compute_metrics(truth, dict(truth))
    assert perfect["exact_accuracy"] == 1.0
    assert perfect["cohen_kappa"] == 1.0
    assert perfect["high_fnr"] == 0.0
    assert perfect["missing"] == 0

    partial = eval_mod.compute_metrics(truth, {1: "中", 2: "中", 3: "低"})
    assert partial["missing"] == 1
    assert partial["high_fnr"] == 1.0
    assert partial["useful_recall"] == 1.0
    assert partial["exact_accuracy"] == 0.5

    no_high = eval_mod.compute_metrics({1: "低", 2: "不相关"}, {1: "低", 2: "低"})
    assert no_high["high_recall"] == 0.0
    assert no_high["high_fnr"] == 0.0


def test_dry_run_cli_and_markdown_report(tmp_path):
    out_md = tmp_path / "bench.md"
    out_json = tmp_path / "bench.json"
    rc = eval_mod.main([
        "sic_al_infiltration",
        "--limit",
        "12",
        "--models",
        "mock-a,mock-b",
        "--dry-run",
        "--out-md",
        str(out_md),
        "--out-json",
        str(out_json),
    ])
    assert rc == 0
    md = out_md.read_text(encoding="utf-8")
    assert "四档一致率" in md and "高相关漏检率" in md and "mock-a" in md and "mock-b" in md
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["sample_size"] == 12
    assert len(data["results"]) == 2
