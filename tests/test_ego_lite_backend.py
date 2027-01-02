"""Offline unit tests for the EGO Lite CDP backend and CloakBrowser deprecation."""

from __future__ import annotations

import io
import json
import socket
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from litloop.browser import backend as bb
from litloop.browser import ego_lite


class _FakeHTTPResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._buf = io.BytesIO(body)
        self.status = status

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class TestNormalizeCdpUrl:
    def test_defaults_when_empty(self):
        assert ego_lite.normalize_cdp_url(None) == "http://127.0.0.1:9222"
        assert ego_lite.normalize_cdp_url("   ") == "http://127.0.0.1:9222"

    def test_accepts_port_host_port_http_and_ws(self):
        assert ego_lite.normalize_cdp_url("9333") == "http://127.0.0.1:9333"
        assert ego_lite.normalize_cdp_url("127.0.0.1:9444") == "http://127.0.0.1:9444"
        assert ego_lite.normalize_cdp_url("http://localhost:9222/json/version") == "http://localhost:9222"
        assert ego_lite.normalize_cdp_url("ws://127.0.0.1:9222/devtools/browser/abc") == "http://127.0.0.1:9222"
        assert ego_lite.normalize_cdp_url("wss://example.org:9443/devtools") == "https://example.org:9443"

    @pytest.mark.parametrize("bad", ["ftp://127.0.0.1:9222", "http:///no-host", "99999", "0"])
    def test_rejects_invalid_urls(self, bad):
        with pytest.raises(ValueError):
            ego_lite.normalize_cdp_url(bad)


class TestFindEgoLiteExecutable:
    def test_explicit_config_wins(self, tmp_path):
        exe = tmp_path / "custom-ego.exe"
        exe.write_bytes(b"")
        assert ego_lite.find_ego_lite_executable({"ego_lite_executable": str(exe)}) == str(exe)

    def test_missing_explicit_falls_back_to_env(self, tmp_path, monkeypatch):
        exe = tmp_path / "env-ego.exe"
        exe.write_bytes(b"")
        monkeypatch.setenv("EGO_LITE_EXECUTABLE", str(exe))
        result = ego_lite.find_ego_lite_executable({"ego_lite_executable": str(tmp_path / "missing.exe")})
        assert result == str(exe)

    def test_windows_candidates_use_env_roots(self, tmp_path):
        exe = tmp_path / "local" / "Programs" / "EGO Lite" / "EGO Lite.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"")
        candidates = ego_lite._windows_candidate_paths({"LOCALAPPDATA": str(tmp_path / "local")})
        assert exe in candidates

    def test_macos_candidates_use_home_and_applications(self, tmp_path):
        candidates = ego_lite._macos_candidate_paths(home=tmp_path)
        assert Path("/Applications/EGO Lite.app/Contents/MacOS/EGO Lite") in candidates
        assert (tmp_path / "Applications/EGO Lite.app/Contents/MacOS/EGO Lite") in candidates

    def test_falls_back_to_which_when_candidates_missing(self, monkeypatch):
        monkeypatch.delenv("EGO_LITE_EXECUTABLE", raising=False)
        monkeypatch.delenv("LITLOOP_EGO_LITE_EXECUTABLE", raising=False)
        monkeypatch.setattr(ego_lite, "_candidate_executable_paths", lambda: [])
        monkeypatch.setattr(ego_lite.shutil, "which", lambda name: "/opt/bin/ego-lite" if name == "ego-lite" else None)
        assert ego_lite.find_ego_lite_executable({}) == "/opt/bin/ego-lite"


