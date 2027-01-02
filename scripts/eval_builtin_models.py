"""Benchmark built-in Agent relevance scoring models on an acceptance set.

Supports both offline ``--dry-run`` smoke tests (deterministic keyword heuristic,
zero network calls) and live comparisons across multiple provider/model specs.

Usage:
    python scripts/eval_builtin_models.py sic_al_infiltration --limit 30 --dry-run
    python scripts/eval_builtin_models.py sic_al_infiltration --limit 30 \\
        --models deepseek:deepseek-flash,gemini:gemini-2.5-flash \\
        --out-md bench.md --out-json bench.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from litloop import config as _config  # noqa: E402
from litloop.agents import client as agent_client  # noqa: E402
from litloop.agents import scorer  # noqa: E402
from litloop.identifiers import canonical_doi  # noqa: E402
from litloop.terms.text import STOPWORDS, plain  # noqa: E402

CLASSES = ("高", "中", "低", "不相关")
_USEFUL = frozenset({"高", "中"})


def load_acceptance_sample(
    set_name: str,
    *,
    limit: int = 30,
    seed: int = 42,
    acceptance_dir: Path | None = None,
) -> dict[str, Any]:
    """Load and deterministically stratify-sample judged papers from an acceptance set."""
    base_dir = acceptance_dir or (ROOT / "tests" / "acceptance")
    spec = json.loads((base_dir / f"{set_name}.json").read_text(encoding="utf-8"))
    judgments = json.loads((base_dir / f"{set_name}.judgments.json").read_text(encoding="utf-8"))["judgments"]

    question = str(spec.get("question") or (spec.get("deep_search") or {}).get("question") or "").strip()
    rules = spec.get("rules") or {}
    criteria: list[str] = []
    if isinstance(rules, dict):
        for key, label in (("target", "目标"), ("borderline", "边界"), ("excluded", "排除")):
            if rules.get(key):
                criteria.append(f"{label}：{rules[key]}")

    by_class: dict[str, list[dict[str, Any]]] = {c: [] for c in CLASSES}
    for doi, j in sorted(judgments.items()):
        rel = str((j or {}).get("relevance") or "").strip()
        if rel not in by_class:
            continue
        by_class[rel].append({
            "doi": canonical_doi(doi) or doi,
            "title": str(j.get("title") or "").strip(),
            "abstract": str(j.get("abstract") or "").strip(),
            "year": j.get("year"),
            "journal": str(j.get("journal") or "").strip(),
            "truth": rel,
        })

    rng = random.Random(seed)
    for bucket in by_class.values():
        rng.shuffle(bucket)

    all_items = [it for c in CLASSES for it in by_class[c]]
    if limit <= 0 or limit >= len(all_items):
        picked = all_items
    else:
        picked = []
        active = [c for c in CLASSES if by_class[c]]
        idx_map = {c: 0 for c in active}
        while len(picked) < limit:
            progressed = False
            for c in active:
                if len(picked) >= limit:
                    break
                pos = idx_map[c]
                if pos < len(by_class[c]):
                    picked.append(by_class[c][pos])
                    idx_map[c] = pos + 1
                    progressed = True
            if not progressed:
                break

    picked.sort(key=lambda x: (CLASSES.index(x["truth"]), x["doi"]))
    items = [{**p, "n": i} for i, p in enumerate(picked, 1)]
    return {
        "set_name": set_name,
        "question": question,
        "criteria": criteria,
        "items": items,
        "total_judged": len(all_items),
    }


def compute_metrics(truth_by_n: dict[int, str], pred_by_n: dict[int, str]) -> dict[str, Any]:
    """Compute 4-class accuracy, High recall/precision/F1/FNR, useful recall, and Cohen's kappa."""
    keys = sorted(truth_by_n)
    total = len(keys)
    confusion: dict[str, dict[str, int]] = {t: {p: 0 for p in CLASSES} for t in CLASSES}

    rated = 0
    exact = 0
    tp_high = fp_high = fn_high = 0
    useful_total = useful_hit = 0
    row_counts = {c: 0 for c in CLASSES}
    col_counts = {c: 0 for c in CLASSES}

    for n in keys:
        t = truth_by_n[n]
        p = pred_by_n.get(n)
        if t in _USEFUL:
            useful_total += 1
        if t == "高":
            if p == "高":
                tp_high += 1
            else:
                fn_high += 1
        elif p == "高":
            fp_high += 1

        if p in CLASSES:
            rated += 1
            confusion[t][p] += 1
            row_counts[t] += 1
            col_counts[p] += 1
            if p == t:
                exact += 1
            if t in _USEFUL and p in _USEFUL:
                useful_hit += 1

    exact_accuracy = (exact / total) if total else 0.0
    high_recall = (tp_high / (tp_high + fn_high)) if (tp_high + fn_high) else 0.0
    high_precision = (tp_high / (tp_high + fp_high)) if (tp_high + fp_high) else 0.0
    high_f1 = (
        (2 * high_precision * high_recall / (high_precision + high_recall))
        if (high_precision + high_recall)
        else 0.0
    )
    high_fnr = (fn_high / (tp_high + fn_high)) if (tp_high + fn_high) else 0.0
    useful_recall = (useful_hit / useful_total) if useful_total else 0.0

    if rated > 0:
        po = sum(confusion[c][c] for c in CLASSES) / rated
        pe = sum((row_counts[c] / rated) * (col_counts[c] / rated) for c in CLASSES)
        cohen_kappa = ((po - pe) / (1.0 - pe)) if abs(1.0 - pe) > 1e-12 else 0.0
    else:
        cohen_kappa = 0.0

    return {
        "total": total,
        "rated": rated,
        "missing": total - rated,
        "exact_accuracy": round(exact_accuracy, 4),
        "high_recall": round(high_recall, 4),
        "high_precision": round(high_precision, 4),
        "high_f1": round(high_f1, 4),
        "high_fnr": round(high_fnr, 4),
        "useful_recall": round(useful_recall, 4),
        "cohen_kappa": round(cohen_kappa, 4),
        "confusion": confusion,
    }


