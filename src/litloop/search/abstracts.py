"""Abstracts for search results: clean what we have, fetch what is missing.

Fetch order, free sources first (measured on 45 materials-science papers,
29 of them Elsevier):

1. OpenAlex - already in the search results; holds almost no Elsevier abstracts.
2. Semantic Scholar batch endpoint - one keyless request, about 2/3 coverage.
3. Scopus Abstract Retrieval API - with ``elsevier_api_key``; covered all 45
   (all publishers, not only Elsevier). Weekly quota, so only for what is
   still missing; Elsevier DOIs go first since 1-2 rarely have them.
4. Crossref - publisher-deposited abstracts (Wiley, Springer, MDPI...), for
   users without an Elsevier key.

Whatever is still missing is marked ``abstract_missing`` so the screener
knows it judged from the title alone.
"""

from __future__ import annotations

import html
import os
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any

import requests

from .. import quota
from ..log import get_logger

log = get_logger()

_MAX_CHARS = 4000  # longer abstracts keep head and tail (conclusions sit at the end)
_HEAD, _TAIL = 2600, 1200

_TAG = re.compile(r"<[^>]+>")
_LEADING = re.compile(r"^\s*(?:graphical\s+abstract|abstract|summary|highlights)\s*[:.\-]?\s*", re.I)
_TRAILING = [
    re.compile(r"\s*(?:Copyright\s*)?(?:©|\(c\)|Copyright)\s*\d{4}.*$", re.I | re.S),
    re.compile(r"\s*This article is protected by copyright\..*$", re.I | re.S),
    re.compile(r"\s*All rights reserved\.?\s*$", re.I),
]


def clean_abstract(text: str) -> str:
    """Plain text: no JATS/HTML tags, entities, boilerplate or copyright line."""
    if not text:
        return ""
    t = str(text)
    # Sub/superscripts: Crossref's pretty-printed JATS puts whitespace around
    # them ("A\n <jats:sub>2</jats:sub>\n B ..."). Attach the index to its
    # symbol, and the next element symbol of a formula to the index.
    t = re.sub(r"\s*<(?:jats:)?(?:sub|sup|inf)\b[^>]*>\s*(.*?)\s*</(?:jats:)?(?:sub|sup|inf)>",
               r"\1", t, flags=re.S | re.I)
    t = re.sub(r"(?<=[A-Z][a-z]\d)\s+(?=[A-Z][a-z]?\d)|(?<=[A-Z]\d)\s+(?=[A-Z][a-z]?\d)", "", t)
    t = html.unescape(t)
    t = _TAG.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for _ in range(2):
        t = _LEADING.sub("", t)
    for pat in _TRAILING:
        t = pat.sub("", t)
    t = t.strip()
    if len(t) > _MAX_CHARS:
        t = t[:_HEAD].rstrip() + " … " + t[-_TAIL:].lstrip()
    return t


def _session() -> requests.Session:
    from ..network import user_agent

    s = requests.Session()
    s.headers["User-Agent"] = user_agent("(https://github.com/dysprosium231/litloop-paper-agent)")
    return s


S2_BATCH = 500


def _semantic_scholar(dois: list[str], timeout: float) -> dict[str, str]:
    if not dois:
        return {}
    headers = {}
    if os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
        headers["x-api-key"] = os.environ["SEMANTIC_SCHOLAR_API_KEY"]
    out: dict[str, str] = {}
    for i in range(0, len(dois), S2_BATCH):  # the batch endpoint takes at most 500 ids
        chunk = dois[i:i + S2_BATCH]
        try:
            s = _session()
            try:
                with quota.slot("semantic_scholar"):
                    r = s.post("https://api.semanticscholar.org/graph/v1/paper/batch",
                               params={"fields": "abstract"}, json={"ids": [f"DOI:{d}" for d in chunk]},
                               headers=headers, timeout=timeout)
            finally:
                close_fn = getattr(s, "close", None)
                if callable(close_fn):
                    close_fn()
            quota.record("semantic_scholar", r)
            if r.status_code != 200:
                log.debug(f"abstracts: Semantic Scholar batch HTTP {r.status_code}")
                break
            rows = r.json()
        except (requests.RequestException, ValueError) as e:
            log.debug(f"abstracts: Semantic Scholar batch failed: {e}")
            break
        if not isinstance(rows, list):
            log.debug("abstracts: Semantic Scholar batch returned no list")
            break
        out.update({d: x["abstract"] for d, x in zip(chunk, rows) if isinstance(x, dict) and x.get("abstract")})
    return out


