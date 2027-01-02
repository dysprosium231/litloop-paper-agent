r"""Path settings are checked before they are saved (2026-10-19: ":\Users\..." was "saved")."""

from __future__ import annotations

import pytest

from litloop.desktop import settings as app_settings


@pytest.mark.parametrize("bad", [r":\Users\Echo\.litloop\papers", r"Users\Echo\papers", "papers", r"Q:\no-such-drive\papers"])
def test_a_bad_save_folder_is_refused(bad, tmp_path):
    import os
    if bad.startswith("Q:") and os.path.exists("Q:\\"):
        pytest.skip("this machine has a Q: drive")
    with pytest.raises(ValueError):
        app_settings.update("output_dir", bad)


def test_a_full_path_is_saved_even_if_the_folder_is_new(tmp_path):
    target = tmp_path / "new-folder"
    app_settings.update("output_dir", str(target))
    from litloop.config import load_config
    assert load_config()["output_dir"] == str(target)


def test_a_file_is_not_a_save_folder(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        app_settings.update("output_dir", str(f))


def test_a_rate_limited_openalex_says_what_to_do():
    """Without a key the budget is shared per IP, so "no connection" would be misleading."""
    why = app_settings._openalex_failure("HTTP 429: rate limit exceeded", False)
    assert "匿名额度" in why and "Key" in why
    assert "学校认证" not in why  # that line is for publishers, not for OpenAlex


def test_a_rate_limited_openalex_with_a_key_only_asks_to_wait():
    why = app_settings._openalex_failure("HTTP 403: forbidden", True)
    assert "限流" in why and "Key" not in why


def test_new_browser_backend_and_self_signed_settings_exposed_and_saved(tmp_path, monkeypatch):
    from litloop import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")

    fields = {f["key"]: f for g in app_settings.settings() for f in g["fields"]}
    assert "browser_backend" in fields
    assert [o[0] for o in fields["browser_backend"]["options"]] == ["patchright", "ego-lite", "camoufox"]
    assert "institutional_allow_self_signed" in fields
    assert fields["institutional_allow_self_signed"]["type"] == "bool"

    updated_b = app_settings.update("browser_backend", "ego-lite")
    assert updated_b["value"] == "ego-lite"
    updated_ssl = app_settings.update("institutional_allow_self_signed", True)
    assert updated_ssl["value"] is True or str(updated_ssl["value"]).lower() == "true"
