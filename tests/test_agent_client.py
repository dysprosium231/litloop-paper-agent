"""The built-in agent's model client: both protocols, one result shape."""

from __future__ import annotations

import json

import pytest

from litloop.agents import client


def _capture(monkeypatch, response: dict):
    seen = {}

    def fake_post(url, headers, body, config, timeout):
        seen.update(url=url, headers=headers, body=body, timeout=timeout)
        return response

    monkeypatch.setattr(client, "_post", fake_post)
    return seen


def test_defaults_to_the_openai_compatible_api():
    cfg = client.model_config({})
    assert cfg["provider"] == "openai" and cfg["protocol"] == "openai"
    assert cfg["base_url"] == "https://api.openai.com/v1"
    assert client.model_config({"builtin_agent_base_url": "http://127.0.0.1:11434/v1/"})["base_url"] == (
        "http://127.0.0.1:11434/v1")
    assert client.model_config({"builtin_agent_provider": "anthropic"})["base_url"] == "https://api.anthropic.com"


def test_anthropic_request_and_reply(monkeypatch):
    seen = _capture(monkeypatch, {"content": [{"type": "text", "text": "好的"},
                                              {"type": "tool_use", "id": "toolu_1", "name": "search",
                                               "input": {"q": "SiC"}}],
                                  "stop_reason": "tool_use", "usage": {"input_tokens": 12}})
    out = client.chat([{"role": "system", "content": "你是助手"}, {"role": "user", "content": "查 SiC"}],
                      [{"name": "search", "description": "检索", "parameters": {"type": "object"}}],
                      config={"builtin_agent_provider": "anthropic", "builtin_agent_api_key": "sk-a",
                              "builtin_agent_model": "claude-sonnet-4-5"})
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == "sk-a" and seen["headers"]["anthropic-version"]
    assert seen["body"]["system"] == "你是助手"
    assert seen["body"]["messages"] == [{"role": "user", "content": "查 SiC"}]
    assert seen["body"]["tools"][0]["input_schema"] == {"type": "object"}
    assert out["text"] == "好的"
    assert out["tool_calls"] == [{"id": "toolu_1", "name": "search", "arguments": {"q": "SiC"}}]
    assert out["stop"] == "tool_use"


def test_openai_request_and_reply(monkeypatch):
    seen = _capture(monkeypatch, {"choices": [{"message": {
        "content": "我查一下",
        "tool_calls": [{"id": "call_1", "function": {"name": "search",
                                        "arguments": json.dumps({"q": "PDC"})}}]},
        "finish_reason": "tool_calls"}]})
    out = client.chat([{"role": "user", "content": "查 PDC"}],
                      [{"name": "search", "parameters": {"type": "object"}}],
                      config={"builtin_agent_api_key": "sk-o", "builtin_agent_model": "deepseek-chat",
                              "builtin_agent_base_url": "https://api.deepseek.com"},
                      system="你是助手")
    assert seen["url"] == "https://api.deepseek.com/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer sk-o"
    assert seen["body"]["messages"][0] == {"role": "system", "content": "你是助手"}
    assert seen["body"]["tools"][0]["type"] == "function"
    assert seen["body"]["tools"][0]["function"]["name"] == "search"
    assert out["tool_calls"] == [{"id": "call_1", "name": "search", "arguments": {"q": "PDC"}}]
    assert out["stop"] == "tool_calls"


def test_bad_tool_arguments_do_not_crash(monkeypatch):
    _capture(monkeypatch, {"choices": [{"message": {"tool_calls": [
        {"function": {"name": "search", "arguments": "{not json"}}]}}]})
    out = client.chat([{"role": "user", "content": "x"}], config={
        "builtin_agent_api_key": "k", "builtin_agent_model": "m"})
    assert len(out["tool_calls"]) == 1
    tc = out["tool_calls"][0]
    assert tc["id"] == "" and tc["name"] == "search" and tc["arguments"] == {}
    assert tc.get("arguments_error")
    assert tc["raw_arguments"] == "{not json"


def test_a_missing_model_name_is_reported_not_raised(monkeypatch):
    monkeypatch.setattr(client, "_post", lambda *a, **k: pytest.fail("no request expected"))
    assert client.test_model({}) == {"ok": False, "detail": "还没有填模型名"}
    with pytest.raises(ValueError, match="模型名"):
        client.chat([{"role": "user", "content": "x"}], config={})


