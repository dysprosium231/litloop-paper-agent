"""Confirmation-card proposal building and execution for the built-in chat agent."""

from __future__ import annotations

import uuid
from typing import Any

from .. import db
from ..terms import glossary
from ._chat_tools import _DECISION_ALIASES, _norm_doi_or_lower

_PROPOSE_SPECS: dict[str, tuple[str, str]] = {
    "propose_start_search": ("start_search", "发起文献检索"),
    "propose_resume_search": ("resume_search", "续跑深度检索"),
    "propose_download": ("download", "下载文献 PDF"),
    "propose_retry_download": ("retry_download", "重试下载 / 启动队列"),
    "propose_zotero_push": ("zotero_push", "推送到 Zotero"),
    "propose_add_glossary": ("add_glossary", "添加术语同义词"),
    "propose_batch_screen": ("batch_screen", "批量调整筛选结果"),
    "propose_start_synthesis": ("start_synthesis", "启动对比表抽取"),
    "propose_add_steering_note": ("add_steering_note", "保存筛选偏好备注"),
}

def _build_action_card(name: str, args: dict[str, Any], default_session: str) -> dict[str, Any]:
    kind, title = _PROPOSE_SPECS[name]
    params = dict(args)
    if kind == "resume_search" and not params.get("session"):
        params["session"] = default_session
    if kind == "download" and "session" not in params and default_session != "__draft__":
        params["session"] = default_session

    if kind == "start_search":
        summary = f"模式：{params.get('mode', 'deep')} | 课题：{params.get('question', '')}"
    elif kind == "resume_search":
        summary = f"会话：{params.get('session', '')} | 批次：{params.get('batches', 2)}"
        if params.get("steering_note"):
            summary += f" | 备注：{params['steering_note']}"
    elif kind == "download":
        from ..desktop import download_jobs

        target_session = str(params.get("session") or default_session)
        skip_downloaded = bool(params.get("skip_downloaded", True))
        missing_doi = 0
        skipped_downloaded = 0
        raw_papers = params.get("papers")
        session_question = ""

        if not raw_papers:
            raw_papers = []
            if target_session and target_session != "__draft__" and db.session_exists(target_session):
                screening = db.load_screening(target_session)
                session_question = str(screening.get("question") or "").strip()
                all_items = screening.get("items") or screening.get("papers") or []
                paper_ns = params.get("paper_ns")
                if isinstance(paper_ns, list) and paper_ns:
                    wanted_ns: set[int] = set()
                    for n in paper_ns:
                        try:
                            wanted_ns.add(int(n))
                        except (TypeError, ValueError):
                            continue
                    candidates = []
                    for it in all_items:
                        try:
                            item_n = int(it.get("n"))
                        except (TypeError, ValueError):
                            continue
                        if item_n in wanted_ns:
                            candidates.append(it)
                else:
                    selection = str(params.get("selection") or "selected").strip()
                    if selection == "high":
                        candidates = [
                            it
                            for it in all_items
                            if str(it.get("user_relevance") or it.get("relevance") or "").strip() == "高"
                        ]
                    elif selection == "high_and_medium":
                        candidates = [
                            it
                            for it in all_items
                            if str(it.get("user_relevance") or it.get("relevance") or "").strip() in ("高", "中")
                        ]
                    else:
                        candidates = [it for it in all_items if it.get("decision") == "selected"]

                for it in candidates:
                    doi = str(it.get("doi") or "").strip()
                    if not doi:
                        missing_doi += 1
                        continue
                    raw_papers.append(
                        {
                            "doi": doi,
                            "title": it.get("title") or doi,
                            "year": it.get("year"),
                            "journal": it.get("journal"),
                        }
                    )
        else:
            normalized_raw: list[dict[str, Any]] = []
            for p in raw_papers:
                if not isinstance(p, dict):
                    continue
                doi = str(p.get("doi") or "").strip()
                if not doi:
                    missing_doi += 1
                    continue
                normalized_raw.append(
                    {
                        "doi": doi,
                        "title": p.get("title") or doi,
                        "year": p.get("year"),
                        "journal": p.get("journal"),
                    }
                )
            raw_papers = normalized_raw

        if skip_downloaded and raw_papers:
            got_dois = download_jobs.downloaded_dois()
            final_papers: list[dict[str, Any]] = []
            for p in raw_papers:
                if download_jobs.same_paper(p["doi"]) & got_dois:
                    skipped_downloaded += 1
                else:
                    final_papers.append(p)
        else:
            final_papers = list(raw_papers)

        dl_title = str(params.get("title") or "").strip() or session_question or (
            target_session if target_session and target_session != "__draft__" else "文献下载"
        )
        preview_titles = [str(p.get("title") or p.get("doi") or "") for p in final_papers[:5]]
        params = {
            "papers": final_papers,
            "title": dl_title,
            "skipped_downloaded": skipped_downloaded,
            "missing_doi": missing_doi,
            "preview_titles": preview_titles,
        }
        if target_session and target_session != "__draft__":
            params["session"] = target_session

        summary = f"任务：{dl_title}（{len(final_papers)} 篇）"
        if skipped_downloaded:
            summary += f" | 跳过已有 {skipped_downloaded} 篇"
        if missing_doi:
            summary += f" | 缺 DOI {missing_doi} 篇"
    elif kind == "retry_download":
        from ..desktop import download_jobs

        job_id = str(params.get("job") or "").strip()
        mode = "publisher_queue" if params.get("mode") == "publisher_queue" else "failed"
        publisher = str(params.get("publisher") or "").strip()
        try:
            data = download_jobs.get(job_id) if job_id else {}
        except (OSError, ValueError):
            data = {}
        items = data.get("items") or []
        if mode == "publisher_queue":
            count = sum(
                1
                for it in items
                if it.get("status") == "queued"
                and (it.get("publisher") or download_jobs.OTHER_PUBLISHER) == publisher
            )
            summary = f"任务：{job_id} | 启动出版商队列：{publisher}（{count} 篇）"
        else:
            count = sum(1 for it in items if it.get("status") == "failed")
            summary = f"任务：{job_id} | 失败文献重试（{count} 篇）"
        params = {"job": job_id, "mode": mode, "count": count}
        if publisher:
            params["publisher"] = publisher
    elif kind == "zotero_push":
        summary = f"任务：{params.get('job', '')}"
        if params.get("collection"):
            summary += f" → 分类：{params['collection']}"
    elif kind == "batch_screen":
        target_session = str(params.get("session") or default_session)
        by_n: dict[int, dict[str, Any]] = {}
        if target_session and target_session != "__draft__" and db.session_exists(target_session):
            screening = db.load_screening(target_session)
            for it in screening.get("items") or screening.get("papers") or []:
                try:
                    item_n = int(it["n"])
                except (KeyError, TypeError, ValueError):
                    continue
                by_n[item_n] = it

        normalized_items: list[dict[str, Any]] = []
        for raw in params.get("items") or []:
            if not isinstance(raw, dict):
                continue
            try:
                n_val = int(raw["n"])
            except (KeyError, TypeError, ValueError):
                continue
            hit = by_n.get(n_val)
            if hit is None:
                continue
            entry: dict[str, Any] = {
                "n": n_val,
                "doi": hit.get("doi") or "",
                "title": hit.get("title") or "",
                "cur_relevance": hit.get("user_relevance") or hit.get("relevance") or "",
                "cur_decision": hit.get("decision"),
            }
            if "relevance" in raw and raw.get("relevance") not in (None, ""):
                entry["relevance"] = str(raw["relevance"])
            if "decision" in raw:
                dec = raw.get("decision")
                if isinstance(dec, str):
                    dec_norm = _DECISION_ALIASES.get(dec.strip().lower(), dec.strip().lower())
                    entry["decision"] = None if dec_norm == "undecided" or not dec_norm else dec_norm
                else:
                    entry["decision"] = None
            if "reject_reason" in raw and raw.get("reject_reason") not in (None, ""):
                entry["reject_reason"] = str(raw["reject_reason"])
            if "note" in raw and raw.get("note") not in (None, ""):
                entry["note"] = str(raw["note"])
            normalized_items.append(entry)

        reason_summary = str(params.get("summary") or "").strip()
        params = {
            "session": target_session,
            "summary": reason_summary,
            "items": normalized_items,
        }
        summary = f"共 {len(normalized_items)} 篇"
        if reason_summary:
            summary += f" | {reason_summary}"
    elif kind == "start_synthesis":
        from ..desktop import synthesis_jobs
        from ..extractors import synthesis

        target_session = str(params.get("session") or default_session).strip()
        norm_schema = synthesis.normalize_schema(params.get("schema"))
        raw_dois = params.get("dois")
        clean_dois = [str(d).strip() for d in raw_dois if str(d).strip()] if isinstance(raw_dois, list) else []
        pdf_count = 0
        if target_session and target_session != "__draft__" and db.session_exists(target_session):
            try:
                all_pdfs = synthesis_jobs.list_session_pdfs(target_session)
                available = [p for p in all_pdfs if p.get("pdf_exists")]
                if clean_dois:
                    wanted = {_norm_doi_or_lower(d) for d in clean_dois}
                    selected = [p for p in available if _norm_doi_or_lower(str(p.get("doi") or "")) in wanted]
                else:
                    selected = [
                        p for p in available
                        if p.get("decision") == "selected" or p.get("relevance") in ("高", "中")
                    ] or available
                pdf_count = len(selected)
            except Exception:
                pdf_count = 0

        user_summary = str(params.get("summary") or "").strip()
        out_params: dict[str, Any] = {
            "session": target_session,
            "schema": norm_schema,
            "pdf_count": pdf_count,
        }
        if clean_dois:
            out_params["dois"] = clean_dois
        params = out_params
        summary = f"会话：{target_session} | 共 {pdf_count} 篇已下载 PDF | {len(norm_schema)} 列"
        if user_summary:
            summary += f" | {user_summary}"
    elif kind == "add_steering_note":
        target_session = str(params.get("session") or default_session).strip()
        note = str(params.get("note") or "").strip()
        params = {"session": target_session, "note": note}
        summary = note[:120]
    else:
        terms = params.get("terms") or []
        summary = " / ".join(str(t) for t in terms)

    return {
        "id": uuid.uuid4().hex[:12],
        "kind": kind,
        "title": title,
        "summary": summary,
        "params": params,
        "status": "pending",
        "result": None,
    }

