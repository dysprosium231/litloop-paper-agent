"""Tests for P1 performance, school database, and publisher profile updates."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor

import requests

import litloop.network as network
from litloop.citations.paper_list import PaperEntry
from litloop.institutional import schools
from litloop.publishers.profiles import (
    get_publisher_profile,
    infer_publisher_profile,
    infer_publisher_profile_from_url,
)
from litloop.search.title_to_doi import batch_resolve, resolve_references


def test_get_session_is_thread_local_and_keeps_trust_env_false():
    cfg_direct: dict[str, object] = {}
    cfg_proxied = {"network_proxy": "http://127.0.0.1:17890"}

    # Same thread reuses the same session per proxy key.
    s_main_1 = network._get_session(cfg_direct)
    s_main_2 = network._get_session(cfg_direct)
    s_proxy = network._get_session(cfg_proxied)
    assert s_main_1 is s_main_2
    assert s_main_1 is not s_proxy
    assert s_main_1.trust_env is False
    assert s_proxy.trust_env is False
    assert s_proxy.proxies == {"http": "http://127.0.0.1:17890", "https": "http://127.0.0.1:17890"}

    # Worker threads receive distinct Session objects with trust_env=False.
    barrier = threading.Barrier(3, timeout=5.0)

    def grab_concurrent(_: int) -> tuple[int, int, bool]:
        sess = network._get_session(cfg_direct)
        barrier.wait()
        return (threading.get_ident(), id(sess), sess.trust_env)

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(grab_concurrent, range(3)))

    thread_ids = {r[0] for r in results}
    session_ids = {r[1] for r in results}
    assert len(thread_ids) == 3
    assert len(session_ids) == 3
    assert id(s_main_1) not in session_ids
    assert all(r[2] is False for r in results)


def test_network_proxy_helpers_preserved(monkeypatch):
    monkeypatch.delenv("LITLOOP_PROXY", raising=False)
    monkeypatch.setattr(network, "_proxy_reachable", lambda url: True)

    cfg = {
        "network_proxy": "http://127.0.0.1:7890",
        "host_proxy_url": "http://127.0.0.1:10808",
        "host_proxy_hosts": [".example.com"],
        "scihub_via_proxy": True,
    }
    assert network.configured_proxy(cfg) == "http://127.0.0.1:7890"
    assert network.host_proxy(cfg) == ("http://127.0.0.1:10808", ("example.com",))
    assert network.grey_proxy(cfg) == "http://127.0.0.1:10808"

    session = requests.Session()
    session.trust_env = False
    network.apply_host_proxy(session, cfg)
    assert isinstance(session.get_adapter("https://sub.example.com/a"), network._HostProxyAdapter)


def test_batch_resolve_overlaps_concurrently_without_losing_results(monkeypatch):
    barrier = threading.Barrier(3, timeout=5.0)
    mapping = {
        "Paper Alpha Title": "10.1000/alpha",
        "Paper Beta Title": "10.1000/beta",
        "Paper Gamma Title": "10.1000/gamma",
    }

    def fake_resolve(title: str, config: dict[str, object]) -> str | None:
        barrier.wait()
        return mapping.get(title)

    monkeypatch.setattr("litloop.search.title_to_doi.resolve_title_to_doi", fake_resolve)

    entries = [
        PaperEntry(title="Already Has DOI", doi="10.1000/existing"),
        PaperEntry(title="", doi=""),
        PaperEntry(title="Paper Alpha Title", doi=""),
        PaperEntry(title="Paper Beta Title", doi=""),
        PaperEntry(title="Paper Gamma Title", doi=""),
    ]
    res = batch_resolve(entries, {}, delay=0, max_workers=3)
    assert res["entries"] is entries
    assert res["stats"] == {
        "total": 5,
        "already_has_doi": 1,
        "resolved_by_title": 3,
        "unresolvable": 1,
    }
    assert entries[2].doi == "10.1000/alpha"
    assert entries[3].doi == "10.1000/beta"
    assert entries[4].doi == "10.1000/gamma"


def test_batch_resolve_handles_exceptions_and_timeouts(monkeypatch):
    def fake_resolve_exc(title: str, config: dict[str, object]) -> str | None:
        if "Boom" in title:
            raise RuntimeError("transient error")
        return "10.1000/ok"

    monkeypatch.setattr("litloop.search.title_to_doi.resolve_title_to_doi", fake_resolve_exc)
    entries = [
        PaperEntry(title="Boom Entry Title", doi=""),
        PaperEntry(title="Good Entry Title", doi=""),
    ]
    res = batch_resolve(entries, {}, delay=0, max_workers=2)
    assert res["stats"] == {
        "total": 2,
        "already_has_doi": 0,
        "resolved_by_title": 1,
        "unresolvable": 1,
    }
    assert entries[0].doi == ""
    assert entries[1].doi == "10.1000/ok"

    release = threading.Event()

    def fake_resolve_slow(title: str, config: dict[str, object]) -> str | None:
        if "Slow" in title:
            release.wait(timeout=2.0)
            return "10.1000/slow"
        return "10.1000/fast"

    monkeypatch.setattr("litloop.search.title_to_doi.resolve_title_to_doi", fake_resolve_slow)
    slow_entries = [
        PaperEntry(title="Slow Paper Title", doi=""),
        PaperEntry(title="Fast Paper Title", doi=""),
    ]
    try:
        res_timeout = batch_resolve(slow_entries, {}, delay=0, max_workers=2, budget_s=0.15)
    finally:
        release.set()

    assert slow_entries[1].doi == "10.1000/fast"
    assert slow_entries[0].doi == ""
    assert res_timeout["stats"]["resolved_by_title"] == 1
    assert res_timeout["stats"]["unresolvable"] == 1


def test_resolve_references_empty_and_exception_safe(monkeypatch):
    assert resolve_references([], {}) == []

    def fake_ref(line: str, config: dict[str, object], timeout: float = 15.0):
        if "bad" in line:
            raise RuntimeError("boom")
        return {"doi": "10.1000/ref", "title": "Ref Title", "year": 2024}

    monkeypatch.setattr("litloop.search.title_to_doi.resolve_reference", fake_ref)
    rows = resolve_references(["good reference line here", "bad reference line here"], {})
    assert rows[0]["doi"] == "10.1000/ref"
    assert rows[1] == {"line": "bad reference line here"}


def test_bucm_and_sisu_entries_and_aliases(monkeypatch, tmp_path):
    monkeypatch.setenv("LITLOOP_DATA_DIR", str(tmp_path))
    schools.clear_schools_cache()
    try:
        bucm = schools.get_school("北京中医药大学")
        assert bucm.host == "https://webvpn.bucm.edu.cn"
        assert bucm.province == "北京"
        assert schools.get_school("北中医").name == "北京中医药大学"
        assert schools.get_school("bucm").name == "北京中医药大学"
        assert schools.search_schools("BUCM")[0].name == "北京中医药大学"

        sisu = schools.get_school("上海外国语大学")
        assert sisu.host == "https://webvpn.shisu.edu.cn"
        assert sisu.province == "上海"
        assert schools.get_school("上外").name == "上海外国语大学"
        assert schools.get_school("sisu").name == "上海外国语大学"
        assert schools.search_schools("SISU")[0].name == "上海外国语大学"
    finally:
        schools.clear_schools_cache()


def test_user_schools_json_override_and_corrupt_tolerance(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("LITLOOP_DATA_DIR", str(tmp_path))
    user_file = tmp_path / "schools.json"
    schools.clear_schools_cache()

    try:
        # Province-grouped override + addition + flat entry addition
        user_payload = {
            "北京": {
                "清华大学": {"host": "custom-webvpn.tsinghua.edu.cn"},
                "测试高校甲": {"host": "webvpn.test-a.edu.cn"},
            },
            "测试高校乙": {
                "host": "webvpn.test-b.edu.cn",
                "province": "江苏",
                "type": "easyconnect",
            },
        }
        user_file.write_text(json.dumps(user_payload, ensure_ascii=False), encoding="utf-8")

        listed = schools.list_schools()
        assert schools.list_schools() is listed
        assert schools.get_school("清华大学").host == "https://custom-webvpn.tsinghua.edu.cn"
        assert schools.get_school("测试高校甲").host == "https://webvpn.test-a.edu.cn"
        entry_b = schools.get_school("测试高校乙")
        assert entry_b.host == "https://webvpn.test-b.edu.cn"
        assert entry_b.province == "江苏"
        assert entry_b.school_type == "easyconnect"

        # Corrupt JSON logs warning and falls back to built-in list.
        user_file.write_text("{not valid json", encoding="utf-8")
        caplog.clear()
        with caplog.at_level("WARNING"):
            fallback = schools.list_schools()
        assert any("Failed to load user schools file" in rec.message for rec in caplog.records)
        assert schools.get_school("清华大学").host == "https://webvpn.tsinghua.edu.cn"
        assert len(fallback) > 0
        assert all(s.name != "测试高校甲" for s in fallback)

        # Non-object JSON logs warning and falls back cleanly.
        user_file.write_text('["not", "a", "dict"]', encoding="utf-8")
        caplog.clear()
        with caplog.at_level("WARNING"):
            schools.list_schools()
        assert any("JSON object" in rec.message for rec in caplog.records)
        assert schools.get_school("北京大学").host == "https://wpn.pku.edu.cn"
    finally:
        schools.clear_schools_cache()


def test_emerald_and_tandfonline_profiles():
    for alias in ("emerald", "Emerald", "emerald-insight", "emeraldinsight"):
        assert get_publisher_profile(alias).name == "Emerald"
    emerald = infer_publisher_profile("10.1108/IntR-03-2018-0089")
    assert emerald is not None and emerald.name == "Emerald"
    assert infer_publisher_profile_from_url(
        "https://www.emerald.com/insight/content/doi/10.1108/IntR-03-2018-0089/full/html"
    ) is emerald
    assert infer_publisher_profile_from_url(
        "https://www.emeraldinsight.com/doi/full/10.1108/IntR-03-2018-0089"
    ) is emerald
    assert emerald.article_url("10.1108/IntR-03-2018-0089").startswith("https://www.emerald.com/insight/")
    assert any("/full/pdf" in u for u in emerald.pdf_urls("10.1108/IntR-03-2018-0089"))

    for alias in ("tandfonline", "Taylor & Francis", "tandf", "t&f", "taylorandfrancis"):
        assert get_publisher_profile(alias).name == "Taylor & Francis"
    tandf = infer_publisher_profile("10.1080/00268976.2019.1660819")
    assert tandf is not None and tandf.name == "Taylor & Francis"
    assert infer_publisher_profile_from_url(
        "https://www.tandfonline.com/doi/full/10.1080/00268976.2019.1660819"
    ) is tandf
    assert "/action/ssostart" in tandf.auth_url_markers
    assert tandf.article_url("10.1080/00268976.2019.1660819") == (
        "https://www.tandfonline.com/doi/10.1080/00268976.2019.1660819"
    )
    assert "https://www.tandfonline.com/doi/pdf/10.1080/00268976.2019.1660819" in tandf.pdf_urls(
        "10.1080/00268976.2019.1660819"
    )