def test_an_http_error_names_the_status(monkeypatch):
    class Resp:
        status_code = 401
        text = '{"error": "bad key"}'
        reason = "Unauthorized"

    monkeypatch.setattr(client.requests, "post", lambda *a, **k: Resp())
    with pytest.raises(RuntimeError, match="HTTP 401"):
        client.chat([{"role": "user", "content": "x"}],
                    config={"builtin_agent_api_key": "k", "builtin_agent_model": "m"})


def test_a_model_that_only_chats_is_not_usable(monkeypatch):
    _capture(monkeypatch, {"choices": [{"message": {"content": "ping 就是 1"}}]})
    reply = client.test_model({"builtin_agent_api_key": "k", "builtin_agent_model": "m"})
    assert reply["ok"] is False and "没有发起工具调用" in reply["detail"]


def test_a_model_that_calls_the_tool_passes(monkeypatch):
    _capture(monkeypatch, {"choices": [{"message": {"tool_calls": [
        {"function": {"name": "ping", "arguments": '{"n": 1}'}}]}}]})
    reply = client.test_model({"builtin_agent_api_key": "k", "builtin_agent_model": "m"})
    assert reply["ok"] is True and "支持工具调用" in reply["detail"]


def test_reasoning_effort_payloads_and_anthropic_sse_thinking():
    msgs = [{"role": "user", "content": "hi"}]

    off_cfg = client.model_config({"builtin_agent_provider": "openai", "builtin_agent_model": "gpt-4.1"})
    off_body = client._payload(off_cfg, msgs, None, 2048, "")
    assert "thinking" not in off_body and "reasoning_effort" not in off_body

    ds_off_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_base_url": "https://api.deepseek.com/v1",
        "builtin_agent_model": "deepseek-flash",
        "builtin_agent_reasoning_effort": "off",
    })
    ds_off_body = client._payload(ds_off_cfg, msgs, None, 2048, "")
    assert ds_off_body["thinking"] == {"type": "disabled"}

    ds_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_base_url": "https://api.deepseek.com/v1",
        "builtin_agent_model": "deepseek-flash",
        "builtin_agent_reasoning_effort": "medium",
    })
    ds_body = client._payload(ds_cfg, msgs, None, 2048, "")
    assert ds_body["thinking"] == {"type": "enabled"}
    assert ds_body["reasoning_effort"] == "medium"
    assert ds_body["max_tokens"] >= 4096

    cost_v4 = client.estimate_cost({
        "deepseek-flash": {"input_tokens": 100_000, "output_tokens": 50_000},
        "deepseek-v4-pro": {"input_tokens": 100_000, "output_tokens": 50_000},
    })
    assert cost_v4["currency"] == "CNY"
    assert cost_v4["estimated"] is not None and cost_v4["estimated"] > 0

    oai_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_model": "o4-mini",
        "builtin_agent_reasoning_effort": "high",
    })
    oai_body = client._payload(oai_cfg, msgs, None, 2048, "")
    assert oai_body["reasoning_effort"] == "high"

    rate_cfg = client.model_config({
        "builtin_agent_provider": "openai",
        "builtin_agent_model": "o4-mini",
        "builtin_agent_reasoning_effort": "high",
    }, task="rate")
    assert rate_cfg["reasoning_effort"] == "off"

    ant_cfg = client.model_config({
        "builtin_agent_provider": "anthropic",
        "builtin_agent_model": "claude-sonnet-4-5",
        "builtin_agent_reasoning_effort": "low",
    })
    ant_body = client._payload(ant_cfg, msgs, None, 2048, "")
    assert ant_body["thinking"] == {"type": "enabled", "budget_tokens": 1024}
    assert ant_body["max_tokens"] >= 3072

    sse_lines = [
        'event: content_block_start',
        'data: {"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":""}}',
        'event: content_block_delta',
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"step1 "}}',
        'event: content_block_delta',
        'data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"答案"}}',
    ]
    r_chunks: list[str] = []
    d_chunks: list[str] = []
    parsed = client._parse_sse_lines(ant_cfg, sse_lines, d_chunks.append, on_reasoning=r_chunks.append)
    assert r_chunks == ["step1 "]
    assert d_chunks == ["答案"]
    assert parsed["reasoning"] == "step1 "
    assert parsed["text"] == "答案"


