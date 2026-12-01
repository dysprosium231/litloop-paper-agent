"""Abstract translation for the app: DeepSeek or DeepL, or left to the agent.

Config:
- ``abstract_translation``: which ratings are translated without asking —
  "高", "高中", "all" or "off" (``screening.translate_wanted``).
- ``translation_provider``: "deepseek", "deepl" or "agent". With an API
  provider the app backend translates a paper when the user opens it, once,
  and stores the result in the record (``abstract_zh``); the agent is not
  asked. With "agent" the agent adds ``abstract_zh`` when it rates.
- ``deepseek_api_key`` / ``deepl_api_key``. A DeepL key ending in ":fx" is a
  free-plan key and goes to the free endpoint.

Errors raise ``TranslationError`` with text the app shows as is.
"""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import threading
from typing import Any

import requests

from ..config import load_config

PROVIDERS = ("builtin", "deepseek", "deepl", "agent")

# DeepSeek is a chat model: say what to keep, so formulas, units and names survive.
PROMPT = ("把下面的英文论文摘要翻译成简体中文学术语言。化学式、元素符号、缩写、数值和单位、"
          "基因与蛋白名称保持原样；专业术语用通行的中文译名，没有通行译名的保留英文。"
          "不要增删内容，不要解释，只输出译文。")


class TranslationError(Exception):
    pass


def provider(config: dict[str, Any] | None = None) -> str:
    value = str((config or load_config()).get("translation_provider") or "agent")
    return value if value in PROVIDERS else "agent"


def by_api(config: dict[str, Any] | None = None) -> bool:
    """True when the app translates (DeepSeek / DeepL / builtin), not the agent."""
    return provider(config) != "agent"


def _builtin_ready(config: dict[str, Any]) -> bool:
    from ..agents import client as aclient

    cfg = aclient.model_config(config, task="rate")
    if not cfg["model"]:
        return False
    if cfg["protocol"] == "anthropic" and not cfg["api_key"]:
        return False
    return True


def is_ready(config: dict[str, Any] | None = None) -> bool:
    """Whether on-demand abstract translation in the app is ready."""
    cfg = config or load_config()
    name = provider(cfg)
    if name in ("builtin", "agent"):
        return _builtin_ready(cfg)
    return bool(str(cfg.get(f"{name}_api_key") or "").strip())


def _key(name: str, config: dict[str, Any]) -> str:
    key = str(config.get(f"{name}_api_key") or "").strip()
    if not key:
        label = "DeepSeek" if name == "deepseek" else "DeepL"
        raise TranslationError(f"未填写 {label} Key。在「设置 → 筛选」中填写")
    return key


def _fail_code(service: str, status_code: int) -> TranslationError:
    if status_code in (401, 403):
        return TranslationError(f"{service} Key 无效")
    if status_code == 402:
        return TranslationError(f"{service} 账户余额不足")
    if status_code == 456:
        return TranslationError("DeepL 本月额度已用完")
    if status_code == 429:
        return TranslationError(f"{service} 请求过于频繁，已被限流")
    return TranslationError(f"{service} 返回错误（HTTP {status_code}）")


def _fail(service: str, r: requests.Response) -> TranslationError:
    return _fail_code(service, r.status_code)


