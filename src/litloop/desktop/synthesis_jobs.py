"""Stage 3 synthesis job runner, session PDF discovery, persistence, and page-evidence lookup."""

from __future__ import annotations

from pathlib import Path
import threading
import time
from typing import Any

from .. import config as _config
from .. import db, store
from ..agents import client as agent_client
from ..extractors import pdf_pages, synthesis
from ..identifiers import canonical_doi
from ..log import get_logger
from . import download_jobs

logger = get_logger()

_LOCK = threading.Lock()
_RUNS: dict[str, dict[str, Any]] = {}
_STOPS: dict[str, threading.Event] = {}


def _syntheses_dir() -> Path:
    d = Path(_config.DATA_DIR) / "syntheses"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _synthesis_path(session_id: str) -> Path:
    safe = "".join(ch if ch not in '\\/:*?"<>|' else "_" for ch in str(session_id or "").strip())
    if not safe or safe == "." or ".." in safe:
        raise ValueError("会话编号不正确")
    return _syntheses_dir() / f"{safe}.json"


def _norm_doi(doi: str) -> str:
    raw = str(doi or "").strip()
    return canonical_doi(raw) or raw.lower()


def _doi_aliases(doi: str) -> set[str]:
    raw = str(doi or "").strip()
    if not raw:
        return set()
    aliases = set(download_jobs.same_paper(raw))
    norm = _norm_doi(raw)
    if norm:
        aliases.add(norm)
    aliases.add(raw.lower())
    return {a for a in aliases if a}


def _session_pdf_map(session_id: str) -> tuple[dict[str, str], set[str]]:
    """Map DOI / arXiv aliases -> local PDF path from desktop download jobs and output_dir (.doi_index.json)."""
    by_doi: dict[str, str] = {}
    all_paths: set[str] = set()
    for job_file in sorted(download_jobs.jobs_dir().glob("*.json"), reverse=True):
        try:
            job = store.read_json(job_file)
        except (OSError, ValueError):
            continue
        for item in job.get("items") or []:
            if item.get("status") != "done":
                continue
            fpath = str(item.get("file") or "").strip()
            if not fpath:
                continue
            p = Path(fpath)
            if p.is_file() and p.suffix.lower() == ".pdf":
                resolved = str(p.resolve())
                all_paths.add(resolved)
                for alias in _doi_aliases(str(item.get("doi") or "")):
                    if alias not in by_doi:
                        by_doi[alias] = resolved

    for alias_key, fpath in download_jobs.local_files().items():
        p = Path(fpath)
        if p.is_file() and p.suffix.lower() == ".pdf":
            resolved = str(p.resolve())
            all_paths.add(resolved)
            for alias in _doi_aliases(alias_key):
                if alias not in by_doi:
                    by_doi[alias] = resolved
    return by_doi, all_paths


def list_session_pdfs(session_id: str) -> list[dict[str, Any]]:
    """List screened papers for a session along with resolved local PDF paths."""
    rec = db.load_screening(session_id)

    by_doi, _ = _session_pdf_map(session_id)
    rank_order = {"高": 0, "中": 1, "低": 2, "不相关": 3}
    out: list[dict[str, Any]] = []
    for item in rec.get("items") or []:
        doi = str(item.get("doi") or "").strip()
        pdf_path = next((by_doi[k] for k in _doi_aliases(doi) if k in by_doi), "")
        rating = str(item.get("user_relevance") or item.get("relevance") or "").strip()
        decision = item.get("decision")
        out.append({
            "n": item.get("n"),
            "doi": doi,
            "title": str(item.get("title") or "").strip(),
            "authors": item.get("authors") or [],
            "year": item.get("year"),
            "journal": str(item.get("journal") or "").strip(),
            "label": synthesis.format_paper_label(item),
            "relevance": rating,
            "decision": decision,
            "pdf_path": pdf_path,
            "pdf_exists": bool(pdf_path),
        })
    out.sort(key=lambda x: (
        0 if x["pdf_exists"] else 1,
        0 if x["decision"] == "selected" else 1,
        rank_order.get(x["relevance"], 9),
        int(x.get("n") or 9999),
    ))
    return out


