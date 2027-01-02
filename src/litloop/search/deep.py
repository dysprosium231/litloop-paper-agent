"""Deep search (stage 2): find the literature on a topic, not just the top hits.

The agent supplies a question, 4-8 English queries, 1-3 core terms and a few
seed papers. The plugin builds a candidate pool from two complementary
routes and hands it to the agent in ranked batches for screening:

* keyword route: every query's raw candidates (100 each, nothing cut);
* citation route: works that cite any of the seeds' references and mention a
  core term in title/abstract, plus the seeds' own references and citing works.

On the acceptance sets neither route alone found most targets, together they
did (docs/dev/TODO.md, 2026-10-15). The first batch is ranked by

    score = shared references with the seeds (anchored to the user's seeds)
            + 2 x queries the record fully matches

From then on a small model trained on every rating so far ranks the rest
(continuous active learning, see ``_rerank``), and missing abstracts of the
top candidates are fetched before ranking. Papers the agent rates 高 join the
seeds, so later batches follow what the user actually wants (snowballing). A batch with almost nothing relevant, or
the screening cap, ends the search with a stated reason.

Ratings live in the screening session (``litloop_screening``); this module
keeps the pool in SQLite (``pool_items`` + ``sessions.pool_state_json``, with
automatic import of legacy ``<session>.pool.json``).
"""

from __future__ import annotations

import json
import math
import random
import re
import sqlite3
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from . import screening
from .. import db, store
from ..desktop import translate
from ..config import load_config
from ..identifiers import canonical_doi
from ..log import get_logger

logger = get_logger()
_run = threading.local()  # the round being worked on in this thread, for progress reports


def _phase(name: str, total: int | None = None) -> None:
    p = getattr(_run, "progress", None)
    if p:
        p.phase(name, total)


def _step(done: int, total: int | None = None) -> None:
    p = getattr(_run, "progress", None)
    if p:
        p.step(done, total)

OPENALEX = "https://api.openalex.org/works"
_FIELDS = ("id,doi,title,publication_year,cited_by_count,referenced_works,"
           "abstract_inverted_index,primary_location,authorships,type")
# Not research papers: never worth a reader's time. Book chapters, theses and
# conference papers stay; the ranking model learns where they belong.
NON_PAPER = {"dataset", "paratext", "erratum", "reference-entry", "book-review", "editorial",
             "peer-review", "grant", "standard", "retraction", "supplementary-materials", "libguides"}
QUERY_WEIGHT = 2
EXACT_WEIGHT = 5.0  # a phrase from the exact pass sitting in the title (see the sweep in DECISIONS)
EXACT_MIN_COVER = 0.75  # ... and most of its words are there: all of a 2-4 word phrase
ABSTRACT_CHARS = 1200   # per paper in a batch; a batch of 20 stays under ~30 KB for the agent
PREFILL = 150          # fetch missing abstracts for this many top candidates before ranking
MIN_LABELS = (3, 5)    # positives (高 + seeds), negatives (中/低/不相关) before the model takes over
PSEUDO_NEGATIVES = 100
TITLE_WEIGHT = 0.3     # extra weight of each title word in the ranking model
KNEE_RATIO = 6         # stop when 高 per batch falls below 1/6 of the best batch
KNEE_PATIENCE = 2      # require consecutive low-yield batches before suggesting stop (SYNERGY: 0.475 -> 0.623)
WORKERS = 4            # parallel OpenAlex requests (each chunk of 50 ids is independent)
# OpenAlex budget guards (LitLoop's own choices, not official limits; the daily budget
# itself is in docs/reference/api-limits.md). A reference cited by thousands of on-topic papers
# (common in biomedicine) used to cost 50 credits for its 1000 most cited citers;
# one 2026-10-16 round spent 2184 credits this way.
SINGLE_REF_CAP = 200   # one reference over the cap: keep only its 200 most cited citers (one page)
ROUND_CREDITS = 800    # stop asking for more citers once a round has spent this many credits
RESERVE_CREDITS = 1000 # and leave this much of the daily budget for everything else


# --------------------------------------------------------------------------- OpenAlex

def _boolean_heavy(params: dict[str, Any]) -> bool:
    """OpenAlex allows only 5 requests/s for searches with more than five boolean operators."""
    text = " ".join(str(v) for v in params.values())
    return len(re.findall(r"\b(?:OR|AND|NOT)\b", text)) > 5


def _get(params: dict[str, Any], *, tries: int = 6) -> dict[str, Any]:
    """One OpenAlex request, paced and counted by ``quota``. A 429 is retried with
    growing waits; a spent daily budget (remaining 0) is reported plainly."""
    from .. import quota
    from .quick import _plain_session
    key = str(load_config().get("openalex_api_key") or "").strip()
    if key:
        params = {**params, "api_key": key}
    lane = ("openalex_boolean" if _boolean_heavy(params) else "openalex") + ("" if key else "_nokey")
    last: Exception | None = None
    for attempt in range(tries):
        wait = min(30.0, 1.5 * 2 ** attempt)
        try:
            with quota.slot(lane):
                r = _plain_session().get(OPENALEX, params=params, timeout=60)
            quota.record("openalex", r)
            remaining = r.headers.get("X-RateLimit-Remaining")
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429 and remaining == "0":
                hours = round(int(r.headers.get("X-RateLimit-Reset") or 0) / 3600, 1)
                raise RuntimeError(f"OpenAlex daily budget used up ({r.headers.get('X-RateLimit-Limit')} "
                                   f"credits); it resets in about {hours} h (midnight UTC)")
            if r.status_code == 429:
                wait = max(wait, float(r.headers.get("Retry-After") or 0))
            last = RuntimeError(f"OpenAlex HTTP {r.status_code}")
        except RuntimeError:
            raise
        except Exception as exc:  # network hiccup: retry
            last = exc
        time.sleep(wait)
    raise RuntimeError(f"OpenAlex request failed: {last}")


def _short(wid: str) -> str:
    return str(wid or "").rsplit("/", 1)[-1]


def _record(w: dict[str, Any]) -> dict[str, Any]:
    from .quick import _reconstruct_abstract
    src = ((w.get("primary_location") or {}).get("source") or {})
    return {
        "openalex": _short(w.get("id")),
        "doi": canonical_doi(w.get("doi")) or None,
        "title": w.get("title") or "",
        "year": w.get("publication_year"),
        "journal": src.get("display_name") or "",
        "issn": list(src.get("issn") or []),
        "authors": [((a.get("author") or {}).get("display_name") or "") for a in (w.get("authorships") or [])[:3]],
        "cited_by_count": w.get("cited_by_count") or 0,
        "abstract": _reconstruct_abstract(w.get("abstract_inverted_index")),
        "refs": [_short(r) for r in (w.get("referenced_works") or [])],
        "type": w.get("type") or "",
    }


def _year_filter(year_from: int | None, year_to: int | None) -> list[str]:
    out = []
    if year_from:
        out.append(f"from_publication_date:{year_from}-01-01")
    if year_to:
        out.append(f"to_publication_date:{year_to}-12-31")
    return out


def _parallel(fn, args: list) -> list:
    """``[fn(a) for a in args]`` with WORKERS threads, results in order and concatenated."""
    if len(args) <= 1:
        return [x for a in args for x in fn(a)]
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        return [x for part in ex.map(fn, args) for x in part]


def _chunks(values: list[str], n: int = 50) -> list[list[str]]:
    return [values[i:i + n] for i in range(0, len(values), n)]


def _by_filter(field: str, values: list[str], extra: list[str] | None = None) -> list[dict[str, Any]]:
    """Fetch works whose ``field`` is any of ``values`` (50 per request)."""
    def one(chunk: list[str]) -> list[dict[str, Any]]:
        flt = ",".join([f"{field}:" + "|".join(chunk)] + (extra or []))
        return _get({"filter": flt, "per-page": 50, "select": _FIELDS}).get("results") or []
    return [_record(w) for w in _parallel(one, _chunks(values))]


def _pages(flt: str, max_records: int, *, split_over: bool = False) -> list[dict[str, Any]] | None:
    """Up to ``max_records`` works matching ``flt``, most cited first, so a cut drops the least cited.

    With ``split_over``, return None as soon as the first page shows more than
    ``max_records`` matches, so the caller can split the query instead; the
    first page already carries the count, so no separate count request is
    needed (each topic-search request costs 10 OpenAlex credits).
    """
    # Cursor paging past the first page needs an API key; without one, page numbers
    # (allowed up to 10,000 results) do the same job.
    keyed = bool(str(load_config().get("openalex_api_key") or "").strip())
    out, cursor, page = [], "*", 1
    while len(out) < max_records:
        params = {"filter": flt, "per-page": 200, "select": _FIELDS, "sort": "cited_by_count:desc"}
        params.update({"cursor": cursor} if keyed else {"page": page})
        d = _get(params)
        meta = d.get("meta") or {}
        if split_over and page == 1 and (meta.get("count") or 0) > max_records:
            return None
        rows = d.get("results") or []
        out += rows
        page += 1
        cursor = meta.get("next_cursor")
        if not rows or (keyed and not cursor) or len(out) >= (meta.get("count") or 0):
            break
    return [_record(w) for w in out[:max_records]]


