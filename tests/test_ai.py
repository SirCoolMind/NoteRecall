"""Your own AI model: settings, the OpenAI-compatible client, summary styles and Ask the meeting."""

import json

import pytest

from noterecall.ai import ask
from noterecall.system import config
from noterecall.ai import llm
from noterecall.ai import summarizer
from conftest import CANNED_SEGMENTS, wait_for


class FakeResponse:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body, text or json.dumps(body)

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


@pytest.fixture
def calls(monkeypatch):
    """Capture POSTs to a model and answer with canned text."""
    seen = []

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.append({"url": url, "headers": headers or {}, "json": json})
        return FakeResponse(body={"choices": [{"message": {"content": seen.reply}}]})
    seen = type("Seen", (list,), {})()
    seen.reply = "OK"
    monkeypatch.setattr(llm.requests, "post", fake_post)
    monkeypatch.setattr(llm, "ollama_model", lambda: None)
    return seen


def test_url_is_normalized():
    assert llm.normalize_url(" https://api.x.com/v1/chat/completions/ ") == "https://api.x.com/v1"
    assert llm.normalize_url("http://localhost:11434/v1/") == "http://localhost:11434/v1"


@pytest.mark.parametrize("url,local", [
    ("http://localhost:1234/v1", True), ("http://127.0.0.1:8080", True),
    ("http://192.168.1.5:8000/v1", True), ("http://172.20.0.2/v1", True), ("http://10.0.0.9", True),
    ("http://box.local:1234", True), ("https://api.openai.com/v1", False),
    ("http://172.32.0.1", False), ("", False), ("not a url", False),
])
def test_local_url_detection(url, local):
    assert llm.is_local_url(url) is local


def test_ai_settings_round_trip_and_key_is_masked(client):
    r = client.post("/api/config", json={"ai_enabled": True, "ai_url": "https://api.x.com/v1/chat/completions",
                                         "ai_model": "gpt-4o-mini", "ai_api_key": "sk-secret-abcdef123456"}).json()
    assert r["ai_enabled"] is True and r["ai_url"] == "https://api.x.com/v1" and r["ai_model"] == "gpt-4o-mini"
    assert r["has_ai_key"] is True and r["ai_api_key_masked"] == "…3456"
    assert "ai_api_key" not in r and r["ai_url_local"] is False
    # the masked echo coming back never overwrites the real key
    client.post("/api/config", json={"ai_api_key": "…3456"})
    assert json.loads(config.CONFIG_PATH.read_text(encoding="utf-8"))["ai_api_key"] == "sk-secret-abcdef123456"
    r = client.post("/api/config", json={"ai_api_key_clear": True}).json()
    assert r["has_ai_key"] is False


def test_summary_style_only_accepts_known_values(client):
    assert client.post("/api/config", json={"summary_style": "minutes"}).json()["summary_style"] == "minutes"
    assert client.post("/api/config", json={"summary_style": "nonsense"}).json()["summary_style"] == "minutes"


def test_provider_prefers_custom_then_ollama(monkeypatch, data_dir):
    monkeypatch.setattr(llm, "ollama_model", lambda: "qwen2.5:7b")
    assert llm.provider()["kind"] == "ollama"
    config.save({"ai_url": "https://api.x.com/v1", "ai_model": "m"})
    assert llm.provider()["kind"] == "ollama", "configured but not turned on"
    config.save({"ai_enabled": True})
    p = llm.provider()
    assert (p["kind"], p["model"], p["local"]) == ("custom", "m", False)
    monkeypatch.setattr(llm, "ollama_model", lambda: None)
    config.save({"ai_enabled": False})
    assert llm.provider() is None