def execute_action(
    session_id: str,
    message_id: int,
    action_id: str,
    *,
    edited_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a pending confirmation card action and persist its outcome."""
    messages = db.list_agent_messages(session_id, limit=500)
    target_msg = next((m for m in messages if m["id"] == int(message_id)), None)
    if target_msg is None:
        raise ValueError(f"未找到消息：{message_id}")
    action = next(
        (a for a in (target_msg.get("actions") or []) if isinstance(a, dict) and a.get("id") == action_id),
        None,
    )
    if action is None:
        raise ValueError(f"未找到动作：{action_id}")
    if action.get("status") != "pending":
        raise ValueError(f"动作状态为 {action.get('status')}，无法执行")

    claimed = db.update_agent_action(
        message_id, action_id, "running", session_id=session_id, expected_status="pending"
    )
    if claimed is None:
        raise ValueError("动作已被执行、取消或正在执行中，无法重复执行")

    params = {**(action.get("params") or {}), **(edited_params or {})}
    kind = str(action.get("kind") or "")
    try:
        if kind == "start_search":
            from ..desktop import agent_runner

            form = dict(params)
            if form.get("queries") and not form.get("planned_queries"):
                form["planned_queries"] = form.pop("queries")
            if form.get("core_terms") and not form.get("planned_core_terms"):
                form["planned_core_terms"] = form.pop("core_terms")
            if session_id == "__draft__":
                form["from_draft"] = True
            result: Any = agent_runner.start(form)
        elif kind == "resume_search":
            from ..desktop import agent_runner

            target_session = str(params.get("session") or session_id)
            note = str(params.get("steering_note") or "").strip()
            if note:
                db.add_steering_note(target_session, note)
            batches = int(params.get("batches") or 0)
            result = agent_runner.resume(target_session, batches=batches)
        elif kind == "download":
            from ..desktop import download_jobs

            papers = list(params.get("papers") or [])
            title = str(params.get("title") or "文献下载")
            dl_session = params.get("session")
            if dl_session is None and session_id != "__draft__":
                dl_session = session_id
            result = download_jobs.start(papers, title, session=dl_session)
        elif kind == "retry_download":
            from ..desktop import download_jobs

            job_id = str(params.get("job") or "").strip()
            mode = str(params.get("mode") or "failed")
            if mode == "publisher_queue":
                publisher = str(params.get("publisher") or "").strip()
                if not publisher:
                    raise ValueError("启动出版商队列时必须指定 publisher")
                job_data = download_jobs.start_queue(job_id, publisher)
                result = {
                    "job": job_data.get("job") or job_id,
                    "mode": mode,
                    "publisher": publisher,
                    "message": f"已启动 {publisher} 队列下载",
                }
            else:
                job_data = download_jobs.retry_failed(job_id)
                new_job = job_data.get("job") or ""
                result = {
                    "job": new_job,
                    "mode": mode,
                    "count": len(job_data.get("items") or []),
                    "message": f"已创建重试下载任务 {new_job}",
                }
        elif kind == "zotero_push":
            from ..desktop import download_jobs

            job = str(params.get("job") or "")
            collection = params.get("collection")
            result = download_jobs.push_zotero(job, collection)
        elif kind == "add_glossary":
            terms = [str(t) for t in (params.get("terms") or [])]
            note = str(params.get("note") or "")
            result = glossary.add(terms, note=note)
        elif kind == "batch_screen":
            target_session = str(params.get("session") or session_id)
            raw_items = params.get("items") or []
            ops: list[dict[str, Any]] = []
            for it in raw_items:
                if not isinstance(it, dict):
                    continue
                op: dict[str, Any] = {
                    "doi": it.get("doi"),
                    "title": it.get("title"),
                }
                if "relevance" in it and it.get("relevance") not in (None, ""):
                    op["relevance"] = str(it["relevance"])
                if "decision" in it:
                    dec = it.get("decision")
                    if isinstance(dec, str):
                        dec_norm = _DECISION_ALIASES.get(dec.strip().lower(), dec.strip().lower())
                        op["decision"] = None if dec_norm == "undecided" or not dec_norm else dec_norm
                    else:
                        op["decision"] = None
                if "reject_reason" in it and it.get("reject_reason") not in (None, ""):
                    op["reject_reason"] = str(it["reject_reason"])
                ops.append(op)
            if not ops:
                raise ValueError("请至少保留 1 篇待调整的文献")
            res = db.batch_update_items(target_session, ops)
            result = {
                "updated": res.get("updated", len(ops)),
                "count": len(ops),
                "message": f"已更新 {len(ops)} 篇筛选记录",
            }
        elif kind == "start_synthesis":
            from ..desktop import synthesis_jobs

            target_session = str(params.get("session") or session_id).strip()
            if not target_session or target_session == "__draft__":
                raise ValueError("请先打开一个检索会话再启动对比表抽取")
            run_state = synthesis_jobs.start_synthesis(
                target_session,
                schema=params.get("schema"),
                dois=params.get("dois"),
            )
            result = {
                **run_state,
                "message": f"已启动 {run_state['total']} 篇文献的对比表抽取",
            }
        elif kind == "add_steering_note":
            target_session = str(params.get("session") or session_id).strip()
            note = str(params.get("note") or "").strip()
            if not note:
                raise ValueError("筛选偏好备注不能为空")
            saved_note = db.add_steering_note(target_session, note)
            result = {
                **saved_note,
                "message": "已保存筛选偏好备注",
            }
        else:
            raise ValueError(f"未知动作类型：{kind}")
    except Exception as exc:
        updated = db.update_agent_action(
            message_id, action_id, "failed", {"error": str(exc)}, session_id=session_id
        )
        return {"ok": False, "action": updated, "result": None, "error": str(exc)}
    except BaseException as exc:
        db.update_agent_action(
            message_id, action_id, "failed", {"error": f"{type(exc).__name__}: {exc}"}, session_id=session_id
        )
        raise

    stored_result = result if isinstance(result, dict) else {"value": result}
    updated = db.update_agent_action(
        message_id, action_id, "confirmed", stored_result, session_id=session_id
    )
    return {"ok": True, "action": updated, "result": result, "error": None}