def _citing(work_ids: list[str], years: list[str], max_records: int = 400) -> list[dict[str, Any]]:
    return _parallel(lambda chunk: _pages(",".join(["cites:" + "|".join(chunk)] + years), max_records),
                     _chunks(work_ids))


def _topic_search(term: str, glossary_alts: dict[str, list[str]] | None = None) -> str:
    """Core term -> OpenAlex search text. Words must all appear; ``a|b`` means either.

    Papers often write only the abbreviation ("Al/SiC"), so the agent writes
    "Al|aluminum SiC"; British spellings are added here, giving
    "(Al OR aluminum OR aluminium) AND SiC". The user's glossary adds its other
    terms to a word it knows (``glossary_alts``, from ``_glossary_expansions``),
    a phrase in quotes: "(PDC OR \"polymer-derived ceramic\") AND aerogel".
    """
    from ..terms.spelling import variants
    from .quick import protect_slash_compounds
    groups = []
    for w in term.replace(",", " ").split():
        alts = [v for a in w.split("|") if a for v in variants(a)]
        for a in w.split("|"):
            for g in (glossary_alts or {}).get(a.lower(), []):
                alts += [f'"{g}"'] if (" " in g or "-" in g) else variants(g)
        if alts:
            groups.append(list(dict.fromkeys(alts)))
    if all(len(g) == 1 for g in groups):
        expr = " ".join(g[0] for g in groups)
    else:
        expr = " AND ".join(("(" + " OR ".join(g) + ")") if len(g) > 1 else g[0] for g in groups)
    return protect_slash_compounds(expr)


def _budget_ok(credits0: int) -> bool:
    """True while this round may still spend OpenAlex credits (see ROUND_CREDITS, RESERVE_CREDITS)."""
    from .. import quota
    if quota.spent("openalex") - credits0 >= ROUND_CREDITS:
        return False
    remaining = (quota.summary().get("openalex") or {}).get("remaining")
    return remaining is None or remaining > RESERVE_CREDITS


def _time_exceeded(deadline: float | None, reserve_s: float = 0.0) -> bool:
    """True when wall-clock time has reached the soft deadline minus ``reserve_s``."""
    return deadline is not None and time.time() >= (deadline - reserve_s)


def _cites_refs_on_topic(ref_ids: list[str], core_terms: list[str], years: list[str],
                         max_records: int = 1000, credits0: int | None = None,
                         glossary_alts: dict[str, list[str]] | None = None,
                         deadline: float | None = None,
                         ) -> tuple[list[dict[str, Any]], set[str]]:
    """Works citing any of ``ref_ids`` whose title/abstract mentions every core term.

    Each core term is one concept the paper must mention (``a|b`` = either);
    the terms are joined into one search, so ["lanthanide|europium",
    "drug|doxorubicin"] means rare earth AND drug. (Until 2026-10-16 each term
    was a separate search and a paper matching any one was kept, which let
    27,000 drug-delivery papers without rare earths into one pool.)
    ``ref_ids`` come most important first. Returns the works and the references
    actually asked about: once the round's credit budget or soft time budget is
    spent, the rest are left for a later round.
    """
    from .. import quota
    credits0 = quota.spent("openalex") if credits0 is None else credits0
    term = " ".join(t.strip() for t in core_terms or [] if t.strip())
    jobs = [(term, chunk) for chunk in _chunks(ref_ids)]

    def flt(term: str, chunk: list[str]) -> str:
        topic = [f"title_and_abstract.search:{_topic_search(term, glossary_alts)}"] if term else []
        return ",".join(["cites:" + "|".join(chunk)] + topic + years)

    def one(job: tuple[str, list[str]]) -> list[tuple[bool, list[dict[str, Any]]]]:
        term, chunk = job
        single = len(chunk) == 1
        got = _pages(flt(term, chunk), SINGLE_REF_CAP if single else max_records, split_over=not single)
        return [(True, [])] if got is None else [(False, got)]

    out: list[dict[str, Any]] = []
    asked: set[str] = set()
    _step(0, len(ref_ids))
    try:
        while jobs:  # a query over the cap is split in halves; a few jobs at a time, budget permitting
            if not _budget_ok(credits0) or _time_exceeded(deadline, reserve_s=5.0):
                break
            wave, jobs = jobs[:WORKERS * 2], jobs[WORKERS * 2:]
            again = []
            for (term, chunk), (split, got) in zip(wave, _parallel(one, wave)):
                if split:
                    half = len(chunk) // 2
                    again += [(term, chunk[:half]), (term, chunk[half:])]
                else:
                    out += got
                    asked.update(chunk)
            _step(len(asked))
            jobs = again + jobs  # finish the halves of important references first
    except BaseException as exc:
        if out or asked:
            exc._partial_expand = (out, asked)  # type: ignore[attr-defined]
        raise
    return out, asked


# --------------------------------------------------------------------------- pool

def _keyword_candidates(queries: list[str], year_from: int | None, year_to: int | None) -> dict[str, list[dict]]:
    from .quick import _collect

    def one(q: str) -> list[dict[str, Any]]:
        try:
            return _collect(q, 100, 100, year_from, year_to, None, None, None, expand_glossary=False)
        except Exception as exc:
            logger.warning("deep search: query %r failed (%s)", q, exc)
            return []

    with ThreadPoolExecutor(max_workers=4) as ex:
        return dict(zip(queries, ex.map(one, queries)))


_FILLER = frozenset("""
a an and as at by for from in into of on or the their to via with using used study studies
effect effects new based nano vitro vivo application applications
""".split())

_FUNCTIONS = ("drug", "delivery", "release", "loading", "imaging", "therapy", "antioxidant",
              "cytotoxicity", "bioactivity", "carrier")


def _exact_terms(queries: list[str], core_terms: list[str]) -> list[str]:
    """Two- and three-word phrases to AND together instead of ranking by overlap.

    OpenAlex's ``search`` ranks by how many words match, so a long query buries
    papers that use one different word: a query saying "cerium oxide" missed a
    paper titled "cerium dioxide nanoparticles" among the first hundred. ANDing
    two or three words shrinks the result set to a few hundred and puts it back
    in view (2026-11-07: the two rare-earth targets the keyword route never
    found sat at ranks 34 and 3 this way).
    """
    known = {a.lower() for term in core_terms for w in term.replace(",", " ").split()
             for a in w.split("|") if a}
    out: list[str] = []
    for q in queries:
        raw_words = re.split(r"[^0-9a-z\u4e00-\u9fff/-]+", q.lower())
        words = [w.strip("/") for w in raw_words if w.strip("/") and w.strip("/") not in _FILLER]
        if not words:
            continue
        out.append(" ".join(words[:3]))
        element = next((w for w in words if w in known), "")
        function = next((w for w in words if w in _FUNCTIONS), "")
        if element and function and element != function:
            out.append(f"{element} nanoparticle {function}")
    seen: list[str] = []
    for t in out:
        if t and t not in seen:
            seen.append(t)
    return seen[:16]


def _exact_candidates(terms: list[str], year_from: int | None, year_to: int | None) -> dict[str, list[dict]]:
    """Up to 60 most cited works whose title or abstract has every word of ``term``."""
    from .quick import protect_slash_compounds
    years = _year_filter(year_from, year_to)

    def one(term: str) -> list[dict[str, Any]]:
        flt = ",".join([f"title_and_abstract.search:{protect_slash_compounds(term)}"] + years)
        try:
            return _pages(flt, 60, split_over=False) or []
        except Exception as exc:
            logger.warning("deep search: exact query %r failed (%s)", term, exc)
            return []

    with ThreadPoolExecutor(max_workers=3) as ex:
        return dict(zip(terms, ex.map(one, terms)))


def _exact_terms_of(rec: dict[str, Any]) -> list[str]:
    """The and-style phrases that found this record (``_exact_terms`` wrote them into ``via``)."""
    return [v[len("exact: "):] for v in (rec.get("via") or []) if v.startswith("exact: ")]


def _title_cover(rec: dict[str, Any], terms: list[str]) -> float:
    """Best share of a phrase's words that the title itself carries (0 when it has none)."""
    from ..terms.text import plain, singular
    if not terms:
        return 0.0
    title = {singular(w) for w in plain(rec.get("title") or "").split()}
    best = 0.0
    for term in terms:
        words = [singular(w) for w in plain(term).split() if w]
        if words:
            best = max(best, sum(1 for w in words if w in title) / len(words))
    return best


