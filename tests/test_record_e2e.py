"""Browser checks for recording in the browser (Chromium's fake microphone) and the
"tell me when a recording is ready" notification switch."""

import pytest

from conftest import wait_for
from test_e2e import live_server  # noqa: F401  (fixture)
from test_e2e import expect, sync_api

pytestmark = pytest.mark.e2e


@pytest.fixture
def media_page():
    try:
        pw = sync_api.sync_playwright().start()
    except Exception as e:  # pragma: no cover
        pytest.skip(f"Playwright unavailable: {e}")
    try:
        browser = pw.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
    except Exception as e:
        pw.stop()
        pytest.skip(f"Chromium not installed: {e}")
    context = browser.new_context()
    context.grant_permissions(["microphone", "notifications"])
    page = context.new_page()
    yield page
    context.close()
    browser.close()
    pw.stop()


NAMES = """
async () => {
  const r = await import('/static/js/recorder.js');
  return {
    title: r.recordingTitle(new Date(2026, 11, 8, 9, 5)),
    clock: [r.elapsedLabel(65.7), r.elapsedLabel(3725)],
    joined: Array.from(r.joinBlocks([new Int16Array([1, 2]), new Int16Array([3])])),
  };
}
"""


def test_recorder_helpers(live_server, media_page):  # noqa: F811
    media_page.goto(live_server + "/")
    got = media_page.evaluate(NAMES)
    assert got["title"] == "Recording 2026-12-08 09-05"
    assert got["clock"] == ["01:05", "1:02:05"]
    assert got["joined"] == [1, 2, 3]


def test_record_shows_the_draft_then_queues_the_full_transcript(live_server, media_page, client, fake_pipeline):  # noqa: F811
    page = media_page
    page.goto(live_server + "/")
    page.get_by_role("button", name="Record", exact=True).click()
    expect(page.get_by_role("timer")).to_be_visible()
    expect(page.get_by_role("heading", name="Live transcript")).to_be_visible()
    meetings = wait_for(lambda: client.get("/api/meetings").json() or None)
    rec = meetings[0]
    assert rec["status"] == "recording" and rec["title"].startswith("Recording ")
    page.wait_for_timeout(2000)
    expect(page.get_by_role("timer")).not_to_have_text("00:00")
    page.get_by_role("button", name="Stop and transcribe").click()
    # the end of the recording is drafted on Stop, then the meeting goes to the queue
    expect(page.get_by_role("log").get_by_text("Draft chunk 1.")).to_be_visible()
    expect(page.get_by_text("Added to the queue to be transcribed in full.")).to_be_visible()
    expect(page.get_by_role("timer")).to_be_hidden()
    assert sum(fake_pipeline.live_chunks) > 16000                # over a second of audio arrived
    done = wait_for(lambda: (m := client.get(f"/api/meetings/{rec['id']}").json()["meta"])["status"] == "done" and m)
    assert done["live"] is True

    # the meeting has a Compare tab with the draft beside the full transcript
    page.get_by_role("link", name="Open the meeting").click()
    page.get_by_role("tab", name="Compare").click()
    expect(page.get_by_text("of the words are the same")).to_be_visible()
    expect(page.get_by_role("columnheader", name="While recording")).to_be_visible()
    expect(page.get_by_role("table").get_by_text("Draft", exact=False).first).to_be_visible()


def test_discard_removes_the_recording(live_server, media_page, client, data_dir):  # noqa: F811
    page = media_page
    page.goto(live_server + "/")
    page.get_by_role("button", name="Record", exact=True).click()
    expect(page.get_by_role("timer")).to_be_visible()
    wait_for(lambda: client.get("/api/meetings").json() or None)
    page.get_by_role("button", name="Discard").click()
    expect(page.get_by_role("button", name="Record", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Live transcript")).to_be_hidden()
    wait_for(lambda: client.get("/api/meetings").json() == [])


FAKE_NOTIFICATION = """
window.Notification = class {
  static permission = 'default';
  static requestPermission() { this.permission = 'granted'; return Promise.resolve('granted'); }
  constructor(title, opts) { (window.__notes = window.__notes || []).push({ title, body: opts.body, tag: opts.tag }); }
};
"""


def test_notification_switch_turns_on_and_notifies_in_the_background(live_server, media_page):  # noqa: F811
    # Headless Chromium always reports notifications as denied, so a stand-in plays the browser's part.
    page = media_page
    page.add_init_script(FAKE_NOTIFICATION)
    page.goto(live_server + "/#settings/general")
    box = page.get_by_role("checkbox", name="Tell me when a recording is ready")
    expect(box).not_to_be_checked()
    box.check()
    expect(box).to_be_checked()
    assert page.evaluate("localStorage.getItem('noterecall.notify')") == "1"
    got = page.evaluate("""async () => {
      const n = await import('/static/js/notify.js');
      const t = (k) => ({ 'notify.ready': 'Recording ready', 'notify.failed': 'Recording failed' })[k];
      const shown = n.notifyFinished({ id: 'a', title: 'Standup' }, 'ready', t);   // tab in front: nothing
      Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
      n.notifyFinished({ id: 'b', title: 'Budget' }, 'ready', t);
      n.notifyFinished({ id: 'c', title: 'Ops' }, 'processing', t);               // not finished: nothing
      return { state: n.notifyState(), shown, notes: window.__notes || [] };
    }""")
    assert got["state"] == "on" and got["shown"] is None
    assert got["notes"] == [{"title": "Recording ready", "body": "Budget", "tag": "noterecall-b"}]


def test_notification_switch_is_disabled_when_blocked(live_server, media_page):  # noqa: F811
    page = media_page
    page.add_init_script("window.Notification = class { static permission = 'denied'; static requestPermission() { return Promise.resolve('denied'); } };")
    page.goto(live_server + "/#settings/general")
    expect(page.get_by_role("checkbox", name="Tell me when a recording is ready")).to_be_disabled()
    expect(page.get_by_text("This browser has blocked notifications")).to_be_visible()
