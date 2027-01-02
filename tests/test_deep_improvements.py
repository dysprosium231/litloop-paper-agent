"""Offline tests for deep search improvements (E2b bigrams, E3 multi-branch exploration,
E4 2-batch stop patience, E5 local DOI abstract cache).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from litloop import cache
from litloop.search import abstracts, deep


def test_e2b_title_bigrams_present_in_features():
    pool = {
        "10.1/a": {"title": "Cerium oxide nanoparticles for drug delivery", "abstract": "cerium oxide carrier", "anchored": 1, "query_hits": 1},
        "10.1/b": {"title": "Cerium oxide hollow spheres in cancer therapy", "abstract": "cerium oxide spheres", "anchored": 0, "query_hits": 1},
        "10.1/c": {"title": "Polymer matrix composite with thermal stability", "abstract": "polymer thermal", "anchored": 0, "query_hits": 0},
    }
    state = {"session": "e2b-unit", "pool": pool, "queries": ["cerium oxide"]}
    feats = deep._features(state)
    # "cerium_oxid" appears in 2 titles (df >= 2) -> included as bigram feature.
    assert any(k.startswith("b:") and "cerium" in k for k in feats["10.1/a"])
    assert any(k.startswith("b:") and "cerium" in k for k in feats["10.1/b"])
    assert not any(k.startswith("b:") and "cerium" in k for k in feats["10.1/c"])


def test_e3_pick_batch_surfaces_underrepresented_branches_and_preserves_single_branch():
    # Dominant branch A occupies top 25 ranks; branches B, C, D sit at ranks 26..40.
    pool: dict[str, dict] = {}
    order: list[str] = []
    for i in range(25):
        k = f"10.1/a{i}"
        pool[k] = {"rank": 100.0 - i, "via": ["query: calcium phosphate"]}
        order.append(k)
    for b_idx, branch in enumerate(("query: cerium oxide", "query: gadolinium carbonate", "exact: lanthanide glass")):
        for j in range(5):
            k = f"10.1/b{b_idx}_{j}"
            pool[k] = {"rank": 50.0 - b_idx * 5 - j, "via": [branch]}
            order.append(k)

    # Pure greedy would pick 20/20 from branch A (0 secondary branches).
    picked = deep._pick_batch(order, pool, batch_size=20)
    assert len(picked) == 20
    assert len(set(picked)) == 20
    branches_hit = {deep._branch_label(pool[k]) for k in picked}
    assert "query: cerium oxide" in branches_hit
    assert "query: gadolinium carbonate" in branches_hit
    assert "exact: lanthanide glass" in branches_hit
    # Top candidate of each secondary branch is chosen (not arbitrary lower-ranked items).
    assert "10.1/b0_0" in picked
    assert "10.1/b1_0" in picked
    assert "10.1/b2_0" in picked

    # Single-branch or citation-only pool degrades identically to order[:batch_size].
    single_pool = {f"10.1/s{i}": {"rank": 10.0 - i, "via": ["cites_seed"]} for i in range(30)}
    single_order = list(single_pool.keys())
    assert deep._pick_batch(single_order, single_pool, 20) == single_order[:20]


def test_e3_pick_batch_initial_multi_branch_and_prior_covered():
    from collections import Counter

    pool: dict[str, dict] = {}
    order: list[str] = []
    # Dominant branch A occupies top 20 ranks; 6 secondary branches sit below.
    for i in range(20):
        k = f"10.1/a{i}"
        pool[k] = {"rank": 100.0 - i, "via": ["query: branch A"]}
        order.append(k)
    for b_idx in range(6):
        k = f"10.1/b{b_idx}"
        pool[k] = {"rank": 50.0 - b_idx, "via": [f"query: branch {b_idx}"]}
        order.append(k)

    # initial_batch=True gives up to batch_size // 2 exploration slots so all 6 secondary branches appear.
    picked_init = deep._pick_batch(order, pool, batch_size=20, initial_batch=True)
    hit_init = {deep._branch_label(pool[k]) for k in picked_init}
    assert len([b for b in hit_init if b.startswith("query: branch ") and b != "query: branch A"]) == 6

    # prior_covered ensures branches with 0 prior hits are preferred in subsequent rounds (batch_size=10 -> 2 explore slots pick branch 2 & 3 by rank, not A/0/1).
    prior = Counter({"query: branch A": 15, "query: branch 0": 3, "query: branch 1": 2})
    picked_next = deep._pick_batch(order, pool, batch_size=10, prior_covered=prior)
    hit_next = {deep._branch_label(pool[k]) for k in picked_next}
    assert "query: branch 2" in hit_next
    assert "query: branch 3" in hit_next
    assert "query: branch 0" not in hit_next
    assert "query: branch 1" not in hit_next


def test_e5_abstract_cache_hits_avoids_network_and_respects_ttl(tmp_path: Path, monkeypatch):
    cfg = {"cache_dir": str(tmp_path / "cache"), "search_fill_abstracts": True, "abstract_cache_ttl_hours": 24}

    s2_calls = 0

    def fake_s2(dois, timeout):
        nonlocal s2_calls
        s2_calls += 1
        return {d: f"Cached abstract body for {d}." for d in dois if d == "10.1/hit"}

    monkeypatch.setattr(abstracts, "_semantic_scholar", fake_s2)
    monkeypatch.setattr(abstracts, "_crossref", lambda doi, timeout, email: "")

    # 1st call hits Semantic Scholar and caches the non-empty abstract; empty one is not cached.
    rows1 = [{"doi": "10.1/hit", "abstract": ""}, {"doi": "10.1/empty", "abstract": ""}]
    abstracts.fill_abstracts(rows1, cfg, budget_s=5.0)
    assert s2_calls == 1
    assert "Cached abstract body" in rows1[0]["abstract"]
    assert rows1[1]["abstract"] == ""
    assert cache.abstract_cache_get("10.1/hit", cfg) is not None
    assert cache.abstract_cache_get("10.1/empty", cfg) is None

    # 2nd call for the cached DOI skips all external API calls.
    rows2 = [{"doi": "10.1/hit", "abstract": ""}]
    abstracts.fill_abstracts(rows2, cfg, budget_s=5.0)
    assert s2_calls == 1
    assert rows2[0]["abstract_source"] == "cache:semantic_scholar"
    assert rows2[0]["abstract_decided"] is True

    # Expire cache mtime beyond TTL -> forces fresh fetch.
    cpath = cache.abstract_cache_path("10.1/hit", cfg)
    old = time.time() - 48 * 3600
    os.utime(cpath, (old, old))
    rows3 = [{"doi": "10.1/hit", "abstract": ""}]
    abstracts.fill_abstracts(rows3, cfg, budget_s=5.0)
    assert s2_calls == 2