def _apply_model_spec(base_config: dict[str, Any], model_spec: str) -> tuple[dict[str, Any], str]:
    cfg = dict(base_config)
    raw = str(model_spec or "").strip()
    if ":" in raw:
        preset_id, model_name = raw.split(":", 1)
        preset = agent_client.get_preset(preset_id.strip())
        if preset:
            cfg["builtin_agent_provider"] = preset["protocol"]
            cfg["builtin_agent_base_url"] = preset["base_url"]
        model = model_name.strip() or (preset["rate_model"] if preset else "")
    else:
        model = raw or str(cfg.get("builtin_agent_rate_model") or cfg.get("builtin_agent_model") or "").strip()
    cfg["builtin_agent_model"] = model
    cfg["builtin_agent_rate_model"] = model
    return cfg, raw or model


def _dry_run_predict(question: str, items: list[dict[str, Any]]) -> dict[int, str]:
    q_terms = {w for w in plain(question).split() if len(w) >= 3 and w not in STOPWORDS}
    out: dict[int, str] = {}
    for it in items:
        text_words = set(plain(f"{it.get('title', '')} {it.get('abstract', '')}").split())
        overlap = len(q_terms & text_words)
        if overlap >= 3:
            out[it["n"]] = "高"
        elif overlap == 2:
            out[it["n"]] = "中"
        elif overlap == 1:
            out[it["n"]] = "低"
        else:
            out[it["n"]] = "不相关"
    return out


