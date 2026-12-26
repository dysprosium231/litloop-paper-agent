"""Background MCP batch download runner and persistent progress status store."""

from __future__ import annotations

from pathlib import Path
import re
import threading
import time
from typing import Any, Callable

from .. import config as _config
from .. import store
from ..log import get_logger

logger = get_logger()

_LOCK = threading.Lock()
_BATCHES: dict[str, dict[str, Any]] = {}
_SAFE_ID_RE = re.compile(r"[^\w.-]+")


def batches_dir() -> Path:
    d = Path(_config.DATA_DIR) / "mcp_batches"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe_id(batch_id: str) -> str:
    cleaned = _SAFE_ID_RE.sub("_", str(batch_id or "").strip()).strip("._")
    return cleaned or f"batch-{int(time.time())}"


def _batch_path(batch_id: str) -> Path:
    return batches_dir() / f"{_safe_id(batch_id)}.json"


def make_batch_id(prefix: str = "batch") -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return _safe_id(f"{prefix}-{stamp}")


def _strip_attempts(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {k: v for k, v in r.items() if k != "attempts"} if isinstance(r, dict) else r
        for r in items
    ]


def _persist(snapshot: dict[str, Any]) -> None:
    try:
        store.write_json(_batch_path(snapshot["batch_id"]), snapshot)
    except OSError as exc:
        logger.debug("mcp_batches persist skipped for %s: %s", snapshot.get("batch_id"), exc)


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def start_async_batch(
    batch_id: str,
    identifiers: list[str],
    *,
    output_dir: str,
    runner_fn: Callable[[Callable[[dict[str, Any]], None]], dict[str, Any]],
    auth_warning: str | None = None,
) -> dict[str, Any]:
    """Launch an MCP batch download in a daemon thread and persist live progress."""
    bid = _safe_id(batch_id or make_batch_id())
    clean_ids = [str(i).strip() for i in identifiers if str(i).strip()]
    now = _now_str()

    with _LOCK:
        existing = _BATCHES.get(bid)
        if existing and existing.get("state") == "running":
            return {
                **dict(existing),
                "async_mode": True,
                "already_running": True,
                "next_step": f"call litloop_batch_status(batch_id='{bid}') to poll progress",
            }
        snapshot: dict[str, Any] = {
            "schema": store.SCHEMA,
            "batch_id": bid,
            "state": "running",
            "output_dir": str(output_dir),
            "total": len(clean_ids),
            "done": 0,
            "succeeded": 0,
            "failed": 0,
            "in_progress": [],
            "pending": list(clean_ids),
            "results": [],
            "failed_dois": [],
            "started_at": now,
            "updated_at": now,
            "finished_at": None,
            "error": None,
            "auth_warning": auth_warning,
        }
        _BATCHES[bid] = snapshot
        _persist(snapshot)
        initial = dict(snapshot)

    def _on_item_done(item: dict[str, Any]) -> None:
        if not isinstance(item, dict):
            return
        ident = str(item.get("identifier") or item.get("doi") or "").strip()
        ok = bool(item.get("success"))
        clean_item = {k: v for k, v in item.items() if k != "attempts"}
        with _LOCK:
            cur = _BATCHES.get(bid)
            if cur is None:
                return
            cur["done"] = int(cur.get("done") or 0) + 1
            if ok:
                cur["succeeded"] = int(cur.get("succeeded") or 0) + 1
            else:
                cur["failed"] = int(cur.get("failed") or 0) + 1
                if ident and ident not in cur["failed_dois"]:
                    cur["failed_dois"].append(ident)
            if ident:
                cur["pending"] = [x for x in cur.get("pending") or [] if x != ident]
                cur["in_progress"] = [x for x in cur.get("in_progress") or [] if x != ident]
            cur["results"].append(clean_item)
            cur["updated_at"] = _now_str()
            _persist(cur)

    def _worker() -> None:
        try:
            summary = runner_fn(_on_item_done)
            raw_results = summary.get("results") if isinstance(summary, dict) else None
            with _LOCK:
                cur = _BATCHES.get(bid)
                if cur is None:
                    return
                if isinstance(raw_results, list):
                    stripped = _strip_attempts(raw_results)
                    cur["results"] = stripped
                    cur["done"] = len(stripped)
                    cur["succeeded"] = sum(1 for r in stripped if isinstance(r, dict) and r.get("success"))
                    cur["failed"] = len(stripped) - cur["succeeded"]
                    cur["failed_dois"] = [
                        str(r.get("doi") or r.get("identifier") or "")
                        for r in stripped
                        if isinstance(r, dict) and not r.get("success")
                    ]
                cur["pending"] = []
                cur["in_progress"] = []
                cur["state"] = "done"
                cur["updated_at"] = _now_str()
                cur["finished_at"] = cur["updated_at"]
                if isinstance(summary, dict) and summary.get("auth_warning") and not cur.get("auth_warning"):
                    cur["auth_warning"] = summary["auth_warning"]
                _persist(cur)
        except Exception as exc:
            logger.debug("async mcp batch %s failed: %s", bid, exc)
            with _LOCK:
                cur = _BATCHES.get(bid)
                if cur is None:
                    return
                cur["state"] = "failed"
                cur["error"] = str(exc)
                cur["updated_at"] = _now_str()
                cur["finished_at"] = cur["updated_at"]
                _persist(cur)

    t = threading.Thread(target=_worker, name=f"litloop-mcp-batch-{bid}", daemon=True)
    t.start()
    return {
        **initial,
        "async_mode": True,
        "next_step": f"call litloop_batch_status(batch_id='{bid}') to poll progress",
    }