def _key(rec: dict[str, Any]) -> str:
    return rec.get("doi") or ("oa:" + rec["openalex"] if rec.get("openalex") else "")


def _add(pool: dict[str, dict], rec: dict[str, Any], via: str) -> None:
    doi = rec.get("doi") or ""
    if doi.startswith("10.1002/ange."):  # Angewandte's German edition: same article as 10.1002/anie.*
        rec = {**rec, "doi": "10.1002/anie." + doi[len("10.1002/ange."):]}
    k = _key(rec)
    if not k or not rec.get("title") or rec.get("type") in NON_PAPER:
        return
    have = pool.get(k)
    if have is None:
        pool[k] = {**rec, "via": [via]}
        return
    for field in ("abstract", "journal", "openalex", "refs", "year", "issn", "authors"):
        if not have.get(field) and rec.get(field):
            have[field] = rec[field]
    if via != "metadata" and via not in have["via"]:  # a metadata lookup is not a way of finding it
        have["via"].append(via)


_PREPRINT_VENUE_MARKERS = (
    "ssrn", "research square", "arxiv", "chemrxiv", "biorxiv", "medrxiv", "preprint",
)


def _is_preprint_record(rec: dict[str, Any]) -> bool:
    from ..terms.text import plain
    from .quick import _is_preprint
    if _is_preprint(rec):
        return True
    if str(rec.get("type") or "").strip().lower() == "preprint":
        return True
    journal_norm = plain(rec.get("journal") or "")
    return any(marker in journal_norm for marker in _PREPRINT_VENUE_MARKERS)


def _first_author_surname(rec: dict[str, Any]) -> str:
    from ..terms.text import STOPWORDS, ascii_dashes, plain
    authors = rec.get("authors") or []
    first = authors[0] if authors else ""
    if isinstance(first, dict):
        first = first.get("family") or first.get("name") or ""
    tokens = re.findall(r"[a-z]+", plain(ascii_dashes(str(first))))
    meaningful = [t for t in tokens if t not in STOPWORDS]
    return meaningful[-1] if meaningful else (tokens[-1] if tokens else "")


def _years_close(y1: Any, y2: Any) -> bool:
    try:
        if y1 is None or y2 is None or y1 == "" or y2 == "":
            return True
        return abs(int(y1) - int(y2)) <= 1
    except (TypeError, ValueError):
        return True


def _dedupe_pool(pool: dict[str, dict[str, Any]], *, protected_keys: set[str] | None = None) -> int:
    """Secondary deduplication by title_key + first-author surname (+ year within 1).

    Prefers formal journal publications over SSRN / Research Square / arXiv / preprint
    duplicates and folds missing metadata and ``via`` provenance into the surviving entry.
    """
    from ..terms.text import ascii_dashes, title_key
    protected = protected_keys or set()
    groups: dict[tuple[str, str], list[str]] = {}
    for k, rec in pool.items():
        tkey = title_key(ascii_dashes(rec.get("title") or ""))
        surname = _first_author_surname(rec)
        if len(tkey) < 16 or not surname:
            continue
        groups.setdefault((tkey, surname), []).append(k)

    removed = 0
    for keys in groups.values():
        if len(keys) < 2:
            continue
        clusters: list[list[str]] = []
        for k in keys:
            yr = pool[k].get("year")
            placed = False
            for cl in clusters:
                if any(_years_close(yr, pool[ck].get("year")) for ck in cl):
                    cl.append(k)
                    placed = True
                    break
            if not placed:
                clusters.append([k])

        for cl in clusters:
            if len(cl) < 2:
                continue

            def _rank_key(k: str) -> tuple[int, int, int, int, int, int]:
                rec = pool[k]
                return (
                    0 if _is_preprint_record(rec) else 1,
                    1 if rec.get("doi") else 0,
                    1 if rec.get("journal") else 0,
                    int(rec.get("cited_by_count") or 0),
                    1 if rec.get("abstract") else 0,
                    1 if k in protected else 0,
                )

            winner_key = max(cl, key=_rank_key)
            winner = pool[winner_key]
            for loser_key in cl:
                if loser_key == winner_key or loser_key in protected:
                    continue
                loser = pool.pop(loser_key, None)
                if loser is None:
                    continue
                removed += 1
                for field in ("abstract", "journal", "openalex", "refs", "year", "issn", "authors"):
                    if not winner.get(field) and loser.get(field):
                        winner[field] = loser[field]
                winner["cited_by_count"] = max(
                    int(winner.get("cited_by_count") or 0),
                    int(loser.get("cited_by_count") or 0),
                )
                winner_via = winner.setdefault("via", [])
                for v in loser.get("via") or []:
                    if v not in winner_via:
                        winner_via.append(v)
                if _is_preprint_record(loser) and loser.get("doi"):
                    winner.setdefault("preprint_doi", loser["doi"])
    return removed


def _score(state: dict[str, Any]) -> None:
    """Formula score: anchored coupling + QUERY_WEIGHT x fully matched queries.

    References of the user's own seeds count fully; references that only
    snowballed seeds cite count by how many seeds share them (1/3 each, at most
    1), so a seed set drifting toward a neighbouring topic cannot outvote the
    original intent.
    """
    from .quick import _match_tier
    pool = state["pool"]
    seed_refs = set(state["seed_refs"])
    orig_refs = {r for s in _orig_seeds(state) for r in (pool.get(s, {}).get("refs") or [])}
    seed_df = Counter(r for s in state["seeds"] for r in set(pool.get(s, {}).get("refs") or []))
    # Matching every query against every record is most of the cost; a record's
    # hits only change with its text or the queries, so only new or changed ones are matched.
    cache = _cache(state)["hits"]
    queries = tuple(state["queries"])
    # A query's glossary variants ("PDC aerogel" -> "polymer-derived ceramic aerogel")
    # count as the query: a paper matching either has matched it once.
    variants = state.get("query_variants") or {}
    sig = (queries, tuple(tuple(variants.get(q) or ()) for q in queries))
    stale = {k: r for k, r in pool.items() if cache.get(k, (None,))[0] != (sig, _text_sig(r))}
    fresh = {k: 0 for k in stale}
    for q in queries:
        rows = [{"title": r["title"], "abstract": r.get("abstract") or "", "_k": k} for k, r in stale.items()]
        hit = set()
        for form in [q, *(variants.get(q) or [])]:
            hit |= {row["_k"] for row in _match_tier(rows, form) if row["_tier"] == 0}
        for k in hit:
            fresh[k] += 1
    for k, n in fresh.items():
        cache[k] = ((sig, _text_sig(stale[k])), n)
    hits = {k: cache[k][1] for k in pool}
    for k, r in pool.items():
        shared = [ref for ref in (r.get("refs") or []) if ref in seed_refs]
        r["coupling"] = len(shared)
        r["anchored"] = round(sum(1.0 if ref in orig_refs else min(1.0, seed_df[ref] / 3) for ref in shared), 2)
        r["query_hits"] = hits[k]
        cover = _title_cover(r, _exact_terms_of(r))
        r["phrase"] = round(cover, 2)
        r["score"] = (r["anchored"] + QUERY_WEIGHT * r["query_hits"]
                      + (EXACT_WEIGHT if cover >= EXACT_MIN_COVER - 1e-9 else 0.0))
        r["rank"] = r["score"]


_CACHES: dict[str, dict[str, dict]] = {}  # session -> per-record results that depend only on the record's text
_CACHES_LOCK = threading.Lock()


def _cache(state: dict[str, Any]) -> dict[str, dict]:
    """In memory only: a restarted server simply recomputes.

    Query hits (one number per paper) are kept for the latest 4 sessions; the
    token counts (measured 2026-10-18: about 37 MB for 7,309 papers, 270 MB for
    52,668) only for the session in use.
    """
    session = str(state.get("session") or "")
    with _CACHES_LOCK:
        c = _CACHES.pop(session, None) or {"hits": {}, "tokens": {}}
        for other in _CACHES.values():
            other["tokens"] = {}
        _CACHES[session] = c  # most recent last
        while len(_CACHES) > 4:
            _CACHES.pop(next(iter(_CACHES)))
        return c


_SESSION_LOCKS: dict[str, threading.Lock] = {}


def _session_lock(session: str) -> threading.Lock:
    """One round at a time per session (the app's 继续检索 and the agent's next
    could otherwise rank the same pool, and its caches, at once)."""
    with _CACHES_LOCK:
        if session not in _SESSION_LOCKS and len(_SESSION_LOCKS) >= 50:
            for old in [s for s, lk in _SESSION_LOCKS.items() if not lk.locked()]:
                del _SESSION_LOCKS[old]  # idle sessions' locks: made again if needed
        return _SESSION_LOCKS.setdefault(session, threading.Lock())


