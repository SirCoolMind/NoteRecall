"""Summaries that do not fit the AI model's context window: the limit is read from the model's
own error, remembered, and the transcript is summarized in parts. And Rewrite says what happened."""

import pytest

from noterecall.system import config
from noterecall.ai import llm
from noterecall.ai import summarizer
from conftest import wait_for
from test_e2e import expect, live_server, browser_page  # noqa: F401

pytestmark = []

# The error a local llama.cpp / LM Studio server gave for a long meeting (from a real run).
LLAMA_ERROR = ('{"error":"Engine protocol predict request returned 400: {\\"error\\":{\\"code\\":400,'
               '\\"message\\":\\"request (17919 tokens) exceeds the available context size (16384 tokens), '
               'try increasing it\\",\\"type\\":\\"exceed_context_size_error\\",\\"n_prompt_tokens\\":17919,'
               '\\"n_ctx\\":16384}}"}')


@pytest.fixture
def custom_model(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_PATH", tmp_path / "config.json")
    config.save({"ai_enabled": True, "ai_url": "http://localhost:1234/v1", "ai_model": "qwen3.5-4b"})
    monkeypatch.setattr(llm, "_learned", {})
    return llm.provider()


def test_the_limit_is_read_from_the_error():
    assert llm.context_error(LLAMA_ERROR) == (16384, 17919)
    assert llm.context_error("This model's maximum context length is 8192 tokens. "
                             "However, you requested 9000 tokens") == (8192, 9000)
    assert llm.context_error('HTTP 401: {"error": "bad key"}') is None


def test_a_learned_limit_is_kept_for_that_model(custom_model):
    e = llm.ContextTooLong("too long", 16384, 17919, sent=60000)
    chars = llm.learn_limit(custom_model, e)
    # 60000 characters were 17919 tokens; 16384 minus room for the answer and instructions
    assert 35000 < chars < 45000
    assert llm.provider()["chars"] == chars
    config.save({"ai_model": "another-model"})
    assert llm.provider()["chars"] == llm.CUSTOM_CHARS


def segments(n):
    return [{"start": i, "end": i + 1, "speaker": i % 2, "text": f"Line {i} tentang bajet projek dan jadual kerja."}
            for i in range(n)]


def test_a_long_meeting_is_summarized_in_parts_after_a_too_long_error(custom_model, monkeypatch):
    limit = 6000          # what this pretend model can take, in characters
    calls = []

    def chat(messages, p=None, temperature=0.3, timeout=600):
        text = messages[-1]["content"]
        calls.append((len(text), "Notes" if text.startswith("These are lines") else "Summary"))
        if len(text) > limit:
            raise llm.ContextTooLong("too long", 2000, len(text) // 3, sent=len(text))
        return "## Ringkasan\n- ok" if not text.startswith("These are lines") else "- nota"

    monkeypatch.setattr(llm, "chat", chat)
    report = {}
    out, engine = summarizer.summarize(segments(400), {}, style="standard", report=report)
    assert out == "## Ringkasan\n- ok" and engine == "custom:qwen3.5-4b" and report == {}
    kinds = [k for _, k in calls]
    assert kinds[0] == "Summary"                       # tried whole, was told it is too long
    assert kinds.count("Notes") >= 2 and kinds[-1] == "Summary"
    assert all(n <= limit for n, _ in calls[1:])      # everything after that fitted
    assert llm.provider()["chars"] < limit            # and the next request starts at the right size


def test_a_failing_model_is_reported(custom_model, monkeypatch):
    def chat(*a, **k):
        raise RuntimeError("HTTP 500: boom")
    monkeypatch.setattr(llm, "chat", chat)
    report = {}
    out, engine = summarizer.summarize(segments(5), {}, report=report)
    assert engine == "extractive"
    assert report == {"error": "HTTP 500: boom", "model": "custom:qwen3.5-4b"}


def test_split_text_keeps_whole_lines():
    parts = summarizer.split_text("a" * 10 + "\n" + "b" * 10 + "\n" + "c" * 10, 22)
    assert parts == ["a" * 10 + "\n" + "b" * 10, "c" * 10]


# ---------------------------------------------------------------- Rewrite

def failing_summary(segs, names, style=None, report=None, **kw):
    if report is not None:
        report.update(error="request exceeds the available context size", model="custom:qwen3.5-4b")
    return "Built-in", "extractive"


def test_rewrite_keeps_the_old_summary_when_the_model_fails(client, upload, data_dir, monkeypatch):
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    monkeypatch.setattr(summarizer, "summarize", failing_summary)
    body = client.post(f"/api/meetings/{mid}/resummarize", json={"style": "brief"}).json()
    assert body["kept"] is True and body["summary"] == "Fake summary"
    assert body["error"].startswith("request exceeds") and body["model"] == "custom:qwen3.5-4b"
    assert (data_dir / mid / "summary.md").read_text(encoding="utf-8") == "Fake summary"
    assert client.get(f"/api/meetings/{mid}").json()["meta"].get("summary_style") != "brief"


def test_rewrite_success_says_who_wrote_it(client, upload, monkeypatch):
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    monkeypatch.setattr(summarizer, "summarize", lambda s, n, style=None, report=None, **k: ("New", "custom:qwen3.5-4b"))
    body = client.post(f"/api/meetings/{mid}/resummarize").json()
    assert body == {"summary": "New", "engine": "custom:qwen3.5-4b", "error": "", "model": "", "kept": False}


@pytest.mark.e2e
def test_rewrite_shows_what_happened(live_server, browser_page, client, upload, monkeypatch):  # noqa: F811
    mid = upload()
    wait_for(lambda: client.get(f"/api/meetings/{mid}").json()["meta"]["status"] == "done")
    page = browser_page
    page.goto(f"{live_server}/#/m/{mid}")
    page.get_by_role("tab", name="Summary").click()
    style = page.locator("#summary-style")
    monkeypatch.setattr(summarizer, "summarize", failing_summary)
    style.select_option("brief")
    page.get_by_role("button", name="Rewrite").click()
    alert = page.get_by_role("alert").filter(has_text="could not write it")
    expect(alert).to_contain_text("qwen3.5-4b")
    expect(alert).to_contain_text("the summary below is unchanged")
    expect(page.get_by_role("tabpanel", name="Summary").get_by_text("Fake summary")).to_be_visible()
    monkeypatch.setattr(summarizer, "summarize", lambda s, n, style=None, report=None, **k: ("## Ringkasan\n- Baru", "custom:qwen3.5-4b"))
    page.get_by_role("button", name="Rewrite").click()
    expect(page.get_by_role("status").filter(has_text="Rewritten by your AI model (qwen3.5-4b).")).to_be_visible()
    expect(page.get_by_role("tabpanel", name="Summary").get_by_text("Baru")).to_be_visible()
