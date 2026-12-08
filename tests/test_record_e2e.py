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
    name: r.recordingName(new Date(2026, 11, 8, 9, 5), 'webm'),
    clock: [r.elapsedLabel(65.7), r.elapsedLabel(3725)],
    ext: [r.extensionFor('audio/webm;codecs=opus'), r.extensionFor('audio/ogg'), r.extensionFor('audio/mp4')],
    pick: r.pickType((t) => t === 'audio/webm'),
  };
}
"""


def test_recorder_helpers(live_server, media_page):  # noqa: F811
    media_page.goto(live_server + "/")
    got = media_page.evaluate(NAMES)
    assert got["name"] == "Recording 2026-12-08 09-05.webm"
    assert got["clock"] == ["01:05", "1:02:05"]
    assert got["ext"] == ["webm", "ogg", "m4a"]
    assert got["pick"] == "audio/webm"


def test_record_stop_and_it_is_queued(live_server, media_page, client):  # noqa: F811
    page = media_page
    page.goto(live_server + "/")
    page.get_by_role("button", name="Record", exact=True).click()
    expect(page.get_by_role("timer")).to_be_visible()
    page.wait_for_timeout(1500)
    expect(page.get_by_role("timer")).not_to_have_text("00:00")
    page.get_by_role("button", name="Stop and transcribe").click()
    meetings = wait_for(lambda: client.get("/api/meetings").json() or None)
    items = meetings if isinstance(meetings, list) else meetings.get("meetings", [])
    assert any(m["title"].startswith("Recording ") for m in items)
    expect(page.get_by_role("timer")).to_be_hidden()


def test_discard_does_not_upload(live_server, media_page, client):  # noqa: F811
    page = media_page
    page.goto(live_server + "/")
    page.get_by_role("button", name="Record", exact=True).click()
    expect(page.get_by_role("timer")).to_be_visible()
    page.get_by_role("button", name="Discard").click()
    expect(page.get_by_role("button", name="Record", exact=True)).to_be_visible()
    page.wait_for_timeout(500)
    items = client.get("/api/meetings").json()
    items = items if isinstance(items, list) else items.get("meetings", [])
    assert items == []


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