def _text_sig(r: dict[str, Any]) -> int:
    return hash((r.get("title") or "", r.get("abstract") or ""))


def _orig_seeds(state: dict[str, Any]) -> list[str]:
    return state.get("orig_seeds") or state["seeds"][:3]


# --------------------------------------------------------------------------- ranking model
#
# Continuous active learning, the usual way screening tools for systematic
# reviews rank: after every batch, train a small logistic regression on all
# ratings so far (高 and the seeds against 中/低/不相关, plus a random sample of
# unscreened papers standing in as negatives) and rank the rest by it.
# Negative ratings pull the ranking back when snowballing drifts. On the
# SiC/Al set, after the first 90 ratings, the 6 targets still unscreened
# ranked [18, 39, 68, 70, 98, 1196] by the old formula and [9, 19, 30, 38, 52,
# 56] by the model (docs/dev/TODO.md, 2026-10-15).

_WORD = re.compile(r"[a-z][a-z0-9]+")


def _tokens(rec: dict[str, Any]) -> Counter:
    from ..terms.spelling import to_us
    from ..terms.text import RANKING_STOPWORDS, stem
    words = (rec.get("title") or "") + " " + (rec.get("abstract") or "")
    return Counter(stem(w) for w in _WORD.findall(to_us(words)) if w not in RANKING_STOPWORDS)


def _title_tokens_and_bigrams(title: str) -> tuple[list[str], list[str]]:
    from ..terms.spelling import to_us
    from ..terms.text import RANKING_STOPWORDS, stem
    seq = [stem(w) for w in _WORD.findall(to_us(title or "")) if w not in RANKING_STOPWORDS]
    bigrams = [f"{seq[i]}_{seq[i + 1]}" for i in range(len(seq) - 1)]
    return list(dict.fromkeys(seq)), list(dict.fromkeys(bigrams))


def _features(state: dict[str, Any]) -> dict[str, dict[str, float]]:
    pool = state["pool"]
    cache = _cache(state)["tokens"]
    docs, titles, bigrams = {}, {}, {}
    for k, r in pool.items():
        sig = _text_sig(r)
        hit = cache.get(k)
        if hit is None or hit[0] != sig or len(hit) < 4:
            t_words, t_bi = _title_tokens_and_bigrams(r.get("title") or "")
            hit = cache[k] = (sig, _tokens(r), t_words, t_bi)
        docs[k], titles[k], bigrams[k] = hit[1], hit[2], hit[3]
    df = Counter(w for c in docs.values() for w in c)
    bi_df = Counter(b for bs in bigrams.values() for b in bs)
    n, nq = len(pool), max(1, len(state["queries"]))
    idf_scale = max(1.0, math.log(max(2, n)))
    out = {}
    for k, c in docs.items():
        v = {w: (1 + math.log(m)) * math.log(n / df[w]) for w, m in c.items() if df[w] >= 2}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        v = {w: x / norm for w, x in v.items()}
        r = pool[k]
        # Title words keep full TITLE_WEIGHT; title bigrams (df >= 2) capture multi-word concepts.
        for w in titles[k]:
            v["t:" + w] = TITLE_WEIGHT
        for b in bigrams[k]:
            if bi_df[b] >= 2:
                v["b:" + b] = 0.25 * (math.log(n / bi_df[b]) / idf_scale)
        v["_coupling"] = math.log1p(r.get("anchored", 0)) / 3
        v["_queries"] = r.get("query_hits", 0) / nq
        v["_no_abstract"] = 0.0 if r.get("abstract") else 1.0
        out[k] = v
    return out


def _train(examples: list[tuple[dict[str, float], int]], epochs: int = 60, lr: float = 0.5,
           l2: float = 1e-3) -> Counter:
    w: Counter = Counter()
    for _ in range(epochs):
        for v, y in examples:
            z = sum(w[f] * x for f, x in v.items()) + w["_bias"]
            g = 1 / (1 + math.exp(-max(-30.0, min(30.0, z)))) - y
            for f, x in v.items():
                w[f] -= lr * (g * x + l2 * w[f])
            w["_bias"] -= lr * g
    return w


def _rerank(state: dict[str, Any], rated: dict[str, str]) -> str:
    """Set every record's ``rank``; returns "model" or "formula"."""
    pool, seeds = state["pool"], set(state["seeds"])
    pos = {k for k, r in rated.items() if r == "高" and k in pool} | {k for k in seeds if k in pool}
    neg = [k for k, r in rated.items() if r != "高" and k in pool]
    if len(pos) < MIN_LABELS[0] or len(neg) < MIN_LABELS[1]:
        for r in pool.values():
            r["rank"] = r.get("score", 0)
        return "formula"
    rng = random.Random(len(rated))  # same ratings, same ranking
    unscreened = sorted(k for k in pool if k not in rated and k not in seeds)
    pseudo = rng.sample(unscreened, min(PSEUDO_NEGATIVES, len(unscreened)))
    feats = _features(state)
    examples = [(feats[k], 1) for k in sorted(pos)] + [(feats[k], 0) for k in neg + pseudo]
    rng.shuffle(examples)
    w = _train(examples)
    for k, r in pool.items():
        r["rank"] = round(sum(w[f] * x for f, x in feats[k].items()) + w["_bias"], 4)
    return "model"


def _prefill_abstracts(state: dict[str, Any], rated: dict[str, str]) -> int:
    """Fetch abstracts for the top unscreened candidates that lack one, once each.

    Ranking reads abstracts, so a paper without one used to sink and never
    reach a batch, which is where its abstract would have been fetched.
    """
    return _prefill_fetch(_prefill_pick(state, rated))


def _prefill_pick(state: dict[str, Any], rated: dict[str, str]) -> list[dict[str, Any]]:
    """The PREFILL best-ranked unscreened records that still lack an abstract."""
    # Pick among the papers that lack one: they rank low for that very reason, so
    # taking the overall top PREFILL would reach almost none of them.
    todo = [r for k in _ranked(state) if k not in rated
            for r in [state["pool"][k]] if not r.get("abstract") and not r.get("abstract_tried") and r.get("doi")]
    return todo[:PREFILL]


def _prefill_fetch(todo: list[dict[str, Any]]) -> int:
    """Fill abstracts into these records in place; returns how many were found."""
    from .abstracts import fill_abstracts
    if not todo:
        return 0
    _phase("abstracts", len(todo))
    # Scopus answers about 3 papers a second at its allowed pace: budget for that.
    fill_abstracts(todo, load_config(), budget_s=min(90.0, max(30.0, len(todo) / 3)), progress=_step)
    for r in todo:
        if r.get("abstract") or r.pop("abstract_decided", False):
            r["abstract_tried"] = True  # undecided ones (timeout, throttled) are asked again next round
    return sum(1 for r in todo if r.get("abstract"))


def _pool_path(session: str):
    return screening.screening_dir() / f"{session}.pool.json"


def has_pool(session: str) -> bool:
    """Return True if a deep-search candidate pool exists for the session."""
    return db.has_pool(session)


def _load(session: str) -> dict[str, Any]:
    return db.load_pool_state(session)


def _save(state: dict[str, Any]) -> None:
    db.save_pool_state(state)