def _post_json(service: str, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    from urllib.parse import urlparse
    from ..agents import client as aclient

    host = (urlparse(url).hostname or "").lower()
    if host and host in aclient._CURL_HOSTS and aclient._curl_bin():
        try:
            return aclient._post_curl(url, headers, body, "", 60)
        except RuntimeError as exc:
            msg = str(exc)
            if msg.startswith("HTTP ") and msg[5:8].isdigit():
                raise _fail_code(service, int(msg[5:8])) from exc
            raise requests.ConnectionError(msg) from exc

    try:
        r = requests.post(url, timeout=60, headers=headers, json=body)
    except (requests.Timeout, requests.ConnectionError):
        if host and aclient._curl_bin():
            try:
                data = aclient._post_curl(url, headers, body, "", 60)
                aclient._CURL_HOSTS.add(host)
                return data
            except RuntimeError as exc:
                msg = str(exc)
                if msg.startswith("HTTP ") and msg[5:8].isdigit():
                    raise _fail_code(service, int(msg[5:8])) from exc
        raise
    if r.status_code != 200:
        raise _fail(service, r)
    return r.json()


def _deepseek(text: str, config: dict[str, Any]) -> str:
    data = _post_json(
        "DeepSeek",
        "https://api.deepseek.com/chat/completions",
        headers={"Authorization": f"Bearer {_key('deepseek', config)}"},
        body={"model": config.get("deepseek_model") or "deepseek-chat", "temperature": 1.3,
              "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}]},
    )
    return data["choices"][0]["message"]["content"].strip()


def _deepl(text: str, config: dict[str, Any]) -> str:
    key = _key("deepl", config)
    host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
    data = _post_json(
        "DeepL",
        f"https://{host}/v2/translate",
        headers={"Authorization": f"DeepL-Auth-Key {key}"},
        body={"text": [text], "source_lang": "EN", "target_lang": "ZH-HANS"},
    )
    return data["translations"][0]["text"].strip()


def _builtin(text: str, config: dict[str, Any]) -> str:
    if not _builtin_ready(config):
        raise TranslationError("请先在「设置 → 内置 Agent」中配置模型，或在「筛选」里填写 DeepSeek/DeepL Key")
    from ..agents import client as aclient

    try:
        res = aclient.chat(
            [{"role": "user", "content": text}],
            tools=None,
            config=config,
            system=PROMPT,
            max_tokens=2400,
            timeout=60,
            task="rate",
        )
    except requests.Timeout as exc:
        raise TranslationError("连接翻译服务超时。检查网络后重试") from exc
    except requests.RequestException as exc:
        raise TranslationError("翻译服务没有响应。检查网络或代理设置") from exc
    except (ValueError, RuntimeError) as exc:
        raise TranslationError(f"内置模型翻译失败：{exc}") from exc
    return aclient.strip_thinking(res.get("text") or "")


def translate_text(text: str, config: dict[str, Any] | None = None) -> str:
    """English abstract -> Chinese with the configured translation provider."""
    config = config or load_config()
    name = provider(config)
    try:
        if name in ("builtin", "agent"):
            out = _builtin(text, config)
        else:
            out = (_deepseek if name == "deepseek" else _deepl)(text, config)
    except requests.Timeout as exc:
        raise TranslationError("连接翻译服务超时。检查网络后重试") from exc
    except requests.RequestException as exc:
        raise TranslationError("翻译服务没有响应。检查网络或代理设置") from exc
    except (KeyError, IndexError, ValueError) as exc:
        raise TranslationError("翻译服务返回了无法识别的结果") from exc
    if not out:
        raise TranslationError("翻译服务返回了空结果")
    return out


_PRETRANSLATE_LOCK = threading.Lock()
_PRETRANSLATE_ACTIVE: set[str] = set()
_STOP_ERRORS = ("Key 无效", "余额不足", "额度已用完", "尚未", "请先在")


def pretranslate_session(
    session: str,
    config: dict[str, Any] | None = None,
    *,
    max_workers: int | None = None,
) -> int:
    """Silently pre-translate abstracts matching ``abstract_translation`` scope for ``session``."""
    from .. import db
    from ..agents import client as aclient
    from ..log import get_logger
    from ..search import screening

    cfg = config or load_config()
    wanted = screening.translate_wanted(cfg)
    if not wanted or not is_ready(cfg) or not db.session_exists(session):
        return 0

    record = db.load_screening(session)
    pending = [
        it
        for it in (record.get("items") or [])
        if screening._rating(it) in wanted
        and str(it.get("abstract") or "").strip()
        and not it.get("abstract_zh")
    ]
    if not pending:
        return 0

    workers = max(1, int(max_workers or min(2, aclient.recommended_concurrency(cfg, task="rate"))))
    log = get_logger()
    translated = 0
    stop_early = threading.Event()

    def _one(it: dict[str, Any]) -> bool:
        if stop_early.is_set():
            return False
        try:
            zh = translate_text(str(it["abstract"]), cfg)
        except TranslationError as exc:
            msg = str(exc)
            log.debug("pretranslate skipped (%s): %s", it.get("doi") or it.get("title"), msg)
            if any(k in msg for k in _STOP_ERRORS):
                stop_early.set()
            return False
        except Exception as exc:
            log.debug("pretranslate error (%s): %s", it.get("doi") or it.get("title"), exc)
            return False
        if zh:
            db.set_item_abstract_zh(session, it.get("doi"), it.get("title"), zh)
            return True
        return False

    if workers == 1 or len(pending) == 1:
        for it in pending:
            if _one(it):
                translated += 1
            if stop_early.is_set():
                break
        return translated

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, it) for it in pending]
        while futures:
            done_set, not_done = wait(futures, return_when=FIRST_COMPLETED)
            for fut in done_set:
                try:
                    if fut.result():
                        translated += 1
                except Exception as exc:
                    log.debug("pretranslate future error: %s", exc)
            if stop_early.is_set():
                for fut in not_done:
                    fut.cancel()
                break
            futures = list(not_done)
    return translated


def start_pretranslate_background(
    session: str,
    config: dict[str, Any] | None = None,
) -> threading.Thread | None:
    """Spawn a background daemon thread to pre-translate matching abstracts once per session."""
    from .. import db
    from ..search import screening

    sid = str(session or "").strip()
    if not sid:
        return None
    cfg = config or load_config()
    if not screening.translate_wanted(cfg) or not is_ready(cfg) or not db.session_exists(sid):
        return None

    with _PRETRANSLATE_LOCK:
        if sid in _PRETRANSLATE_ACTIVE:
            return None
        _PRETRANSLATE_ACTIVE.add(sid)

    def _run() -> None:
        try:
            pretranslate_session(sid, cfg)
        finally:
            with _PRETRANSLATE_LOCK:
                _PRETRANSLATE_ACTIVE.discard(sid)

    t = threading.Thread(target=_run, daemon=True, name=f"pretranslate-{sid[:20]}")
    t.start()
    return t