def test_json_mode_payload_and_http_400_fallback(monkeypatch):
    msgs = [{"role": "user", "content": "return json"}]
    oai_cfg = client.model_config({"builtin_agent_provider": "openai", "builtin_agent_model": "gpt-4.1"})
    ant_cfg = client.model_config({"builtin_agent_provider": "anthropic", "builtin_agent_model": "claude-sonnet-4-5"})
    tools = [{"name": "search", "parameters": {"type": "object"}}]

    assert client._payload(oai_cfg, msgs, None, 256, "", json_mode=True)["response_format"] == {
        "type": "json_object"
    }
    assert "response_format" not in client._payload(oai_cfg, msgs, None, 256, "", json_mode=False)
    assert "response_format" not in client._payload(oai_cfg, msgs, tools, 256, "", json_mode=True)
    assert "response_format" not in client._payload(ant_cfg, msgs, None, 256, "", json_mode=True)

    calls: list[dict] = []

    def fake_post_fallback(url, headers, body, config, timeout):
        calls.append(body)
        if len(calls) == 1:
            raise RuntimeError("HTTP 400: unsupported parameter response_format json_object")
        return {"choices": [{"message": {"content": '{"ok": true}'}, "finish_reason": "stop"}]}

    monkeypatch.setattr(client, "_post", fake_post_fallback)
    out = client.chat(msgs, config={"builtin_agent_api_key": "k", "builtin_agent_model": "m"}, json_mode=True)
    assert len(calls) == 2
    assert calls[0]["response_format"] == {"type": "json_object"}
    assert "response_format" not in calls[1]
    assert out["text"] == '{"ok": true}'

    other_calls: list[dict] = []

    def fake_post_other_400(url, headers, body, config, timeout):
        other_calls.append(body)
        raise RuntimeError("HTTP 400: invalid model name")

    monkeypatch.setattr(client, "_post", fake_post_other_400)
    with pytest.raises(RuntimeError, match="invalid model name"):
        client.chat(msgs, config={"builtin_agent_api_key": "k", "builtin_agent_model": "m"}, json_mode=True)
    assert len(other_calls) == 1


