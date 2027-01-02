"""The tools the built-in agent may call, and the schemas the model sees.

They are thin wrappers over the functions the MCP server exposes, so the app's
own agent finds the same behaviour (same screening files, same sessions) as an
external Agent driving LitLoop through MCP.
"""

from __future__ import annotations

from typing import Any, Callable

from ..search import deep, screening
from ..search.quick import search_papers_v2
from ..terms import glossary, text as _terms_text


def _brief(paper: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for key in (
        "doi",
        "title",
        "year",
        "journal",
        "journal_rank",
        "cited_by_count",
        "is_oa",
        "retracted",
        "abstract_missing",
    ):
        if paper.get(key) not in (None, "", []):
            out[key] = paper[key]
    abstract = str(paper.get("abstract") or "").strip()
    if abstract:
        out["abstract"] = abstract[:800]
    return out


def search(query: str, limit: int = 10, sort: str | None = None,
           year_from: int | None = None, year_to: int | None = None,
           max_cas_zone: int | None = None, max_jcr_quartile: int | None = None,
           exclude_warning: bool = False) -> dict[str, Any]:
    """Quick search. Returns the papers plus how many were filtered out."""
    stats: dict[str, Any] = {}
    expansions: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {
        "limit": min(int(limit or 10), 50),
        "sort": sort,
        "year_from": year_from,
        "year_to": year_to,
        "stats": stats,
        "expansions": expansions,
    }
    if max_cas_zone is not None:
        kwargs["max_cas_zone"] = max_cas_zone
    if max_jcr_quartile is not None:
        kwargs["max_jcr_quartile"] = max_jcr_quartile
    if exclude_warning:
        kwargs["exclude_warning"] = True
    papers = search_papers_v2(query, **kwargs)
    return {"query": query, "count": len(papers), "papers": [_brief(p) for p in papers],
            "filtered": {k: v for k, v in stats.items() if v} or None,
            "glossary": expansions or None}


def lookup_glossary(query: str = "") -> dict[str, Any]:
    """Look up active user glossary entries and enabled built-in element pairs."""
    all_entries = glossary.in_use()
    q_raw = str(query or "").strip()
    q_plain = _terms_text.plain(q_raw)
    q_low = q_raw.lower()

    user_hits: list[dict[str, Any]] = []
    builtin_hits: list[dict[str, Any]] = []
    for entry in all_entries:
        if not isinstance(entry, dict):
            continue
        terms = [str(t).strip() for t in (entry.get("terms") or []) if str(t).strip()]
        if not terms:
            continue
        note = str(entry.get("note") or "").strip()
        if q_raw:
            matched = any(
                q_low in t.lower() or (q_plain and q_plain in _terms_text.plain(t))
                for t in terms
            ) or (note and q_low in note.lower())
            if not matched:
                continue
        row: dict[str, Any] = {
            "id": str(entry.get("id") or ""),
            "terms": terms,
            "source": str(entry.get("source") or ""),
        }
        if note:
            row["note"] = note
        if row["source"] == "builtin":
            builtin_hits.append(row)
        else:
            user_hits.append(row)

    matched_entries = (user_hits + builtin_hits)[:30]
    return {
        "query": q_raw,
        "count": len(matched_entries),
        "total_in_use": len(all_entries),
        "entries": matched_entries,
    }


def deep_search_start(question: str, queries: list[str], seeds: list[str],
                      core_terms: list[str] | None = None, criteria: list[str] | None = None,
                      must_find: list[str] | None = None, batch_size: int = 20) -> dict[str, Any]:
    """Build the candidate pool and return the first batch to screen."""
    return deep.start(question, queries, seeds, core_terms or [], criteria=criteria,
                      must_find=must_find, batch_size=batch_size)


def deep_search_next(session: str, force: bool = False) -> dict[str, Any]:
    """Fold the latest ratings in and serve the next batch."""
    return deep.next_batch(session, force=force)


def deep_search_rate(session: str, ratings: list[dict[str, Any]]) -> dict[str, Any]:
    """Save the agent's ratings for the latest batch by number."""
    return deep.rate(session, ratings)


def deep_search_status(session: str) -> dict[str, Any]:
    """What this session has read and found so far, and whether stopping is suggested."""
    return deep.status(session)


def screening_save(session: str = "", ratings: list[dict[str, Any]] | None = None,
                   question: str = "", criteria: list[str] | None = None) -> dict[str, Any]:
    """Record ratings ([{"doi", "relevance", "reason"}], relevance one of 高/中/低/不相关).

    Without ``session`` a new screening session is created, named by ``question``.
    """
    items = []
    for item in ratings or []:
        doi = str(item.get("doi") or "").strip()
        relevance = str(item.get("relevance") or "").strip()
        if not doi or relevance not in ("高", "中", "低", "不相关"):
            raise ValueError(f"评分不对：{item!r}（要 doi 和 高/中/低/不相关）")
        row = {"doi": doi, "relevance": relevance, "reason": str(item.get("reason") or "")}
        for key in ("title", "year", "journal", "journal_rank", "cited_by_count",
                    "abstract_missing", "retracted", "concern"):
            if item.get(key) not in (None, "", []):
                row[key] = item[key]
        items.append(row)
    if not items:
        raise ValueError("没有评分要保存")
    if session:
        question = question or str(screening.load(session).get("question") or "")
    elif not question.strip():
        raise ValueError("保存评分要带 session，或者给 question 当这次筛选的标题")
    saved = screening.save(question, items, criteria=criteria, session=session or None)
    return {"session": saved["session"], "added": saved["added"], "total": saved["total"],
            "by_relevance": saved["by_relevance"]}


TOOLS: list[dict[str, Any]] = [
    {"name": "search", "description": "快速检索文献，返回 DOI、标题、年份、期刊、被引数。",
     "parameters": {"type": "object", "properties": {
         "query": {"type": "string", "description": "检索式，可用 | 分隔同义词"},
         "limit": {"type": "integer", "description": "最多返回几篇，默认 10"},
         "sort": {"type": "string", "enum": ["cited", "date"], "description": "按被引或时间排序"},
         "year_from": {"type": "integer"}, "year_to": {"type": "integer"},
         "max_cas_zone": {"type": "integer", "description": "仅保留中科院分区 ≤ 此值的期刊"},
         "max_jcr_quartile": {"type": "integer", "description": "仅保留 JCR 分区 ≤ Q 此值的期刊"},
         "exclude_warning": {"type": "boolean", "description": "是否排除预警期刊"}},
         "required": ["query"]}},
    {"name": "lookup_glossary", "description": "查询当前启用的领域词表（用户同义词/缩写与内置化学元素），最多返回 30 条。",
     "parameters": {"type": "object", "properties": {
         "query": {"type": "string", "description": "按词条关键词筛选；留空列出前 30 条"}}}},
    {"name": "deep_search_start", "description": "建候选池并给出第一批待筛文献；需要 4–8 条英文检索词和 1–3 篇种子。",
     "parameters": {"type": "object", "properties": {
         "question": {"type": "string", "description": "用户的研究问题"},
         "queries": {"type": "array", "items": {"type": "string"}},
         "seeds": {"type": "array", "items": {"type": "string"}, "description": "种子 DOI"},
         "core_terms": {"type": "array", "items": {"type": "string"}},
         "criteria": {"type": "array", "items": {"type": "string"}},
         "must_find": {"type": "array", "items": {"type": "string"}},
         "batch_size": {"type": "integer", "description": "每批几篇，默认 20"}},
         "required": ["question", "queries", "seeds"]}},
    {"name": "deep_search_rate", "description": "按编号保存当前批次的深度检索评分：ratings=[{n, relevance, reason}]，relevance 为 高/中/低/不相关。",
     "parameters": {"type": "object", "properties": {
         "session": {"type": "string"},
         "ratings": {"type": "array", "items": {"type": "object", "properties": {
             "n": {"type": "integer"}, "relevance": {"type": "string"},
             "reason": {"type": "string"}},
             "required": ["n", "relevance"]}}},
         "required": ["session", "ratings"]}},
    {"name": "deep_search_next", "description": "提交这一批评分后取下一批。",
     "parameters": {"type": "object", "properties": {
         "session": {"type": "string"}, "force": {"type": "boolean"}},
         "required": ["session"]}},
    {"name": "deep_search_status", "description": "看这个会话读到第几篇、找到多少目标、是否建议停止。",
     "parameters": {"type": "object", "properties": {"session": {"type": "string"}},
                    "required": ["session"]}},
    {"name": "screening_save", "description": "保存一批评分：每篇给 doi、相关度（高/中/低/不相关）和一句理由。不传 session 会新建会话，这时要传 question。",
     "parameters": {"type": "object", "properties": {
         "session": {"type": "string", "description": "已有的筛选会话；新建时不传"},
         "question": {"type": "string", "description": "新建会话时的标题，通常就是检索问题"},
         "criteria": {"type": "array", "items": {"type": "string"}, "description": "纳入标准"},
         "ratings": {"type": "array", "items": {"type": "object", "properties": {
             "doi": {"type": "string"}, "relevance": {"type": "string"},
             "reason": {"type": "string"}, "title": {"type": "string"},
             "year": {"type": "integer"}, "journal": {"type": "string"}},
             "required": ["doi", "relevance"]}}},
         "required": ["ratings"]}},
]

FUNCTIONS: dict[str, Callable[..., Any]] = {
    "search": search,
    "lookup_glossary": lookup_glossary,
    "deep_search_start": deep_search_start,
    "deep_search_rate": deep_search_rate,
    "deep_search_next": deep_search_next,
    "deep_search_status": deep_search_status,
    "screening_save": screening_save,
}
