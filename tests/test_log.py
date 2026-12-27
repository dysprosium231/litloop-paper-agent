"""Offline tests for logging credential redaction, rotating file output, and ring buffer."""

from __future__ import annotations

import logging
from pathlib import Path

from litloop import log as litloop_log


def test_redact_line_masks_common_secret_shapes_and_preserves_query_params() -> None:
    samples = [
        ("Authorization: Bearer abcdef1234567890", "Authorization: Bearer ***"),
        ("key=sk-1234567890abcdef", "key=sk-***"),
        ("claude key sk-ant-api03-abcdef123456", "claude key sk-***"),
        ("api_key=MY_SECRET_KEY_99", "api_key=***"),
        ("https://api.example.com/works?apiKey=SECRET123&query=SiC", "https://api.example.com/works?apiKey=***&query=SiC"),
        ('{"api_key": "mysecret123", "model": "deepseek"}', '{"api_key": "***", "model": "deepseek"}'),
        ("X-LitLoop-Token: tok_987654321", "X-LitLoop-Token: ***"),
        ("proxy http://alice:CampusPass99@proxy.edu.cn:8080 failed", "proxy http://***:***@proxy.edu.cn:8080 failed"),
        ("proxy http://127.0.0.1:7890 ok", "proxy http://127.0.0.1:7890 ok"),
    ]
    for raw, expected in samples:
        assert litloop_log._redact_line(raw) == expected


def test_redacting_formatter_scrubs_exception_tracebacks() -> None:
    formatter = litloop_log._RedactingFormatter("%(levelname)s: %(message)s")
    try:
        raise RuntimeError("Request failed with Bearer secret_token_value_123 and apiKey=topsecret99&foo=bar")
    except RuntimeError:
        import sys

        exc_info = sys.exc_info()
    record = logging.LogRecord(
        name="litloop",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="boom sk-abcdef1234567890",
        args=(),
        exc_info=exc_info,
    )
    rendered = formatter.format(record)
    assert "sk-abcdef1234567890" not in rendered
    assert "secret_token_value_123" not in rendered
    assert "topsecret99" not in rendered
    assert "&foo=bar" in rendered


def test_file_logging_redacts_and_releases_handle_cleanly(tmp_path: Path) -> None:
    target = litloop_log.enable_file_logging(tmp_path, filename="test_audit.log")
    assert target is not None and target.is_file()
    try:
        logger = litloop_log.get_logger()
        logger.info("hello api_key=SUPERSECRETVALUE99 ok")
        lines = litloop_log.tail_file(limit=20, path=target)
        assert any("api_key=***" in ln for ln in lines)
        assert all("SUPERSECRETVALUE99" not in ln for ln in lines)
        assert len(litloop_log.recent(limit=5)) >= 1
    finally:
        litloop_log.disable_file_logging()

    # Handle must be closed so Windows can delete the file cleanly.
    target.unlink()
    assert not target.exists()