def load_saved_synthesis(session_id: str) -> dict[str, Any] | None:
    path = _synthesis_path(session_id)
    if not path.is_file():
        return None
    try:
        data = store.read_json(path)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def get_synthesis(session_id: str) -> dict[str, Any]:
    rec = db.load_screening(session_id)
    papers = list_session_pdfs(session_id)
    saved = load_saved_synthesis(session_id)
    with _LOCK:
        running = dict(_RUNS[session_id]) if session_id in _RUNS else None
    return {
        "session": session_id,
        "question": str(rec.get("question") or "").strip(),
        "criteria": list(rec.get("criteria") or []),
        "default_schema": synthesis.normalize_schema(None),
        "saved": saved,
        "running": running,
        "papers": papers,
    }


def start_synthesis(
    session_id: str,
    *,
    schema: list[dict[str, Any]] | None = None,
    dois: list[str] | None = None,
    max_workers: int | None = None,
) -> dict[str, Any]:
    rec = db.load_screening(session_id)

    cfg = _config.load_config()
    model_cfg = agent_client.model_config(cfg)
    if not model_cfg.get("model"):
        raise ValueError("尚未配置内置 Agent 模型，请先在「设置 → 内置 Agent」填写模型名与 Key")

    all_papers = list_session_pdfs(session_id)
    available = [p for p in all_papers if p["pdf_exists"]]
    if dois:
        wanted = {_norm_doi(d) for d in dois if str(d).strip()}
        selected = [p for p in available if _norm_doi(p["doi"]) in wanted]
    else:
        selected = [
            p for p in available
            if p["decision"] == "selected" or p["relevance"] in ("高", "中")
        ] or available

    if not selected:
        raise ValueError("当前会话还没有已下载的 PDF，请先在「下载」页获取全文后再进行归纳")

    norm_schema = synthesis.normalize_schema(schema)
    question = str(rec.get("question") or "").strip()
    criteria = list(rec.get("criteria") or [])
    workers = max_workers or agent_client.recommended_concurrency(cfg, task="default")

    with _LOCK:
        cur = _RUNS.get(session_id)
        if cur and cur.get("state") == "running":
            raise RuntimeError("此检索会话正在抽取对比表，完成后再试或先取消")
        stop_ev = threading.Event()
        _STOPS[session_id] = stop_ev
        run_state = {
            "session": session_id,
            "state": "running",
            "done": 0,
            "total": len(selected),
            "succeeded": 0,
            "failed": 0,
            "current": "",
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "error": None,
        }
        _RUNS[session_id] = run_state

    def _extractor(sys_prompt: str, user_prompt: str) -> str:
        res = agent_client.chat(
            [{"role": "user", "content": user_prompt}],
            system=sys_prompt,
            config=cfg,
            max_tokens=2048,
            timeout=120,
            task="default",
        )
        return str(res.get("text") or "")

    def _on_progress(ev: dict[str, Any]) -> None:
        with _LOCK:
            st = _RUNS.get(session_id)
            if not st:
                return
            st["done"] = int(ev.get("done") or 0)
            st["succeeded"] = int(ev.get("succeeded") or 0)
            st["failed"] = int(ev.get("failed") or 0)
            st["current"] = str(ev.get("label") or "")

    def _worker() -> None:
        try:
            result = synthesis.synthesize_papers(
                question,
                selected,
                extractor_fn=_extractor,
                criteria=criteria,
                schema=norm_schema,
                max_workers=workers,
                stop_event=stop_ev,
                on_progress=_on_progress,
            )
            payload = {
                "schema": store.SCHEMA,
                "session": session_id,
                "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
                **result,
            }
            store.write_json(_synthesis_path(session_id), payload, indent=1)
            with _LOCK:
                st = _RUNS.get(session_id)
                if st:
                    st["state"] = "cancelled" if result.get("cancelled") else "done"
                    st["done"] = st["total"]
                    st["succeeded"] = int(result["stats"]["succeeded"])
                    st["failed"] = int(result["stats"]["failed"])
                    st["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        except Exception as exc:
            logger.exception("synthesis background worker failed for %s", session_id)
            with _LOCK:
                st = _RUNS.get(session_id)
                if st:
                    st["state"] = "error"
                    st["error"] = str(exc)
                    st["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

    t = threading.Thread(target=_worker, name=f"litloop-synthesis-{session_id[:16]}", daemon=True)
    t.start()
    return dict(run_state)


def cancel_synthesis(session_id: str) -> dict[str, Any]:
    with _LOCK:
        ev = _STOPS.get(session_id)
        if ev is not None:
            ev.set()
        st = _RUNS.get(session_id)
        if st and st.get("state") == "running":
            st["state"] = "cancelling"
        return dict(st) if st else {"session": session_id, "state": "idle"}


def _is_allowed_pdf(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() != ".pdf":
        return False
    try:
        resolved = path.resolve()
    except OSError:
        return False

    cfg = _config.load_config()
    roots = [Path(_config.DATA_DIR)]
    out_dir = str(cfg.get("output_dir") or "").strip()
    if out_dir:
        roots.append(Path(out_dir).expanduser())
    for root in roots:
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue

    # Also allow files explicitly recorded in completed download jobs or saved syntheses.
    resolved_str = str(resolved)
    for job_file in download_jobs.jobs_dir().glob("*.json"):
        try:
            job = store.read_json(job_file)
            for item in job.get("items") or []:
                f = str(item.get("file") or "").strip()
                if f and str(Path(f).resolve()) == resolved_str:
                    return True
        except OSError:
            continue
    for syn_file in _syntheses_dir().glob("*.json"):
        try:
            syn = store.read_json(syn_file)
            for row in syn.get("rows") or []:
                f = str(row.get("pdf_path") or "").strip()
                if f and str(Path(f).resolve()) == resolved_str:
                    return True
        except OSError:
            continue
    for fpath in download_jobs.local_files().values():
        try:
            if fpath and str(Path(fpath).resolve()) == resolved_str:
                return True
        except OSError:
            continue
    return False


def get_page_evidence(pdf_path: str, page: int = 1, quote: str = "") -> dict[str, Any]:
    """Return full text of a PDF page with optional character range highlight for ``quote``."""
    raw = Path(str(pdf_path or "").strip())
    if not _is_allowed_pdf(raw):
        raise PermissionError("只允许读取已下载文献目录或当前任务内的 PDF 文件")

    res = pdf_pages.read_pdf_pages(raw)
    if res["error"]:
        raise ValueError(res["error"])
    pages = res["pages"]
    total = len(pages)
    if total == 0:
        return {
            "pdf_path": str(raw.resolve()),
            "page": 1,
            "total_pages": 0,
            "text": "",
            "quote": quote,
            "match_start": -1,
            "match_end": -1,
            "verified": False,
        }

    clamped = max(1, min(int(page or 1), total))
    chunk = pages[clamped - 1]
    hit = synthesis.verify_quote_in_pages(quote, [chunk], preferred_pages=[clamped]) if quote.strip() else {
        "verified": False, "page": None, "start": -1, "end": -1
    }
    return {
        "pdf_path": str(raw.resolve()),
        "page": clamped,
        "total_pages": total,
        "text": chunk.text,
        "quote": quote,
        "match_start": hit["start"],
        "match_end": hit["end"],
        "verified": hit["verified"],
    }


def generate_synthesis_draft(
    session_id: str,
    *,
    focus: str = "",
    style: str = "comparison",
    language: str = "zh",
) -> dict[str, Any]:
    """Generate and persist a traceable review draft from a saved synthesis table."""
    import inspect

    rec = db.load_screening(session_id)
    saved = load_saved_synthesis(session_id)
    if not saved:
        raise ValueError("当前会话还没有已生成的对比表，请先完成抽取")

    cfg = _config.load_config()
    model_cfg = agent_client.model_config(cfg)
    model_name = str(model_cfg.get("model") or "").strip()
    if not model_name:
        raise ValueError("尚未配置内置 Agent 模型，请先在「设置 → 内置 Agent」填写模型名与 Key")

    question = str(rec.get("question") or saved.get("question") or "").strip()
    usage_by_model: dict[str, dict[str, int]] = {}

    def _generator(sys_p: str, user_p: str) -> str:
        kwargs: dict[str, Any] = {
            "system": sys_p,
            "config": cfg,
            "max_tokens": 4096,
            "timeout": 120,
            "task": "default",
        }
        try:
            sig = inspect.signature(agent_client.chat)
            has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            if "cache_control" in sig.parameters or has_varkw:
                kwargs["cache_control"] = True
        except (TypeError, ValueError):
            pass
        res = agent_client.chat([{"role": "user", "content": user_p}], **kwargs)
        raw_usage = agent_client.normalize_usage(res.get("usage"))
        cur = usage_by_model.setdefault(model_name, {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0})
        cur["input_tokens"] += raw_usage["input_tokens"]
        cur["output_tokens"] += raw_usage["output_tokens"]
        cur["total_tokens"] += raw_usage["total_tokens"]
        if raw_usage.get("cache_read_tokens"):
            cur["cache_read_tokens"] = cur.get("cache_read_tokens", 0) + int(raw_usage["cache_read_tokens"])
        return str(res.get("text") or "")

    res = synthesis.draft_synthesis_review(
        question,
        saved,
        generator_fn=_generator,
        focus=focus,
        style=style,
        language=language,
    )
    draft_record = {
        **res,
        "focus": str(focus or "").strip(),
        "usage": agent_client.estimate_cost(usage_by_model),
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    saved["draft"] = draft_record
    store.write_json(_synthesis_path(session_id), saved, indent=1)
    return draft_record


def run_citation_check(
    text: str,
    *,
    bib_text: str | None = None,
    session_id: str | None = None,
    evidence_map: dict[str, str] | None = None,
    verify_claims: bool = True,
    max_workers: int = 3,
) -> dict[str, Any]:
    """Run two-layer Citation Checker on manuscript text, optionally binding session PDFs."""
    from ..citations import checker

    clean_text = str(text or "").strip()
    if not clean_text:
        raise ValueError("请输入需要核查的手稿正文或参考文献文本")

    pdf_map: dict[str, str] = {}
    if session_id and str(session_id).strip():
        try:
            papers = list_session_pdfs(str(session_id).strip())
            for p in papers:
                if not p.get("pdf_exists") or not p.get("pdf_path"):
                    continue
                for alias in _doi_aliases(str(p.get("doi") or "")):
                    pdf_map[alias] = str(p["pdf_path"])
                label = str(p.get("label") or "").strip()
                if label:
                    pdf_map[label] = str(p["pdf_path"])
        except FileNotFoundError:
            pass

    cfg = _config.load_config()
    model_cfg = agent_client.model_config(cfg)
    has_model = bool(model_cfg.get("model"))

    use_ev_map = evidence_map if verify_claims else {}
    use_pdf_map = pdf_map if verify_claims else {}
    use_judge = None
    if not verify_claims or not has_model:
        # When Layer 2 is disabled or no model is configured, avoid LLM calls cleanly.
        use_ev_map = {}
        use_pdf_map = {}
        use_judge = lambda _sys, _usr: ""  # noqa: E731

    report = checker.check_manuscript(
        clean_text,
        bib_text=bib_text,
        evidence_map=use_ev_map,
        pdf_map=use_pdf_map,
        judge_fn=use_judge,
        config=cfg if (verify_claims and has_model) else None,
        max_workers=max(1, min(int(max_workers or 3), 6)),
    )
    return {
        **report,
        "markdown": checker.to_markdown(report),
        "json_text": checker.to_json(report),
        "attached_pdfs": len(set(pdf_map.values())),
        "layer2_enabled": bool(verify_claims and has_model),
    }


def run_docx_citation_check(
    docx_bytes: bytes,
    *,
    filename: str = "",
    bib_text: str | None = None,
    session_id: str | None = None,
    evidence_map: dict[str, str] | None = None,
    verify_claims: bool = True,
    max_workers: int = 3,
) -> dict[str, Any]:
    """Extract manuscript text from a .docx payload and run two-layer Citation Checker."""
    from ..citations import checker

    if not docx_bytes:
        raise ValueError("上传的 Word（.docx）文件为空")
    if len(docx_bytes) > 25 * 1024 * 1024:
        raise ValueError("Word 文件超过 25 MB 上限")

    extracted = checker.extract_docx_manuscript(docx_bytes)
    text = str(extracted or "").strip()

    if not text:
        raise ValueError("未能从 Word（.docx）文件提取出有效正文或参考文献")

    out = run_citation_check(
        text,
        bib_text=bib_text,
        session_id=session_id,
        evidence_map=evidence_map,
        verify_claims=verify_claims,
        max_workers=max_workers,
    )
    out["source_filename"] = str(filename or "").strip()
    out["extracted_chars"] = len(text)
    return out