def _expand(state: dict[str, Any], new_seed_keys: list[str], *, deadline: float | None = None) -> int:
    """Add citation-route candidates for new seeds; returns how many records were added."""
    pool = state["pool"]
    years = _year_filter(state.get("year_from"), state.get("year_to"))
    from .. import quota
    credits0 = quota.spent("openalex")
    seeds = [pool[k] for k in new_seed_keys if k in pool]
    # References shared by more seeds (the user's own seeds count double) are asked first,
    # so a spent budget drops the least informative ones; they stay for a later round.
    orig = set(_orig_seeds(state))
    weight = Counter(r for k in set(state["seeds"]) | set(new_seed_keys) if k in pool
                     for r in set(pool[k].get("refs") or []) for _ in range(2 if k in orig else 1))
    all_seeds = seeds + [pool[k] for k in state["seeds"] if k in pool]
    new_refs = sorted({r for s in all_seeds for r in (s.get("refs") or [])} - set(state["queried_refs"]),
                      key=lambda r: (-weight[r], r))
    before = len(pool)
    asked: set[str] = set()
    _phase("expand", len(new_refs))
    try:
        if new_refs:
            if _time_exceeded(deadline, reserve_s=5.0):
                state["budget_trimmed"] = True
            else:
                for rec in _by_filter("openalex", new_refs, years):
                    _add(pool, rec, "seed_reference")
                if _time_exceeded(deadline, reserve_s=5.0):
                    state["budget_trimmed"] = True
                else:
                    got, asked = _cites_refs_on_topic(
                        new_refs, state["core_terms"], years, credits0=credits0,
                        glossary_alts=state.get("glossary_alts"), deadline=deadline,
                    )
                    for rec in got:
                        _add(pool, rec, "cites_seed_references")
                    if len(asked) < len(new_refs) and _time_exceeded(deadline, reserve_s=5.0):
                        state["budget_trimmed"] = True
        seed_ids = [s["openalex"] for s in seeds if s.get("openalex")]
        if seed_ids and _budget_ok(credits0):
            if _time_exceeded(deadline, reserve_s=5.0):
                state["budget_trimmed"] = True
            else:
                for rec in _citing(seed_ids, years):
                    _add(pool, rec, "cites_seed")
    except BaseException as exc:
        partial = getattr(exc, "_partial_expand", None)
        if partial:
            partial_got, partial_asked = partial
            for rec in partial_got:
                _add(pool, rec, "cites_seed_references")
            asked |= partial_asked
        state["deferred_refs"] = len(new_refs) - len(asked)
        state["queried_refs"] = sorted(set(state["queried_refs"]) | asked)
        state["seed_refs"] = sorted(set(state["seed_refs"]) | {r for s in seeds for r in (s.get("refs") or [])})
        if state.get("session"):
            _save(state)
        raise
    deferred = len(new_refs) - len(asked)
    state["deferred_refs"] = deferred
    if deferred:
        logger.info("deep search: OpenAlex budget for this round used; %d references left for later", deferred)
    state["queried_refs"] = sorted(set(state["queried_refs"]) | asked)
    state["seed_refs"] = sorted(set(state["seed_refs"]) | {r for s in seeds for r in (s.get("refs") or [])})
    for k in new_seed_keys:
        if k not in state["seeds"]:
            state["seeds"].append(k)
    return len(pool) - before


# --------------------------------------------------------------------------- public

def _core_term_notes(core_terms: list[str]) -> list[str]:
    """Warnings about core terms that would make the citation route far too broad."""
    from ..terms.glossary import AMBIGUOUS_SYMBOLS
    alts = {a.lower() for term in core_terms for w in term.replace(",", " ").split() for a in w.split("|") if a}
    loose = sorted(alts & AMBIGUOUS_SYMBOLS)
    if not loose:
        return []
    return ["core_terms contain element symbols that are also common words (" + ", ".join(loose)
            + "; search ignores case): write the element's full name instead"]


def start(question: str, queries: list[str], seeds: list[str], core_terms: list[str], *,
          criteria: list[str] | None = None, must_find: list[str] | None = None,
          year_from: int | None = None, year_to: int | None = None,
          batch_size: int = 20, cap: int = 200,
          time_budget_s: float = 90.0) -> dict[str, Any]:
    """Build the pool and return the first batch to screen."""
    if not queries:
        raise ValueError("give 4-8 English queries")
    if not seeds:
        raise ValueError("give 1-3 seed DOIs (papers the user already knows are on topic)")
    t0 = time.time()
    deadline = (t0 + float(time_budget_s)) if (time_budget_s and float(time_budget_s) > 0) else None
    from .. import __version__
    session = screening.save(question, [], criteria=criteria, query=" | ".join(queries), mode="deep",
                             search_params={"core_terms": core_terms, "seeds": seeds,
                                            "year_from": year_from, "year_to": year_to,
                                            "sources": ["openalex"], "litloop_version": __version__})["session"]
    _run.progress = store.Progress(session, "start")
    try:
        return _start(session, t0, question, queries, seeds, core_terms, must_find, year_from, year_to,
                      batch_size, cap, deadline=deadline)
    except BaseException as exc:
        _run.progress.finish("failed", error=str(exc) or type(exc).__name__)
        raise
    finally:
        _run.progress = None


def _start(session: str, t0: float, question: str, queries: list[str], seeds: list[str],
           core_terms: list[str], must_find: list[str] | None, year_from: int | None, year_to: int | None,
           batch_size: int, cap: int, *, deadline: float | None = None) -> dict[str, Any]:
    query_variants, glossary_alts, glossary_used = _glossary_expansions(queries, core_terms)
    all_queries = list(dict.fromkeys(queries + [v for q in queries for v in query_variants.get(q, [])]))
    years = _year_filter(year_from, year_to)
    pool: dict[str, dict] = {}
    budget_trimmed = False
    seed_recs = _by_filter("doi", [canonical_doi(s) for s in seeds])
    for rec in seed_recs:
        _add(pool, rec, "seed")
    # Off by default: measured 2026-11-07 on the rare-earth set, it puts 8 of the 9 targets
    # into the pool but the ranking buries them again (the read window found 1 instead of 2).
    # See docs/dev/decisions/2027.md; keep it for experiments until the scorer can tell the hits apart.
    exact_terms = _exact_terms(queries, core_terms) if load_config().get("deep_exact_queries") else []
    _phase("keywords", len(all_queries) + len(exact_terms))
    if exact_terms and not _time_exceeded(deadline, reserve_s=10.0):
        for term, rows in _exact_candidates(exact_terms, year_from, year_to).items():
            for rec in rows:
                _add(pool, rec, f"exact: {term}")
    elif exact_terms:
        budget_trimmed = True
    for q, rows in _keyword_candidates(all_queries, year_from, year_to).items():
        for r in rows:
            _add(pool, {"openalex": None, "doi": canonical_doi(r.get("doi")) or None,
                        "title": r.get("title") or "", "year": r.get("year"), "journal": r.get("journal") or "",
                        "issn": r.get("issn") or [], "authors": r.get("authors") or [],
                        "cited_by_count": r.get("cited_by_count") or 0, "abstract": r.get("abstract") or "",
                        "refs": None}, f"query: {q}")
    # Keyword hits come without reference lists; fetch them so coupling can count.
    missing = [k for k, r in pool.items() if r.get("refs") is None and r.get("doi")]
    if deadline is None:
        for rec in _by_filter("doi", missing):
            _add(pool, rec, "metadata")
    else:
        for chunk in _chunks(missing):
            if _time_exceeded(deadline, reserve_s=10.0):
                budget_trimmed = True
                break
            for rec in _by_filter("doi", chunk):
                _add(pool, rec, "metadata")
    seed_keys = [_key(r) for r in seed_recs]
    state = {"session": session, "question": question, "queries": queries, "core_terms": core_terms,
             "orig_seeds": seed_keys,
             "year_from": year_from, "year_to": year_to, "batch_size": batch_size, "cap": cap,
             "must_find": [canonical_doi(d) for d in (must_find or [])], "seeds": [], "seed_refs": [],
             "queried_refs": [], "served": [], "rounds": [], "pool": pool,
             "query_variants": query_variants, "glossary_alts": glossary_alts, "glossary_used": glossary_used}
    _save(state)
    if _time_exceeded(deadline, reserve_s=8.0):
        budget_trimmed = True
        state["budget_trimmed"] = True
        for k in seed_keys:
            if k not in state["seeds"]:
                state["seeds"].append(k)
    else:
        _expand(state, seed_keys, deadline=deadline)
    _dedupe_pool(state["pool"], protected_keys=set(state["seeds"]) | set(seed_keys))
    _score(state)
    state["rounds"].append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "event": "start",
                            "pool": len(pool), "seconds": round(time.time() - t0, 1)})
    _save(state)
    out = _next_batch(state, deadline=deadline)
    if budget_trimmed or state.get("budget_trimmed"):
        out["budget_trimmed"] = True
    notes = _core_term_notes(core_terms)
    if notes:
        out["core_term_notes"] = notes
    if glossary_used:
        out["glossary"] = glossary_used
    _run.progress.finish()
    return out


def _glossary_expansions(queries: list[str], core_terms: list[str],
                         ) -> tuple[dict[str, list[str]], dict[str, list[str]], list[dict[str, Any]]]:
    """What the glossary (``glossary.py``: the user's entries and the built-in
    elements) adds to this search: other wordings of each query, other terms for
    the words of the core terms, and a report of both for the user. Core-term
    words are expanded only when there are at least two of them, so another
    concept keeps each expansion on topic."""
    from ..terms import glossary
    try:
        use = glossary.in_use()
    except Exception as exc:  # an unreadable glossary must not stop the search
        logger.warning("deep search: glossary not read (%s)", exc)
        return {}, {}, []
    variants: dict[str, list[str]] = {}
    used: list[dict[str, Any]] = []
    for q in queries:
        v, u = glossary.query_variants(q, use)
        if v:
            variants[q] = v
        used += u
    alts: dict[str, list[str]] = {}
    words = [a for term in core_terms for w in term.replace(",", " ").split() for a in w.split("|") if a]
    if len(words) >= 2:
        for a in words:
            more, kinds = glossary.alternatives(a, use)
            if more and a.lower() not in alts:
                alts[a.lower()] = more
                used.append({"term": a, "with": more, "core_term": True, **({"builtin": kinds[0]} if kinds else {})})
    return variants, alts, used