class _Scopus:
    """Scopus Abstract Retrieval: 9 requests/s and 10,000 per week per key
    (dev.elsevier.com/api_key_settings.html). Parallelism and pacing come from
    ``quota``; a 429 carrying ``X-ELS-Status: QUOTA_EXCEEDED`` means the weekly
    quota is spent, any other 429 is the per-second throttle."""

    def __init__(self, key: str):
        self.key = key
        self.exhausted = False  # weekly quota spent: stop asking this run

    def get(self, doi: str, timeout: float) -> str | None:
        """The abstract, "" if Scopus has none, None if it could not be asked."""
        for attempt in range(3):
            if self.exhausted:
                return None
            try:
                doi_q = urllib.parse.quote(doi, safe="")
                s = _session()
                try:
                    with quota.slot("scopus"):
                        r = s.get(f"https://api.elsevier.com/content/abstract/doi/{doi_q}",
                                  headers={"X-ELS-APIKey": self.key, "Accept": "application/json"},
                                  timeout=timeout)
                finally:
                    close_fn = getattr(s, "close", None)
                    if callable(close_fn):
                        close_fn()
            except requests.RequestException:
                return None
            quota.record("scopus", r)
            if r.status_code == 401:
                self.exhausted = True
                log.warning("abstracts: Scopus API key rejected (HTTP 401); skipping remaining Scopus lookups")
                return None
            if r.status_code == 429:
                if "QUOTA_EXCEEDED" in str(r.headers.get("X-ELS-Status") or ""):
                    self.exhausted = True
                    log.warning("abstracts: Scopus weekly quota exhausted")
                    return None
                time.sleep(1.0 + attempt)  # throttled: slow down and retry
                continue
            if r.status_code in (400, 404):
                return ""  # not in Scopus
            if r.status_code != 200:
                return None
            try:
                core = (r.json().get("abstracts-retrieval-response") or {}).get("coredata") or {}
            except ValueError:
                return None
            return str(core.get("dc:description") or "")
        return None  # still throttled


def _crossref(doi: str, timeout: float, email: str = "") -> str | None:
    """One Crossref record. With a contact email the request joins the polite
    pool (3 parallel requests instead of 1)."""
    provider = "crossref_polite" if email else "crossref"
    try:
        doi_q = urllib.parse.quote(doi, safe="")
        s = _session()
        try:
            with quota.slot(provider):
                r = s.get(f"https://api.crossref.org/works/{doi_q}",
                          params={"mailto": email} if email else None, timeout=timeout)
        finally:
            close_fn = getattr(s, "close", None)
            if callable(close_fn):
                close_fn()
        quota.record("crossref", r)
        if r.status_code == 404:
            return ""
        return str(r.json().get("message", {}).get("abstract") or "") if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


ELSEVIER_PREFIX = "10.1016/"
# DOI prefixes of Springer Nature (Springer, Nature, BMC, Kluwer, Palgrave, EPJ).
SPRINGER_PREFIXES = ("10.1007/", "10.1038/", "10.1186/", "10.1023/", "10.1057/", "10.1140/")


def _springer(doi: str, timeout: float, key: str, daily_limit: int) -> str | None:
    """Abstract from the Springer Nature Meta API (subscription articles too).
    Abstracts are licensed for personal, non-commercial use only."""
    if quota.summary().get("springer", {}).get("requests_today", 0) >= daily_limit:
        return None  # the plan's daily allowance is used up
    try:
        s = _session()
        try:
            with quota.slot("springer"):
                r = s.get("https://api.springernature.com/meta/v2/json",
                          params={"q": f"doi:{doi}", "api_key": key}, timeout=timeout)
        finally:
            close_fn = getattr(s, "close", None)
            if callable(close_fn):
                close_fn()
        quota.record("springer", r)
        if r.status_code != 200:
            return None
        records = r.json().get("records") or []
    except (requests.RequestException, ValueError):
        return None
    if not records:
        return ""
    ab = records[0].get("abstract") or ""
    if isinstance(ab, dict):  # {"h1": "Abstract", "p": [...]}
        ab = ab.get("p") or ""
    return " ".join(ab) if isinstance(ab, list) else str(ab)