def _reconcile_stale(data: dict[str, Any]) -> dict[str, Any]:
    """Mark a persisted ``running`` batch as ``interrupted`` when no live worker owns it."""
    if data.get("state") != "running":
        return data
    out = dict(data)
    now = _now_str()
    out["state"] = "interrupted"
    out["in_progress"] = []
    if not out.get("error"):
        out["error"] = (
            "MCP 服务已重启，后台批量下载任务已中断；已完成篇目已写入本地缓存与 .doi_index.json，"
            "可对剩余 DOI 重新发起下载。"
        )
    out["updated_at"] = now
    if not out.get("finished_at"):
        out["finished_at"] = now
    _persist(out)
    return out


def get_batch_status(batch_id: str = "", *, limit: int = 20) -> dict[str, Any]:
    """Return status of one async MCP batch or list recent batches when ``batch_id`` is empty."""
    bid = str(batch_id or "").strip()
    if bid:
        safe = _safe_id(bid)
        with _LOCK:
            live = _BATCHES.get(safe)
            if live is not None:
                return dict(live)
            path = _batch_path(safe)
            if path.is_file():
                try:
                    data = store.read_json(path)
                    if isinstance(data, dict):
                        if data.get("state") == "running":
                            return _reconcile_stale(data)
                        return data
                except (OSError, ValueError):
                    pass
        return {"error": f"batch not found: {bid}"}

    entries: dict[str, dict[str, Any]] = {}
    for p in sorted(batches_dir().glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = store.read_json(p)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("batch_id"):
            bid_key = str(data["batch_id"])
            if data.get("state") == "running":
                with _LOCK:
                    if bid_key not in _BATCHES:
                        data = _reconcile_stale(data)
            entries[bid_key] = data
    with _LOCK:
        for k, v in _BATCHES.items():
            entries[k] = dict(v)

    ordered = sorted(
        entries.values(),
        key=lambda d: str(d.get("updated_at") or d.get("started_at") or ""),
        reverse=True,
    )[: max(1, int(limit or 20))]
    return {
        "batches": [
            {
                "batch_id": d.get("batch_id"),
                "state": d.get("state"),
                "total": d.get("total", 0),
                "done": d.get("done", 0),
                "succeeded": d.get("succeeded", 0),
                "failed": d.get("failed", 0),
                "started_at": d.get("started_at"),
                "finished_at": d.get("finished_at"),
                "auth_warning": d.get("auth_warning"),
            }
            for d in ordered
        ]
    }