def _glossary_suggestions(state: dict[str, Any], rated: dict[str, str]) -> list[dict[str, Any]]:
    """Abbreviations the papers read so far define ("polymer-derived ceramics
    (PDCs)"), added to the glossary as suggestions for the user to confirm."""
    from ..terms import glossary
    pool = state["pool"]
    keys = set(state["seeds"]) | {k for k, r in rated.items() if r in ("高", "中")}
    texts = [pool[k].get("abstract") or "" for k in keys if k in pool]
    try:
        return [{k: e.get(k) for k in ("id", "terms", "note")} for e in glossary.suggest_from(texts)]
    except Exception as exc:  # a suggestion is a convenience; the search goes on without it
        logger.warning("deep search: no glossary suggestions (%s)", exc)
        return []


def next_batch(session: str, force: bool = False) -> dict[str, Any]:
    """Fold the latest ratings back in (高 papers become seeds) and serve the next batch.

    force: serve a batch even when stopping is suggested (the user chose to go on;
    the app's 继续检索 button).
    """
    _run.progress = store.Progress(session, "next")
    try:
        with _session_lock(session):
            out = _next_round(session, force)
    except BaseException as exc:
        _run.progress.finish("failed", error=str(exc) or type(exc).__name__)
        raise
    finally:
        p, _run.progress = _run.progress, None
    p.finish()
    return out


def _next_round(session: str, force: bool = False) -> dict[str, Any]:
    from .. import quota
    t0 = time.time()
    credits0 = quota.spent("openalex")
    state = _load(session)
    rated = _ratings(state)
    orig_missing = [k for k in _orig_seeds(state) if k in state["pool"] and k not in state["seeds"]]
    new_seeds = list(dict.fromkeys(orig_missing + [
        k for k, rel in rated.items() if rel == "高" and k in state["pool"] and k not in state["seeds"]
    ]))
    # Abstracts for the best-ranked papers without one, fetched while the pool is
    # expanded (2026-10-20: the two ran one after the other, 12-25 s + ~50 s a
    # round). Picked from last round's ranking, so papers this expansion adds
    # get theirs next round.
    todo = _prefill_pick(state, rated) if force or not _stop(state, rated)["stop_suggested"] else []
    added, found = 0, 0
    with ThreadPoolExecutor(max_workers=1) as ex:
        filling = ex.submit(_prefill_fetch, todo) if todo else None
        if new_seeds or state.get("deferred_refs"):
            added = _expand(state, new_seeds)
        t_exp = time.time()
        if filling is not None:
            if not filling.done():
                _phase("abstracts", len(todo))
            found = filling.result()
    if added:
        served_keys = {k for b in state.get("served") or [] for k in b}
        _dedupe_pool(state["pool"], protected_keys=set(state["seeds"]) | served_keys)
    if added or found or not state.get("rounds"):
        _score(state)
    t1 = time.time()
    rnd = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "event": "next", "new_seeds": len(new_seeds),
           "pool_added": added, "expand_seconds": round(t_exp - t0, 1),
           "abstracts_asked": len(todo), "abstracts_found": found,
           "abstracts_wait_seconds": round(t1 - t_exp, 1)}  # beyond the expansion
    state["rounds"].append(rnd)
    _save(state)
    out = _next_batch(state, rated, force, prefilled=True)
    suggested = _glossary_suggestions(state, rated)
    if suggested:
        out["glossary_suggestions"] = suggested
    rnd["rank_seconds"] = round(time.time() - t1, 1)  # abstracts, model, journal ranks
    rnd["openalex_credits"] = quota.spent("openalex") - credits0
    rnd["api_budget"] = {k: {f: v.get(f) for f in ("remaining", "limit", "resets_at")}
                         for k, v in quota.summary().items()}
    _save(state)
    return out


_RELEVANCE_ALIASES: dict[str, str] = {
    "high": "高",
    "medium": "中",
    "med": "中",
    "low": "低",
    "irrelevant": "不相关",
    "none": "不相关",
    "not_relevant": "不相关",
    "not relevant": "不相关",
}


def _normalize_relevance(raw: Any) -> str:
    val = str(raw or "").strip()
    if val in screening.RELEVANCE:
        return val
    return _RELEVANCE_ALIASES.get(val.lower(), val)


def rate(session: str, ratings: list[dict[str, Any]]) -> dict[str, Any]:
    """Save the agent's ratings for the latest batch by number: [{"n": 3, "relevance": "高", "reason": "..."}].

    Title, DOI, year and journal come from the batch, so the agent writes only
    its judgement. Accepts Chinese labels (高/中/低/不相关) and case-insensitive
    English aliases (high/medium/med/low/irrelevant/none/not_relevant). Nothing
    is saved if any number or relevance is invalid.
    """
    state = _load(session)
    batch = state.get("last_batch") or []
    if not batch:
        raise ValueError("no batch to rate yet; call action='start' or 'next' first")
    items, bad = [], []
    for r in ratings or []:
        try:
            n = int(r.get("n"))
        except (TypeError, ValueError):
            n = 0
        rel = _normalize_relevance(r.get("relevance"))
        if not 1 <= n <= len(batch) or rel not in screening.RELEVANCE:
            bad.append(r)
            continue
        b = batch[n - 1]
        items.append({**{f: b.get(f) for f in _BATCH_FIELDS},
                      "relevance": rel, "reason": str(r.get("reason") or rel), "abstract_zh": r.get("abstract_zh")})
    if bad:
        raise ValueError(
            f"nothing saved: invalid entries {bad[:3]}; n is 1-{len(batch)}, "
            f"relevance one of {'/'.join(screening.RELEVANCE)} "
            "(or English aliases: high/medium/med/low/irrelevant/none/not_relevant)"
        )
    saved = screening.save("", items, session=session, mode="deep")
    done = {int(r["n"]) for r in ratings}
    out = {"session": session, "saved": len(items), "total": saved["total"], "by_relevance": saved["by_relevance"],
           "not_rated": [i for i in range(1, len(batch) + 1) if i not in done],
           "next_step": "action='next'" if len(done) == len(batch) else "rate the papers in not_rated, then action='next'"}
    left = screening.untranslated(session)
    if left:  # the app shows these abstracts in Chinese
        out["untranslated"] = left
        out["next_step"] = ("translate their abstracts into Chinese: litloop_screening(action='translate', session=..., "
                            "items=[{doi, abstract_zh}]); then " + out["next_step"])
    return out


def status(session: str) -> dict[str, Any]:
    """Counts, coverage, the stop rule, and the latest batch's papers nobody has rated:
    the app can serve a batch itself (继续检索), so the agent may come back to one."""
    state = _load(session)
    rated = _ratings(state)
    order = _ranked(state)
    agent = _agent_rated(state)
    unrated = [{"n": n, **{f: b.get(f) for f in _BATCH_FIELDS}}
               for n, b in enumerate(state.get("last_batch") or [], 1) if _batch_key(b) not in agent]
    stop = _stop(state, rated)
    remaining = len([k for k in order if k not in rated])
    batches = len([b for b in state.get("served") or [] if b])
    deferred_refs = int(state.get("deferred_refs") or 0)
    prog = store.read_progress(session)
    progress_info: dict[str, Any] | None = None
    if prog:
        progress_info = {}
        for k in ("event", "state", "phase", "stopped_phase", "error", "updated"):
            v = prog.get(k)
            if k == "phase" and isinstance(v, dict):
                v = v.get("name")
            if v is not None:
                progress_info[k] = v
    resumable = bool(
        unrated
        or (not stop["stop_suggested"] and (remaining > 0 or deferred_refs > 0 or not state.get("served")))
        or (prog and prog.get("state") in ("failed", "interrupted"))
    )
    out = {"session": session, "pool": len(state["pool"]), "screened": len(rated),
           "batches": batches, "remaining": remaining, "deferred_refs": deferred_refs,
           "unrated_count": len(unrated), "progress": progress_info, "resumable": resumable,
           "by_relevance": {r: sum(1 for v in rated.values() if v == r) for r in screening.RELEVANCE},
           "seeds": len(state["seeds"]), "coverage": _coverage(state, rated, order), **stop}
    if unrated:
        out["unrated"] = unrated
        out["next_step"] = ("rate these papers of the latest batch by their n (action='rate'; "
                            "a rating the user already gave in the app stays), then action='next'")
    elif resumable:
        out["next_step"] = "resume from where this session stopped: call action='next'"
    return out


