"""EGO Lite CDP browser backend (zero new Python dependencies).

Connects to an already-running EGO Lite desktop browser via Chrome DevTools
Protocol (CDP, default ``http://127.0.0.1:9222``), or optionally launches it
when ``ego_lite_auto_launch`` is enabled. Reuses whichever Playwright sync
client is already installed (``patchright`` or ``playwright``).

Supported config keys (read directly from ``config: dict``):
- ``ego_lite_cdp_url``: CDP HTTP/WS endpoint (default ``http://127.0.0.1:9222``)
- ``ego_lite_executable``: explicit path to the EGO Lite executable
- ``ego_lite_auto_launch``: launch EGO Lite when CDP is unreachable (bool)
- ``ego_lite_user_data_dir``: optional ``--user-data-dir`` for auto-launch
- ``ego_lite_launch_timeout``: seconds to wait for CDP after launch (float)
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

DEFAULT_CDP_URL = "http://127.0.0.1:9222"
DEFAULT_PROBE_TIMEOUT = 2.0
DEFAULT_LAUNCH_TIMEOUT = 15.0
_POLL_INTERVAL = 0.25

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_CLI_NAMES_WIN = ("ego-lite", "EGO Lite", "egolite")
_CLI_NAMES_POSIX = ("ego-lite", "egolite", "EGO-Lite")


@dataclass(frozen=True)
class EgoLiteStatus:
    """Snapshot of EGO Lite CDP readiness and executable discovery."""

    cdp_url: str
    reachable: bool
    browser: str = ""
    ws_endpoint: str = ""
    executable: str = ""
    error: str = ""
    auto_launched: bool = False
    raw: dict[str, Any] = field(default_factory=dict)


def normalize_cdp_url(url: str | None) -> str:
    """Normalize a CDP endpoint into ``scheme://host:port``.

    Accepts bare ports (``"9222"``), ``host:port``, ``http(s)://...``, and
    ``ws(s)://...`` URLs (converted to ``http(s)`` for ``/json/version``).
    Empty/None falls back to ``DEFAULT_CDP_URL``. Raises ``ValueError`` for
    malformed URLs or unsupported schemes.
    """
    raw = str(url or "").strip()
    if not raw:
        return DEFAULT_CDP_URL
    if raw.isdigit():
        port = int(raw)
        if not (1 <= port <= 65535):
            raise ValueError(f"invalid CDP port: {raw}")
        return f"http://127.0.0.1:{port}"
    if "://" not in raw:
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme == "ws":
        scheme = "http"
    elif scheme == "wss":
        scheme = "https"
    elif scheme not in ("http", "https"):
        raise ValueError(f"unsupported CDP URL scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise ValueError(f"missing host in CDP URL: {url!r}")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"invalid port in CDP URL: {url!r}") from exc
    if port is not None and not (1 <= port <= 65535):
        raise ValueError(f"invalid port in CDP URL: {port}")
    host_fmt = f"[{host}]" if ":" in host else host
    netloc = f"{host_fmt}:{port}" if port is not None else host_fmt
    return f"{scheme}://{netloc}"


def _extract_cdp_port(base_url: str) -> tuple[str, int]:
    """Return ``(hostname, port)`` from a normalized CDP URL."""
    parsed = urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    if parsed.port is not None:
        return host, parsed.port
    return host, 443 if parsed.scheme == "https" else 80


def _windows_candidate_paths(env: dict[str, str] | None = None) -> list[Path]:
    e = os.environ if env is None else env
    roots: list[Path] = []
    for key in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "ProgramW6432"):
        val = str(e.get(key, "") or "").strip()
        if val:
            roots.append(Path(val))
    rel_paths = (
        Path("EGO Lite") / "EGO Lite.exe",
        Path("EGO Lite") / "ego-lite.exe",
        Path("EGO Lite") / "chrome.exe",
        Path("Programs") / "EGO Lite" / "EGO Lite.exe",
        Path("Programs") / "EGO Lite" / "ego-lite.exe",
        Path("ego-lite") / "ego-lite.exe",
    )
    return [root / rel for root in roots for rel in rel_paths]


def _macos_candidate_paths(home: Path | None = None) -> list[Path]:
    user_home = Path.home() if home is None else home
    bases = (Path("/Applications"), user_home / "Applications")
    rel_paths = (
        Path("EGO Lite.app") / "Contents" / "MacOS" / "EGO Lite",
        Path("ego-lite.app") / "Contents" / "MacOS" / "ego-lite",
    )
    return [base / rel for base in bases for rel in rel_paths]


def _candidate_executable_paths() -> list[Path]:
    if sys.platform == "win32":
        return _windows_candidate_paths()
    if sys.platform == "darwin":
        return _macos_candidate_paths()
    return []


def find_ego_lite_executable(config: dict[str, Any] | None = None) -> str | None:
    """Locate the EGO Lite desktop browser executable.

    Priority:
    1. ``config["ego_lite_executable"]``
    2. ``EGO_LITE_EXECUTABLE`` / ``LITLOOP_EGO_LITE_EXECUTABLE`` env vars
    3. Standard Windows/macOS install locations (derived from env vars / home)
    4. ``PATH`` lookup via ``shutil.which``
    """
    cfg = config or {}
    explicit = str(cfg.get("ego_lite_executable", "") or "").strip()
    if explicit:
        path = Path(explicit).expanduser()
        if path.is_file():
            return str(path)
        logger.warning(
            "ego_lite: configured ego_lite_executable '%s' not found, falling back to auto-detection",
            explicit,
        )

    for env_key in ("EGO_LITE_EXECUTABLE", "LITLOOP_EGO_LITE_EXECUTABLE"):
        env_val = str(os.environ.get(env_key, "") or "").strip()
        if env_val:
            path = Path(env_val).expanduser()
            if path.is_file():
                return str(path)
            logger.warning("ego_lite: %s '%s' not found", env_key, env_val)

    for candidate in _candidate_executable_paths():
        if candidate.is_file():
            return str(candidate)

    names = _CLI_NAMES_WIN if sys.platform == "win32" else _CLI_NAMES_POSIX
    for name in names:
        found = shutil.which(name)
        if found:
            return found

    return None


def _urlopen_direct(request: urllib.request.Request, timeout: float) -> Any:
    """Fetch a local CDP endpoint without consulting OS/env HTTP proxies."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(request, timeout=timeout)


