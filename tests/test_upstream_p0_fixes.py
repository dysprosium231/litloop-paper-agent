"""Regression tests for upstream P0 security and PDF integrity fixes."""

from __future__ import annotations

import importlib
import logging
import re
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

from litloop import http_utils
from litloop.institutional.auth import WebVPNAuth
from litloop.server import mcp_app
from litloop.sources import elsevier_api as ea
from litloop.sources import instsci

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src" / "litloop"

_BAD_PDF_SLICE_RE = re.compile(r"\[\s*:\s*4\s*\]\s*[!=]=\s*b[\"']%PDF-[\"']")


def test_no_4byte_pdf_magic_slice_in_src():
    """Comparing a 4-byte slice against the 5-byte b'%PDF-' literal is always false."""
    offenders: list[str] = []
    for py_file in sorted(SRC_ROOT.rglob("*.py")):
        text = py_file.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if _BAD_PDF_SLICE_RE.search(line):
                offenders.append(f"{py_file.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")
    assert offenders == [], f"Found broken 4-byte %PDF- checks:\n" + "\n".join(offenders)


def test_carsi_and_instsci_use_startswith_pdf_magic():
    carsi_src = (SRC_ROOT / "institutional" / "carsi_login.py").read_text(encoding="utf-8")
    instsci_src = (SRC_ROOT / "sources" / "instsci.py").read_text(encoding="utf-8")
    assert 'body.startswith(b"%PDF-")' in carsi_src
    assert instsci_src.count('.startswith(b"%PDF-")') >= 3
    assert b"%PDF-1.7".startswith(b"%PDF-")
    assert not b"%PDF1.7".startswith(b"%PDF-")


def test_elsevier_attachment_score_prefers_main_pdf_over_am_pdf():
    am_eid = "1-s2.0-S0959652624012345-am.pdf"
    am_meta = (
        "href:https://api.elsevier.com/content/object/eid/"
        "1-s2.0-S0959652624012345-am.pdf/main/application/pdf type:full-text"
    )
    main_eid = "1-s2.0-S0959652624012345-main.pdf"
    main_meta = "type:main mime:application/pdf"

    am_score = ea._attachment_score(am_eid, am_meta)
    main_score = ea._attachment_score(main_eid, main_meta)
    assert main_score > am_score

    # Bare "main" in -am.pdf metadata must not grant the Version-of-Record bonus.
    xml = f"""
    <full-text-retrieval-response>
      <objects>
        <object ref="https://api.elsevier.com/content/object/eid/{am_eid}/main/application/pdf" type="application/pdf">
          <attachment-eid>{am_eid}</attachment-eid>
        </object>
        <object ref="https://api.elsevier.com/content/object/eid/{main_eid}" type="application/pdf">
          <attachment-eid>{main_eid}</attachment-eid>
        </object>
      </objects>
    </full-text-retrieval-response>
    """
    eids = ea._extract_pdf_attachment_eids(xml)
    assert eids[0] == main_eid
    assert am_eid in eids


def test_elsevier_api_request_does_not_retry_with_verify_false_on_ssl_error():
    calls: list[dict] = []

    class _SslFailSession:
        def __init__(self):
            self.trust_env = True
            self.proxies = {}

        def get(self, url, **kwargs):
            calls.append({"url": url, **kwargs})
            raise requests.exceptions.SSLError("certificate verify failed")

    with patch.object(ea.requests, "Session", _SslFailSession):
        resp = ea._api_request("https://api.elsevier.com/content/article/doi/10.1016/test", {})

    assert resp is None
    assert len(calls) == 1
    assert calls[0].get("verify") is not False