def test_chat_sends_openai_request_with_key(calls, data_dir):
    config.save({"ai_enabled": True, "ai_url": "https://api.x.com/v1", "ai_model": "m", "ai_api_key": "sk-1"})
    calls.reply = "hello"
    assert llm.chat([{"role": "user", "content": "hi"}]) == "hello"
    assert calls[0]["url"] == "https://api.x.com/v1/chat/completions"
    assert calls[0]["headers"]["Authorization"] == "Bearer sk-1"
    assert calls[0]["json"]["model"] == "m"


def test_chat_without_key_sends_no_auth_header(calls, data_dir):
    config.save({"ai_enabled": True, "ai_url": "http://localhost:1234/v1", "ai_model": "m"})
    llm.chat([{"role": "user", "content": "hi"}])
    assert "Authorization" not in calls[0]["headers"]


def test_test_route_reports_failures(client, monkeypatch):
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResponse(401, text="bad key"))
    out = client.post("/api/config/test-ai", json={"ai_url": "https://api.x.com/v1", "ai_model": "m",
                                                   "ai_api_key": "sk-x"}).json()
    assert out["ok"] is False and "401" in out["message"]
    assert client.post("/api/config/test-ai", json={"ai_url": "ftp://x", "ai_model": "m"}).json()["ok"] is False


def test_summary_uses_style_and_falls_back_when_model_fails(calls, data_dir, monkeypatch):
    config.save({"ai_enabled": True, "ai_url": "https://api.x.com/v1", "ai_model": "m"})
    calls.reply = "## Minit"
    text, engine = summarizer.summarize(CANNED_SEGMENTS, {"0": "Aminah"}, style="minutes")
    assert text == "## Minit" and engine == "custom:m"
    prompt = calls[0]["json"]["messages"][0]["content"]
    assert "minit mesyuarat" in prompt and "Aminah: Selamat pagi semua." in prompt

    config.save({"summary_style": "custom", "summary_prompt": "Tulis satu ayat sahaja."})
    summarizer.summarize(CANNED_SEGMENTS, {})
    assert "Tulis satu ayat sahaja." in calls[1]["json"]["messages"][0]["content"]

    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResponse(500, text="down"))
    text, engine = summarizer.summarize(CANNED_SEGMENTS, {})
    assert engine == "extractive"


def test_citations_are_read_from_the_answer():
    assert ask.citations("Yes [00:05], and again [1:02:03] and [00:05].") == [5, 3723]
    assert ask.stamp(3723) == "1:02:03" and ask.stamp(65) == "01:05"


def test_ask_route(client, upload, calls, data_dir):
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    # no model yet
    assert client.post(f"/api/meetings/{mid}/ask", json={"question": "Siapa?"}).status_code == 409
    config.save({"ai_enabled": True, "ai_url": "https://api.x.com/v1", "ai_model": "m"})
    calls.reply = "Dia memberi salam [00:00]."
    r = client.post(f"/api/meetings/{mid}/ask",
                    json={"question": "Siapa beri salam?", "history": [{"q": "Hi", "a": "Hello"}]})
    assert r.status_code == 200
    out = r.json()
    assert out["citations"] == [0] and out["engine"] == "custom:m"
    msgs = calls[-1]["json"]["messages"]
    assert msgs[0]["role"] == "system" and "[00:00] Speaker 1: Selamat pagi semua." in msgs[0]["content"]
    assert [m["role"] for m in msgs[1:]] == ["user", "assistant", "user"]
    assert client.post(f"/api/meetings/{mid}/ask", json={"question": "  "}).status_code == 400


def test_resummarize_keeps_the_chosen_style(client, upload, monkeypatch):
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    seen = []
    monkeypatch.setattr(summarizer, "summarize", lambda segs, names, style=None, **k: (seen.append(style) or ("S", "fake")))
    client.post(f"/api/meetings/{mid}/resummarize", json={"style": "actions"})
    client.post(f"/api/meetings/{mid}/resummarize")
    assert seen == ["actions", "actions"]
    assert client.get(f"/api/meetings/{mid}").json()["meta"]["summary_style"] == "actions"