def run_model_eval(
    sample: dict[str, Any],
    *,
    model_spec: str,
    base_config: dict[str, Any],
    dry_run: bool = False,
    chunk_size: int = 5,
    max_workers: int | None = None,
) -> dict[str, Any]:
    """Run one model spec over ``sample`` and return metrics, timing, and cost summary."""
    cfg, label = _apply_model_spec(base_config, model_spec)
    items = list(sample.get("items") or [])
    truth_by_n = {int(it["n"]): str(it["truth"]) for it in items}

    t0 = time.monotonic()
    if dry_run:
        pred_by_n = _dry_run_predict(sample.get("question", ""), items)
        usage = agent_client.estimate_cost({})
        error = None
    else:
        papers = [
            {
                "n": it["n"],
                "doi": it["doi"],
                "title": it["title"],
                "abstract": it["abstract"],
                "year": it["year"],
                "journal": it["journal"],
            }
            for it in items
        ]
        res = scorer.score_papers(
            sample.get("question", ""),
            list(sample.get("criteria") or []),
            papers,
            config=cfg,
            chunk_size=chunk_size,
            max_workers=max_workers,
        )
        pred_by_n = {int(r["n"]): str(r["relevance"]) for r in (res.get("ratings") or [])}
        usage = res.get("usage") or agent_client.estimate_cost({})
        error = res.get("error")

    elapsed = round(time.monotonic() - t0, 2)
    metrics = compute_metrics(truth_by_n, pred_by_n)
    return {
        "model": label,
        "dry_run": bool(dry_run),
        "elapsed_s": elapsed,
        "usage": usage,
        "error": error,
        "metrics": metrics,
    }


def _pct(val: float) -> str:
    return f"{val * 100:.1f}%"


def format_markdown_report(set_name: str, sample_size: int, results: list[dict[str, Any]]) -> str:
    """Format benchmark results into a concise Markdown comparison table."""
    lines = [
        f"# 内置 Agent 评分模型基准报告（{set_name}，样本 {sample_size} 篇）",
        "",
        "| 模型 | 四档一致率 | 高相关召回 | 高相关精确 | 高相关 F1 | 高相关漏检率 | 中高召回 | Cohen's κ | 缺漏 | 耗时 | 估算费用 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        m = r["metrics"]
        cost = (r.get("usage") or {}).get("cost_text") or "—"
        lines.append(
            f"| {r['model']} | {_pct(m['exact_accuracy'])} | {_pct(m['high_recall'])} "
            f"| {_pct(m['high_precision'])} | {_pct(m['high_f1'])} | {_pct(m['high_fnr'])} "
            f"| {_pct(m['useful_recall'])} | {m['cohen_kappa']:.3f} | {m['missing']} "
            f"| {r['elapsed_s']:.1f}s | {cost} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("set", nargs="?", default="sic_al_infiltration", help="acceptance set name")
    ap.add_argument("--limit", type=int, default=30, help="stratified sample size (<=0 means all)")
    ap.add_argument("--seed", type=int, default=42, help="sampling seed")
    ap.add_argument("--models", default="", help="comma-separated model specs (e.g. deepseek:deepseek-flash,gemini:gemini-2.5-flash)")
    ap.add_argument("--chunk-size", type=int, default=5, help="papers per scoring chunk")
    ap.add_argument("--workers", type=int, default=None, help="override concurrency")
    ap.add_argument("--dry-run", action="store_true", help="offline heuristic smoke test (no API calls)")
    ap.add_argument("--out-md", default="", help="optional path to write Markdown report")
    ap.add_argument("--out-json", default="", help="optional path to write JSON report")
    args = ap.parse_args(argv)

    base_cfg = _config.load_config()
    sample = load_acceptance_sample(args.set, limit=args.limit, seed=args.seed)
    model_specs = [s.strip() for s in str(args.models or "").split(",") if s.strip()]
    if not model_specs:
        default_m = str(base_cfg.get("builtin_agent_rate_model") or base_cfg.get("builtin_agent_model") or "dry-run-default").strip()
        model_specs = [default_m]

    results = [
        run_model_eval(
            sample,
            model_spec=spec,
            base_config=base_cfg,
            dry_run=args.dry_run,
            chunk_size=args.chunk_size,
            max_workers=args.workers,
        )
        for spec in model_specs
    ]
    md = format_markdown_report(args.set, len(sample["items"]), results)
    print(md, end="")

    if args.out_md:
        Path(args.out_md).write_text(md, encoding="utf-8", newline="\n")
    if args.out_json:
        payload = {"set": args.set, "sample_size": len(sample["items"]), "results": results}
        Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
