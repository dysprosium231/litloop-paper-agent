"""Cache management for LitLoop."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any


def cache_key(identifier: str) -> str:
    return hashlib.sha256(identifier.lower().encode("utf-8")).hexdigest()[:24]


def cache_path(identifier: str, config: dict[str, Any]) -> Path:
    return Path(config["cache_dir"]) / f"{cache_key(identifier)}.json"


def cache_get(identifier: str, config: dict[str, Any]) -> dict[str, Any] | None:
    path = cache_path(identifier, config)
    if not path.exists():
        return None
    ttl = float(config.get("cache_ttl_hours", 168)) * 3600
    if ttl > 0 and time.time() - path.stat().st_mtime > ttl:
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def cache_set(identifier: str, result: dict[str, Any], config: dict[str, Any]) -> None:
    cache_dir = Path(config["cache_dir"])
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(identifier, config)
    tmp = target.with_suffix(".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, ensure_ascii=False)
        tmp.replace(target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def cache_clear(identifier: str | None, config: dict[str, Any]) -> int:
    cache_dir = Path(config["cache_dir"])
    if not cache_dir.exists():
        return 0
    if identifier:
        path = cache_path(identifier, config)
        if path.exists():
            path.unlink()
            return 1
        return 0
    count = 0
    for f in cache_dir.glob("*.json"):
        f.unlink()
        count += 1
    return count


def search_cache_key(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def search_cache_path(payload: dict[str, Any], config: dict[str, Any]) -> Path:
    return Path(config["cache_dir"]) / f"search_{search_cache_key(payload)}.json"


def search_cache_get(payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any] | None:
    ttl_hours = float(config.get("search_cache_ttl_hours", 168))
    if ttl_hours <= 0:
        return None
    path = search_cache_path(payload, config)
    if not path.exists():
        return None
    if time.time() - path.stat().st_mtime > ttl_hours * 3600:
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def search_cache_set(payload: dict[str, Any], data: dict[str, Any], config: dict[str, Any]) -> None:
    if float(config.get("search_cache_ttl_hours", 168)) <= 0:
        return
    cache_dir = Path(config["cache_dir"])
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = search_cache_path(payload, config)
    tmp = target.with_name(f".{target.name}.{hash(target) & 0xFFFF:x}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        tmp.replace(target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def abstract_cache_path(doi: str, config: dict[str, Any]) -> Path:
    return Path(config["cache_dir"]) / f"abs_{cache_key(doi)}.json"


def abstract_cache_get(doi: str, config: dict[str, Any]) -> tuple[str, str] | None:
    """Return ``(abstract_text, source)`` from local DOI abstract cache, or ``None``."""
    if not doi or not config.get("cache_dir"):
        return None
    ttl_hours = float(config.get("abstract_cache_ttl_hours", 2160))  # 90 days default
    if ttl_hours <= 0:
        return None
    path = abstract_cache_path(doi, config)
    if not path.exists():
        return None
    try:
        if time.time() - path.stat().st_mtime > ttl_hours * 3600:
            return None
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get("abstract"):
            return str(data["abstract"]), str(data.get("source") or "cache")
    except Exception:
        return None
    return None


def abstract_cache_set(doi: str, abstract: str, source: str, config: dict[str, Any]) -> None:
    """Persist a non-empty cleaned abstract keyed by DOI."""
    if not doi or not abstract or not config.get("cache_dir"):
        return
    if float(config.get("abstract_cache_ttl_hours", 2160)) <= 0:
        return
    cache_dir = Path(config["cache_dir"])
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = abstract_cache_path(doi, config)
    tmp = target.with_name(f".{target.name}.{hash(target) & 0xFFFF:x}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            json.dump({"doi": doi.lower(), "abstract": abstract, "source": source}, fh, ensure_ascii=False)
        tmp.replace(target)
    except Exception:
        tmp.unlink(missing_ok=True)