def test_anthropic_cache_control_payload_and_stream(monkeypatch):
    msgs = [{"role": "user", "content": "hi"}]
    tools = [
        {"name": "t1", "description": "one", "parameters": {"type": "object"}},
        {"name": "t2", "description": "two", "parameters": {"type": "object"}},
    ]
    ant_cfg = client.model_config({
        "builtin_agent_provider": "anthropic",
        "builtin_agent_api_key": "sk-a",
        "builtin_agent_model": "claude-sonnet-4-5",
    })
    body_off = client._payload(ant_cfg, msgs, tools, 512, "sys", cache_control=False)
    assert body_off["system"] == "sys"
    assert "cache_control" not in body_off["tools"][-1]

    body_on = client._payload(ant_cfg, msgs, tools, 512, "sys", cache_control=True)
    assert body_on["system"] == [{"type": "text", "text": "sys", "cache_control": {"type": "ephemeral"}}]
    assert "cache_control" not in body_on["tools"][0]
    assert body_on["tools"][-1]["cache_control"] == {"type": "ephemeral"}

    body_no_sys = client._payload(ant_cfg, msgs, None, 512, "", cache_control=True)
    assert "system" not in body_no_sys

    oai_cfg = client.model_config({"builtin_agent_provider": "openai", "builtin_agent_model": "gpt-4.1"})
    oai_body = client._payload(oai_cfg, msgs, tools, 512, "sys", cache_control=True)
    assert oai_body["messages"][0] == {"role": "system", "content": "sys"}
    assert "cache_control" not in oai_body["tools"][-1]

    seen_stream: dict = {}

    def fake_post_stream(cfg, url, headers, body, config, timeout, on_delta, on_reasoning=None, cancel_event=None):
        seen_stream["body"] = body
        return {"text": "ok", "tool_calls": [], "stop": "end_turn", "usage": {}}

    monkeypatch.setattr(client, "_post_stream", fake_post_stream)
    client.chat_stream(
        msgs, tools,
        config={"builtin_agent_provider": "anthropic", "builtin_agent_api_key": "sk-a",
                "builtin_agent_model": "claude-sonnet-4-5"},
        system="sys", cache_control=True,
    )
    assert seen_stream["body"]["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert seen_stream["body"]["tools"][-1]["cache_control"] == {"type": "ephemeral"}


def test_normalize_usage_and_estimate_cost_cache_read_tokens():
    base = client.normalize_usage({"input_tokens": 10, "output_tokens": 5})
    assert base == {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
    assert "cache_read_tokens" not in base

    zero_cache = client.normalize_usage({"prompt_tokens": 10, "completion_tokens": 5, "cache_read_input_tokens": 0})
    assert "cache_read_tokens" not in zero_cache

    assert client.normalize_usage({"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 60})[
        "cache_read_tokens"] == 60
    assert client.normalize_usage({"prompt_tokens": 100, "completion_tokens": 20, "prompt_cache_hit_tokens": 80})[
        "cache_read_tokens"] == 80
    assert client.normalize_usage({
        "prompt_tokens": 100,
        "completion_tokens": 20,
        "prompt_tokens_details": {"cached_tokens": 40},
    })["cache_read_tokens"] == 40

    no_cache_cost = client.estimate_cost({"gpt-4.1": {"input_tokens": 1000, "output_tokens": 500}})
    assert "cache_read_tokens" not in no_cache_cost

    cached_cost = client.estimate_cost({
        "claude-sonnet-4-5": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 500},
        "gemini-2.5-flash": {"input_tokens": 2000, "output_tokens": 300, "prompt_cache_hit_tokens": 700},
    })
    assert cached_cost["cache_read_tokens"] == 1200
    assert cached_cost["currency"] == "USD"
    assert cached_cost["estimated"] is not None


def test_malformed_tool_arguments_preserved_in_sse_parsers():
    raw_bad = '{"q": "SiC"' + ("x" * 350)
    oai_lines = [
        'data: ' + json.dumps({"choices": [{"delta": {"tool_calls": [
            {"index": 0, "id": "call_bad", "function": {"name": "search", "arguments": raw_bad}}
        ]}}]}),
        'data: [DONE]',
    ]
    oai_parsed = client._parse_openai_sse(oai_lines)
    assert len(oai_parsed["tool_calls"]) == 1
    oai_tc = oai_parsed["tool_calls"][0]
    assert oai_tc["id"] == "call_bad" and oai_tc["name"] == "search" and oai_tc["arguments"] == {}
    assert oai_tc.get("arguments_error")
    assert oai_tc["raw_arguments"] == raw_bad[:300]

    ant_lines = [
        'event: content_block_start',
        'data: ' + json.dumps({"type": "content_block_start", "index": 0,
                               "content_block": {"type": "tool_use", "id": "toolu_bad", "name": "fetch"}}),
        'event: content_block_delta',
        'data: ' + json.dumps({"type": "content_block_delta", "index": 0,
                               "delta": {"type": "input_json_delta", "partial_json": "{oops"}}),
        'event: content_block_stop',
        'data: {"type":"content_block_stop","index":0}',
    ]
    ant_parsed = client._parse_anthropic_sse(ant_lines)
    assert len(ant_parsed["tool_calls"]) == 1
    ant_tc = ant_parsed["tool_calls"][0]
    assert ant_tc["id"] == "toolu_bad" and ant_tc["name"] == "fetch" and ant_tc["arguments"] == {}
    assert ant_tc.get("arguments_error")
    assert ant_tc["raw_arguments"] == "{oops"


def test_gemini_preset_pricing_and_extra_models():
    preset = client.get_preset("gemini")
    assert preset is not None
    assert preset["label"] == "Google Gemini"
    assert preset["protocol"] == "openai"
    assert preset["base_url"] == "https://generativelanguage.googleapis.com/v1beta/openai"
    assert preset["model"] == "gemini-2.5-flash"
    assert preset["plan_model"] == "gemini-2.5-pro"
    assert preset["rate_model"] == "gemini-2.5-flash"
    assert preset["extra_models"] == ["gemini-2.5-pro", "gemini-2.5-flash-lite"]
    assert preset["needs_key"] is True
    assert preset["link"] == "https://aistudio.google.com/apikey"

    cost = client.estimate_cost({
        "gemini-2.5-flash": {"input_tokens": 1_000_000, "output_tokens": 1_000_000},
        "gemini-2.5-pro": {"input_tokens": 1_000_000, "output_tokens": 1_000_000},
    })
    assert cost["currency"] == "USD"
    assert cost["estimated"] == pytest.approx(0.30 + 2.50 + 1.25 + 10.00)

    for pid in ("kimi", "glm", "ollama", "qwen"):
        p = client.get_preset(pid)
        assert p is not None and isinstance(p.get("extra_models"), list) and len(p["extra_models"]) >= 1