class TestProbeEgoLiteCdp:
    def test_reachable_valid_json(self, monkeypatch):
        payload = {
            "Browser": "Chrome/134.0.0.0",
            "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/browser/123",
        }
        monkeypatch.setattr(
            ego_lite,
            "_urlopen_direct",
            lambda req, timeout: _FakeHTTPResponse(json.dumps(payload).encode("utf-8")),
        )
        res = ego_lite.probe_ego_lite_cdp("http://127.0.0.1:9222/")
        assert res["ok"] is True
        assert res["cdp_url"] == "http://127.0.0.1:9222"
        assert res["browser"] == "Chrome/134.0.0.0"
        assert res["ws_endpoint"] == "ws://127.0.0.1:9222/devtools/browser/123"
        assert res["error"] == ""

    def test_unreachable_connection_error(self, monkeypatch):
        def _fail(req, timeout):
            raise urllib.error.URLError("connection refused")

        monkeypatch.setattr(ego_lite, "_urlopen_direct", _fail)
        res = ego_lite.probe_ego_lite_cdp("127.0.0.1:9222")
        assert res["ok"] is False
        assert "unreachable" in res["error"].lower()

    def test_timeout_error(self, monkeypatch):
        def _timeout(req, timeout):
            raise urllib.error.URLError(socket.timeout("timed out"))

        monkeypatch.setattr(ego_lite, "_urlopen_direct", _timeout)
        res = ego_lite.probe_ego_lite_cdp("http://127.0.0.1:9222", timeout=0.5)
        assert res["ok"] is False
        assert "timed out" in res["error"].lower()

    def test_non_json_response(self, monkeypatch):
        monkeypatch.setattr(
            ego_lite,
            "_urlopen_direct",
            lambda req, timeout: _FakeHTTPResponse(b"<html>not json</html>"),
        )
        res = ego_lite.probe_ego_lite_cdp("http://127.0.0.1:9222")
        assert res["ok"] is False
        assert "non-json" in res["error"].lower()

    def test_non_object_json_response(self, monkeypatch):
        monkeypatch.setattr(
            ego_lite,
            "_urlopen_direct",
            lambda req, timeout: _FakeHTTPResponse(b'["unexpected"]'),
        )
        res = ego_lite.probe_ego_lite_cdp("http://127.0.0.1:9222")
        assert res["ok"] is False
        assert "non-object" in res["error"].lower()

    def test_http_error_response(self, monkeypatch):
        def _http_err(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", None, None)

        monkeypatch.setattr(ego_lite, "_urlopen_direct", _http_err)
        res = ego_lite.probe_ego_lite_cdp("http://127.0.0.1:9222")
        assert res["ok"] is False
        assert "503" in res["error"]

    def test_invalid_url_returns_structured_failure(self):
        res = ego_lite.probe_ego_lite_cdp("ftp://bad-host:9222")
        assert res["ok"] is False
        assert "invalid cdp url" in res["error"].lower()


class TestAttachAndLaunch:
    def test_missing_playwright_client_raises_clear_error(self, monkeypatch):
        real_import = __import__

        def _deny(name, *args, **kwargs):
            if name in ("patchright.sync_api", "playwright.sync_api"):
                raise ImportError(name)
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr("builtins.__import__", _deny)
        assert ego_lite.is_ego_lite_client_available() is False
        with pytest.raises(RuntimeError, match="pip install patchright"):
            ego_lite.attach_ego_lite({})

    def test_attach_unreachable_without_auto_launch_raises(self, monkeypatch):
        monkeypatch.setattr(ego_lite, "_load_sync_playwright", lambda: object)
        monkeypatch.setattr(
            ego_lite,
            "probe_ego_lite_cdp",
            lambda url, timeout=2.0: {
                "ok": False,
                "cdp_url": "http://127.0.0.1:9222",
                "browser": "",
                "ws_endpoint": "",
                "error": "CDP endpoint unreachable: refused",
                "raw": {},
            },
        )
        with pytest.raises(RuntimeError, match="ego_lite_auto_launch"):
            ego_lite.attach_ego_lite({"ego_lite_cdp_url": "http://127.0.0.1:9222"})

    def test_attach_connects_over_cdp_and_cleans_up(self, monkeypatch):
        events: list[str] = []

        class _FakeBrowser:
            def close(self):
                events.append("browser.close")

        class _FakeChromium:
            def connect_over_cdp(self, endpoint):
                events.append(f"connect:{endpoint}")
                return _FakeBrowser()

        class _FakePW:
            chromium = _FakeChromium()

            def stop(self):
                events.append("pw.stop")

        monkeypatch.setattr(
            ego_lite,
            "_load_sync_playwright",
            lambda: lambda: SimpleNamespace(start=lambda: _FakePW()),
        )
        monkeypatch.setattr(
            ego_lite,
            "probe_ego_lite_cdp",
            lambda url, timeout=2.0: {
                "ok": True,
                "cdp_url": "http://127.0.0.1:9222",
                "browser": "Chrome/134",
                "ws_endpoint": "ws://127.0.0.1:9222/devtools/browser/xyz",
                "error": "",
                "raw": {},
            },
        )

        browser = ego_lite.attach_ego_lite({"ego_lite_cdp_url": "http://127.0.0.1:9222"})
        browser.close()
        assert events == [
            "connect:ws://127.0.0.1:9222/devtools/browser/xyz",
            "browser.close",
            "pw.stop",
        ]

    def test_launch_rejects_non_local_cdp_host(self):
        proc, status = ego_lite.launch_ego_lite_process(
            {"ego_lite_cdp_url": "http://192.0.2.10:9222"}
        )
        assert proc is None
        assert status.reachable is False
        assert "non-local" in status.error.lower()

    def test_launch_passes_user_data_dir_and_waits_until_ready(self, tmp_path, monkeypatch):
        exe = tmp_path / "ego-lite.exe"
        exe.write_bytes(b"")
        profile_dir = tmp_path / "profile"
        captured: dict = {}

        class _FakeProc:
            pid = 4242

        def _fake_popen(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return _FakeProc()

        probes = iter([
            {"ok": False, "cdp_url": "http://127.0.0.1:9555", "browser": "", "ws_endpoint": "", "error": "starting", "raw": {}},
            {"ok": True, "cdp_url": "http://127.0.0.1:9555", "browser": "Chrome/134", "ws_endpoint": "ws://127.0.0.1:9555/ws", "error": "", "raw": {}},
        ])
        monkeypatch.setattr(ego_lite.subprocess, "Popen", _fake_popen)
        monkeypatch.setattr(ego_lite, "probe_ego_lite_cdp", lambda url, timeout=2.0: next(probes))
        monkeypatch.setattr(ego_lite.time, "sleep", lambda _s: None)

        proc, status = ego_lite.launch_ego_lite_process({
            "ego_lite_cdp_url": "http://127.0.0.1:9555",
            "ego_lite_executable": str(exe),
            "ego_lite_user_data_dir": str(profile_dir),
            "ego_lite_launch_timeout": 5.0,
        })
        assert proc is not None
        assert status.reachable is True
        assert status.auto_launched is True
        assert "--remote-debugging-port=9555" in captured["cmd"]
        assert f"--user-data-dir={profile_dir}" in captured["cmd"]


class TestBackendIntegration:
    def test_resolve_ego_lite_stays_selected(self, monkeypatch):
        monkeypatch.setattr(bb, "is_available", lambda name=None: name == bb.BACKEND_EGO_LITE)
        assert bb.resolve_backend({"browser_backend": "ego-lite"}) == bb.BACKEND_EGO_LITE

    def test_browser_info_for_ego_lite(self, monkeypatch):
        monkeypatch.setattr(bb, "is_available", lambda name=None: True)
        monkeypatch.setattr(
            ego_lite,
            "ego_lite_status",
            lambda cfg: ego_lite.EgoLiteStatus(
                cdp_url="http://127.0.0.1:9222",
                reachable=True,
                browser="Chrome/134",
                executable="/opt/ego-lite",
            ),
        )
        info = bb.browser_info({"browser_backend": "ego-lite"})
        assert info["backend"] == bb.BACKEND_EGO_LITE
        assert info["binary"] == "/opt/ego-lite"
        assert info["version"] == "Chrome/134"
        assert info["reachable"] is True

    def test_cloakbrowser_emits_deprecation_and_falls_back_to_patchright(self, monkeypatch):
        monkeypatch.setattr(bb, "is_available", lambda name=None: True)
        monkeypatch.setattr(bb, "_cloakbrowser_dist_version", lambda: (0, 5, 9))
        with pytest.warns(DeprecationWarning, match="cloakbrowser"):
            resolved = bb.resolve_backend({"browser_backend": "cloakbrowser"})
        assert resolved == bb.BACKEND_PATCHRIGHT

    def test_cloakbrowser_stale_still_redirects_to_camoufox_with_warning(self, monkeypatch):
        monkeypatch.setattr(bb, "is_available", lambda name=None: True)
        monkeypatch.setattr(bb, "_cloakbrowser_dist_version", lambda: (0, 4, 0))
        monkeypatch.delenv("LITLOOP_ALLOW_OLD_CLOAKBROWSER", raising=False)
        with pytest.warns(DeprecationWarning, match="cloakbrowser"):
            resolved = bb.resolve_backend({"browser_backend": "cloakbrowser"})
        assert resolved == bb.BACKEND_CAMOUFOX