def _agent_rated(state: dict[str, Any]) -> set[str]:
    """Screening keys of the papers the agent itself rated (the app's own ratings have no reason)."""
    return {screening._key(it) for it in screening.load(state["session"])["items"] if it.get("reason")}


def _batch_key(b: dict[str, Any]) -> str:
    return screening._key({"doi": b.get("doi"), "title": b.get("title")})


def batch_paper(session: str, doi: str | None, title: str | None) -> dict[str, Any] | None:
    """A paper of the latest batch, as the batch showed it (for a rating the user gives first)."""
    return db.get_batch_paper(session, doi, title)


# --------------------------------------------------------------------------- helpers

def _ratings(state: dict[str, Any]) -> dict[str, str]:
    """Ratings keyed like the pool. Papers without a DOI are matched back by title, the way screening keys them."""
    by_title = {screening._key({"title": r.get("title")}): k for k, r in state["pool"].items() if not r.get("doi")}
    out = {}
    for it in screening.load(state["session"])["items"]:
        key = screening._key(it)
        key = by_title.get(key) if key.startswith("title:") else key
        if key:
            out[key] = screening._rating(it)  # the user's own rating (from the app) wins
    return out


def _ranked(state: dict[str, Any]) -> list[str]:
    seeds = set(state["seeds"])
    pool = state["pool"]
    return sorted((k for k in pool if k not in seeds),
                  key=lambda k: (-pool[k].get("rank", pool[k].get("score", 0)), -(pool[k].get("cited_by_count") or 0)))


def _branch_label(rec: dict[str, Any]) -> str:
    """Primary query/exact sub-branch that discovered ``rec``, or '' for citation-only hits."""
    for v in rec.get("via") or []:
        if isinstance(v, str) and (v.startswith("query: ") or v.startswith("exact: ")):
            return v
    return ""


def _pick_batch(
    order: list[str],
    pool: dict[str, dict[str, Any]],
    batch_size: int,
    *,
    prior_covered: Counter | None = None,
    initial_batch: bool = False,
) -> list[str]:
    """Select ``batch_size`` candidates: exploit top-ranked hits while reserving exploration slots
    for underrepresented query/exact sub-branches so one branch cannot starve the rest.

    Degrades identically to ``order[:batch_size]`` when fewer than 2 query/exact branches exist.
    """
    if batch_size <= 0 or not order:
        return []
    if batch_size <= 4 or len(order) <= batch_size:
        return order[:batch_size]

    branch_buckets: dict[str, list[str]] = {}
    for k in order:
        lbl = _branch_label(pool.get(k) or {})
        if lbl:
            branch_buckets.setdefault(lbl, []).append(k)
    if len(branch_buckets) < 2:
        return order[:batch_size]

    if initial_batch and len(branch_buckets) >= 5:
        explore = min(len(branch_buckets), batch_size // 2)
    else:
        explore = min(max(2, batch_size // 5), len(branch_buckets) - 1, batch_size // 3)
    exploit = batch_size - explore
    picked = list(order[:exploit])
    picked_set = set(picked)

    covered: Counter = Counter(prior_covered) if prior_covered else Counter()
    for k in picked:
        lbl = _branch_label(pool.get(k) or {})
        if lbl:
            covered[lbl] += 1

    # Remove already-picked candidates from each branch bucket while preserving rank order.
    remaining: dict[str, list[str]] = {
        lbl: [k for k in keys if k not in picked_set]
        for lbl, keys in branch_buckets.items()
    }
    remaining = {lbl: keys for lbl, keys in remaining.items() if keys}

    while len(picked) < batch_size and remaining:
        # Pick from the least-covered branch first, breaking ties by its top candidate's rank.
        best_lbl = min(
            remaining,
            key=lambda lbl: (
                covered[lbl],
                -(pool.get(remaining[lbl][0], {}).get("rank", pool.get(remaining[lbl][0], {}).get("score", 0))),
            ),
        )
        cand = remaining[best_lbl].pop(0)
        if not remaining[best_lbl]:
            del remaining[best_lbl]
        if cand not in picked_set:
            picked.append(cand)
            picked_set.add(cand)
            covered[best_lbl] += 1

    if len(picked) < batch_size:
        for k in order:
            if k not in picked_set:
                picked.append(k)
                picked_set.add(k)
                if len(picked) >= batch_size:
                    break
    return picked


def _remaining_estimate(state: dict[str, Any], rated: dict[str, str]) -> dict[str, Any] | None:
    """Roughly how many 高 papers are still unread, from the yield curve.

    The model's scores are not calibrated probabilities (it is trained against a
    random sample of unread papers), so the estimate comes from what the ratings
    show instead: fit a geometric decay to the share of 高 per batch (least
    squares on log share, recent batches weighted more) and sum the batches
    still ahead, as far as the pool goes. Needs at least three rated batches;
    a flat or rising curve has no finite tail and gives no total.
    """
    batches = [b for b in state["served"] if b]
    rates, sizes = [], []
    for b in batches:
        judged = [k for k in b if k in rated]
        if len(judged) < max(3, len(b) // 2):
            continue
        rates.append(sum(1 for k in judged if rated[k] == "高") / len(judged))
        sizes.append(len(judged))
    if len(rates) < 3:
        return None
    size = state.get("batch_size") or len(batches[-1])
    xs = list(range(len(rates)))
    ys = [math.log(r + 0.02) for r in rates]  # 0.02: a batch without 高 is not log(0)
    ws = [1 + i for i in xs]
    sw = sum(ws)
    mx = sum(w * x for w, x in zip(ws, xs)) / sw
    my = sum(w * y for w, y in zip(ws, ys)) / sw
    var = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs))
    slope = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys)) / var if var else 0.0
    q = math.exp(slope)
    last = max(0.0, math.exp(my + slope * (xs[-1] - mx)) - 0.02)
    seeds = set(state.get("seeds") or [])
    unread = sum(1 for k in state.get("pool") or {} if k not in rated and k not in seeds)
    out = {"next_batch": round(last * q * size, 1), "batches": len(rates), "decay": round(q, 2)}
    if q < 0.95 and unread:
        ahead = min(unread // max(1, size), 50)
        out["remaining"] = round(sum(last * q ** j * size for j in range(1, ahead + 1)), 1)
    return out


def _batch_stop_signal(batches: list[list[str]], idx: int, rated: dict[str, str]) -> tuple[str, str]:
    """Evaluate knee / few_useful stop signals for batch ``batches[idx]``."""
    cur = batches[idx]
    judged = [rated[k] for k in cur if k in rated]
    if idx < 1 or not judged or len(judged) < len(cur) // 2:
        return "", ""
    high = sum(1 for r in judged if r == "高")
    prev_rates = [
        sum(1 for k in b if rated.get(k) == "高") / max(1, sum(1 for k in b if k in rated))
        for b in batches[:idx]
    ]
    best = max(prev_rates)
    if best > 0 and high / len(judged) <= best / KNEE_RATIO:
        return (
            "knee",
            f"连续低产出：本批 {len(judged)} 篇中只有 {high} 篇评为高，不到此前最好一批"
            f"（{best:.0%}）的 1/{KNEE_RATIO}，相关文献大多已读到",
        )
    useful = sum(1 for r in judged if r in ("高", "中"))
    if useful <= max(1, len(judged) // 15):
        return (
            "few_useful",
            f"连续低产出：本批 {len(judged)} 篇中只有 {useful} 篇评为高或中，新增已经很少",
        )
    return "", ""


def _stop(state: dict[str, Any], rated: dict[str, str], *, patience: int = KNEE_PATIENCE) -> dict[str, Any]:
    """Suggest stopping at the cap, or once ``patience`` consecutive batches show low yield.

    Knee rule, as in screening for systematic reviews: requiring 2 consecutive low-yield
    batches (``KNEE_PATIENCE = 2``) avoids premature stopping on a single noisy batch
    (SYNERGY 4-review benchmark: mean recall at stop rose from 0.475 to 0.623).
    """
    est = _remaining_estimate(state, rated)
    if len(rated) >= state["cap"]:
        return _with_estimate({"stop_suggested": True, "stop_rule": "cap",
                               "stop_reason": f"已评分 {len(rated)} 篇，达到上限 {state['cap']} 篇"}, est)
    batches = [b for b in state["served"] if b]
    need = max(1, int(patience))
    if len(batches) < need + 1:
        return _with_estimate({"stop_suggested": False, "stop_reason": ""}, est)
    signals = [_batch_stop_signal(batches, len(batches) - 1 - offset, rated) for offset in range(need)]
    if all(rule for rule, _ in signals):
        rule, reason = signals[0]
        return _with_estimate({"stop_suggested": True, "stop_rule": rule, "stop_reason": reason}, est)
    return _with_estimate({"stop_suggested": False, "stop_reason": ""}, est)


def _stop_rule(stop: dict[str, Any]) -> str:
    """Which rule suggested stopping ("" when none): ``stop_rule`` as _stop sets it."""
    return str(stop.get("stop_rule") or "") if stop.get("stop_suggested") else ""


def _log_stop(state: dict[str, Any], rated: dict[str, str], stop: dict[str, Any]) -> None:
    """Keep what the stop rule and the estimate said at each point, to calibrate them later.

    ``scripts/stop_calibration.py`` compares each entry with how many 高 papers
    were still found after it. One entry per number of rated papers.
    """
    log = state.setdefault("stop_checks", [])
    if log and log[-1].get("screened") == len(rated):
        log.pop()  # asked again without new ratings: keep the latest answer
    est = stop.get("remaining_estimate") or {}
    log.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "screened": len(rated),
                "high": sum(1 for r in rated.values() if r == "高"), "rule": _stop_rule(stop),
                "estimate": est.get("remaining"), "next_batch": est.get("next_batch"), "decay": est.get("decay")})


