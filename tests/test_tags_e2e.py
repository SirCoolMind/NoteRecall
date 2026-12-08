"""Browser checks for tags: tag a meeting on its page, see the tag on its row, filter the list by it."""

import pytest

from conftest import make_wav_bytes
from test_corrections import seed
from test_e2e import browser_page, live_server  # noqa: F401  (fixtures)
from test_e2e import expect

pytestmark = pytest.mark.e2e


@pytest.fixture
def two(data_dir):
    for mid, title in (("a", "Budget review"), ("b", "Ops sync")):
        seed(data_dir, mid=mid)
        meta = data_dir / mid / "meta.json"
        meta.write_text(meta.read_text(encoding="utf-8").replace('"Standup"', f'"{title}"'), encoding="utf-8")
        (data_dir / mid / "audio.wav").write_bytes(make_wav_bytes(seconds=2))


def test_tag_a_meeting_and_filter_by_it(live_server, browser_page, two):  # noqa: F811
    page = browser_page
    page.goto(f"{live_server}/#/m/a")
    expect(page.get_by_role("heading", name="Budget review")).to_be_visible()
    box = page.get_by_role("combobox", name="Add a tag")
    box.fill("Kewangan, Q4")
    box.press("Enter")
    group = page.get_by_role("group", name="Tags")
    expect(group.get_by_text("Kewangan")).to_be_visible()
    expect(group.get_by_text("Q4")).to_be_visible()
    page.get_by_role("button", name="Remove tag Q4").click()
    expect(group.get_by_text("Q4")).to_have_count(0)

    page.get_by_role("link", name="Back to schedule").click()
    chip = page.get_by_role("button", name="Kewangan", exact=True)
    expect(chip).to_be_visible()
    chip.click()
    expect(page.get_by_role("link", name="Ready. Open Budget review")).to_be_visible()
    expect(page.get_by_text("Ops sync")).to_have_count(0)
    expect(page.get_by_role("combobox", name="Filter by tag")).to_have_value("Kewangan")
    page.get_by_role("combobox", name="Filter by tag").select_option("")
    expect(page.get_by_text("Ops sync")).to_be_visible()