def fill_abstracts(results: list[dict[str, Any]], config: dict[str, Any] | None = None,
                   budget_s: float = 20.0, progress: Any = None) -> None:
    """Clean every abstract in place; fetch missing ones within BUDGET_S seconds.

    ``progress(done, total)``, if given, is called as papers are settled
    (found, or every source asked said there is none), for a progress bar.
    """
    for r in results:
        r["abstract"] = clean_abstract(r.get("abstract") or "")
        if r["abstract"] and not r.get("abstract_source"):
            r["abstract_source"] = str(r.get("source") or "search")
    missing = {str(r["doi"]).lower(): r for r in results if not r["abstract"] and r.get("doi")}
    if missing and (config or {}).get("search_fill_abstracts", True):
        from .. import cache as _cache

        cfg = config or {}
        for doi in list(missing):
            cached = _cache.abstract_cache_get(doi, cfg)
            if cached:
                text, src = cached
                cleaned = clean_abstract(text)
                if cleaned:
                    missing[doi]["abstract"] = cleaned
                    missing[doi]["abstract_source"] = f"cache:{src}"
                    missing[doi]["abstract_decided"] = True
                    del missing[doi]
    if missing and (config or {}).get("search_fill_abstracts", True):
        from .. import cache as _cache

        cfg = config or {}
        deadline = time.monotonic() + budget_s
        left = lambda: max(2.0, deadline - time.monotonic())  # noqa: E731
        key = str(cfg.get("elsevier_api_key") or "").strip()
        # The contact email (Crossref polite pool); the shipped placeholder does not count.
        email = str(cfg.get("email") or "").strip()
        email = "" if email.endswith(".invalid") else email
        springer_key = str(cfg.get("springer_meta_api_key") or "").strip()
        springer_limit = int(cfg.get("springer_meta_daily_limit") or 500)
        scopus = _Scopus(key) if key else None

        def take(doi: str, text: str, source: str) -> None:
            text = clean_abstract(text)
            if text and doi in missing and not missing[doi]["abstract"]:
                missing[doi]["abstract"] = text
                missing[doi]["abstract_source"] = source
                try:
                    _cache.abstract_cache_set(doi, text, source, cfg)
                except OSError:
                    pass

        def ask(source: str, doi: str) -> tuple[str, str, str | None]:
            if missing[doi]["abstract"] or time.monotonic() >= deadline:  # another source was faster
                return source, doi, None
            if source == "scopus":
                return source, doi, scopus.get(doi, min(15.0, left()))
            if source == "springer":
                return source, doi, _springer(doi, min(15.0, left()), springer_key, springer_limit)
            return source, doi, _crossref(doi, min(15.0, left()), email)

        # All sources at once, first answer wins: asking them in turn made one
        # slow source (Semantic Scholar without a key often takes 10 s or more)
        # hold up abstracts another source returns in a second.
        # Scopus jobs are queued before Crossref ones, and Elsevier DOIs skip
        # Crossref (Elsevier does not deposit abstracts there): with 150
        # papers to fill, Crossref calls queued alongside used to crowd the
        # Scopus ones out of the budget.
        answered: dict[str, set[str]] = {}  # sources that gave a definite reply, per DOI
        asked: dict[str, list[str]] = {}
        pool = ThreadPoolExecutor(max_workers=12)
        try:
            jobs = [pool.submit(lambda: ("semantic_scholar", _semantic_scholar(list(missing), min(8.0, left()))))]
            if scopus:
                jobs += [pool.submit(ask, "scopus", doi) for doi in missing]
            asked = {doi: (["scopus"] if scopus else []) +
                     (["springer"] if springer_key and doi.startswith(SPRINGER_PREFIXES) else []) +
                     ([] if scopus and doi.startswith(ELSEVIER_PREFIX) else ["crossref"]) for doi in missing}
            jobs += [pool.submit(ask, "springer", doi) for doi in missing if "springer" in asked[doi]]
            jobs += [pool.submit(ask, "crossref", doi) for doi in missing if "crossref" in asked[doi]]
            settled = lambda: sum(1 for d, r in missing.items()  # noqa: E731
                                  if r["abstract"] or (asked.get(d) and set(asked[d]) <= answered.get(d, set())))
            if progress:
                progress(settled(), len(missing))
            for job in as_completed(jobs, timeout=max(0.1, deadline - time.monotonic())):
                res = job.result()
                if res[0] == "semantic_scholar":
                    for doi, text in res[1].items():
                        take(doi, text, "semantic_scholar")
                else:
                    if res[2] is not None:
                        answered.setdefault(res[1], set()).add(res[0])
                        take(res[1], res[2], res[0])
                if progress:
                    progress(settled(), len(missing))
                if all(r["abstract"] for r in missing.values()):
                    break
        except FuturesTimeout:
            log.debug("abstracts: budget used up")
        finally:
            pool.shutdown(wait=False, cancel_futures=True)  # do not wait for the slow ones
        # Decided: found, or every source asked gave a definite "none". Papers left
        # undecided (timeout, throttling, budget) are worth asking again later.
        for doi, r in missing.items():
            r["abstract_decided"] = bool(r["abstract"]) or set(asked.get(doi, [])) <= answered.get(doi, set()) != set()
    for r in results:
        if not r["abstract"]:
            r["abstract_missing"] = True  # judge from the title only


def trim_authors(results: list[dict[str, Any]], keep: int = 3) -> None:
    """First authors only; consortium papers list hundreds."""
    for r in results:
        authors = r.get("authors") or []
        if len(authors) > keep:
            r["author_count"] = len(authors)
            r["authors"] = list(authors[:keep])
