"""Browser checks for the watch folder setting, restoring a backup, and the meeting's backup link."""

import pytest

from conftest import make_wav_bytes
from test_corrections import seed
from test_e2e import browser_page, live_server  # noqa: F401  (fixtures)
from test_e2e import expect

pytestmark = pytest.mark.e2e


def test_watch_folder_says_whether_it_can_watch(live_server, browser_page, tmp_path):  # noqa: F811
    page = browser_page
    page.goto(live_server + "/#settings/general")
    box = page.get_by_role("textbox", name="Folder on this computer")
    box.fill(str(tmp_path / "missing"))
    expect(page.get_by_text("That folder does not exist.")).to_be_visible()
    (tmp_path / "in").mkdir()
    box.fill(str(tmp_path / "in"))
    expect(page.get_by_text("Watching. Nothing new yet.")).to_be_visible()


def test_backup_link_and_restore(live_server, browser_page, client, data_dir, tmp_path):  # noqa: F811
    seed(data_dir, mid="m1")
    (data_dir / "m1" / "audio.wav").write_bytes(make_wav_bytes(seconds=1))
    page = browser_page
    page.goto(f"{live_server}/#/m/m1")
    page.get_by_role("button", name="More actions").click()
    link = page.get_by_role("menuitem", name="Download backup (.zip)")
    expect(link).to_have_attribute("href", "/api/meetings/m1/backup")
    with page.expect_download() as dl:
        link.click()
    path = tmp_path / "b.zip"
    dl.value.save_as(path)

    page.goto(live_server + "/#settings/general")
    page.locator("input[type=file][accept^='.zip']").set_input_files(str(path))
    expect(page.get_by_text("Restored 1 meeting.")).to_be_visible()
    page.get_by_role("button", name="Close").first.click()
    expect(page.get_by_text("Standup")).to_have_count(2)
