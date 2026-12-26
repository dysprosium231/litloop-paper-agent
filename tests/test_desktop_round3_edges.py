"""Round 3 offline edge-case tests for desktop settings, translate, and download_jobs."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import pytest
import requests

from litloop import config, server, store
from litloop.agents import client as agent_client
from litloop.desktop import download_jobs, settings as app_settings, translate
from litloop.download import progress as progress_reporter
from litloop.search import screening


@pytest.fixture
def isolated_desktop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate config, screening DB, and download_jobs state inside tmp_path."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(screening._config, "DATA_DIR", tmp_path)
    monkeypatch.setitem(config.DEFAULT_CONFIG, "output_dir", str(tmp_path / "papers"))
    for env_name in config.ENV_KEYS.values():
        monkeypatch.delenv(env_name, raising=False)

    if download_jobs._RUN_LOCK.locked():
        try:
            download_jobs._RUN_LOCK.release()
        except RuntimeError:
            pass
    download_jobs._CURRENT.update(job=None, cancelled=False)
    download_jobs._PUSHING["job"] = None
    progress_reporter._LISTENERS.clear()

    yield tmp_path

    for t in threading.enumerate():
        if t.name.startswith("download-") or t.name.startswith("zotero-"):
            t.join(timeout=2.0)
    if download_jobs._RUN_LOCK.locked():
        try:
            download_jobs._RUN_LOCK.release()
        except RuntimeError:
            pass
    download_jobs._CURRENT.update(job=None, cancelled=False)
    download_jobs._PUSHING["job"] = None
    progress_reporter._LISTENERS.clear()


def _wait_job(job_id: str, timeout: float = 3.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for t in threading.enumerate():
            if t.name == f"download-{job_id}":
                t.join(timeout=0.05)
                break
        data = download_jobs.get(job_id)
        if data.get("state") != "running":
            return data
        time.sleep(0.02)
    raise TimeoutError(f"Job {job_id} did not finish within {timeout}s")


# ---------------------------------------------------------------------------
# desktop/settings.py edge cases
# ---------------------------------------------------------------------------


def test_settings_mask_boundary_lengths():
    """mask() handles empty, short (<=12), and long (>12) secrets consistently."""
    assert app_settings.mask("") == ""
    assert app_settings.mask("short") == "••••••••"
    assert app_settings.mask("123456789012") == "••••••••"
    assert app_settings.mask("1234567890123") == "1234…0123"


def test_settings_hides_placeholder_email_and_maps_legacy_deepseek(isolated_desktop: Path):
    """settings() hides .invalid placeholder emails and maps legacy deepseek provider to builtin."""
    cfg_file = isolated_desktop / "config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "translation_provider": "deepseek",
                "email": "user@example.invalid",
            }
        ),
        encoding="utf-8",
    )
    groups = app_settings.settings()
    flat = {f["key"]: f for g in groups for f in g["fields"]}
    assert flat["translation_provider"]["value"] == "builtin"
    assert flat["email"]["value"] == ""
    assert flat["email"]["set"] is False


def test_settings_update_validation_and_side_effects(isolated_desktop: Path):
    """update() rejects unknown keys, invalid select/email/file-path values, and enables auto_rename."""
    with pytest.raises(KeyError):
        app_settings.update("nonexistent_key", "abc")

    with pytest.raises(ValueError, match="从列表中选择一项"):
        app_settings.update("abstract_translation", "invalid-scope")

    with pytest.raises(ValueError, match="邮箱"):
        app_settings.update("email", "not-an-email")

    missing_exe = isolated_desktop / "missing-python.exe"
    with pytest.raises(ValueError, match="找不到这个文件"):
        app_settings.update("zotero_mcp_python", str(missing_exe))

    app_settings.update("zotero_auto_push", "1")
    assert config.load_config()["zotero_auto_push"] is True

    app_settings.update("zotero_auto_push", "false")
    assert config.load_config()["zotero_auto_push"] is False

    valid_fmt = next(iter(app_settings._RENAME_FORMATS))
    app_settings.update("rename_format", valid_fmt)
    loaded = config.load_config()
    assert loaded["rename_format"] == valid_fmt
    assert loaded["auto_rename"] is True


def test_settings_onboarding_heuristics(isolated_desktop: Path):
    """onboarding() stays undone on fresh defaults and completes when a key, real email, or flag is set."""
    assert app_settings.onboarding()["done"] is False

    app_settings.update("email", "researcher@university.edu")
    assert app_settings.onboarding()["done"] is True

    app_settings.update("email", "")
    assert app_settings.onboarding()["done"] is False

    app_settings.update("openalex_api_key", "oa-key-123")
    assert app_settings.onboarding()["done"] is True

    app_settings.update("openalex_api_key", "")
    app_settings.finish_onboarding(True)
    assert app_settings.onboarding()["done"] is True


# ---------------------------------------------------------------------------
# desktop/translate.py edge cases
# ---------------------------------------------------------------------------


def test_translate_provider_fallback_and_is_ready_rules():
    """provider() falls back to 'agent' on unknown values; is_ready() enforces anthropic api_key."""
    assert translate.provider({"translation_provider": "unknown"}) == "agent"
    assert translate.provider({"translation_provider": "builtin"}) == "builtin"

    assert translate.is_ready({"translation_provider": "builtin", "builtin_agent_model": ""}) is False
    assert translate.is_ready(
        {
            "translation_provider": "builtin",
            "builtin_agent_provider": "openai",
            "builtin_agent_model": "qwen2.5",
            "builtin_agent_api_key": "",
        }
    ) is True
    assert translate.is_ready(
        {
            "translation_provider": "builtin",
            "builtin_agent_provider": "anthropic",
            "builtin_agent_model": "claude-sonnet",
            "builtin_agent_api_key": "",
        }
    ) is False
    assert translate.is_ready(
        {
            "translation_provider": "builtin",
            "builtin_agent_provider": "anthropic",
            "builtin_agent_model": "claude-sonnet",
            "builtin_agent_api_key": "sk-ant-123",
        }
    ) is True
    assert translate.is_ready({"translation_provider": "deepl", "deepl_api_key": ""}) is False
    assert translate.is_ready({"translation_provider": "deepl", "deepl_api_key": "dl-key"}) is True


def test_translate_builtin_strips_thinking_and_rejects_unconfigured(monkeypatch: pytest.MonkeyPatch):
    """Built-in provider requires a model and strips <think> blocks from model output."""
    with pytest.raises(translate.TranslationError, match="内置 Agent"):
        translate.translate_text(
            "Abstract text.",
            {"translation_provider": "builtin", "builtin_agent_model": ""},
        )

    def fake_chat(messages, tools=None, **kw):
        return {"text": "<think>internal reasoning</think>\n这是清洗后的中文摘要。", "tool_calls": []}

    monkeypatch.setattr(agent_client, "chat", fake_chat)
    out = translate.translate_text(
        "Abstract text.",
        {"translation_provider": "builtin", "builtin_agent_model": "deepseek-chat"},
    )
    assert out == "这是清洗后的中文摘要。"


def test_translate_timeout_empty_result_rate_limit_and_deepl_pro(monkeypatch: pytest.MonkeyPatch):
    """translate_text handles Timeout, empty payload, HTTP 429, and DeepL Pro endpoint selection."""
    cfg_ds = {"translation_provider": "deepseek", "deepseek_api_key": "sk-test"}
    monkeypatch.setattr(agent_client, "_curl_bin", lambda: None)
    monkeypatch.setattr(agent_client, "_CURL_HOSTS", set())

    def raise_timeout(url, **kw):
        raise requests.Timeout("timed out")

    monkeypatch.setattr(requests, "post", raise_timeout)
    with pytest.raises(translate.TranslationError, match="超时"):
        translate.translate_text("Hello.", cfg_ds)

    class FakeResp:
        def __init__(self, status: int, body: dict[str, Any]):
            self.status_code = status
            self._body = body

        def json(self) -> dict[str, Any]:
            return self._body

    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResp(200, {"choices": [{"message": {"content": "   "}}]}))
    with pytest.raises(translate.TranslationError, match="空结果"):
        translate.translate_text("Hello.", cfg_ds)

    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResp(429, {}))
    with pytest.raises(translate.TranslationError, match="已被限流"):
        translate.translate_text("Hello.", cfg_ds)

    seen: dict[str, Any] = {}

    def fake_deepl_pro(url, **kw):
        seen["url"] = url
        return FakeResp(200, {"translations": [{"text": "专业版译文"}]})

    monkeypatch.setattr(requests, "post", fake_deepl_pro)
    cfg_pro = {"translation_provider": "deepl", "deepl_api_key": "pro-key-without-fx"}
    assert translate.translate_text("Hello.", cfg_pro) == "专业版译文"
    assert "api-free" not in seen["url"]
    assert seen["url"].endswith("/v2/translate")


def test_pretranslate_session_early_stops_on_fatal_error_and_ignores_empty_session(
    isolated_desktop: Path, monkeypatch: pytest.MonkeyPatch
):
    """pretranslate_session stops immediately on fatal key errors and returns 0 when off/missing."""
    sid = screening.save(
        "early-stop",
        [
            {"doi": "10.1/p1", "title": "P1", "relevance": "高", "reason": "r", "abstract": "First."},
            {"doi": "10.1/p2", "title": "P2", "relevance": "高", "reason": "r", "abstract": "Second."},
            {"doi": "10.1/p3", "title": "P3", "relevance": "高", "reason": "r", "abstract": "Third."},
        ],
    )["session"]

    assert translate.pretranslate_session(sid, {"translation_provider": "builtin", "abstract_translation": "off"}) == 0
    assert translate.pretranslate_session("no-such-session", {"translation_provider": "builtin", "builtin_agent_model": "m", "abstract_translation": "高"}) == 0
    assert translate.start_pretranslate_background("") is None

    calls: list[str] = []

    def fail_invalid_key(text: str, cfg=None) -> str:
        calls.append(text)
        raise translate.TranslationError("DeepSeek Key 无效")

    monkeypatch.setattr(translate, "translate_text", fail_invalid_key)
    cfg_ready = {"translation_provider": "deepseek", "deepseek_api_key": "sk-bad", "abstract_translation": "高"}
    count = translate.pretranslate_session(sid, cfg_ready, max_workers=1)
    assert count == 0
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# desktop/download_jobs.py edge cases
# ---------------------------------------------------------------------------


def test_download_jobs_same_paper_and_queues_sorting():
    """same_paper() maps arXiv DOI/id aliases; queues() puts OTHER_PUBLISHER last regardless of count."""
    assert download_jobs.same_paper("") == set()
    assert download_jobs.same_paper("10.48550/arxiv.2401.12345") == {
        "10.48550/arxiv.2401.12345",
        "2401.12345",
    }
    assert download_jobs.same_paper("2401.12345") == {
        "2401.12345",
        "10.48550/arxiv.2401.12345",
    }

    items = [
        {"doi": "10.1/1", "status": "queued", "publisher": None},
        {"doi": "10.1/2", "status": "queued", "publisher": ""},
        {"doi": "10.1/3", "status": "queued", "publisher": None},
        {"doi": "10.1/4", "status": "queued", "publisher": "Wiley"},
        {"doi": "10.1/5", "status": "queued", "publisher": "Elsevier"},
        {"doi": "10.1/6", "status": "queued", "publisher": "Elsevier"},
        {"doi": "10.1/7", "status": "done", "publisher": "Springer"},
    ]
    assert download_jobs.queues(items) == [
        {"publisher": "Elsevier", "count": 2},
        {"publisher": "Wiley", "count": 1},
        {"publisher": download_jobs.OTHER_PUBLISHER, "count": 3},
    ]


def test_download_jobs_start_short_circuits_local_cached_pdf(
    isolated_desktop: Path, monkeypatch: pytest.MonkeyPatch
):
    """Papers already present in local_files() are marked done ('本机已有') without calling the engine."""
    existing_pdf = isolated_desktop / "papers" / "cached.pdf"
    existing_pdf.parent.mkdir(parents=True, exist_ok=True)
    existing_pdf.write_bytes(b"%PDF-1.4 cached")

    monkeypatch.setattr(
        download_jobs,
        "local_files",
        lambda dois=None: {"10.1000/already-local": str(existing_pdf)},
    )

    seen_dois: list[str] = []

    def fake_engine(dois: list[str], batch_id=None, keep_attempts=False, rounds="all") -> str:
        seen_dois.extend(dois)
        return json.dumps(
            {
                "results": [
                    {
                        "doi": d,
                        "success": True,
                        "source": "unpaywall",
                        "file": str(existing_pdf),
                        "error": None,
                    }
                    for d in dois
                ]
            }
        )

    monkeypatch.setattr(server, "_batch_download_impl", fake_engine)

    info = download_jobs.start(
        [
            {"doi": "10.1000/already-local", "title": "Cached Paper"},
            {"doi": "10.1000/needs-fetch", "title": "Fresh Paper"},
        ],
        title="Local Hit Test",
    )
    data = _wait_job(info["job"])
    assert data["state"] == "done"
    assert seen_dois == ["10.1000/needs-fetch"]

    by_doi = {it["doi"]: it for it in data["items"]}
    assert by_doi["10.1000/already-local"]["status"] == "done"
    assert by_doi["10.1000/already-local"]["source"] == download_jobs.LOCAL
    assert by_doi["10.1000/already-local"]["file"] == str(existing_pdf)
    assert by_doi["10.1000/needs-fetch"]["status"] == "done"


def test_download_jobs_retry_failed_error_and_subset_relaunch(
    isolated_desktop: Path, monkeypatch: pytest.MonkeyPatch
):
    """retry_failed() raises ValueError when nothing failed, and otherwise relaunches only failed items."""
    ok_job_id = "20261226-100000"
    store.write_json(
        download_jobs.job_path(ok_job_id),
        {
            "schema": store.SCHEMA,
            "job": ok_job_id,
            "title": "All Done",
            "session": "sess-1",
            "state": "done",
            "created": "2026-12-26 10:00:00",
            "finished": "2026-12-26 10:01:00",
            "output_dir": "",
            "error": None,
            "items": [
                {
                    "doi": "10.1000/ok",
                    "title": "OK",
                    "year": 2024,
                    "journal": "Nature",
                    "status": "done",
                    "source": "unpaywall",
                    "file": "ok.pdf",
                    "error": None,
                }
            ],
        },
    )
    with pytest.raises(ValueError, match="没有下载失败的文献"):
        download_jobs.retry_failed(ok_job_id)

    mixed_job_id = "20261226-100500"
    store.write_json(
        download_jobs.job_path(mixed_job_id),
        {
            "schema": store.SCHEMA,
            "job": mixed_job_id,
            "title": "Mixed Batch",
            "session": "sess-2",
            "zotero_target": "LitLoop/Mixed",
            "state": "done",
            "created": "2026-12-26 10:05:00",
            "finished": "2026-12-26 10:06:00",
            "output_dir": "",
            "error": None,
            "items": [
                {
                    "doi": "10.1000/ok",
                    "title": "OK",
                    "year": 2024,
                    "journal": "Nature",
                    "status": "done",
                    "source": "unpaywall",
                    "file": "ok.pdf",
                    "error": None,
                },
                {
                    "doi": "10.1000/failed-only",
                    "title": "Retry Target",
                    "year": 2025,
                    "journal": "Science",
                    "status": "failed",
                    "source": None,
                    "file": None,
                    "error": "timeout",
                },
            ],
        },
    )

    retried: list[str] = []

    def fake_engine(dois: list[str], batch_id=None, keep_attempts=False, rounds="all") -> str:
        retried.extend(dois)
        return json.dumps(
            {
                "results": [
                    {
                        "doi": d,
                        "success": True,
                        "source": "unpaywall",
                        "file": None,
                        "error": None,
                    }
                    for d in dois
                ]
            }
        )

    monkeypatch.setattr(server, "_batch_download_impl", fake_engine)

    retry_info = download_jobs.retry_failed(mixed_job_id)
    retry_data = _wait_job(retry_info["job"])
    assert retry_data["title"] == "Mixed Batch（重试）"
    assert retry_data["session"] == "sess-2"
    assert retry_data["zotero_target"] == "LitLoop/Mixed"
    assert retried == ["10.1000/failed-only"]
    assert [it["doi"] for it in retry_data["items"]] == ["10.1000/failed-only"]
    assert retry_data["items"][0]["status"] == "done"