def _with_estimate(stop: dict[str, Any], est: dict[str, Any] | None) -> dict[str, Any]:
    """Attach the estimate; when stopping is suggested, also say it in the reason."""
    if est is None:
        return stop
    stop["remaining_estimate"] = est
    if stop["stop_suggested"] and "remaining" in est:
        stop["stop_reason"] += (f"。按每批高相关比例的下降趋势估算，继续读约还能找到 "
                                f"{est['remaining']:.0f} 篇高相关文献（下一批约 {est['next_batch']:.0f} 篇）")
    return stop


def _coverage(state: dict[str, Any], rated: dict[str, str], order: list[str]) -> list[dict[str, Any]]:
    pos = {k: i for i, k in enumerate(order, 1)}
    out = []
    for doi in state.get("must_find") or []:
        if doi in rated:
            out.append({"doi": doi, "status": "screened", "relevance": rated[doi]})
        elif doi in state["seeds"]:
            out.append({"doi": doi, "status": "seed"})
        elif doi in pos:
            out.append({"doi": doi, "status": "in_pool", "rank": pos[doi]})
        else:
            out.append({"doi": doi, "status": "not_found"})
    return out


# What a rated paper keeps in the screening record, so the app can show it
# (abstract and authors included: the app never reads the pool).
_BATCH_FIELDS = ("doi", "title", "year", "journal", "journal_rank", "retracted", "concern",
                 "authors", "cited_by_count", "abstract", "abstract_missing")


def _write_summary(state: dict[str, Any], rated: dict[str, str], stop: dict[str, Any],
                   coverage: list[dict[str, Any]], notes: list[str], remaining: int,
                   batch: list[dict[str, Any]]) -> None:
    """A small overview of the session for the app, which never reads the (huge) pool."""
    batches = []
    for i, keys in enumerate(b for b in state["served"] if b):
        counts = {r: sum(1 for k in keys if rated.get(k) == r) for r in screening.RELEVANCE}
        batches.append({"batch": i + 1, "size": len(keys), "rated": sum(counts.values()), **counts})
    rounds = [{f: r.get(f) for f in ("time", "event", "new_seeds", "pool_added", "expand_seconds",
                                     "rank_seconds", "openalex_credits", "seconds") if r.get(f) is not None}
              for r in state["rounds"]]
    summary = {"session": state["session"], "question": state["question"], "mode": "deep",
               "updated": time.strftime("%Y-%m-%d %H:%M:%S"), "pool": len(state["pool"]),
               "screened": len(rated), "remaining": remaining, "ranked_by": state.get("ranked_by", "formula"),
               "seeds": len(state["seeds"]), "batches": batches, "rounds": rounds,
               "stop_suggested": stop.get("stop_suggested", False), "stop_reason": stop.get("stop_reason", ""),
               "remaining_estimate": stop.get("remaining_estimate"),
               "coverage": coverage, "api_warnings": notes, "core_terms": state.get("core_terms", []),
               "glossary": state.get("glossary_used", []),
               "queries": state.get("queries", []), "current_batch": batch}
    try:
        db.save_summary(state["session"], summary)
    except (OSError, sqlite3.Error) as exc:
        logger.warning("deep search: could not write the session summary (%s)", exc)


def _next_batch(state: dict[str, Any], rated: dict[str, str] | None = None, force: bool = False,
                prefilled: bool = False, *, deadline: float | None = None) -> dict[str, Any]:
    from .abstracts import clean_abstract, fill_abstracts
    from .quick import _add_journal_rank, _flag_retractions
    rated = rated if rated is not None else _ratings(state)
    stop = _stop(state, rated)
    _log_stop(state, rated, stop)
    go_on = force or not stop["stop_suggested"]
    if go_on:
        if not prefilled:
            if _time_exceeded(deadline, reserve_s=3.0):
                state["budget_trimmed"] = True
            elif _prefill_abstracts(state, rated):
                _score(state)
        _phase("rank")
        state["ranked_by"] = _rerank(state, rated)
    served_before = {k for b in state["served"] for k in b}
    order = [k for k in _ranked(state) if k not in rated]
    fresh = [k for k in order if k not in served_before]
    # Unrated papers from earlier batches come back first: the agent may have skipped some.
    pending = [k for k in order if k in served_before]
    if go_on:
        need_fresh = max(0, state["batch_size"] - len(pending))
        prior_covered = Counter(
            _branch_label(state["pool"].get(k) or {})
            for b in (state.get("served") or [])
            for k in b
            if _branch_label(state["pool"].get(k) or {})
        )
        picked = (pending + _pick_batch(
            fresh,
            state["pool"],
            need_fresh,
            prior_covered=prior_covered,
            initial_batch=not bool(state.get("served")),
        ))[: state["batch_size"]]
    else:
        picked = []
    items = [dict(state["pool"][k]) for k in picked]
    if items:
        _phase("batch", len(items))
        fill_abstracts([it for it in items if not it.get("abstract")], load_config(), progress=_step)
        for k, it in zip(picked, items):  # keep what was found, so ranking can use it too
            if it.get("abstract") and not state["pool"][k].get("abstract"):
                state["pool"][k]["abstract"] = it["abstract"]
                state["pool"][k]["abstract_source"] = it.get("abstract_source")
        _add_journal_rank(items)
        _flag_retractions(items)
    batch = []
    for n, (k, it) in enumerate(zip(picked, items), 1):
        batch.append({
            "n": n, "doi": it.get("doi"), "title": it["title"], "year": it.get("year"), "journal": it.get("journal"),
            "journal_rank": it.get("journal_rank"), "authors": (it.get("authors") or [])[:3],
            "cited_by_count": it.get("cited_by_count"),
            "abstract": clean_abstract(it.get("abstract") or "")[:ABSTRACT_CHARS],
            "abstract_missing": not it.get("abstract"),
            "retracted": it.get("retracted") or None, "concern": it.get("concern") or None,
            "why": {"shared_refs_with_seeds": it.get("coupling", 0), "queries_matched": it.get("query_hits", 0),
                    "found_via": it.get("via", [])[:2]},
        })
    if picked:
        state["served"].append([k for k in picked if k not in served_before])
        # What action="rate" needs to turn "n=3 高" back into a screening item.
        state["last_batch"] = [{"key": k, **{f: b.get(f) for f in _BATCH_FIELDS}} for k, b in zip(picked, batch)]
        _save(state)
    from .. import quota
    notes = quota.warnings()
    if not str(load_config().get("openalex_api_key") or "").strip():
        notes.insert(0, "no OpenAlex API key: the free daily budget without one is about 1,000 credits, "
                        "which one deep search can use up; add a free key (openalex_api_key)")
    if state.get("deferred_refs"):
        notes.append(f"openalex: this round's credit budget was used; {state['deferred_refs']} seed references "
                     "were not followed yet and are tried again in later rounds")
    coverage = _coverage(state, rated, _ranked(state))
    _write_summary(state, rated, stop, coverage, notes, remaining=len(order) - len(picked), batch=batch)
    return {"session": state["session"], "pool": len(state["pool"]), "screened": len(rated),
            "api_warnings": notes,
            "remaining": len(order) - len(picked), "ranked_by": state.get("ranked_by", "formula"), "batch": batch,
            "coverage": coverage, **stop,
            "next_step": ("rate every paper: action='rate', session=..., ratings=[{n, relevance, reason}"
                          + (f", abstract_zh (Chinese abstract) for {'/'.join(screening.translate_wanted())}"
                             if screening.translate_wanted() and not translate.by_api() else "")
                          + "], then action='next'") if batch else
                         "stop: show the user the screening session and let them choose"}
