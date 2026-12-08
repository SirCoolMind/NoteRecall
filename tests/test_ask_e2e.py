"""Browser checks for Ask the meeting: an answer's times become buttons that play that moment,
and without a model the tab says how to set one up."""

import pytest

from noterecall.system import config
from noterecall.ai import llm
from conftest import make_wav_bytes
from test_corrections import seed
from test_e2e import browser_page, live_server  # noqa: F401  (fixtures)
from test_e2e import expect

pytestmark = pytest.mark.e2e

LINES = r"""
async () => {
  const a = await import('/static/js/ask.js');
  return a.answerLines('She agreed [00:04] and **Ravi** [1:00:02].\n- Next: Friday [00:04]');
}
"""


@pytest.fixture
def meeting(data_dir):
    seed(data_dir, mid="m1")
    (data_dir / "m1" / "audio.wav").write_bytes(make_wav_bytes(seconds=9))
    return "m1"


def test_answer_lines_split_out_citations(live_server, browser_page):  # noqa: F811
    page = browser_page
    page.goto(live_server + "/")
    lines = page.evaluate(LINES)
    assert len(lines) == 2 and lines[1]["bullet"] is True
    cites = [p for p in lines[0]["parts"] if "cite" in p]
    assert [(c["cite"], c["label"]) for c in cites] == [(4, "00:04"), (3602, "1:00:02")]
    assert {"text": "Ravi", "bold": True} in lines[0]["parts"][2]["runs"]
    assert lines[1]["parts"][0]["runs"][0]["text"] == "Next: Friday "


def test_ask_answers_and_plays_the_cited_moment(live_server, browser_page, meeting, monkeypatch):  # noqa: F811
    config.save({"ai_enabled": True, "ai_url": "http://localhost:9/v1", "ai_model": "tiny"})
    monkeypatch.setattr(llm, "chat", lambda messages, p=None, **k: "They said good morning [00:04].")
    page = browser_page
    page.goto(f"{live_server}/#/m/{meeting}")
    page.get_by_role("tab", name="Ask").click()
    expect(page.get_by_text("Answered by tiny, on this computer or network.")).to_be_visible()
    page.get_by_role("textbox", name="Your question").fill("Who greeted?")
    page.get_by_role("button", name="Ask", exact=True).click()
    expect(page.get_by_text("They said good morning")).to_be_visible()
    page.get_by_role("button", name="Play from 00:04").click()
    expect(page.locator(".ribbon__clock")).to_contain_text("0:04")


def test_ask_without_a_model_points_to_settings(live_server, browser_page, meeting, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "ollama_model", lambda: None)
    page = browser_page
    page.goto(f"{live_server}/#/m/{meeting}")
    page.get_by_role("tab", name="Ask").click()
    expect(page.get_by_text("Asking questions needs an AI model")).to_be_visible()
    expect(page.get_by_role("link", name="Set one up")).to_have_attribute("href", "#settings/summary")
    expect(page.get_by_role("textbox", name="Your question")).to_be_hidden()