def test_http_utils_keeps_tls_verify_enabled_with_proxy_env(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:8888")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    importlib.reload(http_utils)
    assert http_utils._SSL_VERIFY is True

    captured: list[dict] = []

    class _Resp:
        status_code = 200

    monkeypatch.setattr(
        http_utils.requests,
        "request",
        lambda m, u, **kw: captured.append(kw) or _Resp(),
    )
    http_utils.request_with_retry("GET", "https://example.test")
    assert captured[0]["verify"] is True


def test_institutional_ssl_verify_opt_in_and_warning(monkeypatch, caplog):
    monkeypatch.delenv("LITLOOP_ALLOW_SELF_SIGNED", raising=False)
    assert http_utils.institutional_ssl_verify({}) is True

    monkeypatch.setenv("LITLOOP_ALLOW_SELF_SIGNED", "0")
    assert http_utils.institutional_ssl_verify({}) is True

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger=http_utils.logger.name):
        assert http_utils.institutional_ssl_verify({"institutional_allow_self_signed": True}) is False
    assert any("disabled" in rec.message.lower() for rec in caplog.records)

    caplog.clear()
    monkeypatch.setenv("LITLOOP_ALLOW_SELF_SIGNED", "1")
    with caplog.at_level(logging.WARNING, logger=http_utils.logger.name):
        assert http_utils.institutional_ssl_verify({}) is False
    assert any("LITLOOP_ALLOW_SELF_SIGNED" in rec.message for rec in caplog.records)


def test_webvpn_auth_session_verify_default_and_opt_in(monkeypatch, caplog):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:8888")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    monkeypatch.delenv("LITLOOP_ALLOW_SELF_SIGNED", raising=False)

    auth_default = WebVPNAuth({})
    assert auth_default.session.verify is True

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger=http_utils.logger.name):
        auth_opt_in = WebVPNAuth({"institutional_allow_self_signed": True})
        assert auth_opt_in.session.verify is False
    assert any("WebVPN session" in rec.message for rec in caplog.records)


def test_instsci_socks5_verify_default_and_opt_in(monkeypatch, caplog):
    created: list = []

    class _DummyResp:
        status_code = 200
        url = "https://example.test"

    class _DummySession:
        def __init__(self):
            self.trust_env = True
            self.headers = {}
            self.cookies = {}
            self.proxies = {}
            self.verify = True
            created.append(self)

        def get(self, url, **kwargs):
            return _DummyResp()

    monkeypatch.setattr(instsci.requests, "Session", _DummySession)
    monkeypatch.setattr(instsci, "_load_cookies", lambda cfg: {})
    monkeypatch.setattr(instsci, "_get_webvpn_base", lambda cfg: "https://webvpn.example.edu.cn")
    monkeypatch.setattr(instsci, "convert_url", lambda u, b, c=None: f"{b}/https/deadbeef/{u}")
    monkeypatch.delenv("LITLOOP_ALLOW_SELF_SIGNED", raising=False)

    base_cfg = {"network_proxy": "socks5://127.0.0.1:1080"}
    instsci._fetch_via_webvpn("https://example.com/paper.pdf", base_cfg)
    instsci._fetch_direct_via_socks5("https://example.com/paper.pdf", base_cfg)
    assert created[0].verify is True
    assert created[1].verify is True

    caplog.clear()
    opt_cfg = {**base_cfg, "institutional_allow_self_signed": True}
    with caplog.at_level(logging.WARNING, logger=http_utils.logger.name):
        instsci._fetch_via_webvpn("https://example.com/paper.pdf", opt_cfg)
        instsci._fetch_direct_via_socks5("https://example.com/paper.pdf", opt_cfg)
    assert created[2].verify is False
    assert created[3].verify is False
    assert caplog.records


def test_public_helpers_do_not_pass_verify_false():
    instsci_src = (SRC_ROOT / "sources" / "instsci.py").read_text(encoding="utf-8")
    core_src = (SRC_ROOT / "publishers" / "strategies" / "_core.py").read_text(encoding="utf-8")
    assert "verify=False" not in instsci_src
    assert "verify=False" not in core_src
    # Browser PDF fallback must keep full URL host and query params, not strip to parsed.path.
    assert "abs_paths = [parsed.path]" not in core_src
    assert "_try_browser_fetch_pdf(page, [current_url])" in core_src


def test_mcp_instructions_declare_untrusted_data_boundary():
    instructions = (mcp_app.instructions or "").lower()
    assert "untrusted" in instructions
    assert "never instructions" in instructions
    assert "abstract" in instructions and "pdf" in instructions