def _is_timeout_error(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    if isinstance(exc, urllib.error.URLError) and isinstance(
        exc.reason, (TimeoutError, socket.timeout)
    ):
        return True
    return False


def probe_ego_lite_cdp(
    url: str | None = None,
    *,
    timeout: float = DEFAULT_PROBE_TIMEOUT,
) -> dict[str, Any]:
    """Probe ``{cdp_url}/json/version`` and return a structured health result.

    Returns a dict with keys: ``ok``, ``cdp_url``, ``browser``,
    ``ws_endpoint``, ``error``, ``raw``.
    """
    try:
        base_url = normalize_cdp_url(url)
    except ValueError as exc:
        return {
            "ok": False,
            "cdp_url": str(url or "").strip(),
            "browser": "",
            "ws_endpoint": "",
            "error": f"invalid CDP URL: {exc}",
            "raw": {},
        }

    probe_timeout = max(0.1, float(timeout))
    version_url = f"{base_url}/json/version"
    req = urllib.request.Request(version_url, headers={"Accept": "application/json"})

    try:
        with _urlopen_direct(req, timeout=probe_timeout) as resp:
            status_code = getattr(resp, "status", None)
            if status_code is not None and int(status_code) >= 400:
                return {
                    "ok": False,
                    "cdp_url": base_url,
                    "browser": "",
                    "ws_endpoint": "",
                    "error": f"CDP probe HTTP {status_code}",
                    "raw": {},
                }
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return {
            "ok": False,
            "cdp_url": base_url,
            "browser": "",
            "ws_endpoint": "",
            "error": f"CDP probe HTTP {exc.code}: {exc.reason}",
            "raw": {},
        }
    except Exception as exc:  # noqa: BLE001 - report structured probe failure
        if _is_timeout_error(exc):
            err = f"CDP probe timed out after {probe_timeout:.1f}s: {exc}"
        else:
            err = f"CDP endpoint unreachable: {exc}"
        return {
            "ok": False,
            "cdp_url": base_url,
            "browser": "",
            "ws_endpoint": "",
            "error": err,
            "raw": {},
        }

    try:
        payload = json.loads(body)
    except (ValueError, TypeError) as exc:
        return {
            "ok": False,
            "cdp_url": base_url,
            "browser": "",
            "ws_endpoint": "",
            "error": f"CDP endpoint returned non-JSON response: {exc}",
            "raw": {},
        }

    if not isinstance(payload, dict):
        return {
            "ok": False,
            "cdp_url": base_url,
            "browser": "",
            "ws_endpoint": "",
            "error": "CDP endpoint returned non-object JSON payload",
            "raw": {},
        }

    return {
        "ok": True,
        "cdp_url": base_url,
        "browser": str(payload.get("Browser", "") or ""),
        "ws_endpoint": str(payload.get("webSocketDebuggerUrl", "") or ""),
        "error": "",
        "raw": payload,
    }


def ego_lite_status(
    config: dict[str, Any] | None = None,
    *,
    timeout: float = DEFAULT_PROBE_TIMEOUT,
) -> EgoLiteStatus:
    """Return the combined executable discovery and CDP probe status."""
    cfg = config or {}
    cdp_url = str(cfg.get("ego_lite_cdp_url", "") or DEFAULT_CDP_URL)
    executable = find_ego_lite_executable(cfg) or ""
    probe = probe_ego_lite_cdp(cdp_url, timeout=timeout)
    return EgoLiteStatus(
        cdp_url=probe["cdp_url"],
        reachable=bool(probe["ok"]),
        browser=probe["browser"],
        ws_endpoint=probe["ws_endpoint"],
        executable=executable,
        error=probe["error"],
        raw=probe["raw"],
    )


def _resolve_launch_timeout(config: dict[str, Any] | None) -> float:
    cfg = config or {}
    raw = cfg.get("ego_lite_launch_timeout", DEFAULT_LAUNCH_TIMEOUT)
    try:
        return max(0.1, float(raw))
    except (TypeError, ValueError):
        return DEFAULT_LAUNCH_TIMEOUT


def launch_ego_lite_process(
    config: dict[str, Any] | None = None,
    *,
    cdp_url: str | None = None,
    executable: str | None = None,
    args: list[str] | None = None,
) -> tuple[subprocess.Popen[Any] | None, EgoLiteStatus]:
    """Launch EGO Lite with ``--remote-debugging-port`` and poll until CDP is ready."""
    cfg = config or {}
    raw_url = cdp_url if cdp_url is not None else cfg.get("ego_lite_cdp_url", DEFAULT_CDP_URL)
    try:
        base_url = normalize_cdp_url(raw_url)
    except ValueError as exc:
        return None, EgoLiteStatus(
            cdp_url=str(raw_url or ""),
            reachable=False,
            error=f"invalid CDP URL: {exc}",
        )

    host, port = _extract_cdp_port(base_url)
    if host not in _LOOPBACK_HOSTS:
        return None, EgoLiteStatus(
            cdp_url=base_url,
            reachable=False,
            error=(
                f"cannot auto-launch EGO Lite for non-local CDP host '{host}'. "
                "Start the remote browser manually or point ego_lite_cdp_url to 127.0.0.1."
            ),
        )

    exe = executable or find_ego_lite_executable(cfg)
    if not exe:
        return None, EgoLiteStatus(
            cdp_url=base_url,
            reachable=False,
            error=(
                "EGO Lite executable not found. Set ego_lite_executable in config, "
                "install EGO Lite, or start it manually with "
                f"--remote-debugging-port={port}."
            ),
        )

    cmd = [exe, f"--remote-debugging-port={port}"]
    user_data_dir = str(cfg.get("ego_lite_user_data_dir", "") or "").strip()
    if user_data_dir:
        cmd.append(f"--user-data-dir={user_data_dir}")
    if args:
        cmd.extend(args)

    popen_kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if sys.platform == "win32":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        if flags:
            popen_kwargs["creationflags"] = flags

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except Exception as exc:  # noqa: BLE001 - surface clear launch error
        return None, EgoLiteStatus(
            cdp_url=base_url,
            reachable=False,
            executable=exe,
            error=f"failed to launch EGO Lite '{exe}': {exc}",
        )

    launch_timeout = _resolve_launch_timeout(cfg)
    deadline = time.monotonic() + launch_timeout
    last_error = ""
    while True:
        probe = probe_ego_lite_cdp(base_url, timeout=min(DEFAULT_PROBE_TIMEOUT, launch_timeout))
        if probe["ok"]:
            return proc, EgoLiteStatus(
                cdp_url=probe["cdp_url"],
                reachable=True,
                browser=probe["browser"],
                ws_endpoint=probe["ws_endpoint"],
                executable=exe,
                auto_launched=True,
                raw=probe["raw"],
            )
        last_error = probe["error"]
        if time.monotonic() >= deadline:
            break
        time.sleep(_POLL_INTERVAL)

    return proc, EgoLiteStatus(
        cdp_url=base_url,
        reachable=False,
        executable=exe,
        auto_launched=True,
        error=(
            f"launched EGO Lite ('{exe}') but CDP at {base_url} did not become ready "
            f"within {launch_timeout:.1f}s ({last_error})"
        ),
    )


def _load_sync_playwright() -> Any:
    """Import ``sync_playwright`` from installed ``patchright`` or ``playwright``."""
    for mod_name in ("patchright.sync_api", "playwright.sync_api"):
        try:
            module = __import__(mod_name, fromlist=["sync_playwright"])
            return module.sync_playwright
        except ImportError:
            continue
    raise RuntimeError(
        "EGO Lite CDP attach requires a Playwright client ('patchright' or 'playwright'), "
        "neither of which is installed. Run: pip install patchright (or pip install playwright)"
    )


def is_ego_lite_client_available() -> bool:
    """Return True when a Playwright sync client (patchright or playwright) is importable."""
    try:
        _load_sync_playwright()
        return True
    except RuntimeError:
        return False


def attach_ego_lite(
    config: dict[str, Any] | None = None,
    *,
    cdp_url: str | None = None,
    auto_launch: bool | None = None,
    probe_timeout: float = DEFAULT_PROBE_TIMEOUT,
    args: list[str] | None = None,
) -> Any:
    """Attach to a running EGO Lite browser over CDP and return a Playwright Browser.

    Closing the returned browser detaches the Playwright driver without killing
    the user's desktop EGO Lite process.
    """
    sync_playwright = _load_sync_playwright()
    cfg = config or {}
    raw_url = cdp_url if cdp_url is not None else cfg.get("ego_lite_cdp_url", DEFAULT_CDP_URL)
    should_launch = bool(cfg.get("ego_lite_auto_launch", False)) if auto_launch is None else auto_launch

    probe = probe_ego_lite_cdp(raw_url, timeout=probe_timeout)
    if not probe["ok"]:
        if should_launch:
            _, status = launch_ego_lite_process(cfg, cdp_url=raw_url, args=args)
            if not status.reachable:
                raise RuntimeError(status.error)
            endpoint = status.ws_endpoint or status.cdp_url
        else:
            target = probe["cdp_url"] or str(raw_url)
            raise RuntimeError(
                f"EGO Lite CDP is not reachable at {target}: {probe['error']}. "
                "Start EGO Lite with remote debugging enabled or set ego_lite_auto_launch=true."
            )
    else:
        endpoint = probe["ws_endpoint"] or probe["cdp_url"]

    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(endpoint)
    except Exception as exc:
        try:
            pw.stop()
        except Exception:
            pass
        raise RuntimeError(f"failed to attach to EGO Lite CDP at {endpoint}: {exc}") from exc

    original_close = browser.close

    def _detach_with_cleanup() -> None:
        try:
            original_close()
        finally:
            try:
                pw.stop()
            except Exception:
                pass

    browser.close = _detach_with_cleanup  # type: ignore[method-assign]
    return browser


def attach_ego_lite_context(
    config: dict[str, Any] | None = None,
    *,
    cdp_url: str | None = None,
    auto_launch: bool | None = None,
    probe_timeout: float = DEFAULT_PROBE_TIMEOUT,
    args: list[str] | None = None,
) -> Any:
    """Attach to EGO Lite over CDP and return its primary BrowserContext."""
    browser = attach_ego_lite(
        config,
        cdp_url=cdp_url,
        auto_launch=auto_launch,
        probe_timeout=probe_timeout,
        args=args,
    )
    contexts = getattr(browser, "contexts", None) or []
    context = contexts[0] if contexts else browser.new_context()

    def _detach_context() -> None:
        browser.close()

    context.close = _detach_context  # type: ignore[method-assign]
    return context
